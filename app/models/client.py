"""Client request/response models and lifecycle enums."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class SubmissionStatus(str, Enum):
    received = "received"
    registered = "registered"
    failed = "failed"


class ProposalStatus(str, Enum):
    pending = "pending"
    processing = "processing"
    generated = "generated"
    sent = "sent"
    failed = "failed"


CURRENCY = "INR"


def _require_min(length: int):
    def _validator(value: str) -> str:
        cleaned = (value or "").strip()
        if len(cleaned) < length:
            raise ValueError(f"must be at least {length} non-whitespace character(s)")
        return cleaned

    return _validator


class ClientCreateRequest(BaseModel):
    """Payload sent by the n8n Client Intake workflow to ``POST /clients``."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)

    client_name: str = Field(..., description="Client's full name")
    company_name: str = Field(..., description="Client's company name")
    email: EmailStr
    project_goals: str = Field(..., description="What the client wants built")
    budget: float = Field(..., description="Estimated budget in INR (must be positive)")

    # Trim then enforce minimum lengths.
    _validate_name = field_validator("client_name", "company_name")(_require_min(2))
    _validate_goals = field_validator("project_goals")(_require_min(10))

    @field_validator("budget")
    @classmethod
    def _validate_budget(cls, value: float) -> float:
        if value <= 0:
            raise ValueError("budget must be a positive value")
        return value

    @property
    def currency(self) -> str:
        return CURRENCY


class ClientUpdateRequest(BaseModel):
    """Editable fields for ``PATCH /clients/{client_id}``."""

    model_config = ConfigDict(extra="forbid")

    client_name: str | None = Field(default=None, min_length=2)
    company_name: str | None = Field(default=None, min_length=2)
    email: EmailStr | None = None
    project_goals: str | None = Field(default=None, min_length=10)
    budget: float | None = Field(default=None, gt=0)
    submission_status: SubmissionStatus | None = None
    proposal_status: ProposalStatus | None = None
    proposal_url: str | None = None

    @field_validator("client_name", "company_name", "project_goals")
    @classmethod
    def _strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned


class ClientRecord(BaseModel):
    """A single client record as returned by the GET endpoints."""

    model_config = ConfigDict(extra="ignore")

    client_id: str
    airtable_record_id: str
    client_name: str
    company_name: str
    email: EmailStr
    project_goals: str
    budget: float
    currency: str = CURRENCY
    submission_status: str
    proposal_status: str
    proposal_url: str | None = None
    execution_id: str | None = None
    last_event: str | None = None
    error_details: str | None = None
    excel_status: str | None = None
    slack_status: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @field_validator("created_at", "updated_at", mode="before")
    @classmethod
    def _coerce_datetime(cls, value):
        if value is None or isinstance(value, datetime):
            return value
        try:
            # Airtable returns ISO-8601 with a trailing 'Z'; fromisoformat needs +00:00.
            return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except (TypeError, ValueError):
            return None
