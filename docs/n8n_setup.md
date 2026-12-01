# n8n Setup

Two workflows drive the client-facing flow. Import both, then configure credentials and the few
node values marked `REPLACE_...` or documented below.

The **original Phase 7 export is never modified** — the modified version is a separate file
(`n8n/phase7_modified_workflow.json`).

## Prerequisites in n8n

These credentials already exist in your Phase 7 workflow; the modified version keeps the same
credential references, so they are reused automatically:

- Google Sheets (was the old trigger — no longer needed by Phase 7, but you can keep it for other uses).
- Google Drive, Google Docs, Gmail, HubSpot (app token), OpenRouter, Slack.

> After import, open each Google/HubSpot/OpenRouter/Slack node and re-select its credential if n8n
> shows it unselected (credential IDs are instance-specific and won't match a different n8n instance).

---

## Workflow A — `CF | 01 Client Intake & Backend Processing`

File: `n8n/client_intake_workflow.json`

```
Form Trigger → Config (Backend) → Normalize & Build Request → HTTP Request → IF
  IF true  → Prepare Phase 7 Input → Trigger Phase 7 Proposal
  IF false → Notify Intake Failure (Slack)
```

### Configure (in order)

1. **Form Trigger — "Client Project Inquiry Form"**
   - Open the node. Confirm the 5 fields: Client Name, Company Name (text), Email Address (email),
     Project Goals (textarea), Estimated Budget (INR) (number, required).
   - **Respond When**: set to **Workflow Finishes** (so the acknowledgement reflects registration).
   - **Completion message** (Node options → "Completion Webhook Response Text" / form submitted text):
     ```
     Thank you! We've received your project inquiry (Ref {{ $('Register Client (HTTP Request)').item.json.client_id }}).
     Our team will prepare your customized proposal and email it to you shortly.
     ```
     (On the failure branch the `client_id` is absent; the message still reads fine. To show a
     branded failure page instead, add an n8n "Stop and Error" node on the false branch.)
   - Publish the workflow and use the **Production URL** for real submissions.

2. **Config (Backend)** — edit the Code node constants:
   - `BACKEND_BASE_URL`: where FastAPI is reachable from n8n, e.g. `http://127.0.0.1:8000` (local) or
     `https://clientflow.example.com` (prod). No trailing slash.
   - `N8N_API_SECRET`: the value of `N8N_API_SECRET` from FastAPI's `.env`.

3. **Register Client (HTTP Request)**
   - URL: `={{ $('Config (Backend)').item.json.BACKEND_BASE_URL + '/api/v1/clients' }}` (already set).
   - Sends headers `X-N8N-Api-Secret`, `Idempotency-Key`, and the 5-field JSON body automatically.
   - Request timeout is 30s. n8n will retry the node on timeout; the idempotency key makes retries safe.

4. **Registration OK? (IF)** — already checks `success == true`, `client_id` not empty, and
   `submission_status != "duplicate"`. No change needed. True → trigger Phase 7; false → Slack alert
   (and Phase 7 is **not** triggered, so no duplicate proposal emails on retries).

5. **Prepare Phase 7 Input** — already builds the 7 fields
   (`client_id`, `airtable_record_id`, `client_name`, `company_name`, `email`, `project_goals`, `budget`)
   from the form data + the FastAPI response.

6. **Trigger Phase 7 Proposal (Execute Sub-workflow)**
   - Select the imported Phase 7 workflow (by ID/name) in the node. The JSON placeholder is
     `REPLACE_WITH_PHASE7_WORKFLOW_ID`.
   - **Turn OFF "Wait for Sub-Workflow Completion"** so the form responds promptly while Phase 7 runs.

7. **Notify Intake Failure (Slack)** — select your Slack credential and the internal channel
   (replace `REPLACE_WITH_SLACK_CHANNEL_ID`). This fires only on the failure branch.

---

## Workflow B — Phase 7 (modified)

File: `n8n/phase7_modified_workflow.json` (name: `[PHASE-7][ClientFlow] Create and send AI sales proposals (test 1)`).

### What changed vs the original

- **Trigger replaced**: Google Sheets Trigger → **Execute Sub-workflow Trigger** ("When Executed by
  Another Workflow"), set to **Accept all data** (`inputSource: passthrough`). The parent intake
  workflow passes the 7 fields; they are normalized by a new **Map Input Fields** Code node into the
  legacy field names the existing nodes already use (`Client Name`, `Company Name`, `Email`,
  `Project Goals`, `Budget`) plus `client_id` and `airtable_record_id`.
- **All existing nodes, prompts, models, credentials, templates, and expressions are preserved.**
- The only references to the old trigger (Budget/Email placeholders in the Google Docs node, and the
  Slack error node text) were remapped to `$('Picking Each Client Requests')`.
- **5 status-callback HTTP nodes** were added as parallel branches (see `docs/workflow_setup.md`).
- The Gmail node now uses **Continue On Error** so email failures route to the `email_failed` callback.

### Configure

1. **Execute Sub-workflow Trigger** — confirm input mode is **Accept all data**. (No field list is
   required; the parent passes the 7 fields explicitly.)

2. **Map Input Fields** — already maps `$json.client_name` → `Client Name`, etc. No change needed.

3. **Callback Config** — edit the Code node constants:
   - `backend_webhook_url`: the FastAPI base URL (no trailing slash), same as `BACKEND_BASE_URL` above.
   - `n8n_webhook_secret`: the value of `N8N_WEBHOOK_SECRET` from FastAPI's `.env`.

4. Each **Callback: ...** node is an HTTP Request that POSTs to
   `{backend_webhook_url}/api/v1/webhooks/n8n/proposal-status` with `X-Webhook-Secret` and the event
   body. They are set to never fail the run (`continueOnFail`).

5. Re-select the Google/HubSpot/OpenRouter/Slack credentials on the existing nodes (ids are
   instance-specific). Verify the Drive template file ID and Docs template are unchanged.

See `n8n/workflow_setup.md` for the precise, step-by-step modification guide (useful if you prefer to
apply the changes manually to your existing workflow instead of importing).
