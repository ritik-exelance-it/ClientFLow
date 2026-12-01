"""Shared response models (integration status, create response, list response)."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field

from app.models.client import ClientRecord


class IntegrationResult(str, Enum):
    success = "success"
    warning = "warning"
    failed = "failed"
    skipped = "skipped"


class IntegrationDetail(BaseModel):
    status: IntegrationResult
    message: str | None = None


class ClientCreateResponse(BaseModel):
    """Response for ``POST /api/v1/clients``.

    ``submission_status`` is ``registered`` for a fresh registration and
    ``duplicate`` for an idempotent replay (same idempotency key already seen).
    """

    success: bool
    client_id: str
    airtable_record_id: str
    submission_status: str = Field(description="registered | duplicate")
    proposal_status: str = "pending"
    idempotency_key: str | None = None
    integrations: dict[str, IntegrationDetail]
    message: str


class ClientListResponse(BaseModel):
    """Response for ``GET /api/v1/clients``."""

    success: bool
    clients: list[ClientRecord]
    total_returned: int
    offset: str | None = Field(
        default=None, description="Airtable pagination token for the next page"
    )
    message: str = "OK"


class ErrorResponse(BaseModel):
    """Structured error body returned for non-2xx responses."""

    success: bool = False
    error: dict[str, str]
    message: str
