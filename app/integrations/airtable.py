"""Thin async Airtable Web API client (Personal Access Token auth).

Implements create / get / list / update with:
- ``typecast`` enabled so plain strings map onto Airtable field types.
- ``filterByFormula``-based lookups (idempotency key, client id).
- 429 rate-limit handling with exponential backoff / ``Retry-After``.
- Request timeouts.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any
from urllib.parse import quote

import httpx

from app.exceptions import AirtableError

logger = logging.getLogger("clientflow.integrations.airtable")

AIRTABLE_API_BASE = "https://api.airtable.com/v0"


def escape_formula_value(value: str) -> str:
    """Escape a literal for use inside Airtable ``filterByFormula`` single quotes."""
    return str(value).replace("\\", "\\\\").replace("'", "\\'")


class AirtableClient:
    """Async wrapper around the Airtable REST API for one table."""

    def __init__(
        self,
        token: str,
        base_id: str,
        table_name: str,
        *,
        timeout: float = 30.0,
        max_retries: int = 3,
    ) -> None:
        if not token:
            raise AirtableError("Airtable token is not configured")
        if not base_id:
            raise AirtableError("Airtable base id is not configured")
        self._token = token
        self._table_url = f"{AIRTABLE_API_BASE}/{base_id}/{quote(table_name, safe='')}"
        self._timeout = timeout
        self._max_retries = max(0, max_retries)

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
        }

    async def _request(
        self,
        method: str,
        url: str,
        *,
        json: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        last_error: AirtableError | None = None
        for attempt in range(self._max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    response = await client.request(
                        method, url, json=json, params=params, headers=self._headers()
                    )
            except httpx.TimeoutException as exc:
                raise AirtableError(f"Airtable request timed out: {exc}", status_code=504) from exc
            except httpx.HTTPError as exc:
                raise AirtableError(f"Airtable connection error: {exc}", status_code=502) from exc

            if response.status_code == 429 and attempt < self._max_retries:
                retry_after = response.headers.get("Retry-After")
                delay = (
                    float(retry_after) if retry_after and retry_after.isdigit() else (2**attempt)
                )
                logger.warning("Airtable rate limited (429); retrying in %.1fs", delay)
                await asyncio.sleep(delay)
                continue
            if response.status_code == 429:
                last_error = AirtableError(
                    "Airtable rate limit exceeded after retries",
                    status_code=503,
                    airtable_status=429,
                )

            return self._parse(response)

        assert last_error is not None
        raise last_error or AirtableError(
            "Airtable rate limit exceeded after retries", status_code=429
        )

    @staticmethod
    def _parse(response: httpx.Response) -> dict[str, Any]:
        if 200 <= response.status_code < 300:
            return response.json() if response.content else {}

        try:
            body = response.json()
        except ValueError:
            body = None

        message: str
        error_type: str | None = None
        if isinstance(body, dict):
            err = body.get("error")
            if isinstance(err, dict):
                message = str(err.get("message") or err)
                error_type = err.get("type")
            else:
                message = str(err)
        else:
            message = response.text or response.reason_phrase

        if error_type:
            message = f"{message} (Airtable error type: {error_type})"
        logger.error("Airtable API error %s: %s", response.status_code, message)
        if response.status_code == 404:
            http_status = 404
        elif response.status_code == 429:
            http_status = 503
        else:
            http_status = 502
        raise AirtableError(
            f"Airtable API error ({response.status_code}): {message}",
            status_code=http_status,
            airtable_status=response.status_code,
        )

    # ------------------------------------------------------------------
    # Record operations
    # ------------------------------------------------------------------
    async def create_record(self, fields: dict[str, Any]) -> dict[str, Any]:
        body = {"records": [{"fields": fields}], "typecast": True}
        data = await self._request("POST", self._table_url, json=body)
        return data["records"][0]

    async def upsert_record(
        self, fields: dict[str, Any], *, merge_field: str
    ) -> tuple[dict[str, Any], bool]:
        body = {
            "performUpsert": {"fieldsToMergeOn": [merge_field]},
            "records": [{"fields": fields}],
            "typecast": True,
        }
        data = await self._request("PATCH", self._table_url, json=body)
        records = data.get("records", [])
        if not records:
            raise AirtableError("Airtable upsert returned no records")

        record = records[0]
        record_id = record.get("id")
        created_ids = set(data.get("createdRecords", []))
        updated_ids = set(data.get("updatedRecords", []))
        if record_id in created_ids:
            created = True
        elif record_id in updated_ids:
            created = False
        else:
            created = True
        return record, created

    async def get_record(self, record_id: str) -> dict[str, Any]:
        return await self._request("GET", f"{self._table_url}/{record_id}")

    async def update_record(self, record_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        body = {"fields": fields, "typecast": True}
        return await self._request("PATCH", f"{self._table_url}/{record_id}", json=body)

    async def delete_record(self, record_id: str) -> dict[str, Any]:
        return await self._request("DELETE", f"{self._table_url}/{record_id}")

    async def list_records(
        self,
        *,
        filter_by_formula: str | None = None,
        page_size: int = 100,
        offset: str | None = None,
        sort_field: str | None = None,
        sort_direction: str = "desc",
    ) -> tuple[list[dict[str, Any]], str | None]:
        params: dict[str, Any] = {"pageSize": min(max(page_size, 1), 100)}
        if filter_by_formula:
            params["filterByFormula"] = filter_by_formula
        if offset:
            params["offset"] = offset
        if sort_field:
            params["sort[0][field]"] = sort_field
            params["sort[0][direction]"] = sort_direction
        data = await self._request("GET", self._table_url, params=params)
        return data.get("records", []), data.get("offset")

    async def find_by_formula(self, field_name: str, value: str) -> dict[str, Any] | None:
        formula = f"{{{field_name}}}='{escape_formula_value(value)}'"
        records, _ = await self.list_records(filter_by_formula=formula, page_size=1)
        return records[0] if records else None
