"""End-to-end endpoint tests for /api/v1/clients (Airtable+Slack mocked, Excel real)."""

from __future__ import annotations

import httpx
from openpyxl import load_workbook

from app.config import get_settings
from app.exceptions import ExcelError
from app.integrations.excel import ExcelStore
from app.utils.client_id import is_valid_client_id
from tests.conftest import (
    SLACK_URL,
    airtable_record_url,
    airtable_table_url,
    make_airtable_record,
    valid_client_payload,
)


def _register_create_routes(respx_mock, record_id="recXYZ"):
    respx_mock.get(airtable_table_url()).respond(200, json={"records": []})
    respx_mock.patch(airtable_table_url()).respond(
        200, json={"records": [make_airtable_record(record_id=record_id)]}
    )
    respx_mock.patch(airtable_record_url(record_id)).respond(
        200, json=make_airtable_record(record_id=record_id, **{"Submission Status": "Registered"})
    )
    respx_mock.post(SLACK_URL).respond(200, json={"ok": True, "ts": "1.2"})


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
    assert "environment" in resp.json()


def test_create_client_success(client, respx_mock, n8n_headers):
    _register_create_routes(respx_mock)
    resp = client.post(
        "/api/v1/clients",
        json=valid_client_payload(),
        headers={**n8n_headers, "Idempotency-Key": "icf-123"},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["success"] is True
    assert body["submission_status"] == "registered"
    assert body["proposal_status"] == "pending"
    assert body["airtable_record_id"] == "recXYZ"
    assert is_valid_client_id(body["client_id"])
    assert body["idempotency_key"] == "icf-123"
    integ = body["integrations"]
    assert integ["airtable"]["status"] == "success"
    assert integ["excel"]["status"] == "success"
    assert integ["slack"]["status"] == "success"

    # Excel reporting workbook created with the new row.
    wb = load_workbook(get_settings().excel_file_path)
    ws = wb["Clients"]
    assert ws.cell(row=2, column=1).value == body["client_id"]
    assert ws.cell(row=2, column=10).value == "Pending"


def test_create_client_airtable_failure(client, respx_mock, n8n_headers):
    respx_mock.get(airtable_table_url()).respond(200, json={"records": []})
    respx_mock.patch(airtable_table_url()).respond(500, json={"error": "boom"})
    resp = client.post(
        "/api/v1/clients",
        json=valid_client_payload(),
        headers={**n8n_headers, "Idempotency-Key": "icf-fail"},
    )
    assert resp.status_code == 502
    assert resp.json()["error"]["code"] == "AIRTABLE_ERROR"


def test_create_client_airtable_timeout(client, respx_mock, n8n_headers):
    respx_mock.get(airtable_table_url()).respond(200, json={"records": []})
    respx_mock.patch(airtable_table_url()).mock(side_effect=httpx.ConnectTimeout("timed out"))
    resp = client.post(
        "/api/v1/clients",
        json=valid_client_payload(),
        headers={**n8n_headers, "Idempotency-Key": "icf-timeout"},
    )
    assert resp.status_code == 504
    assert resp.json()["error"]["code"] == "AIRTABLE_ERROR"


def test_create_client_excel_failure_is_warning(client, respx_mock, n8n_headers, monkeypatch):
    _register_create_routes(respx_mock)

    async def boom(self, row):
        raise ExcelError("disk full")

    monkeypatch.setattr(ExcelStore, "upsert_client_row", boom)
    resp = client.post(
        "/api/v1/clients",
        json=valid_client_payload(),
        headers={**n8n_headers, "Idempotency-Key": "icf-excel"},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["integrations"]["excel"]["status"] == "warning"
    assert body["integrations"]["slack"]["status"] == "success"
    assert body["integrations"]["airtable"]["status"] == "success"


def test_create_client_slack_failure_is_warning(client, respx_mock, n8n_headers):
    respx_mock.get(airtable_table_url()).respond(200, json={"records": []})
    respx_mock.patch(airtable_table_url()).respond(200, json={"records": [make_airtable_record()]})
    respx_mock.patch(airtable_record_url()).respond(200, json=make_airtable_record())
    respx_mock.post(SLACK_URL).respond(200, json={"ok": False, "error": "rate_limited"})
    resp = client.post(
        "/api/v1/clients",
        json=valid_client_payload(),
        headers={**n8n_headers, "Idempotency-Key": "icf-slack"},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["integrations"]["slack"]["status"] == "warning"
    assert body["integrations"]["excel"]["status"] == "success"


def test_create_client_duplicate_replay(client, respx_mock, n8n_headers):
    respx_mock.get(airtable_table_url()).respond(
        200, json={"records": [make_airtable_record(idempotency_key="icf-existing")]}
    )
    resp = client.post(
        "/api/v1/clients",
        json=valid_client_payload(),
        headers={**n8n_headers, "Idempotency-Key": "icf-existing"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["submission_status"] == "duplicate"
    assert body["client_id"] == "CL-20261124-AB12CD"
    assert body["airtable_record_id"] == "recXYZ"
    assert body["integrations"]["excel"]["status"] == "skipped"


def test_create_missing_auth_rejected(client):
    resp = client.post("/api/v1/clients", json=valid_client_payload())
    assert resp.status_code == 401


def test_create_invalid_auth_rejected(client):
    resp = client.post(
        "/api/v1/clients",
        json=valid_client_payload(),
        headers={"X-N8N-Api-Secret": "wrong"},
    )
    assert resp.status_code == 401


def test_default_api_secret_is_rejected(client, monkeypatch):
    monkeypatch.setenv("N8N_API_SECRET", "replace_me")
    get_settings.cache_clear()

    resp = client.get("/api/v1/clients", headers={"X-N8N-Api-Secret": "replace_me"})

    assert resp.status_code == 500
    assert resp.json()["error"]["code"] == "HTTP_500"


def test_create_invalid_payload_rejected(client, respx_mock, n8n_headers):
    resp = client.post(
        "/api/v1/clients",
        json={"client_name": "A", "email": "bad"},
        headers=n8n_headers,
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"


def test_list_clients(client, respx_mock, n8n_headers):
    respx_mock.get(airtable_table_url()).respond(
        200,
        json={
            "records": [make_airtable_record(), make_airtable_record(client_id="CL-2")],
            "offset": "next-token",
        },
    )
    resp = client.get("/api/v1/clients?page_size=10", headers=n8n_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert len(body["clients"]) == 2
    assert body["offset"] == "next-token"
    assert body["clients"][0]["client_id"] == "CL-20261124-AB12CD"
    assert body["clients"][0]["airtable_record_id"] == "recXYZ"


def test_get_client_success(client, respx_mock, n8n_headers):
    respx_mock.get(airtable_table_url()).respond(200, json={"records": [make_airtable_record()]})
    resp = client.get("/api/v1/clients/CL-20261124-AB12CD", headers=n8n_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["client_id"] == "CL-20261124-AB12CD"
    assert body["airtable_record_id"] == "recXYZ"


def test_get_client_not_found(client, respx_mock, n8n_headers):
    respx_mock.get(airtable_table_url()).respond(200, json={"records": []})
    resp = client.get("/api/v1/clients/CL-MISSING", headers=n8n_headers)
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "NOT_FOUND"


def test_patch_client(client, respx_mock, n8n_headers):
    respx_mock.get(airtable_table_url()).respond(200, json={"records": [make_airtable_record()]})
    respx_mock.patch(airtable_record_url()).respond(
        200, json=make_airtable_record(**{"Company Name": "New Co"})
    )
    resp = client.patch(
        "/api/v1/clients/CL-20261124-AB12CD",
        json={"company_name": "New Co"},
        headers=n8n_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["company_name"] == "New Co"
