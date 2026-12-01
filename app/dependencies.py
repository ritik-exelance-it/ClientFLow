"""FastAPI dependency providers.

Tests override these (``app.dependency_overrides``) to inject mocks, so the
production wiring stays here and the app stays testable without real creds.
"""

from __future__ import annotations

from app.config import get_settings
from app.integrations.airtable import AirtableClient
from app.integrations.excel import ExcelStore
from app.integrations.slack import SlackClient
from app.services.airtable_service import AirtableService
from app.services.client_service import ClientService
from app.services.excel_service import ExcelService
from app.services.slack_service import SlackService


def get_airtable_client() -> AirtableClient:
    s = get_settings()
    return AirtableClient(
        s.airtable_token,
        s.airtable_base_id,
        s.airtable_table_name,
        timeout=s.airtable_request_timeout,
        max_retries=s.airtable_max_retries,
    )


def get_airtable_service() -> AirtableService:
    return AirtableService(get_airtable_client())


def get_excel_service() -> ExcelService:
    s = get_settings()
    return ExcelService(ExcelStore(s.excel_file_path))


def get_slack_service() -> SlackService:
    s = get_settings()
    client = SlackClient(s.slack_token, timeout=s.slack_request_timeout)
    return SlackService(client, s.slack_channel_id)


def get_client_service() -> ClientService:
    return ClientService(get_airtable_service(), get_excel_service(), get_slack_service())
