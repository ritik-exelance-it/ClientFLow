"""Shared constants: Airtable field names and lifecycle status values.

Centralising these keeps the Airtable service, Excel store and Slack service
in sync with the documented Airtable schema (see docs/airtable_setup.md).
"""

from __future__ import annotations


# Airtable "Clients" table field names (exact strings the base must use).
class AirtableField:
    CLIENT_ID = "Client ID"
    IDEMPOTENCY_KEY = "Idempotency Key"
    CLIENT_NAME = "Client Name"
    COMPANY_NAME = "Company Name"
    EMAIL = "Email"
    PROJECT_GOALS = "Project Goals"
    BUDGET = "Budget"
    CURRENCY = "Currency"
    SUBMISSION_STATUS = "Submission Status"
    PROPOSAL_STATUS = "Proposal Status"
    CREATED_AT = "Created At"
    UPDATED_AT = "Updated At"
    PROPOSAL_URL = "Proposal URL"
    EXECUTION_ID = "Execution ID"
    LAST_EVENT = "Last Event"
    ERROR_DETAILS = "Error Details"
    EXCEL_STATUS = "Excel Status"
    SLACK_STATUS = "Slack Status"


# Allowed Airtable single-select option values.
SUBMISSION_STATUSES = ("Received", "Registered", "Failed")
PROPOSAL_STATUSES = ("Pending", "Processing", "Generated", "Sent", "Failed")

# Monotonic ordering used to prevent stale callbacks from regressing a record.
# "Sent" and "Failed" are terminal and never overwritten by an older event.
PROPOSAL_STATUS_ORDER = {
    "Pending": 0,
    "Processing": 1,
    "Generated": 2,
    "Sent": 3,
}
TERMINAL_PROPOSAL_STATUSES = frozenset({"Sent", "Failed"})

CURRENCY = "INR"

# Excel "Clients" worksheet column headers (in order).
EXCEL_HEADERS = (
    "Client ID",
    "Client Name",
    "Company Name",
    "Email",
    "Project Goals",
    "Budget",
    "Currency",
    "Created At",
    "Submission Status",
    "Proposal Status",
    "Proposal URL",
)
