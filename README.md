# ClientFlow

AI-powered client onboarding and proposal automation: **one client submission → validated backend
processing → centralized client record → automated proposal generation → proposal delivered by email
→ Airtable updated with final status.**

There is **no custom frontend**. The n8n Form Trigger is the client-facing form. FastAPI is the
business-logic and integration layer. Airtable is the central source of truth. An existing Phase 7
n8n workflow generates and delivers the proposal.

```
Client → n8n Form Trigger → n8n HTTP Request → FastAPI
  → Pydantic validation → Airtable (create) → Excel reporting + Slack notify
  → FastAPI 201 { client_id, airtable_record_id, integrations }
  → n8n IF (success & not duplicate) → Execute Sub-workflow → Phase 7
  → AI proposal → HubSpot → Google Docs → Google Drive (PDF) → Gmail
  → Phase 7 status callbacks → FastAPI → Airtable status update
```

---

## What's in this folder

```
clientflow/
├── app/                      FastAPI backend
│   ├── main.py               App factory, error handlers
│   ├── config.py             Settings (env vars, secrets)
│   ├── constants.py          Airtable field names + status values
│   ├── exceptions.py         Domain errors (AirtableError, SlackError, …)
│   ├── api/v1/               Routers + endpoints (clients, webhooks, health)
│   ├── models/               Pydantic v2 models (client, webhook, responses)
│   ├── services/             Business orchestration (airtable, excel, slack, client)
│   ├── integrations/         Thin external clients (Airtable HTTP, Slack HTTP, OpenPyXL)
│   ├── security/             Shared-secret header auth
│   └── utils/                Client ID + idempotency + logging (with secret redaction)
├── tests/                    69 tests (no real credentials; respx + temp files)
├── n8n/                      Workflow JSONs + generator + setup guide (workflow_setup.md)
├── docs/                     architecture, api_contracts, airtable_setup, n8n_setup, deployment
├── data/                     Excel reporting workbook (created at runtime, git-ignored)
├── .env.example              Environment template (no real secrets)
├── requirements.txt          Pinned dependencies
└── pyproject.toml            Ruff + pytest config
```

> The original Phase 7 export (`[PHASE-7] … .json` in the workspace root) is **never modified** by
> this project. The modified version is generated into `n8n/phase7_modified_workflow.json`.

---

## Step 0: Prepare your Windows environment

Open **PowerShell** and start in the workspace folder:

```powershell
cd "E:\AI_Internship\phase_projects\backend + api"
py -0p
```

You need the **3.13** Python entry. If it is missing, install Python 3.13 from python.org or the
Microsoft Store, then reopen PowerShell. Confirm it:

```powershell
py -3.13 --version
```

You will also need:

- An n8n instance (Cloud or self-hosted).
- An Airtable account and a `ClientFlow` base.
- A Slack app and bot token only if Slack notifications are required.
- The existing Phase 7 workflow JSON and its Google/HubSpot/OpenRouter credentials.

---

## Step 1: Create the backend environment

Run these commands from the workspace folder:

```powershell
cd "E:\AI_Internship\phase_projects\backend + api\clientflow"
py -3.13 -m venv --clear .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If PowerShell blocks activation, allow scripts for the current process only:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Create the local configuration file:

```powershell
Copy-Item .env.example .env
```

Edit `.env`:
- `N8N_API_SECRET` and `N8N_WEBHOOK_SECRET`: generate strong values:
  ```powershell
  python -c "import secrets;print(secrets.token_urlsafe(32))"
  ```
  Use one for `N8N_API_SECRET` (intake → backend) and a different one for `N8N_WEBHOOK_SECRET`
  (Phase 7 → callback). Keep them; you'll paste them into n8n later.
- `AIRTABLE_API_TOKEN`, `AIRTABLE_BASE_ID`, `AIRTABLE_TABLE_NAME` — see [docs/airtable_setup.md](docs/airtable_setup.md).
- `SLACK_BOT_TOKEN`, `SLACK_CHANNEL_ID` — optional; see [docs/n8n_setup.md](docs/n8n_setup.md).
- `BACKEND_BASE_URL` — the URL n8n can reach this service at (e.g. `http://127.0.0.1:8000` locally,
  or your tunnel/prod URL).

### Run it

