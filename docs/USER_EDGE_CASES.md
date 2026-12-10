# User scenarios, edge cases, and actual system behavior

This guide describes behavior implemented in the current repository. It is not a promise that
ClientFlow handles every operational failure: live n8n/provider behavior depends on your
credentials and permissions. A controlled happy path succeeded on the earlier active workflows;
the sanitized workflow exports now in the repository have not yet been imported and live-tested.

## What is implemented, and what provides it

| Capability | Technology / implementation | What the user or operator gets |
|---|---|---|
| Intake field validation | Pydantic v2 models in `app/models/client.py`, called by FastAPI | Invalid bodies are rejected before business processing with HTTP `422` and structured field details. |
| Client ID | `app/utils/client_id.py` | Each new registration gets a generated ID in `CL-YYYYMMDD-XXXXXX` form. It is separate from Airtable's `rec...` record ID. |
| Request authentication | FastAPI header dependencies and Python `secrets.compare_digest` in `app/security/authentication.py` | Client routes require `X-N8N-Api-Secret`; callbacks require a separate `X-Webhook-Secret`. |
| Duplicate/retry handling | Intake workflow `Idempotency-Key`, per-key async lock, and Airtable `performUpsert` | Reusing a key returns the existing registration and prevents the intake workflow from launching another proposal for that duplicate. |
| Intake HTTP failures | HTTP Request retries, `neverError` response handling, and registration gates in the intake workflow | Non-2xx backend responses and exhausted request errors route to failure notification; duplicates use a separate response path and are not reported as failures. |
| Source-of-truth record | Airtable Web API through `httpx` in `app/integrations/airtable.py` and mapping/orchestration in `app/services/airtable_service.py` | Client and proposal data are stored centrally; Airtable failures block new registration. |
| Reporting workbook | OpenPyXL in `app/integrations/excel.py` and `app/services/excel_service.py` | A local workbook row is keyed by Client ID and updated with callback proposal status. It is a reporting copy, not the database of record. |
| Internal notification | Slack `chat.postMessage` through `httpx` in `app/integrations/slack.py` and `app/services/slack_service.py` | New-client alert includes the client, company, budget (INR-formatted), goals, and current statuses. |
| Proposal lifecycle | n8n callback nodes plus `WebhookPayload` and `ClientService.process_webhook` | Proposal start, generation, send, and failure events update Airtable and best-effort update Excel. |
| Callback duplicate protection | SQLite `processed_events` table in `app/utils/persistent_events.py`, with an in-process bounded cache | Replayed completed event IDs are acknowledged as duplicates instead of applying the same update again. |
| Stale callback protection | Status-order and terminal-state rules in `app/services/client_service.py` | Out-of-order callbacks that would regress progress are acknowledged as ignored. `Sent` cannot be changed by later callbacks. |
| API and structured errors | FastAPI routes, Pydantic, and exception handlers in `app/api/v1/` and `app/main.py` | API consumers receive HTTP status codes plus a JSON error code/message; validation errors include details. |

## Intake validation cases

The create route is `POST /api/v1/clients`. The following outcomes are enforced by the current
`ClientCreateRequest` model:

| Input case | Actual behavior | Response |
|---|---|---|
| Required `client_name` or `company_name` is missing | Request is rejected; no Airtable record is created. | `422 VALIDATION_ERROR`; error details identify the missing field. |
| Name is empty, whitespace-only, or fewer than 2 non-whitespace characters | Text is trimmed, then rejected if fewer than 2 characters remain. | `422 VALIDATION_ERROR`. |
| Name contains leading/trailing whitespace but otherwise has at least 2 characters | Name is stored after trimming. | Continues validation. |
| Email is malformed | `EmailStr` rejects it. | `422 VALIDATION_ERROR`. |
| `project_goals` is missing, whitespace-only, or fewer than 10 non-whitespace characters | Text is trimmed and minimum length is checked. | `422 VALIDATION_ERROR`. |
| Budget is zero, negative, or cannot be converted to a number | Budget must be positive and numeric. | `422 VALIDATION_ERROR`. |
| Budget is supplied as a numeric string (for example `"150000"`) | Pydantic can coerce it to a number. | Accepted if positive. |
| A body includes an unknown field, including a client-supplied currency | Create model forbids extra fields; currency is fixed server-side to INR. | `422 VALIDATION_ERROR`. |
| Payload is valid but authentication header is absent/wrong | Authentication is checked before registration. | `401`; no registration is attempted. |

Validation errors have this general shape (the precise `type`, `loc`, and message depend on the
invalid field):

```json
{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Request validation failed",
    "details": [
      {
        "type": "greater_than",
        "loc": ["body", "budget"],
        "msg": "Input should be greater than 0",
        "input": 0
      }
    ]
  },
  "message": "Request validation failed"
}
```

For the API request fields and exact endpoint contracts, see [API contracts](api_contracts.md).

## Registration and integration failure cases

