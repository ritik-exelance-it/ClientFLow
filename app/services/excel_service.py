"""Excel reporting service (appends/updates client rows)."""

from __future__ import annotations

import logging

from app.constants import CURRENCY
from app.exceptions import ExcelError
from app.integrations.excel import ExcelStore
from app.models.client import ClientCreateRequest
from app.models.responses import IntegrationDetail, IntegrationResult

logger = logging.getLogger("clientflow.services.excel")


class ExcelService:
    def __init__(self, store: ExcelStore) -> None:
        self._store = store

    async def append_client(
        self,
        req: ClientCreateRequest,
        client_id: str,
        created_at: str,
        submission_status: str = "Registered",
        proposal_status: str = "Pending",
    ) -> IntegrationDetail:
        row = {
            "Client ID": client_id,
            "Client Name": req.client_name,
            "Company Name": req.company_name,
            "Email": str(req.email),
            "Project Goals": req.project_goals,
            "Budget": req.budget,
            "Currency": CURRENCY,
            "Created At": created_at,
            "Submission Status": submission_status,
            "Proposal Status": proposal_status,
            "Proposal URL": "",
        }
        try:
            await self._store.upsert_client_row(row)
            return IntegrationDetail(status=IntegrationResult.success)
        except ExcelError as exc:
            logger.warning("Excel append failed for %s: %s", client_id, exc)
            return IntegrationDetail(status=IntegrationResult.warning, message=str(exc))

    async def update_proposal_status(
        self, client_id: str, proposal_status: str, proposal_url: str | None = None
    ) -> bool:
        return await self._store.update_proposal_status(client_id, proposal_status, proposal_url)