Run this from the `clientflow` folder (the folder containing `app\`):

```powershell
cd "E:\AI_Internship\phase_projects\backend + api\clientflow"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- API docs: <http://127.0.0.1:8000/docs>
- Health: <http://127.0.0.1:8000/health>

### Run tests (no real credentials needed)

```powershell
pytest
```

All 69 tests pass with mocked Airtable/Slack and a temp Excel file. Lint/format:

```powershell
ruff check app tests
ruff format app tests
```

---

## 2. Set up Airtable

Follow [docs/airtable_setup.md](docs/airtable_setup.md): create a base `ClientFlow`, a table
`Clients` with the exact field names/types listed there, create a Personal Access Token, and put the
token + base ID into `.env`.

---

## 3. Import and configure the n8n workflows

The workflow JSONs are already generated in `n8n/` (regenerate anytime with
`python n8n/build_workflows.py`).

1. Import **`n8n/client_intake_workflow.json`** into n8n.
2. Import **`n8n/phase7_modified_workflow.json`** into n8n (keep your existing Phase 7 too; this is a copy).
3. Follow [docs/n8n_setup.md](docs/n8n_setup.md) to configure the few node values:
   - Intake `Config (Backend)`: set `BACKEND_BASE_URL` and `N8N_API_SECRET`.
   - Phase 7 `Callback Config`: set `backend_webhook_url` and `n8n_webhook_secret`.
   - Intake `Trigger Phase 7 Proposal`: select the imported Phase 7 workflow; turn **off** "Wait for
     Sub-Workflow Completion".
   - Re-select Google/HubSpot/OpenRouter/Slack credentials on the Phase 7 nodes if n8n shows them unset.
   - Slack failure node: select credential + channel.
   - Form Trigger: set **Respond When = Workflow Finishes** and the completion message (see
     [docs/n8n_setup.md](docs/n8n_setup.md)).
4. Publish/activate both workflows.

If you'd rather modify your existing Phase 7 by hand, use [n8n/workflow_setup.md](n8n/workflow_setup.md).

---

## 4. End-to-end test

Once backend + Airtable + n8n are configured:

1. Open the intake Form Trigger **Production URL** (or Test URL while building).
2. Submit the example:
   - Client Name: `Rahul Sharma`
   - Company Name: `ABC Technologies`
   - Email: `rahul@example.com`
   - Project Goals: `We need an AI-powered customer support platform that handles FAQs and escalations.`
   - Budget: `150000`
3. The form acknowledges receipt. Then verify, in order:
   - Airtable `Clients` table has a new row with    `Submission Status = Registered`,
   `Proposal Status = Pending`, `Excel Status = Success`, `Slack Status = Success`.
   - The Slack channel received the `NEW CLIENT SUBMISSION` notification (budget shown as `₹1,50,000`).
   - The local Excel workbook (`data/clientflow_reports.xlsx`) has the new client row.
   - Phase 7 executed (check n8n Executions): HubSpot contact created/updated, Google Doc proposal
     created from the template, PDF generated, email sent to `rahul@example.com`.
   - Airtable `Proposal Status` progresses: `Processing` → `Generated` → `Sent` (with `Proposal URL`),
     and `Last Event` / `Execution ID` are filled in.
   - The Excel row's `Proposal Status` mirrors Airtable.
4. Retry test: re-submit the form with the same `Idempotency-Key` behavior is automatic (each new form
   submission gets a new key). To test an HTTP retry, manually re-run the intake HTTP Request node —
   FastAPI returns `submission_status: "duplicate"` and Phase 7 is **not** re-triggered (no duplicate
   proposal email).

> The n8n workflows are **not** tested against your live n8n instance (I can't access it). The backend
> is integration-tested with mocks; the live end-to-end run is the final step you perform above.

---

## API quick reference

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/api/v1/clients` | `X-N8N-Api-Secret` + `Idempotency-Key` | Register a client |
| GET | `/api/v1/clients` | `X-N8N-Api-Secret` | List clients (paginated) |
| GET | `/api/v1/clients/{client_id}` | `X-N8N-Api-Secret` | Get one client |
| PATCH | `/api/v1/clients/{client_id}` | `X-N8N-Api-Secret` | Update client fields/status |
| POST | `/api/v1/webhooks/n8n/proposal-status` | `X-Webhook-Secret` | Phase 7 status callback |
| GET | `/health` | none | Liveness |

Full request/response shapes: [docs/api_contracts.md](docs/api_contracts.md).

---

## How idempotency works (short version)

The intake workflow generates an `idempotency_key` and sends it in the `Idempotency-Key` header. If
n8n retries the HTTP request after a timeout, FastAPI finds the existing Airtable record by that key
and returns it as a `duplicate` (HTTP 200). The intake `IF` skips Phase 7 for duplicates, so retries
never create a second client record or a second proposal email. Limitations (multi-worker race,
in-memory event dedup) are documented in [docs/architecture.md](docs/architecture.md).

---

## Status of each deliverable

| Item | Status |
|---|---|
| FastAPI backend (all 6 endpoints) | Implemented |
| Pydantic v2 request/response models | Implemented |
| Airtable integration (create/get/list/update, retry, pagination) | Implemented, mock-tested |
| Excel reporting (OpenPyXL, locking, dedup, status sync) | Implemented, tested |
| Slack `chat.postMessage` (INR formatting) | Implemented, mock-tested |
| Client ID + idempotency | Implemented, tested |
| Callback handler (dedup, association check, stale-event protection) | Implemented, tested |
| Security (shared secrets, constant-time, redaction, `.gitignore`) | Implemented |
| n8n Client Intake workflow JSON | Implemented (awaiting live n8n import) |
| Phase 7 modified workflow JSON + guide | Implemented (awaiting live n8n import) |
| Automated tests | 69 passing (validation, Airtable, integrations, clients, webhooks, workflows) |
| Docs (architecture, contracts, airtable, n8n, deployment, workflow guide) | Done |
| Live end-to-end (real n8n + Google/HubSpot/Airtable) | Awaiting your credentials + run |

---

## Troubleshooting

- **401 from `/clients`**: wrong/missing `X-N8N-Api-Secret`, or the `.env` secret doesn't match the
  n8n `Config (Backend)` value.
- **422 from `POST /api/v1/clients`**: the request must be a JSON object with `client_name`,
  `company_name`, `email`, `project_goals`, and positive numeric `budget`. In the intake workflow,
  `Normalize & Build Request` must keep `request_body` as an object (not `JSON.stringify(...)`); inspect
  the HTTP Request node's error response for field-level validation details.
- **502 `AIRTABLE_ERROR`**: check `AIRTABLE_API_TOKEN`, `AIRTABLE_BASE_ID`, table name, and that the
  Airtable select options (`Submission Status`, `Proposal Status`) exist.
- **`slack` warning but 201**: Slack failed; registration still succeeded. Check the bot token and
  that the bot is in the channel.
- **Callback `ignored`**: a newer state already exists (e.g. `Sent`). This is the stale-event guard
  working as designed.
- **Callback `client_not_found` (404)**: the `airtable_record_id` doesn't exist, or its `Client ID`
  field doesn't match the callback's `client_id`.
- **Form hangs**: turn off "Wait for Sub-Workflow Completion" in the intake Execute Sub-workflow node.
- **`[WinError 10048]` / port 8000 already in use**: another process is already listening on that
  port. If ClientFlow is already running, keep using it instead of starting a second copy. Otherwise,
  identify the listener in PowerShell with
  `Get-NetTCPConnection -LocalPort 8000 -State Listen | Select-Object LocalAddress,OwningProcess`.
  Stop it only if you recognize it and intend to stop that service. Or run ClientFlow on port 8001:
  `python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8001`. If using Cloudflare Tunnel
  to expose this local backend, point the tunnel to `http://127.0.0.1:8001` and update both n8n
  workflow URLs to the resulting tunnel URL.
- **`ModuleNotFoundError: No module named 'app'`**: Uvicorn was started outside the `clientflow`
  folder. Run `cd "E:\AI_Internship\phase_projects\backend + api\clientflow"` first, then start it
  with the command in **Run it** above. From the workspace parent folder, the equivalent is
  `.\clientflow\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir .\clientflow --reload --host 127.0.0.1 --port 8000`.

---

## Tech stack

Python 3.13 · FastAPI · Pydantic v2 · HTTPX · OpenPyXL · Pytest · Ruff · Airtable Web API · Slack API ·
n8n (Form Trigger, HTTP Request, Execute Sub-workflow, Execute Sub-workflow Trigger) · existing
Phase 7 (OpenRouter, HubSpot, Google Docs/Drive, Gmail).
