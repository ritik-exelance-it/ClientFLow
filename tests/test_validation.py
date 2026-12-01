"""Pydantic v2 validation tests for ClientCreateRequest / ClientUpdateRequest."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.models.client import ClientCreateRequest, ClientUpdateRequest
from app.utils.client_id import generate_client_id, is_valid_client_id
from tests.conftest import valid_client_payload


def test_valid_client():
    req = ClientCreateRequest(**valid_client_payload())
    assert req.client_name == "Rahul Sharma"
    assert req.budget == 150000.0
    assert req.currency == "INR"


def test_trims_whitespace_names_and_goals():
    req = ClientCreateRequest(
        **valid_client_payload(
            client_name="  Rahul Sharma  ",
            company_name="  ABC Technologies  ",
            project_goals="   Build an AI-powered customer support platform.   ",
        )
    )
    assert req.client_name == "Rahul Sharma"
    assert req.company_name == "ABC Technologies"
    assert req.project_goals == "Build an AI-powered customer support platform."


def test_missing_client_name_rejected():
    payload = valid_client_payload()
    del payload["client_name"]
    with pytest.raises(ValidationError):
        ClientCreateRequest(**payload)


def test_short_client_name_rejected():
    with pytest.raises(ValidationError):
        ClientCreateRequest(**valid_client_payload(client_name="A"))
    with pytest.raises(ValidationError):
        ClientCreateRequest(**valid_client_payload(client_name="   A   "))


def test_missing_company_name_rejected():
    payload = valid_client_payload()
    del payload["company_name"]
    with pytest.raises(ValidationError):
        ClientCreateRequest(**payload)


def test_invalid_email_rejected():
    with pytest.raises(ValidationError):
        ClientCreateRequest(**valid_client_payload(email="not-an-email"))
    with pytest.raises(ValidationError):
        ClientCreateRequest(**valid_client_payload(email="rahul@"))


def test_empty_project_goals_rejected():
    with pytest.raises(ValidationError):
        ClientCreateRequest(**valid_client_payload(project_goals="short"))
    with pytest.raises(ValidationError):
        ClientCreateRequest(**valid_client_payload(project_goals="          "))


def test_zero_budget_rejected():
    with pytest.raises(ValidationError):
        ClientCreateRequest(**valid_client_payload(budget=0))


def test_negative_budget_rejected():
    with pytest.raises(ValidationError):
        ClientCreateRequest(**valid_client_payload(budget=-5000))


def test_incorrect_budget_type_rejected():
    with pytest.raises(ValidationError):
        ClientCreateRequest(**valid_client_payload(budget="not-a-number"))


def test_extra_fields_rejected():
    with pytest.raises(ValidationError):
        ClientCreateRequest(**valid_client_payload(unexpected_field="nope"))


def test_numeric_string_budget_coerced():
    req = ClientCreateRequest(**valid_client_payload(budget="150000"))
    assert req.budget == 150000.0


def test_update_request_all_optional():
    upd = ClientUpdateRequest()
    assert upd.client_name is None
    upd = ClientUpdateRequest(proposal_status="sent")
    assert upd.proposal_status.value == "sent"


def test_client_id_format():
    for _ in range(50):
        cid = generate_client_id()
        assert is_valid_client_id(cid), cid
    assert not is_valid_client_id("CL-20261124-AB12C")  # too short
    assert not is_valid_client_id("CL-2026112-AB12CD")  # bad date
    assert not is_valid_client_id("XX-20261124-AB12CD")
