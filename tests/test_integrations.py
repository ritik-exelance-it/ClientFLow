"""Slack client/service and Excel store/service tests."""

from __future__ import annotations

import pytest

from app.exceptions import SlackError
from app.integrations.excel import ExcelStore
from app.integrations.slack import SlackClient
from app.models.client import ClientCreateRequest
from app.services.excel_service import ExcelService
from app.services.slack_service import SlackService, format_inr
from tests.conftest import SLACK_URL, valid_client_payload


# ---------------------------------------------------------------- Slack
@pytest.fixture()
def slack_client(reset_settings) -> SlackClient:
    return SlackClient(reset_settings.slack_token, timeout=5.0)


async def test_slack_post_message_success(respx_mock, slack_client):
    route = respx_mock.post(SLACK_URL)
    route.respond(200, json={"ok": True, "channel": "CTESTCHANNELID", "ts": "123.45"})
    data = await slack_client.post_message("CTESTCHANNELID", "hello")
    assert data["ok"] is True
    import json

    body = json.loads(route.calls.last.request.read())
    assert body["channel"] == "CTESTCHANNELID"
    assert body["text"] == "hello"
    assert route.calls.last.request.headers["Authorization"] == "Bearer xoxb-test-token-secret-123"


async def test_slack_api_error_raises(respx_mock, slack_client):
    respx_mock.post(SLACK_URL).respond(200, json={"ok": False, "error": "invalid_auth"})
    with pytest.raises(SlackError):
        await slack_client.post_message("CTESTCHANNELID", "x")


async def test_slack_http_error_raises(respx_mock, slack_client):
    respx_mock.post(SLACK_URL).respond(500, text="server error")
    with pytest.raises(SlackError):
        await slack_client.post_message("CTESTCHANNELID", "x")


async def test_slack_service_success_returns_success_detail(respx_mock, slack_client):
    respx_mock.post(SLACK_URL).respond(200, json={"ok": True})
    service = SlackService(slack_client, "CTESTCHANNELID")
    req = ClientCreateRequest(**valid_client_payload())
    detail = await service.notify_new_client(req, "CL-20261124-AB12CD")
    assert detail.status.value == "success"


async def test_slack_service_failure_returns_warning(respx_mock, slack_client):
    respx_mock.post(SLACK_URL).respond(200, json={"ok": False, "error": "rate_limited"})
    service = SlackService(slack_client, "CTESTCHANNELID")
    req = ClientCreateRequest(**valid_client_payload())
    detail = await service.notify_new_client(req, "CL-20261124-AB12CD")
    assert detail.status.value == "warning"


def test_format_inr():
    assert format_inr(150000) == "₹1,50,000"
    assert format_inr(95000) == "₹95,000"
    assert format_inr(1000) == "₹1,000"
    assert format_inr(100) == "₹100"
    assert format_inr(12000000) == "₹1,20,00,000"
    assert format_inr(150000.49) == "₹1,50,000"


async def test_slack_message_contains_indian_budget(respx_mock, slack_client):
    route = respx_mock.post(SLACK_URL)
    route.respond(200, json={"ok": True})
    service = SlackService(slack_client, "CTESTCHANNELID")
    req = ClientCreateRequest(**valid_client_payload(budget=150000))
    await service.notify_new_client(req, "CL-20261124-AB12CD")
    import json

    body = json.loads(route.calls.last.request.read())
    assert "₹1,50,000" in body["text"]
    assert "NEW CLIENT SUBMISSION" in body["text"]


# ---------------------------------------------------------------- Excel
@pytest.fixture()
def excel_store(tmp_path) -> ExcelStore:
    return ExcelStore(str(tmp_path / "reports.xlsx"))


async def test_excel_creates_workbook_and_appends(excel_store):
    row = {
        "Client ID": "CL-20261124-AB12CD",
        "Client Name": "Rahul",
        "Company Name": "ABC",
        "Email": "r@e.com",
        "Project Goals": "goals",
        "Budget": 150000,
        "Currency": "INR",
        "Created At": "2026-11-24",
        "Submission Status": "Registered",
        "Proposal Status": "Pending",
        "Proposal URL": "",
    }
    result = await excel_store.upsert_client_row(row)
    assert result == "appended"
    from openpyxl import load_workbook

    wb = load_workbook(excel_store._path)
    ws = wb["Clients"]
    assert ws.max_row == 2
    assert ws.cell(row=2, column=1).value == "CL-20261124-AB12CD"


async def test_excel_prevents_duplicate_client_id(excel_store):
    row = {
        "Client ID": "CL-20261124-AB12CD",
        "Client Name": "Rahul",
        "Company Name": "ABC",
        "Email": "r@e.com",
        "Project Goals": "goals",
        "Budget": 150000,
        "Currency": "INR",
        "Created At": "2026-11-24",
        "Submission Status": "Registered",
        "Proposal Status": "Pending",
        "Proposal URL": "",
    }
    await excel_store.upsert_client_row(row)
    row["Proposal Status"] = "Sent"
    result = await excel_store.upsert_client_row(row)
    assert result == "updated"
    from openpyxl import load_workbook

    wb = load_workbook(excel_store._path)
    ws = wb["Clients"]
    assert ws.max_row == 2  # no duplicate row
    assert ws.cell(row=2, column=10).value == "Sent"


async def test_excel_update_proposal_status(excel_store):
    row = {
        "Client ID": "CL-20261124-AB12CD",
        "Client Name": "Rahul",
        "Company Name": "ABC",
        "Email": "r@e.com",
        "Project Goals": "goals",
        "Budget": 150000,
        "Currency": "INR",
        "Created At": "2026-11-24",
        "Submission Status": "Registered",
        "Proposal Status": "Pending",
        "Proposal URL": "",
    }
    await excel_store.upsert_client_row(row)
    updated = await excel_store.update_proposal_status(
        "CL-20261124-AB12CD", "Sent", "https://example.com/p.pdf"
    )
    assert updated is True
    from openpyxl import load_workbook

    wb = load_workbook(excel_store._path)
    ws = wb["Clients"]
    assert ws.cell(row=2, column=10).value == "Sent"
    assert ws.cell(row=2, column=11).value == "https://example.com/p.pdf"


async def test_excel_update_status_returns_false_when_missing(excel_store):
    updated = await excel_store.update_proposal_status("CL-MISSING", "Sent")
    assert updated is False


async def test_excel_repairs_missing_header_columns(excel_store):
    from openpyxl import Workbook, load_workbook

    excel_store._path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = "Clients"
    ws.append(["Client ID", "Client Name"])
    wb.save(excel_store._path)

    await excel_store.upsert_client_row({"Client ID": "CL-20261124-AB12CD"})

    wb = load_workbook(excel_store._path)
    ws = wb["Clients"]
    assert ws.cell(row=1, column=10).value == "Proposal Status"
    assert ws.cell(row=1, column=11).value == "Proposal URL"


async def test_excel_service_append_success(excel_store):
    service = ExcelService(excel_store)
    req = ClientCreateRequest(**valid_client_payload())
    detail = await service.append_client(req, "CL-20261124-AB12CD", "2026-11-24T10:00:00Z")
    assert detail.status.value == "success"
