"""Shared pytest fixtures and test environment.

Environment defaults are set at import time (before ``app`` is imported) so
pydantic-settings picks them up. External HTTP (Airtable, Slack) is mocked with
``respx``; Excel uses a real per-test temp workbook.
"""

from __future__ import annotations

import os
from pathlib import Path

# --- Test environment (set BEFORE importing app) ---------------------------
os.environ["APP_ENV"] = "test"
os.environ["APP_NAME"] = "ClientFlow"
os.environ["DEBUG"] = "false"
os.environ["LOG_LEVEL"] = "WARNING"
os.environ["API_V1_PREFIX"] = "/api/v1"
os.environ["AIRTABLE_BASE_ID"] = "appTestBaseId"
os.environ["AIRTABLE_API_TOKEN"] = "patTestTokenSecret123"
os.environ["AIRTABLE_TABLE_NAME"] = "Clients"
os.environ["AIRTABLE_REQUEST_TIMEOUT"] = "10"
os.environ["AIRTABLE_MAX_RETRIES"] = "2"
os.environ["SLACK_BOT_TOKEN"] = "xoxb-test-token-secret-123"
os.environ["SLACK_CHANNEL_ID"] = "CTESTCHANNELID"
os.environ["N8N_API_SECRET"] = "test-api-secret-value"
os.environ["N8N_WEBHOOK_SECRET"] = "test-webhook-secret-value"
os.environ["EXCEL_FILE_PATH"] = "data/_test_clientflow_reports.xlsx"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.services.client_service import reset_clientflow_state  # noqa: E402

# --- Constants -------------------------------------------------------------
AIRTABLE_BASE_URL = "https://api.airtable.com/v0"
SLACK_URL = "https://slack.com/api/chat.postMessage"


def airtable_table_url() -> str:
    s = get_settings()
    return f"{AIRTABLE_BASE_URL}/{s.airtable_base_id}/{s.airtable_table_name}"


def airtable_record_url(record_id: str = "recXYZ") -> str:
    return f"{airtable_table_url()}/{record_id}"


def make_airtable_record(
    client_id: str = "CL-20261124-AB12CD",
    record_id: str = "recXYZ",
    idempotency_key: str = "icf-existing",
    **field_overrides,
) -> dict:
    fields = {
        "Client ID": client_id,
        "Idempotency Key": idempotency_key,
        "Client Name": "Rahul Sharma",
        "Company Name": "ABC Technologies",
        "Email": "rahul@example.com",
        "Project Goals": "Build an AI-powered customer support platform.",
        "Budget": 150000,
        "Currency": "INR",
        "Submission Status": "Registered",
        "Proposal Status": "Pending",
        "Created At": "2026-11-24T10:00:00.000Z",
        "Updated At": "2026-11-24T10:00:00.000Z",
        "Excel Status": "success",
        "Slack Status": "success",
        "Proposal URL": "",
        "Execution ID": "",
        "Last Event": "",
        "Error Details": "",
    }
    fields.update(field_overrides)
    return {"id": record_id, "createdTime": "2026-11-24T10:00:00.000Z", "fields": fields}


def valid_client_payload(**overrides) -> dict:
    base = {
        "client_name": "Rahul Sharma",
        "company_name": "ABC Technologies",
        "email": "rahul@example.com",
        "project_goals": "We need an AI-powered customer support platform that handles FAQs and escalations.",
        "budget": 150000,
    }
    base.update(overrides)
    return base


def valid_webhook_payload(**overrides) -> dict:
    base = {
        "client_id": "CL-20261124-AB12CD",
        "airtable_record_id": "recXYZ",
        "execution_id": "12345",
        "event_id": "evt-unique-1",
        "event": "proposal_started",
        "status": "success",
        "proposal_url": None,
        "message": "Proposal generation started",
        "error_details": None,
        "occurred_at": "2026-11-24T12:30:00Z",
    }
    base.update(overrides)
    return base


# --- Fixtures --------------------------------------------------------------
@pytest.fixture()
def reset_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Isolate settings + Excel path + in-process state per test."""
    monkeypatch.setenv("EXCEL_FILE_PATH", str(tmp_path / "reports.xlsx"))
    monkeypatch.setenv("CALLBACK_EVENT_STORE_PATH", str(tmp_path / "callback_events.sqlite3"))
    get_settings.cache_clear()
    reset_clientflow_state()
    yield get_settings()
    reset_clientflow_state()
    get_settings.cache_clear()


@pytest.fixture()
def app(reset_settings):
    return create_app()


@pytest.fixture()
def client(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def n8n_headers():
    return {"X-N8N-Api-Secret": "test-api-secret-value"}


@pytest.fixture()
def webhook_headers():
    return {"X-Webhook-Secret": "test-webhook-secret-value"}