| Scenario | Actual system behavior | What to check |
|---|---|---|
| First valid request, Airtable succeeds | Airtable upsert creates the record, then Excel and Slack are attempted. Response is `201`, with generated IDs and per-integration results. The initial Airtable write uses `Received`/`Pending`; finalization normally changes submission status to `Registered` and records Excel/Slack outcomes. | Confirm Airtable `Client ID`, `Submission Status`, and integration-status fields. |
| Same `Idempotency-Key` is sent again | Existing record is returned with HTTP `200`, `submission_status: "duplicate"`, and Excel/Slack shown as `skipped`. The intake workflow's success/duplicate gate must not start another proposal. | Use the same key only when retrying the same logical submission. |
| Same key is reused with different body data | The key identifies the prior request; the backend returns the existing record. It does not compare the new body with the stored request or replace the original client data. | Use a new key for a genuinely new submission. |
| `Idempotency-Key` is omitted by a direct API caller | Backend generates a key for that request. A later request without the same explicit key is not guaranteed to be recognized as the same submission. | Direct clients should send a stable key when they may retry. The supplied n8n intake workflow creates one. |
| Airtable is unavailable, rejects the schema/field values, or returns a non-rate-limit error | Registration does not proceed as a success. The API returns an Airtable integration error, generally HTTP `502`; Airtable 422 responses (for example wrong field/select configuration) are mapped to `502`, with Airtable's error message/type in the integration message. | Check token scope, base/table, exact field names/types/select options, and backend logs. |
| Airtable request times out | The call is not treated as a successful registration. | API returns `504` with `AIRTABLE_ERROR`; check network connectivity and timeout settings. |
| Airtable returns `429` | The HTTP client retries up to configured `AIRTABLE_MAX_RETRIES`, honoring a numeric `Retry-After` header when present or using exponential delays. | If retries are exhausted, API returns `503`; reduce request rate or investigate Airtable limits. |
| Excel workbook is unwritable, invalid, or cannot be saved after Airtable succeeds | Registration remains successful because Airtable is authoritative; Excel result is returned as `warning`, and Airtable finalization records `Excel Status = Failed` when that finalization succeeds. | Resolve the file/path/permission problem. The system does not automatically retry the failed Excel write later. |
| Slack API call fails after Airtable succeeds | Registration remains successful; `integrations.slack.status` is `warning`, and finalization records `Slack Status = Failed` when possible. | Check bot token, `chat:write` permission, channel ID, and bot membership. There is no automatic notification retry queue. |
| Airtable succeeds but the final status-field update fails | API still returns `201` for the newly created client and appends `"; Airtable status finalization pending"` to the message. The record may still show its initial `Received` and `Pending` values even if the response reports the registration outcome. | Inspect the Airtable record and retry/reconcile the status operationally; no background finalization job is implemented. |
| Airtable registration succeeds but n8n cannot start the proposal workflow | Backend registration is already complete; this is a later workflow/orchestration failure, not a rollback of the client record. | Inspect the n8n execution and use its configured failure handling. A live n8n run is not guaranteed by backend tests. |
| Backend returns a non-2xx response during intake | The HTTP node passes the response through; the registration check routes it to the failure notification instead of starting the proposal. | Inspect the HTTP response and n8n execution. The changed export is statically checked but this path has not been live-tested. |
| Intake HTTP request times out or cannot reach the backend | The HTTP node retries up to three times, then continues to the failure notification when retries are exhausted. | Check backend reachability and execution details. The registration may have reached Airtable before the connection failed; replay a manual retry with the same idempotency key. |

### Current Slack configuration caveat

Slack notification errors during `postMessage` are non-blocking as described above. However, the
current dependency wiring constructs `SlackClient` while constructing the shared service, and
`SlackClient` requires a bot token. Therefore, a missing `SLACK_BOT_TOKEN` can fail dependency
construction with `SLACK_ERROR` / HTTP `502` before a route runs—including client read routes and
callbacks. In the current implementation, configure a Slack bot token to use the API reliably; a
channel ID is required for a successful notification. An empty/missing channel is caught as a
non-blocking Slack notification warning during registration. Slack is not safely optional merely by
leaving both settings blank.

## Status lifecycle and callback cases

Normal callback-driven progress is:

```text
Pending --proposal_started--> Processing
Processing --proposal_generated--> Generated
Generated --proposal_sent--> Sent
Pending/Processing/Generated --proposal_failed or email_failed--> Failed
```

`Sent` and `Failed` are terminal for callbacks. This means a callback failure after `Sent` is
ignored, and later success callbacks after `Failed` are also ignored. Only the authenticated
operator-facing `PATCH /api/v1/clients/{client_id}` route can directly change a status; direct PATCH
updates do not apply the callback transition-order guard.

