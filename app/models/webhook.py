"""Webhook callback models for Phase 7 -> FastAPI status updates."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProposalEvent(str, Enum):
    proposal_started = "proposal_started"
    proposal_generated = "proposal_generated"
    proposal_sent = "proposal_sent"
    proposal_failed = "proposal_failed"
    email_failed = "email_failed"


# Event -> Airtable "Proposal Status" mapping (see docs/api_contracts.md).
PROPOSAL_EVENT_TARGET_STATUS: dict[str, str] = {
    ProposalEvent.proposal_started.value: "Processing",
    ProposalEvent.proposal_generated.value: "Generated",
    ProposalEvent.proposal_sent.value: "Sent",
    ProposalEvent.proposal_failed.value: "Failed",
    ProposalEvent.email_failed.value: "Failed",
}


class WebhookPayload(BaseModel):
    """Callback payload posted by the Phase 7 workflow."""

    model_config = ConfigDict(extra="forbid")

    client_id: str = Field(..., min_length=1)
    airtable_record_id: str = Field(..., min_length=1)
    execution_id: str | None = None
    event_id: str = Field(..., min_length=1)
    event: ProposalEvent
    status: str = "success"
    proposal_url: str | None = None
    message: str | None = None
    error_details: str | None = None
    occurred_at: datetime

    @field_validator("occurred_at")
    @classmethod
    def _ensure_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


class WebhookAck(BaseModel):
    """Response returned to the Phase 7 callback."""

    success: bool
    event_id: str
    event: str
    client_id: str
    airtable_record_id: str
    status: str  # "accepted" | "duplicate" | "ignored" | "client_not_found"
    airtable_updated: bool
    message: str
