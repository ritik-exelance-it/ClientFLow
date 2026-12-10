# ClientFlow

ClientFlow helps a consulting or services team turn a new-project inquiry into a tracked proposal
workflow. A client submits a form, the backend validates and records the request, and the proposal
automation prepares and emails a document. The team can follow the request and proposal status in
Airtable, receive an internal Slack notification, and use an Excel reporting copy.

It combines a FastAPI backend with two ready-to-import n8n workflow exports. There is no separate
web application: the n8n form is the client-facing intake page. Airtable is the system of record;
Excel is a local reporting copy.

## What it solves

Without a coordinated intake process, project details can arrive through email or chat, get copied
manually into a CRM, and be lost between qualification and proposal delivery. ClientFlow provides a
repeatable path:

1. Capture a consistent set of client and project fields.
2. Validate the submission and give it a unique Client ID.
3. Store the authoritative client record in Airtable.
4. Notify the internal team in Slack and update a local Excel report.
5. Start the existing n8n proposal workflow only for a new registration.
6. Record proposal progress and failures through authenticated callbacks.

Typical use: an agency or consultancy receives an inquiry for a software, automation, or AI project.
The team gets one CRM record and notification, then can track whether the proposal is being prepared,
generated, sent, or failed. The proposal-generation services and their credentials are supplied by
the connected n8n workflow; ClientFlow coordinates the intake and status tracking.

## How a request moves through the system

```text
Client
  -> n8n intake form
  -> FastAPI validation and duplicate check
  -> Airtable client record (source of truth)
  -> Excel reporting copy + Slack notification
  -> n8n proposal workflow
  -> AI proposal -> HubSpot -> Google Docs/Drive PDF -> Gmail
  -> authenticated status callbacks -> Airtable + Excel status update
```

| Stage | What changes |
|---|---|
| Client submits the form | Required fields are validated. A new request receives a `Client ID`; an idempotency key protects against retry duplicates. |
| Registration succeeds | Airtable is written first with `Submission Status = Registered` and `Proposal Status = Pending`. Excel and Slack are attempted as secondary integrations. |
| Proposal workflow starts | `proposal_started` changes the proposal status to `Processing`. |
| Proposal is generated | `proposal_generated` changes it to `Generated` and records the proposal URL when supplied. |
| Email succeeds | `proposal_sent` changes it to `Sent`. Sent is terminal so a late callback cannot undo a successful delivery. |
| A proposal or email step fails | `proposal_failed` or `email_failed` changes it to `Failed` and stores available error details. |

Callbacks include the Client ID and Airtable record ID so the backend can verify that the event refers
to the right record. Each callback has an `event_id`: SQLite persistence prevents a repeated event
from being applied twice, and retryable failures release the reservation. Events that would regress
a newer status are acknowledged as ignored. Airtable remains authoritative; Excel status updates are
best-effort.

## Services and what they contribute

| Service | Role in ClientFlow |
|---|---|
| FastAPI + Pydantic | API, request validation, business rules, structured responses, and health check. |
| n8n | Client form, workflow orchestration, proposal steps, and lifecycle callbacks. |
| Airtable | Central client record and proposal lifecycle status; the source of truth. |
| Excel / OpenPyXL | Downloadable local reporting copy keyed by Client ID; not a shared database. |
| Slack | Internal new-client alert. Its failure is reported as a warning and does not undo an Airtable registration. |
| OpenRouter | AI model access used by the connected proposal workflow. |
| HubSpot | Contact create/update in the existing proposal workflow. |
| Google Docs and Drive | Proposal document creation and PDF output in the existing workflow. |
| Gmail | Proposal delivery in the existing workflow. |

Provider accounts, n8n credentials, and permissions are managed in their respective services. They
are not included in this repository.

## Authentication and why it is used

ClientFlow uses two independent **shared-secret headers** between n8n and FastAPI. It does not use
OAuth or user accounts. The secrets make sure that only a workflow configured with the matching
value can register clients or report proposal events.

| Request | Header | Backend setting |
|---|---|---|
| Client API routes (`/api/v1/clients...`) | `X-N8N-Api-Secret` | `N8N_API_SECRET` |
| Proposal callback (`/api/v1/webhooks/n8n/proposal-status`) | `X-Webhook-Secret` | `N8N_WEBHOOK_SECRET` |
| Health check (`/health`) | None | Public liveness check only |

