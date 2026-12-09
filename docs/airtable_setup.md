# Airtable Setup

Airtable is the central source of truth. You create the Base; the backend talks to it via the
official Web API using a **Personal Access Token** (the old API-key auth is deprecated and not used).

## 1. Create the Base and table

1. Create a base named **`ClientFlow`**.
2. Create a table named **`Clients`** (this matches `AIRTABLE_TABLE_NAME` in `.env`).
3. Add the fields below **with the exact field names** (the backend writes/reads these literal names).

> Field names are case- and space-sensitive. Airtable's "primary" field (first column) can be `Client ID` (Single line text). Set it as the primary field for the cleanest UX.

## Required schema

| Field name | Airtable type | Purpose |
|---|---|---|
| Client ID | Single line text | Unique internal identifier (`CL-YYYYMMDD-XXXXXX`) |
| Idempotency Key | Single line text | Prevent duplicate submissions |
| Client Name | Single line text | Client's name |
| Company Name | Single line text | Client's company |
| Email | Email | Client email |
| Project Goals | Long text | Project requirements |
| Budget | Number | Budget in INR |
| Currency | Single line text | `INR` |
| Submission Status | Single select | `Received`, `Registered`, `Failed` |
| Proposal Status | Single select | `Pending`, `Processing`, `Generated`, `Sent`, `Failed` |
| Created At | Date (with time) | Submission timestamp |
| Updated At | Date (with time) | Latest update |
| Proposal URL | URL | Generated proposal link |
| Execution ID | Single line text | n8n execution reference |
| Last Event | Single line text | Latest callback event |
| Error Details | Long text | Failure details |
| Excel Status | Single select | Reporting sync result (`Pending`/`Success`/`Failed`) |
| Slack Status | Single select | Notification result (`Pending`/`Success`/`Failed`) |

For the two **Single select** fields, add the option values listed above (capitalized) before the
first run. The backend writes capitalized values and uses `typecast: true`; missing options would
otherwise cause Airtable to reject the write.

## 2. Create a Personal Access Token

1. Go to <https://airtable.com/create/tokens>.
2. Create a token with:
   - Scopes: `data.records:read`, `data.records:write`, `schema.bases:read`.
   - Access: the `ClientFlow` base (or all bases).
3. Copy the token (`pat...`).

## 3. Find your Base ID

Open the Airtable **API docs** for your base (Help → API documentation, or `https://airtable.com/api`).
The Base ID is shown at the top and starts with `app`.

## 4. Configure the backend

In `.env`:

```
AIRTABLE_API_TOKEN=pat...your...token...
AIRTABLE_BASE_ID=appXXXXXXXXXXXXXX
AIRTABLE_TABLE_NAME=Clients
```

## 5. Verify (optional)

With the backend running and a valid `.env`, create a client via the intake form (or the API) and
confirm a row appears in the `Clients` table with `Submission Status = Registered`.

To inspect the configured table schema without creating or changing records, run this from the
`clientflow` folder:

```powershell
.\.venv\Scripts\python.exe tests\inspect_airtable_schema.py
```

This read-only check uses the `schema.bases:read` token scope and prints field names, types, and
single-select choices only (no token or client data).

## Idempotency implementation

The backend creates records through Airtable `performUpsert`, merging on `Idempotency Key`.
`createdRecords` and `updatedRecords` distinguish a fresh insert from a replay.

## Rate limits & retries

- Airtable allows ~5 requests/second per base. The client retries `429` responses using exponential
  backoff (or the `Retry-After` header) up to `AIRTABLE_MAX_RETRIES` times, then raises an error that
  the API maps to `503`.
- Timeouts are configurable via `AIRTABLE_REQUEST_TIMEOUT`.
