# Phase 7 — Precise Modification Guide

Use this if you prefer to modify your existing Phase 7 workflow by hand in the n8n editor instead of
importing `n8n/phase7_modified_workflow.json`. The import file applies exactly these changes.

**Do not overwrite the original export.** Keep a backup, and make changes on a copy.

The existing proposal-generation logic (AI agent, prompts, OpenRouter models, output cleaning,
HubSpot, Google Docs/Drive, Gmail, Slack error node) is preserved. Only the **input mechanism** is
changed, and **status callbacks** are added.

---

## A. Replace the trigger

1. Delete the **Google Sheets Trigger** node.
2. Add an **Execute Sub-workflow Trigger** (titled "When Executed by Another Workflow").
   - Input data mode: **Accept all data**.
3. Add a **Code** node named **Map Input Fields** after the trigger:

```js
const j = $input.first().json;
return [{ json: {
  client_id: j.client_id,
  airtable_record_id: j.airtable_record_id,
  'Client Name': j.client_name,
  'Company Name': j.company_name,
  'Email': j.email,
  'Project Goals': j.project_goals,
  'Budget': Number(j.budget),
} }];
```

4. Connect: **Execute Sub-workflow Trigger → Map Input Fields → Picking Each Client Requests** (the
   loop node the old Google Sheets Trigger fed).

> Why keep the Loop (`Picking Each Client Requests`) node? Every downstream expression reads
> `$('Picking Each Client Requests').item.json['Client Name']` etc. The Map Input Fields node outputs
> those exact legacy names, and the loop passes them through. Removing the loop would break all those
> expressions. With one client per execution, the loop runs once.

## B. Remap the two old-trigger references

These are the only expressions that pointed at the deleted Google Sheets Trigger:

- **PlaceHolders updated** (Google Docs) — the `{{Budget}}` and `({{Client Email}})` replacements:
  - change `{{ $('Google Sheets Trigger').item.json.Budget }}` → `{{ $('Picking Each Client Requests').item.json.Budget }}`
  - change `{{ $('Google Sheets Trigger').item.json.Email }}` → `{{ $('Picking Each Client Requests').item.json.Email }}`
- **Error Message Sent for Client** (Slack) text:
  - replace every `$('Google Sheets Trigger').item.json['...']` with `$('Picking Each Client Requests').item.json['...']`
    (Client Name, Company Name, Project Goals, Budget).

## C. Add status callbacks to FastAPI

Add a **Code** node **Callback Config** connected from the trigger (runs first, stores config):

```js
return [{ json: {
  backend_webhook_url: 'http://127.0.0.1:8000',
  n8n_webhook_secret: 'replace_me',
} }];
```

Add five **HTTP Request** nodes, each POSTing to
`={{ $('Callback Config').item.json.backend_webhook_url + '/api/v1/webhooks/n8n/proposal-status' }}`
with header `X-Webhook-Secret: {{ $('Callback Config').item.json.n8n_webhook_secret }}`. Set each to
**Continue On Error** so a callback failure never breaks the proposal run.

Body template (edit `event`, `status`, `message`, `proposal_url`, `error_details` per node):

```json
{
  "client_id": "{{ $('Map Input Fields').item.json.client_id }}",
  "airtable_record_id": "{{ $('Map Input Fields').item.json.airtable_record_id }}",
  "execution_id": "{{ $execution.id }}",
  "event_id": "evt-{{ $execution.id }}-<event>",
  "event": "<event>",
  "status": "<status>",
  "proposal_url": null,
  "message": "<message>",
  "error_details": null,
  "occurred_at": "{{ $now.toISO() }}"
}
```

Wire each callback as a parallel branch off an existing node (do not break the main chain):

| Callback node | event | status | proposal_url | Branch from |
|---|---|---|---|---|
| Callback: Proposal Started | `proposal_started` | `success` | null | Map Input Fields (parallel) |
| Callback: Proposal Generated | `proposal_generated` | `success` | `{{ 'https://docs.google.com/document/d/' + $('PlaceHolders updated').item.json.documentId + '/edit' }}` | PlaceHolders updated (parallel) |
| Callback: Proposal Sent | `proposal_sent` | `success` | (same doc URL) | Proposal to Client **success** output |
| Callback: Proposal Failed | `proposal_failed` | `failed` | null | Error Message Sent for Client (parallel) |
| Callback: Email Failed | `email_failed` | `failed` | (same doc URL) | Proposal to Client **error** output |

For the email-failed branch: open the **Proposal to Client** (Gmail) node → Settings → **On Error** →
**Continue (using error output)**. This gives the node a second output for failures; connect that
output to the Callback: Email Failed node.

> `event_id` is built as `evt-<execution.id>-<event>`, so it is unique per execution-and-event and
> stable across n8n retries — FastAPI deduplicates on it and the stale-event rules apply.

## D. Make the workflow callable

In the workflow's Settings, ensure **"This workflow can be called by"** allows other workflows
(default is "From any workflow" or a specific project — choose what fits your n8n setup).

## Verification checklist

- [ ] No node references `$('Google Sheets Trigger')` (search the workflow).
- [ ] No `googleSheetsTrigger` node remains; an `executeWorkflowTrigger` is the first node.
- [ ] Loop node input now comes from **Map Input Fields**.
- [ ] Budget/Email placeholders and the Slack error text reference `$('Picking Each Client Requests')`.
- [ ] Five callback HTTP nodes exist and are set to Continue On Error.
- [ ] Gmail node On Error = Continue (using error output).
- [ ] Credentials re-selected on all Google/HubSpot/OpenRouter/Slack nodes.
