"""Webhook callback endpoint tests (Airtable mocked, Excel real)."""

from __future__ import annotations

import json

import httpx

from tests.conftest import (
    airtable_record_url,
    make_airtable_record,
    valid_webhook_payload,
)


def test_webhook_proposal_started_accepted(client, respx_mock, webhook_headers):
    respx_mock.get(airtable_record_url()).respond(
        200, json=make_airtable_record(**{"Proposal Status": "Pending"})
    )
    patch = respx_mock.patch(airtable_record_url())
    patch.respond(200, json=make_airtable_record(**{"Proposal Status": "Processing"}))
    resp = client.post(
        "/api/v1/webhooks/n8n/proposal-status",
        json=valid_webhook_payload(event="proposal_started", event_id="evt-started"),
        headers=webhook_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "accepted"
    assert body["airtable_updated"] is True
    sent = json.loads(patch.calls.last.request.read())
    assert sent["fields"]["Proposal Status"] == "Processing"
    assert sent["fields"]["Last Event"] == "proposal_started"


def test_webhook_proposal_sent_with_url(client, respx_mock, webhook_headers):
    respx_mock.get(airtable_record_url()).respond(
        200, json=make_airtable_record(**{"Proposal Status": "Generated"})
    )
    patch = respx_mock.patch(airtable_record_url())
    patch.respond(200, json=make_airtable_record(**{"Proposal Status": "Sent"}))
    resp = client.post(
        "/api/v1/webhooks/n8n/proposal-status",
        json=valid_webhook_payload(
            event="proposal_sent", event_id="evt-sent", proposal_url="https://example.com/p.pdf"
        ),
        headers=webhook_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "accepted"
    sent = json.loads(patch.calls.last.request.read())
    assert sent["fields"]["Proposal Status"] == "Sent"
    assert sent["fields"]["Proposal URL"] == "https://example.com/p.pdf"


def test_webhook_proposal_failed_records_error(client, respx_mock, webhook_headers):
    respx_mock.get(airtable_record_url()).respond(
        200, json=make_airtable_record(**{"Proposal Status": "Generated"})
    )
    patch = respx_mock.patch(airtable_record_url())
    patch.respond(200, json=make_airtable_record(**{"Proposal Status": "Failed"}))
    resp = client.post(
        "/api/v1/webhooks/n8n/proposal-status",
        json=valid_webhook_payload(
            event="proposal_failed", event_id="evt-fail", error_details="AI generation error"
        ),
        headers=webhook_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "accepted"
    sent = json.loads(patch.calls.last.request.read())
    assert sent["fields"]["Proposal Status"] == "Failed"
    assert sent["fields"]["Error Details"] == "AI generation error"
    assert sent["fields"]["Last Event"] == "proposal_failed"


def test_webhook_email_failed(client, respx_mock, webhook_headers):
    respx_mock.get(airtable_record_url()).respond(
        200, json=make_airtable_record(**{"Proposal Status": "Generated"})
    )
    patch = respx_mock.patch(airtable_record_url())
    patch.respond(200, json=make_airtable_record(**{"Proposal Status": "Failed"}))
    resp = client.post(
        "/api/v1/webhooks/n8n/proposal-status",
        json=valid_webhook_payload(
            event="email_failed", event_id="evt-email", error_details="gmail refused"
        ),
        headers=webhook_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "accepted"
    sent = json.loads(patch.calls.last.request.read())
    assert sent["fields"]["Proposal Status"] == "Failed"


def test_webhook_duplicate_event_id(client, respx_mock, webhook_headers):
    respx_mock.get(airtable_record_url()).respond(
        200, json=make_airtable_record(**{"Proposal Status": "Pending"})
    )
    patch = respx_mock.patch(airtable_record_url())
    patch.respond(200, json=make_airtable_record(**{"Proposal Status": "Processing"}))
    payload = valid_webhook_payload(event="proposal_started", event_id="evt-duplicate")
    r1 = client.post("/api/v1/webhooks/n8n/proposal-status", json=payload, headers=webhook_headers)
    r2 = client.post("/api/v1/webhooks/n8n/proposal-status", json=payload, headers=webhook_headers)
    assert r1.json()["status"] == "accepted"
    assert r2.json()["status"] == "duplicate"
    assert r2.json()["airtable_updated"] is False
    assert patch.call_count == 1


def test_webhook_out_of_order_ignored(client, respx_mock, webhook_headers):
    # proposal_started arriving after the record already reached Generated must NOT regress it.
    respx_mock.get(airtable_record_url()).respond(
        200, json=make_airtable_record(**{"Proposal Status": "Generated"})
    )
    resp = client.post(
        "/api/v1/webhooks/n8n/proposal-status",
        json=valid_webhook_payload(event="proposal_started", event_id="evt-o1"),
        headers=webhook_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "ignored"
    assert resp.json()["airtable_updated"] is False


def test_webhook_terminal_sent_not_regressed(client, respx_mock, webhook_headers):
    respx_mock.get(airtable_record_url()).respond(
        200, json=make_airtable_record(**{"Proposal Status": "Sent"})
    )
    resp = client.post(
        "/api/v1/webhooks/n8n/proposal-status",
        json=valid_webhook_payload(event="proposal_failed", event_id="evt-t1"),
        headers=webhook_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "ignored"
    assert resp.json()["airtable_updated"] is False


def test_webhook_invalid_secret_rejected(client):
    resp = client.post(
        "/api/v1/webhooks/n8n/proposal-status",
        json=valid_webhook_payload(event_id="evt-nosecret"),
    )
    assert resp.status_code == 401


def test_webhook_unknown_client(client, respx_mock, webhook_headers):
    respx_mock.get(airtable_record_url()).respond(404, json={"error": "not found"})
    resp = client.post(
        "/api/v1/webhooks/n8n/proposal-status",
        json=valid_webhook_payload(event_id="evt-unknown"),
        headers=webhook_headers,
    )
    assert resp.status_code == 404
    assert resp.json()["status"] == "client_not_found"


def test_webhook_incorrect_airtable_association(client, respx_mock, webhook_headers):
    respx_mock.get(airtable_record_url()).respond(
        200, json=make_airtable_record(client_id="CL-DIFFERENT")
    )
    resp = client.post(
        "/api/v1/webhooks/n8n/proposal-status",
        json=valid_webhook_payload(event_id="evt-assoc"),
        headers=webhook_headers,
    )
    assert resp.status_code == 404
    assert resp.json()["status"] == "client_not_found"


def test_webhook_airtable_update_failure(client, respx_mock, webhook_headers):
    respx_mock.get(airtable_record_url()).respond(
        200, json=make_airtable_record(**{"Proposal Status": "Pending"})
    )
    respx_mock.patch(airtable_record_url()).respond(500, json={"error": "boom"})
    resp = client.post(
        "/api/v1/webhooks/n8n/proposal-status",
        json=valid_webhook_payload(event_id="evt-updfail"),
        headers=webhook_headers,
    )
    assert resp.status_code == 502
    assert resp.json()["status"] == "error"


def test_webhook_update_failure_remains_retryable(client, respx_mock, webhook_headers):
    respx_mock.get(airtable_record_url()).respond(
        200, json=make_airtable_record(**{"Proposal Status": "Pending"})
    )
    patch = respx_mock.patch(airtable_record_url())
    patch.mock(side_effect=[
        httpx.Response(500, json={"error": "temporary"}),
        httpx.Response(200, json=make_airtable_record(**{"Proposal Status": "Processing"})),
    ])
    payload = valid_webhook_payload(event="proposal_started", event_id="evt-retry")

    first = client.post(
        "/api/v1/webhooks/n8n/proposal-status", json=payload, headers=webhook_headers
    )
    second = client.post(
        "/api/v1/webhooks/n8n/proposal-status", json=payload, headers=webhook_headers
    )

    assert first.status_code == 502
    assert first.json()["status"] == "error"
    assert second.status_code == 200
    assert second.json()["status"] == "accepted"
    assert patch.call_count == 2


def test_webhook_invalid_payload_rejected(client, webhook_headers):
    resp = client.post(
        "/api/v1/webhooks/n8n/proposal-status",
        json={
            "client_id": "x",
            "airtable_record_id": "y",
            "event_id": "z",
            "event": "not_a_real_event",
        },
        headers=webhook_headers,
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"
