# Integration Verification

## Scope note

The controlled live run on 2026-12-10 used the then-active n8n workflows. The sanitized workflow
exports in this repository have since changed and have not yet been imported or live-tested. No live
n8n workflows were edited as part of this repository work. The active instance still needs its
shared-secret headers moved from Code nodes into protected n8n credentials before production use.

## FastAPI

- **Expected:** versioned routes, Pydantic validation, health route, shared-secret auth.
- **Actual:** implemented in `app/`.
- **Mock test:** passed.
- **Live test (2026-12-10):** `/health` returned 200 through the configured tunnel; an unauthenticated
  request to `/api/v1/clients` returned the expected 401. The authenticated intake registration
  succeeded, and the three success callbacks were accepted with `airtable_updated: true`.
- **Remaining action:** verify final record fields and callback-driven Excel status directly; use a
  stable protected HTTPS deployment for production.

## Airtable

- **Expected:** central source of truth with exact fields and idempotent lookups.
- **Actual:** create/get/list/update implemented with timeout and 429 handling.
- **Mock test:** passed.
- **Live test:** schema/metadata was previously checked read-only. One controlled test record was
  created on 2026-12-10; the registration response reported Airtable success, and the
  `proposal_started`, `proposal_generated`, and `proposal_sent` callbacks were accepted with
  `airtable_updated: true`. No separate manual record read-back was performed.
- **Failure handling:** 429, timeout, HTTP, and missing-record cases map to structured errors.
- **Remaining action:** manually verify the test record's final fields and confirm the test base,
  token scopes, and schema before production.

## Excel

- **Expected:** local OpenPyXL workbook, append/update by Client ID, proposal status sync.
- **Actual:** implemented and header repair was fixed.
- **Mock test:** real temp-workbook tests passed.
- **Live test:** registration reported Excel success. Callback status synchronization is best-effort
  and the final workbook row was not independently inspected.
- **Remaining action:** verify the test row ends at Sent and keep the single-instance storage
  constraints in mind.

## Slack

- **Expected:** chat.postMessage with bot token and channel ID.
- **Actual:** implemented with warning-on-failure behavior.
- **Mock test:** passed.
- **Live test:** registration reported Slack success; the channel message was not independently
  inspected.
- **Remaining action:** confirm the test message and verify bot membership and `chat:write`.

## n8n Intake

- **Expected:** Form Trigger, normalize, idempotency key, HTTP request, success gate, sub-workflow execution.
- **Actual:** JSON implemented with retries and non-waiting sub-workflow option.
- **Mock test:** static JSON tests passed.
- **Live test (2026-12-10):** controlled manual form execution succeeded. It registered one test
  client, reported Airtable/Excel/Slack success, and triggered the proposal sub-workflow once.
- **Current export:** uses Header Auth credentials, routes non-2xx responses to the failure branch,
  and sends duplicate registrations down a separate no-second-proposal/no-failure-alert path.
- **Remaining action:** import the current export and verify credential assignment, non-2xx routing,
  duplicate handling, and transport-error behavior in test resources.

## n8n Phase 7

- **Expected:** Execute Sub-workflow Trigger, input mapping, preserved AI proposal logic, callback nodes.
- **Actual:** modified export exists; original Google Sheets trigger removed; existing proposal logic is retained.
- **Current export:** provider credential references were removed, the template ID and Slack channel
  are placeholders, and all five callbacks use Header Auth credentials with three attempts.
- **Mock test:** static JSON tests passed.
- **Live test (2026-12-10):** integrated execution completed successfully. HubSpot contact update,
  template loading, Google Docs update, PDF download, and Gmail send nodes succeeded. The generated
  PDF binary was present, and the Started, Generated, and Sent callbacks were accepted by FastAPI.
- **Remaining action:** run the sanitized export in a test instance; confirm inbox
  delivery/attachment and final Airtable/Excel values; test failure callbacks and exhausted retries.

## OpenRouter

- **Expected:** primary/fallback model behavior preserved.
- **Actual:** retained in modified export.
- **Live test:** the controlled proposal execution completed successfully through document and email
  generation.
- **Remaining action:** exercise and verify the fallback-model path.

## HubSpot

- **Expected:** contact create/update.
- **Actual:** preserved in modified export.
- **Live test:** the contact create/update node succeeded during the controlled proposal execution.
- **Remaining action:** verify the test contact and ensure production permissions are appropriately scoped.

## Google Docs

- **Expected:** copy template and replace placeholders.
- **Actual:** preserved.
- **Live test:** template loading and placeholder update nodes succeeded.
- **Remaining action:** inspect the generated test document and verify its sharing permissions.

## Google Drive

- **Expected:** download/copy proposal as PDF.
- **Actual:** copy plus PDF conversion node preserved.
- **Live test:** the attachment download node produced a PDF binary during the controlled run.
- **Remaining action:** confirm the received email includes the PDF and the stored Google Docs URL is
  accessible to its intended audience.

## Gmail

- **Expected:** send attached proposal, callback Sent only after success.
- **Actual:** Gmail node and success/error branches are present.
- **Live test:** Gmail returned a successful send result for the authorized test mailbox; inbox
  delivery and attachment receipt were not independently checked.
- **Remaining action:** confirm receipt and attachment in the mailbox; do not use a customer address
  for further tests.

## FastAPI callbacks

- **Expected:** authenticated lifecycle events, association checks, duplicate/stale protection.
- **Actual:** implemented.
- **Mock test:** passed.
- **Live test:** Started, Generated, and Sent callbacks were accepted and each reported
  `airtable_updated: true`.
- **Remaining action:** verify the new per-node retries and test failure/stale callbacks in an
  isolated test environment; there is no durable n8n callback retry queue after attempts exhaust.

