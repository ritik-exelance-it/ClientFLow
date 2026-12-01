"""Local Excel reporting store (OpenPyXL) with single-process file locking.

This is a *reporting copy* of the data that lives in Airtable. Airtable remains
the central source of truth. The workbook is created on first use and rows are
keyed by ``Client ID`` so re-registration or proposal-status callbacks update
rather than duplicate.

LIMITATION: file locking is process-local (a :class:`threading.Lock`). It is
safe for a single FastAPI worker process. In a multi-instance deployment each
instance would need its own workbook, or this should be replaced by a shared
store. See docs/deployment.md.
"""

from __future__ import annotations

import asyncio
import logging
import threading
from pathlib import Path
from typing import Any
from zipfile import BadZipFile

from openpyxl import Workbook, load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from app.constants import EXCEL_HEADERS
from app.exceptions import ExcelError

logger = logging.getLogger("clientflow.integrations.excel")


class ExcelStore:
    def __init__(self, file_path: str) -> None:
        self._path = Path(file_path)
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # Synchronous core (runs in a worker thread)
    # ------------------------------------------------------------------
    def _ensure_workbook(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        if not self._path.exists():
            wb = Workbook()
            ws = wb.active
            ws.title = "Clients"
            ws.append(list(EXCEL_HEADERS))
            try:
                wb.save(self._path)
            except OSError as exc:
                raise ExcelError(f"Could not create Excel workbook at {self._path}: {exc}") from exc

    def _load_worksheet(self):
        try:
            wb = load_workbook(self._path)
        except (OSError, BadZipFile, InvalidFileException) as exc:
            raise ExcelError(f"Could not open Excel workbook at {self._path}: {exc}") from exc
        if "Clients" not in wb.sheetnames:
            ws = wb.create_sheet("Clients")
            ws.append(list(EXCEL_HEADERS))
        ws = wb["Clients"]
        # Repair a manually-created or partial header row instead of mixing rows
        # with missing/incorrect columns.
        if ws.max_row == 0:
            for col, header in enumerate(EXCEL_HEADERS, start=1):
                ws.cell(row=1, column=col, value=header)
        else:
            for col, header in enumerate(EXCEL_HEADERS, start=1):
                if ws.cell(row=1, column=col).value != header:
                    ws.cell(row=1, column=col, value=header)
        return wb, ws

    @staticmethod
    def _find_row_index(ws, client_id: str) -> int | None:
        for row_idx in range(2, ws.max_row + 1):
            if ws.cell(row=row_idx, column=1).value == client_id:
                return row_idx
        return None

    def _sync_upsert(self, row: dict[str, Any]) -> str:
        with self._lock:
            self._ensure_workbook()
            wb, ws = self._load_worksheet()
            client_id = row.get(EXCEL_HEADERS[0])
            if not client_id:
                raise ExcelError("Excel row is missing the Client ID")
            row_idx = self._find_row_index(ws, client_id)
            if row_idx is None:
                ws.append([row.get(h, "") for h in EXCEL_HEADERS])
                result = "appended"
            else:
                for col, header in enumerate(EXCEL_HEADERS, start=1):
                    if header in row:
                        ws.cell(row=row_idx, column=col, value=row.get(header))
                result = "updated"
            try:
                wb.save(self._path)
            except OSError as exc:
                raise ExcelError(f"Could not save Excel workbook at {self._path}: {exc}") from exc
            return result

    def _sync_update_status(
        self, client_id: str, proposal_status: str, proposal_url: str | None
    ) -> bool:
        with self._lock:
            self._ensure_workbook()
            wb, ws = self._load_worksheet()
            row_idx = self._find_row_index(ws, client_id)
            if row_idx is None:
                return False
            headers = list(EXCEL_HEADERS)
            ws.cell(row=row_idx, column=headers.index("Proposal Status") + 1, value=proposal_status)
            if proposal_url is not None:
                ws.cell(row=row_idx, column=headers.index("Proposal URL") + 1, value=proposal_url)
            try:
                wb.save(self._path)
            except OSError as exc:
                raise ExcelError(f"Could not save Excel workbook at {self._path}: {exc}") from exc
            return True

    # ------------------------------------------------------------------
    # Async public API
    # ------------------------------------------------------------------
    async def upsert_client_row(self, row: dict[str, Any]) -> str:
        """Append or update a client row keyed by Client ID. Returns 'appended'/'updated'."""
        return await asyncio.to_thread(self._sync_upsert, row)

    async def update_proposal_status(
        self, client_id: str, proposal_status: str, proposal_url: str | None = None
    ) -> bool:
        """Update an existing row's proposal status. Returns False if the row was not found."""
        return await asyncio.to_thread(
            self._sync_update_status, client_id, proposal_status, proposal_url
        )