| Callback case | Actual response and stored effect |
|---|---|
| Valid event for an existing, correctly associated client | HTTP `200`, `status: "accepted"`, `airtable_updated: true`; maps the event to Processing/Generated/Sent/Failed, updates `Last Event`/`Updated At`, and stores optional execution ID, URL, and failure details when supplied. Excel status update is attempted best-effort. |
| Same `event_id` has already been completed | HTTP `200`, `status: "duplicate"`, `airtable_updated: false`; no second Airtable status write. |
| Event arrives out of sequence (for example `proposal_started` after Generated) | HTTP `200`, `status: "ignored"`, `airtable_updated: false`; event is marked completed so the same stale callback is not retried indefinitely. |
| Event points to a missing Airtable record or its `client_id` does not match that record | HTTP `404`, `status: "client_not_found"`; event reservation is released so a corrected/retried callback can be processed. |
| Callback body has a missing field, unknown event, malformed datetime, or extra field | HTTP `422 VALIDATION_ERROR`; no lifecycle update. `occurred_at` is required and parsed as a datetime; naive values are treated as UTC. |
| Callback secret is absent or wrong | With a configured non-placeholder secret, HTTP `401`; an unset secret returns `503`, and the default `replace_me` returns `500`. The callback is not processed. |
| Airtable lookup or update fails | HTTP `502`, `status: "error"`; the reserved event is released so a retry using that event ID can be accepted. |
| Excel status sync fails after Airtable update | Callback still returns accepted; the failure is logged and is not included in the callback acknowledgement. Airtable remains authoritative. |

The callback payload's `status`, `message`, and `occurred_at` values are accepted/validated as
applicable but do **not** determine the Airtable transition: the `event` field selects the target
status. `occurred_at` is not used to compare event chronology; ordering protection compares the
record's current status. For failure events, the workflow currently sends generic diagnostic text
such as “check n8n execution,” not a full provider stack trace.

### Callback persistence limits

- Each workflow callback HTTP node retries three times. If all attempts fail, the n8n execution
  records the failure and continues; there is no durable callback retry queue or automatic
  reconciliation after the workflow finishes.
- SQLite prevents reprocessing a completed `event_id` across restarts when the same persistent
  database file is retained.
- A process crash after reserving an ID but before completing/releasing it can leave a `reserved`
  row. The current store has no lease/expiry cleanup; a retry with that ID may be acknowledged as a
  duplicate rather than resumed. Investigate such a case in SQLite and reconcile it deliberately.
- Callback rows are not automatically pruned, so the SQLite database can grow over time.
- Multiple backend workers must share the same persistent SQLite path. Excel itself uses
  process-local locking and is intended for a single backend instance.
- Failure event callbacks can update any non-terminal status to Failed. A later callback cannot
  recover a Failed record through the callback route; use the authenticated PATCH route if an
  operator must correct the status.

## Retrieval and manual update cases

| User action | Actual behavior |
|---|---|
| List clients with `page_size` from 1 to 100 | Returns records sorted by Created At descending; Airtable's `offset` token can be supplied for the next page. |
| List with `page_size` outside 1–100 | FastAPI query validation returns `422`. |
| Get a non-existent Client ID | HTTP `404` with `NOT_FOUND`. |
| PATCH an unknown Client ID | HTTP `404` with `NOT_FOUND`. |
| PATCH with an unknown field or invalid email/status/budget | Pydantic rejects the request with `422`. |
| PATCH with an empty body | All update fields are optional; no Airtable update is sent, and the current mapped record is returned. |
| PATCH `proposal_status` directly to an earlier state | Accepted if it is a valid status and Airtable accepts it. PATCH is not guarded against lifecycle regression. |

PATCH text fields are trimmed but have different edge behavior from create validation: their field
constraints run before the custom trimming step. Runtime verification confirms a whitespace-only
value long enough to pass the initial minimum length is accepted and becomes an empty string before
being sent to Airtable; whether Airtable stores that as blank depends on its field behavior. This is
not a designed clear-field feature and should not be relied on. A PATCH field set to JSON `null` is
treated as “no update” by the service. There is no delete-client route in this API.

## Cases not promised by the current system

- Public anonymous-form abuse protection such as CAPTCHA, rate limiting, or per-user authorization.
  Add these at the edge/application layer before publishing the form for unrestricted use.
- Uniqueness by email/company/person: duplicate detection is by idempotency key, not email or
  company name.
- Automatic retries/reconciliation queues for failed Excel or Slack writes.
- Reliable optional Slack with no bot token (see caveat above).
- Cancellation, deletion, proposal regeneration, or a full audit trail of every edited field.
- Chronological callback checks based on `occurred_at`.
- Automatic recovery/expiry of an event left `reserved` by a hard process crash.
- Multi-user accounts/roles, OAuth login, or end-user authorization.
- Live verification of the sanitized exports, your n8n credentials, model/provider availability,
  Google/HubSpot permissions, or Gmail delivery. The earlier live happy path used the then-active
  workflows; import and test the current exports in your environment.

For installation and service setup, see the [project README](../README.md). For exact wire formats,
see [API contracts](api_contracts.md); for a controlled external-service check, see the
[end-to-end test plan](END_TO_END_TEST_PLAN.md).
