"""Airtable business service: maps ClientFlow models <-> Airtable fields."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from app.constants import CURRENCY, PROPOSAL_STATUSES, SUBMISSION_STATUSES, AirtableField
from app.exceptions import AirtableError, ClientNotFoundError
from app.integrations.airtable import AirtableClient
from app.models.client import ClientCreateRequest, ClientRecord, ClientUpdateRequest

logger = logging.getLogger("clientflow.services.airtable")


def utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


class AirtableService:
    def __init__(self, client: AirtableClient) -> None:
        self._client = client

    # ------------------------------------------------------------------
    # Field mapping
    # ------------------------------------------------------------------
    @staticmethod
    def build_create_fields(
        req: ClientCreateRequest, client_id: str, idempotency_key: str
    ) -> dict[str, Any]:
        now = utc_now_iso()
        return {
            AirtableField.CLIENT_ID: client_id,
            AirtableField.IDEMPOTENCY_KEY: idempotency_key,
            AirtableField.CLIENT_NAME: req.client_name,
            AirtableField.COMPANY_NAME: req.company_name,
            AirtableField.EMAIL: str(req.email),
            AirtableField.PROJECT_GOALS: req.project_goals,
            AirtableField.BUDGET: req.budget,
            AirtableField.CURRENCY: CURRENCY,
            AirtableField.SUBMISSION_STATUS: "Received",
            AirtableField.PROPOSAL_STATUS: "Pending",
            AirtableField.CREATED_AT: now,
            AirtableField.UPDATED_AT: now,
            AirtableField.EXCEL_STATUS: "Pending",
            AirtableField.SLACK_STATUS: "Pending",
        }

    @staticmethod
    def record_to_client_record(record: dict[str, Any]) -> ClientRecord:
        fields = record.get("fields", {})
        return ClientRecord(
            client_id=str(fields.get(AirtableField.CLIENT_ID, "")),
            airtable_record_id=record.get("id", ""),
            client_name=str(fields.get(AirtableField.CLIENT_NAME, "")),
            company_name=str(fields.get(AirtableField.COMPANY_NAME, "")),
            email=str(fields.get(AirtableField.EMAIL, "")),
            project_goals=str(fields.get(AirtableField.PROJECT_GOALS, "")),
            budget=float(fields.get(AirtableField.BUDGET, 0) or 0),
            currency=str(fields.get(AirtableField.CURRENCY, CURRENCY)),
            submission_status=str(fields.get(AirtableField.SUBMISSION_STATUS, "")),
            proposal_status=str(fields.get(AirtableField.PROPOSAL_STATUS, "")),
            proposal_url=fields.get(AirtableField.PROPOSAL_URL),
            execution_id=fields.get(AirtableField.EXECUTION_ID),
            last_event=fields.get(AirtableField.LAST_EVENT),
            error_details=fields.get(AirtableField.ERROR_DETAILS),
            excel_status=fields.get(AirtableField.EXCEL_STATUS),
            slack_status=fields.get(AirtableField.SLACK_STATUS),
            created_at=fields.get(AirtableField.CREATED_AT),
            updated_at=fields.get(AirtableField.UPDATED_AT),
        )

    # ------------------------------------------------------------------
    # Lookups
    # ------------------------------------------------------------------
    async def find_by_idempotency_key(self, key: str) -> dict[str, Any] | None:
        return await self._client.find_by_formula(AirtableField.IDEMPOTENCY_KEY, key)

    async def find_by_client_id(self, client_id: str) -> dict[str, Any] | None:
        return await self._client.find_by_formula(AirtableField.CLIENT_ID, client_id)

    async def get_record(self, record_id: str) -> dict[str, Any]:
        return await self._client.get_record(record_id)

    async def get_by_client_id(self, client_id: str) -> ClientRecord:
        record = await self.find_by_client_id(client_id)
        if not record:
            raise ClientNotFoundError(f"No client found with Client ID '{client_id}'")
        return self.record_to_client_record(record)

    # ------------------------------------------------------------------
    # Mutations
    # ------------------------------------------------------------------
    async def create_client(
        self, req: ClientCreateRequest, client_id: str, idempotency_key: str
    ) -> dict[str, Any]:
        fields = self.build_create_fields(req, client_id, idempotency_key)
        record, created = await self._client.upsert_record(
            fields, merge_field=AirtableField.IDEMPOTENCY_KEY
        )
        record["_clientflow_created"] = created
        return record

    async def finalize_registration(
        self,
        record_id: str,
        *,
        excel_status: str,
        slack_status: str,
    ) -> dict[str, Any]:
        fields = {
            AirtableField.SUBMISSION_STATUS: "Registered",
            AirtableField.EXCEL_STATUS: excel_status,
            AirtableField.SLACK_STATUS: slack_status,
            AirtableField.UPDATED_AT: utc_now_iso(),
        }
        return await self._client.update_record(record_id, fields)

    async def update_proposal_status(
        self,
        record_id: str,
        *,
        proposal_status: str,
        proposal_url: str | None = None,
        error_details: str | None = None,
        execution_id: str | None = None,
        last_event: str | None = None,
    ) -> dict[str, Any]:
        if proposal_status not in PROPOSAL_STATUSES:
            raise AirtableError(f"Invalid proposal status '{proposal_status}'")
        fields: dict[str, Any] = {
            AirtableField.PROPOSAL_STATUS: proposal_status,
            AirtableField.UPDATED_AT: utc_now_iso(),
        }
        if proposal_url is not None:
            fields[AirtableField.PROPOSAL_URL] = proposal_url
        if error_details is not None:
            fields[AirtableField.ERROR_DETAILS] = error_details
        if execution_id is not None:
            fields[AirtableField.EXECUTION_ID] = execution_id
        if last_event is not None:
            fields[AirtableField.LAST_EVENT] = last_event
        return await self._client.update_record(record_id, fields)

    async def list_clients(
        self, *, page_size: int = 100, offset: str | None = None
    ) -> tuple[list[dict[str, Any]], str | None]:
        return await self._client.list_records(
            page_size=page_size,
            offset=offset,
            sort_field=AirtableField.CREATED_AT,
            sort_direction="desc",
        )

    async def apply_client_update(
        self, client_id: str, update: ClientUpdateRequest
    ) -> ClientRecord:
        record = await self.find_by_client_id(client_id)
        if not record:
            raise ClientNotFoundError(f"No client found with Client ID '{client_id}'")
        fields: dict[str, Any] = {}
        if update.client_name is not None:
            fields[AirtableField.CLIENT_NAME] = update.client_name
        if update.company_name is not None:
            fields[AirtableField.COMPANY_NAME] = update.company_name
        if update.email is not None:
            fields[AirtableField.EMAIL] = str(update.email)
        if update.project_goals is not None:
            fields[AirtableField.PROJECT_GOALS] = update.project_goals
        if update.budget is not None:
            fields[AirtableField.BUDGET] = update.budget
        if update.submission_status is not None:
            value = update.submission_status.value.capitalize()
            if value not in SUBMISSION_STATUSES:
                raise AirtableError(f"Invalid submission status '{value}'")
            fields[AirtableField.SUBMISSION_STATUS] = value
        if update.proposal_status is not None:
            value = update.proposal_status.value.capitalize()
            if value not in PROPOSAL_STATUSES:
                raise AirtableError(f"Invalid proposal status '{value}'")
            fields[AirtableField.PROPOSAL_STATUS] = value
        if update.proposal_url is not None:
            fields[AirtableField.PROPOSAL_URL] = update.proposal_url
        if not fields:
            return self.record_to_client_record(record)
        fields[AirtableField.UPDATED_AT] = utc_now_iso()
        updated = await self._client.update_record(record["id"], fields)
        return self.record_to_client_record(updated)
