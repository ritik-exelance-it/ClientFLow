"""Read-only check of the configured Airtable table schema."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import httpx

CLIENTFLOW_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CLIENTFLOW_DIR))

from app.config import get_settings  # noqa: E402
from app.constants import AirtableField  # noqa: E402

EXPECTED_FIELDS = {
    AirtableField.CLIENT_ID: "singleLineText",
    AirtableField.IDEMPOTENCY_KEY: "singleLineText",
    AirtableField.CLIENT_NAME: "singleLineText",
    AirtableField.COMPANY_NAME: "singleLineText",
    AirtableField.EMAIL: "email",
    AirtableField.PROJECT_GOALS: "multilineText",
    AirtableField.BUDGET: "number",
    AirtableField.CURRENCY: "singleLineText",
    AirtableField.SUBMISSION_STATUS: "singleSelect",
    AirtableField.PROPOSAL_STATUS: "singleSelect",
    AirtableField.CREATED_AT: "dateTime",
    AirtableField.UPDATED_AT: "dateTime",
    AirtableField.PROPOSAL_URL: "url",
    AirtableField.EXECUTION_ID: "singleLineText",
    AirtableField.LAST_EVENT: "singleLineText",
    AirtableField.ERROR_DETAILS: "multilineText",
    AirtableField.EXCEL_STATUS: "singleSelect",
    AirtableField.SLACK_STATUS: "singleSelect",
}

EXPECTED_CHOICES = {
    AirtableField.SUBMISSION_STATUS: {"Received", "Registered", "Failed"},
    AirtableField.PROPOSAL_STATUS: {"Pending", "Processing", "Generated", "Sent", "Failed"},
    AirtableField.EXCEL_STATUS: {"Pending", "Success", "Failed"},
    AirtableField.SLACK_STATUS: {"Pending", "Success", "Failed"},
}


async def inspect_schema() -> int:
    settings = get_settings()
    if not settings.airtable_configured:
        print("Set AIRTABLE_API_TOKEN and AIRTABLE_BASE_ID in .env first.")
        return 2

    url = f"https://api.airtable.com/v0/meta/bases/{settings.airtable_base_id}/tables"
    async with httpx.AsyncClient(timeout=settings.airtable_request_timeout) as client:
        response = await client.get(
            url,
            headers={"Authorization": f"Bearer {settings.airtable_token}"},
        )

    if response.is_error:
        try:
            error = response.json().get("error", {})
        except ValueError:
            error = response.reason_phrase
        print(f"Airtable metadata API returned HTTP {response.status_code}: {error}")
        print("The token needs the schema.bases:read scope and access to this base.")
        return 1

    tables = response.json().get("tables", [])
    table = next((item for item in tables if item.get("name") == settings.airtable_table_name), None)
    if table is None:
        print(f"Configured table {settings.airtable_table_name!r} was not found.")
        print("Tables in this base: " + ", ".join(item.get("name", "") for item in tables))
        return 1

    fields = {field.get("name"): field for field in table.get("fields", [])}
    problems: list[str] = []
    for name, expected_type in EXPECTED_FIELDS.items():
        field = fields.get(name)
        if field is None:
            problems.append(f"Missing field: {name}")
            continue
        actual_type = field.get("type")
        print(f"{name}: {actual_type}")
        if actual_type != expected_type:
            problems.append(f"{name}: expected {expected_type}, found {actual_type}")

        expected_choices = EXPECTED_CHOICES.get(name)
        if expected_choices:
            choices = {
                choice.get("name")
                for choice in field.get("options", {}).get("choices", [])
                if isinstance(choice.get("name"), str)
            }
            print(f"  choices: {', '.join(sorted(choices))}")
            missing_choices = expected_choices - choices
            if missing_choices:
                problems.append(f"{name}: missing choices {', '.join(sorted(missing_choices))}")

    if problems:
        print("\nSchema problems:")
        for problem in problems:
            print(f"- {problem}")
        return 1

    print("\nConfigured Airtable schema matches ClientFlow's expected fields and select choices.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(inspect_schema()))