Use a different randomly generated value for each secret. The backend compares secrets in constant
time, rejects the default `replace_me` value, and keeps secret settings redacted. Keep real values in
the ignored `.env` file and n8n's protected credential store, never in source control, Code nodes,
screenshots, or form data. The checked-in HTTP Request nodes use n8n's Generic Header Auth credential
type; create one credential for each header and select it on the applicable node. The
`Idempotency-Key` header is for retry deduplication; it is not an authentication secret.

With valid backend configuration, a missing or wrong request header returns `401`; an unset secret
returns `503`; and the placeholder `replace_me` returns `500` even if that placeholder is supplied
as the request header.

The workflow exports in this repository contain placeholders, not usable credentials. If an earlier
copy with real values was ever committed or shared, rotate those values: replacing them in the
current files does not revoke them.

## Quick start

### Requirements

- Python 3.13.
- An Airtable base and Personal Access Token with record read/write access.
- An n8n instance to import and run the provided workflows.
- A Slack bot token is required by the current backend dependency wiring; a channel is needed for
  internal notifications. See
  [user scenarios and edge cases](docs/USER_EDGE_CASES.md#current-slack-configuration-caveat).
- For proposal generation: the provider accounts and credentials already used by the proposal
  workflow (OpenRouter, HubSpot, Google Docs/Drive, Gmail).

### 1. Get the code and install dependencies

Run these commands from the cloned repository root (the directory containing `app/`, `n8n/`, and
`.env.example`). If you are in its parent directory, first change into the directory created by
`git clone`.

**Windows PowerShell**

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

**Ubuntu / Linux**

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

If PowerShell blocks activation, allow it for the current terminal only:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### 2. Configure the backend

Edit `.env` and set:

- `N8N_API_SECRET` and `N8N_WEBHOOK_SECRET` to two different random values. Generate each with:
  `python -c "import secrets; print(secrets.token_urlsafe(32))"`
- `AIRTABLE_API_TOKEN` and `AIRTABLE_BASE_ID`; see [Airtable setup](docs/airtable_setup.md).
- `AIRTABLE_TABLE_NAME`, normally `Clients`.
- `SLACK_BOT_TOKEN` is required by the current backend wiring; `SLACK_CHANNEL_ID` is required for
  Slack notifications to succeed. Without a channel, registration is expected to continue with a
  Slack warning.

The Airtable `Clients` table must use the exact field names and types in
[the Airtable schema guide](docs/airtable_setup.md). The workbook and callback database are created
under `data/` on first use. Their paths can be changed with `EXCEL_FILE_PATH` and
`CALLBACK_EVENT_STORE_PATH`.

### 3. Start and check the API

Run these commands from the repository root (the directory that contains `app/`):

```powershell
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The same command works after activating the virtual environment on Linux. Check:

- Health: <http://127.0.0.1:8000/health>
- Interactive API documentation: <http://127.0.0.1:8000/docs>

Starting Uvicorn from the repository's parent directory can produce
`ModuleNotFoundError: No module named 'app'`. Run it from the repository root.

### 4. Import the ready-to-use n8n workflows

Import these exported workflows from `n8n/` into your n8n instance:

1. [`client_intake_workflow.json`](n8n/client_intake_workflow.json) — client form, registration,
   duplicate gate, and proposal-workflow trigger.
2. [`phase7_modified_workflow.json`](n8n/phase7_modified_workflow.json) — proposal workflow trigger,
   existing proposal steps, and status callbacks.

There is no workflow-generation or build step. After importing:

1. In the intake workflow's `Config (Backend)` node and proposal workflow's `Callback Config` node,
   set the same public HTTPS backend base URL, reachable from the n8n runtime.
2. In n8n, create two **Header Auth** credentials:
   - API credential: header name `X-N8N-Api-Secret`, value matching `N8N_API_SECRET`.
   - Callback credential: header name `X-Webhook-Secret`, value matching `N8N_WEBHOOK_SECRET`.
   Select the API credential on `Register Client (HTTP Request)` and the callback credential on
   each `Callback: ...` HTTP Request node. Do not put these values in a Code node.
3. In `Trigger Phase 7 Proposal`, select the proposal workflow you imported.
4. Replace the Slack channel placeholders in both workflows with channels you control, and select
   your Slack credentials. Re-select the HubSpot, OpenRouter, Google Drive/Docs, and Gmail
   credentials for your own accounts.
5. Set `REPLACE_WITH_GOOGLE_DOC_TEMPLATE_ID` to a Google Docs template you control. The template
   must contain the placeholder strings configured in `PlaceHolders updated`. Review the proposal
   email wording and sender identity before sending to anyone.
6. Configure appropriate access for generated Google Docs. The workflow attaches a PDF to the
   email, but does not make the stored Google Docs URL public.
7. Test both workflows with a dedicated Airtable base, test Slack channel, and authorized test
   mailbox before activating the form's production URL.

The two workflow secrets must match the corresponding values in `.env`; do not use the same secret
for both directions. n8n exports cannot carry provider credentials from one instance to another, so
you must select your own credentials after import. Only the earlier active workflow version was
tested live; the sanitized exports in this repository have not yet been imported and run in your
n8n instance.

### 5. Submit a safe test request

Use an authorized test mailbox and a test Airtable base. Example intake body:

```json
{
  "client_name": "Jordan Lee",
  "company_name": "Example Studio",
  "email": "jordan.lee@example.com",
  "project_goals": "Create a support assistant to answer common product questions.",
  "budget": 150000
}
```

The intake workflow generates an `Idempotency-Key` for the HTTP registration request. Direct API
callers should provide a stable key when they may retry; if omitted, the backend generates a new key
for that request. After submitting the form, verify the Airtable record, the optional Slack
notification, the local Excel row, and the proposal callbacks. The complete controlled
end-to-end checklist is in [the end-to-end test plan](docs/END_TO_END_TEST_PLAN.md).

## Does this need a tunnel?

Only if n8n cannot otherwise reach the FastAPI server. The URL in the workflow must be reachable
**from the n8n runtime**, not just from your own browser.

- If FastAPI is already deployed on Ubuntu behind a public HTTPS domain/reverse proxy, use that URL;
  no ngrok tunnel is needed.
- If FastAPI and n8n share a private network, use the backend's private/service address. In Docker,
  `127.0.0.1` inside n8n usually means the n8n container itself, not the backend host.
- If n8n is remote (for example on an Ubuntu server) and FastAPI runs on your development computer,
  a tunnel such as ngrok can expose the local port temporarily. A Cloudflare Tunnel to the n8n UI
  does not expose a separate FastAPI process unless it is configured to forward to that process.

### Temporary ngrok setup

1. Start FastAPI locally on port `8000`.
2. Install ngrok using its official instructions and configure its authentication token locally.
   Never paste that token into this repository.
3. In a second terminal, run:

   ```powershell
   ngrok http 8000
   ```

4. Copy the HTTPS forwarding address shown by ngrok. Use it as the backend URL in both n8n workflow
   config nodes, without adding API paths.
5. Keep ngrok running while n8n sends requests. If the free URL changes after restart, update both
   workflow nodes again.

A tunnel makes the local API reachable from the internet. Use strong secrets, test data, and a
temporary development environment; prefer a protected HTTPS deployment for production. See
[deployment notes](docs/deployment.md).

## Before public use or publishing

This repository is a deployable starting point, not a turnkey public service. Before accepting
anonymous real-user submissions:

- The reachable Git history contains previously committed workflow secrets, a temporary tunnel URL,
  and a runtime callback database. The values were rotated for the earlier test, but publishing the
  existing history would still expose old sensitive material. Clean the history or create a fresh,
  sanitized repository before pushing; current-file cleanup alone is not enough.
- The live n8n workflows were not changed by this repository update and still need their secret
  headers moved to protected n8n credentials. The checked-in exports are sanitized; import and test
  them before relying on them.
- Add deployment-specific abuse controls such as rate limiting/CAPTCHA, monitoring, and an
  appropriate privacy/consent disclosure. The current form is public when activated and the backend
  does not provide end-user accounts or roles.
- This project intentionally has no license. Public visibility does not grant permission to reuse,
  modify, or redistribute it. A no-license status cannot guarantee that nobody will copy or
  misattribute the work; retain evidence of authorship and seek legal advice if you need enforcement.
- Use a stable HTTPS deployment, a dedicated production Airtable base, and provider credentials
  with only the required permissions. Do not use a temporary development tunnel for production.

## API at a glance

All API paths except `/health` require the applicable shared-secret header.

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/v1/clients` | Register a client; supports idempotent retries. |
| `GET` | `/api/v1/clients` | List clients with pagination. |
| `GET` | `/api/v1/clients/{client_id}` | Retrieve a client. |
| `PATCH` | `/api/v1/clients/{client_id}` | Update client fields or status. |
| `POST` | `/api/v1/webhooks/n8n/proposal-status` | Accept a proposal lifecycle callback. |
| `GET` | `/health` | Public liveness check. |

The example request above creates a record with this response shape (IDs are illustrative):

```json
{
  "success": true,
  "client_id": "CL-20260101-ABC123",
  "airtable_record_id": "recExample123456",
  "submission_status": "registered",
  "proposal_status": "pending",
  "integrations": {
    "airtable": { "status": "success" },
    "excel": { "status": "success" },
    "slack": { "status": "success" }
  },
  "message": "Client registered successfully"
}
```

Full request/response fields, status codes, and callback examples are in
[the API contracts](docs/api_contracts.md).

## Example files

The repository includes sanitized, synthetic examples to show the report and callback-state formats:

- [Example Excel report](data/examples/clientflow_demo.xlsx)
- [Example callback SQLite database](data/examples/callback_events_demo.sqlite3)

These are samples only and are not used by the running application. Runtime files
(`data/clientflow_reports.xlsx` and `data/callback_events.sqlite3`) are local and git-ignored; do
not replace them with customer data in a public commit.

## Repository map

| Path | What it contains / how it is used |
|---|---|
| `app/` | FastAPI application and ClientFlow business logic. |
| `app/api/v1/endpoints/` | Client routes, proposal callbacks, and health route. |
| `app/models/` | Pydantic request, response, and callback schemas. |
| `app/services/` | Registration, Airtable/Excel/Slack orchestration, and callback lifecycle rules. |
| `app/integrations/` | Airtable and Slack HTTP clients plus Excel workbook read/write. |
| `app/security/` | Shared-secret header authentication. |
| `app/utils/` | Client ID generation, logging/redaction, and persistent callback-event deduplication. |
| `n8n/` | The two ready-to-import workflow JSON exports; no builder is required. |
| `docs/` | Architecture, API/schema guidance, deployment, verification, and engineering trackers. Start at [docs/README.md](docs/README.md). |
| `tests/` | Pytest unit/integration tests using mocks and temporary files; includes optional Airtable verification utilities. |
| `data/` | Local runtime reports/database are ignored by Git; `data/examples/` contains tracked synthetic samples. |
| `.env.example` | Safe configuration template. Copy to `.env` and add deployment-specific values. |
| `requirements.txt` | Python runtime and test dependencies. |
| `pyproject.toml` | Pytest and Ruff configuration. |

## Testing and verification

From the repository root with the virtual environment active:

```powershell
pytest
ruff check app tests
```

Tests use mocks and temporary files; they do not call live Airtable, Slack, n8n, or proposal
providers. The schema inspector is a separate read-only Airtable check and requires valid Airtable
credentials. See [integration verification](docs/INTEGRATION_VERIFICATION.md) and the
[latest audit](docs/FINAL_AUDIT_REPORT.md) for what has and has not been tested live.

## Important operating limits

- Airtable is the source of truth. Excel is a reporting copy on the backend host and uses
  process-local locking; it is intended for a single backend instance.
- Use one backend worker unless the deployment has shared persistent callback storage and has
  addressed Excel's single-process constraint.
- Shared-secret authentication is simple service-to-service authentication, not per-user
  authorization. Protect the API with HTTPS and network controls; the callback has no HMAC or
  timestamp replay window.
- A `200 duplicate` registration is an idempotent retry; the intake workflow should not start a
  second proposal for it.
- If Airtable registration fails, the request fails. Excel and Slack failures are non-blocking and
  appear as integration warnings.

## Documentation

Use [the documentation index](docs/README.md) to find the architecture, exact Airtable schema, API
contracts, [user scenarios and edge cases](docs/USER_EDGE_CASES.md), deployment guidance,
end-to-end checks, and engineering status reports.
