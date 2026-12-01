"""Central business orchestration: registration, retrieval, and webhook handling.

Design notes
------------
* **Idempotency**: each registration is serialised per idempotency key with an
  in-process :class:`asyncio.Lock`, then checked against Airtable. An existing
  key returns the already-created record (status ``duplicate``) instead of
  creating a second one. n8n's IF node skips Phase 7 for duplicates, which also
  prevents duplicate proposal emails on HTTP retries. See docs/architecture.md
  for the full strategy and its limitations.

* **Non-blocking secondary integrations**: Excel and Slack run after Airtable
  succeeds. Their failure is recorded as a *warning* (Airtable stays the source
  of truth and Phase 7 still triggers).

* **Webhook callbacks**: deduplicated by ``event_id`` (in-process bounded set),
  associated against the Airtable record, and protected against stale events
  that would regress a newer successful state (``Sent`` is terminal).
"""

from __future__ import annotations

import asyncio
import logging
from collections import deque
from contextlib import suppress
from datetime import datetime

from app.constants import (
    PROPOSAL_STATUS_ORDER,
    TERMINAL_PROPOSAL_STATUSES,
    AirtableField,
)
from app.exceptions import AirtableError
from app.models.client import ClientCreateRequest, ClientRecord, ClientUpdateRequest
from app.models.responses import (
    ClientCreateResponse,
    ClientListResponse,
    IntegrationDetail,
    IntegrationResult,
)
from app.models.webhook import (
    PROPOSAL_EVENT_TARGET_STATUS,
    ProposalEvent,
    WebhookAck,
    WebhookPayload,
)
from app.services.airtable_service import AirtableService
from app.services.excel_service import ExcelService
from app.services.slack_service import SlackService
from app.utils.client_id import (
    generate_client_id,
    generate_idempotency_key,
    normalize_idempotency_key,
)
from app.utils.persistent_events import PersistentEventStore

logger = logging.getLogger("clientflow.services.client")


class _BoundedSet:
    """Thread/async-safe-ish bounded FIFO set for dedup memory."""

    def __init__(self, maxsize: int = 10_000) -> None:
        self._set: set[str] = set()
        self._order: deque[str] = deque()
        self._maxsize = maxsize

    def add(self, item: str) -> bool:
        if item in self._set:
            return False
        self._set.add(item)
        self._order.append(item)
        while len(self._order) > self._maxsize:
            old = self._order.popleft()
            self._set.discard(old)
        return True

    def clear(self) -> None:
        self._set.clear()
        self._order.clear()

    def discard(self, item: str) -> None:
        self._set.discard(item)
        with suppress(ValueError):
            self._order.remove(item)

    def __contains__(self, item: str) -> bool:
        return item in self._set


# Process-wide state so dedup/locking survives across requests. Cleared in
# tests via reset_clientflow_state().
_SEEN_EVENTS = _BoundedSet()
_IDEM_LOCKS: dict[str, asyncio.Lock] = {}
_IDEM_GUARD = asyncio.Lock()
_EVENT_STORE: PersistentEventStore | None = None
_EVENT_STORE_PATH: str | None = None


def _get_event_store() -> PersistentEventStore:
    global _EVENT_STORE, _EVENT_STORE_PATH
    from app.config import get_settings

    path = get_settings().callback_event_store_path
    if _EVENT_STORE is None or path != _EVENT_STORE_PATH:
        _EVENT_STORE = PersistentEventStore(path)
        _EVENT_STORE_PATH = path
    return _EVENT_STORE


def reset_clientflow_state() -> None:
    """Clear in-process dedup/lock state (used by tests)."""
    _SEEN_EVENTS.clear()
    _IDEM_LOCKS.clear()
    if _EVENT_STORE is not None:
        _EVENT_STORE.clear()


def _should_apply(current_status: str, event: ProposalEvent) -> bool:
    """Decide whether a callback event should update the record.

    ``Sent`` is terminal-success and is never overwritten. ``Failed`` events
    apply to any non-``Sent`` status. Success events only progress strictly
    forward; ``proposal_started`` only transitions out of ``Pending``.
    """
    current = current_status or "Pending"
    if current == "Sent":
        return False
    target = PROPOSAL_EVENT_TARGET_STATUS[event.value]
    if target == "Failed":
        return True
    if event is ProposalEvent.proposal_started:
        return current == "Pending"
    current_rank = PROPOSAL_STATUS_ORDER.get(current, 0)  # Failed/Pending -> 0
    target_rank = PROPOSAL_STATUS_ORDER.get(target, 0)
    return target_rank > current_rank


