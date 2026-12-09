"""AirtableClient + AirtableService tests (HTTP mocked with respx)."""

from __future__ import annotations

import httpx
import pytest

from app.exceptions import AirtableError
from app.integrations.airtable import AirtableClient, escape_formula_value
from app.services.airtable_service import AirtableService
from tests.conftest import airtable_record_url, airtable_table_url, make_airtable_record


@pytest.fixture()
def airtable_client(reset_settings) -> AirtableClient:
    s = reset_settings
    return AirtableClient(
        s.airtable_token,
        s.airtable_base_id,
        s.airtable_table_name,
        timeout=5.0,
        max_retries=s.airtable_max_retries,
    )


async def test_create_record_sends_typecast_and_fields(respx_mock, airtable_client):
    route = respx_mock.post(airtable_table_url())
    route.respond(200, json={"records": [make_airtable_record()]})
    record = await airtable_client.create_record({"Client Name": "Rahul"})
    assert record["id"] == "recXYZ"
    sent = route.calls.last.request.read()
    import json

    body = json.loads(sent)
    assert body["typecast"] is True
    assert body["records"][0]["fields"]["Client Name"] == "Rahul"
    assert route.calls.last.request.headers["Authorization"] == "Bearer patTestTokenSecret123"


async def test_upsert_record_merges_idempotency_key(respx_mock, airtable_client):
    record = make_airtable_record()
    route = respx_mock.patch(airtable_table_url())
    route.respond(
        200,
        json={
            "records": [record],
            "createdRecords": ["recXYZ"],
            "updatedRecords": [],
        },
    )
    returned, created = await airtable_client.upsert_record(
        {"Idempotency Key": "icf-key"}, merge_field="Idempotency Key"
    )
    assert returned["id"] == "recXYZ"
    assert created is True
    import json

    body = json.loads(route.calls.last.request.read())
    assert body["performUpsert"]["fieldsToMergeOn"] == ["Idempotency Key"]
    assert body["typecast"] is True


async def test_get_record(respx_mock, airtable_client):
    respx_mock.get(airtable_record_url()).respond(200, json=make_airtable_record())
    record = await airtable_client.get_record("recXYZ")
    assert record["id"] == "recXYZ"
    assert record["fields"]["Client Name"] == "Rahul Sharma"


async def test_list_records_pagination_and_params(respx_mock, airtable_client):
    route = respx_mock.get(airtable_table_url())
    route.respond(
        200,
        json={
            "records": [make_airtable_record(), make_airtable_record(client_id="CL-2")],
            "offset": "next-page",
        },
    )
    records, offset = await airtable_client.list_records(
        page_size=50, sort_field="Created At", sort_direction="desc"
    )
    assert len(records) == 2
    assert offset == "next-page"
    query = route.calls.last.request.url.query.decode()
    assert "pageSize=50" in query
    assert "sort" in query and "Created" in query and "desc" in query


async def test_update_record_patch(respx_mock, airtable_client):
    route = respx_mock.patch(airtable_record_url())
    route.respond(200, json=make_airtable_record(**{"Proposal Status": "Sent"}))
    record = await airtable_client.update_record("recXYZ", {"Proposal Status": "Sent"})
    assert record["fields"]["Proposal Status"] == "Sent"
    import json

    body = json.loads(route.calls.last.request.read())
    assert body["fields"]["Proposal Status"] == "Sent"
    assert body["typecast"] is True


async def test_find_by_formula_returns_none_when_empty(respx_mock, airtable_client):
    respx_mock.get(airtable_table_url()).respond(200, json={"records": []})
    assert await airtable_client.find_by_formula("Idempotency Key", "missing") is None


async def test_find_by_formula_returns_record(respx_mock, airtable_client):
    respx_mock.get(airtable_table_url()).respond(200, json={"records": [make_airtable_record()]})
    found = await airtable_client.find_by_formula("Client ID", "CL-20261124-AB12CD")
    assert found["id"] == "recXYZ"


def test_formula_value_escaping():
    raw = "O'Reilly\\Backslash"
    escaped = escape_formula_value(raw)
    assert escaped == "O\\'Reilly\\\\Backslash"


async def test_rate_limit_retried_then_succeeds(respx_mock, airtable_client):
    respx_mock.post(airtable_table_url()).mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": "0"}),
            httpx.Response(200, json={"records": [make_airtable_record()]}),
        ]
    )
    record = await airtable_client.create_record({"Client Name": "X"})
    assert record["id"] == "recXYZ"


async def test_rate_limit_exhausted_raises(respx_mock):
    client = AirtableClient(
        "patTestTokenSecret123", "appTestBaseId", "Clients", timeout=5.0, max_retries=1
    )
    respx_mock.post(airtable_table_url()).mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": "0"}),
            httpx.Response(429, headers={"Retry-After": "0"}),
        ]
    )
    with pytest.raises(AirtableError) as exc_info:
        await client.create_record({"Client Name": "X"})
    assert exc_info.value.airtable_status == 429


async def test_server_error_raises_airtable_error(respx_mock, airtable_client):
    respx_mock.post(airtable_table_url()).respond(500, json={"error": "boom"})
    with pytest.raises(AirtableError):
        await airtable_client.create_record({"Client Name": "X"})


def test_airtable_error_type_is_preserved():
    response = httpx.Response(
        422,
        json={"error": {"type": "INVALID_REQUEST", "message": "parameter validation failed"}},
    )
    with pytest.raises(AirtableError, match="Airtable error type: INVALID_REQUEST"):
        AirtableClient._parse(response)


async def test_record_not_found_status_preserved(respx_mock, airtable_client):
    respx_mock.get(airtable_record_url("recMissing")).respond(404, json={"error": "NOT_FOUND"})
    with pytest.raises(AirtableError) as exc_info:
        await airtable_client.get_record("recMissing")
    assert exc_info.value.airtable_status == 404


def test_build_fields_and_record_mapping(reset_settings):
    from app.models.client import ClientCreateRequest

    req = ClientCreateRequest(
        **{
            "client_name": "Rahul Sharma",
            "company_name": "ABC Technologies",
            "email": "rahul@example.com",
            "project_goals": "Build a platform now.",
            "budget": 150000,
        }
    )
    fields = AirtableService.build_create_fields(req, "CL-20261124-AB12CD", "icf-key")
    assert fields["Client ID"] == "CL-20261124-AB12CD"
    assert fields["Idempotency Key"] == "icf-key"
    assert fields["Currency"] == "INR"
    assert fields["Submission Status"] == "Received"
    assert fields["Proposal Status"] == "Pending"
    assert fields["Excel Status"] == "Pending"
    assert fields["Slack Status"] == "Pending"
    record = AirtableService.record_to_client_record(make_airtable_record())
    assert record.client_id == "CL-20261124-AB12CD"
    assert record.airtable_record_id == "recXYZ"
    assert record.budget == 150000.0