class ClientService:
    def __init__(self, airtable: AirtableService, excel: ExcelService, slack: SlackService) -> None:
        self._airtable = airtable
        self._excel = excel
        self._slack = slack

    # ------------------------------------------------------------------
    # Registration
    # ------------------------------------------------------------------
    async def _lock_for(self, key: str) -> asyncio.Lock:
        async with _IDEM_GUARD:
            lock = _IDEM_LOCKS.get(key)
            if lock is None:
                lock = asyncio.Lock()
                _IDEM_LOCKS[key] = lock
            return lock

    async def register_client(
        self, req: ClientCreateRequest, idempotency_key: str | None
    ) -> tuple[int, ClientCreateResponse]:
        key = normalize_idempotency_key(idempotency_key) or generate_idempotency_key()
        lock = await self._lock_for(key)
        async with lock:
            existing = await self._airtable.find_by_idempotency_key(key)
            if existing:
                return 200, self._duplicate_response(existing, key)

            client_id = generate_client_id()
            # Airtable is the anchor; its failure aborts the whole flow.
            record = await self._airtable.create_client(req, client_id, key)
            if record.pop("_clientflow_created", True) is False:
                return 200, self._duplicate_response(record, key)
            record_id = record["id"]
            fields = record.get("fields", {})
            created_at = fields.get(AirtableField.CREATED_AT) or datetime.utcnow().isoformat()

            excel_detail = await self._excel.append_client(req, client_id, str(created_at))
            slack_detail = await self._slack.notify_new_client(req, client_id)

            excel_status = (
                "Success" if excel_detail.status is IntegrationResult.success else "Failed"
            )
            slack_status = (
                "Success" if slack_detail.status is IntegrationResult.success else "Failed"
            )

            finalize_warning = False
            try:
                await self._airtable.finalize_registration(
                    record_id, excel_status=excel_status, slack_status=slack_status
                )
            except AirtableError as exc:
                logger.error("Airtable finalize failed for %s: %s", client_id, exc)
                finalize_warning = True

            return 201, self._success_response(
                client_id, record_id, key, excel_detail, slack_detail, finalize_warning
            )

    @staticmethod
    def _success_response(
        client_id: str,
        record_id: str,
        key: str,
        excel_detail: IntegrationDetail,
        slack_detail: IntegrationDetail,
        finalize_warning: bool,
    ) -> ClientCreateResponse:
        integrations = {
            "airtable": IntegrationDetail(status=IntegrationResult.success),
            "excel": excel_detail,
            "slack": slack_detail,
        }
        warnings = [
            name
            for name, detail in (("excel", excel_detail), ("slack", slack_detail))
            if detail.status is not IntegrationResult.success
        ]
        message = "Client registered successfully"
        if warnings:
            message += f" (non-blocking warnings: {', '.join(warnings)})"
        if finalize_warning:
            message += "; Airtable status finalization pending"
        return ClientCreateResponse(
            success=True,
            client_id=client_id,
            airtable_record_id=record_id,
            submission_status="registered",
            proposal_status="pending",
            idempotency_key=key,
            integrations=integrations,
            message=message,
        )

    @staticmethod
    def _duplicate_response(existing_record: dict, key: str) -> ClientCreateResponse:
        fields = existing_record.get("fields", {})
        client_id = str(fields.get(AirtableField.CLIENT_ID, ""))
        record_id = str(existing_record.get("id", ""))
        proposal_status = str(fields.get(AirtableField.PROPOSAL_STATUS) or "Pending").lower()
        return ClientCreateResponse(
            success=True,
            client_id=client_id,
            airtable_record_id=record_id,
            submission_status="duplicate",
            proposal_status=proposal_status,
            idempotency_key=key,
            integrations={
                "airtable": IntegrationDetail(
                    status=IntegrationResult.success, message="existing record"
                ),
                "excel": IntegrationDetail(
                    status=IntegrationResult.skipped, message="idempotent replay"
                ),
                "slack": IntegrationDetail(
                    status=IntegrationResult.skipped, message="idempotent replay"
                ),
            },
            message="Client already registered (idempotent replay)",
        )

    # ------------------------------------------------------------------
    # Retrieval / update
    # ------------------------------------------------------------------
    async def list_clients(
        self, *, page_size: int = 100, offset: str | None = None
    ) -> ClientListResponse:
        records, next_offset = await self._airtable.list_clients(page_size=page_size, offset=offset)
        clients = [AirtableService.record_to_client_record(r) for r in records]
        return ClientListResponse(
            success=True, clients=clients, total_returned=len(clients), offset=next_offset
        )

    async def get_client(self, client_id: str) -> ClientRecord:
        return await self._airtable.get_by_client_id(client_id)

    async def update_client(self, client_id: str, update: ClientUpdateRequest) -> ClientRecord:
        return await self._airtable.apply_client_update(client_id, update)

    # ------------------------------------------------------------------
    # Webhook callback from Phase 7
    # ------------------------------------------------------------------
    async def process_webhook(self, payload: WebhookPayload) -> tuple[int, WebhookAck]:
        def ack(
            status: str, *, airtable_updated: bool, message: str, success: bool = True
        ) -> WebhookAck:
            return WebhookAck(
                success=success,
                event_id=payload.event_id,
                event=payload.event.value,
                client_id=payload.client_id,
                airtable_record_id=payload.airtable_record_id,
                status=status,
                airtable_updated=airtable_updated,
                message=message,
            )

        # 1. Deduplicate only events that were successfully processed or
        # deliberately ignored. Failures remain retryable.
        event_store = await asyncio.to_thread(_get_event_store)
        reserved = await asyncio.to_thread(event_store.reserve, payload.event_id)
        if not reserved or payload.event_id in _SEEN_EVENTS:
            if reserved:
                await asyncio.to_thread(event_store.release, payload.event_id)
            return 200, ack(
                "duplicate", airtable_updated=False, message="Duplicate event already processed"
            )

        # 2. Verify the Airtable record exists and belongs to this client_id.
        try:
            record = await self._airtable.get_record(payload.airtable_record_id)
        except AirtableError as exc:
            if exc.airtable_status == 404:
                await asyncio.to_thread(event_store.release, payload.event_id)
                return 404, ack(
                    "client_not_found",
                    airtable_updated=False,
                    success=False,
                    message=f"Airtable record not found: {payload.airtable_record_id}",
                )
            logger.error("Airtable lookup failed in webhook: %s", exc)
            await asyncio.to_thread(event_store.release, payload.event_id)
            return 502, ack(
                "error", airtable_updated=False, success=False, message="Airtable lookup failed"
            )

        fields = record.get("fields", {})
        if str(fields.get(AirtableField.CLIENT_ID, "")) != payload.client_id:
            logger.warning(
                "Webhook association mismatch: payload client_id=%s record client_id=%s",
                payload.client_id,
                fields.get(AirtableField.CLIENT_ID),
            )
            await asyncio.to_thread(event_store.release, payload.event_id)
            return 404, ack(
                "client_not_found",
                airtable_updated=False,
                success=False,
                message="client_id does not match the Airtable record",
            )

        # 3. Stale-event protection.
        current_status = str(fields.get(AirtableField.PROPOSAL_STATUS) or "Pending")
        if current_status in TERMINAL_PROPOSAL_STATUSES or not _should_apply(
            current_status, payload.event
        ):
            await asyncio.to_thread(event_store.complete, payload.event_id)
            _SEEN_EVENTS.add(payload.event_id)
            return 200, ack(
                "ignored",
                airtable_updated=False,
                message=f"Event '{payload.event.value}' is stale relative to current status '{current_status}'",
            )

        # 4. Apply the update to Airtable.
        target_status = PROPOSAL_EVENT_TARGET_STATUS[payload.event.value]
        is_failure = payload.event.value in ("proposal_failed", "email_failed")
        error_details = payload.error_details if is_failure else None
        try:
            await self._airtable.update_proposal_status(
                payload.airtable_record_id,
                proposal_status=target_status,
                proposal_url=payload.proposal_url,
                error_details=error_details,
                execution_id=payload.execution_id,
                last_event=payload.event.value,
            )
        except AirtableError as exc:
            logger.error("Airtable proposal-status update failed: %s", exc)
            await asyncio.to_thread(event_store.release, payload.event_id)
            return 502, ack(
                "error", airtable_updated=False, success=False, message="Airtable update failed"
            )

        # 5. Best-effort Excel reporting copy update (non-fatal).
        try:
            await self._excel.update_proposal_status(
                payload.client_id, target_status, payload.proposal_url
            )
        except Exception as exc:  # noqa: BLE001 - reporting copy must not break the callback
            logger.warning("Excel status sync failed for %s: %s", payload.client_id, exc)

        await asyncio.to_thread(event_store.complete, payload.event_id)
        _SEEN_EVENTS.add(payload.event_id)
        return 200, ack("accepted", airtable_updated=True, message="Callback processed")
