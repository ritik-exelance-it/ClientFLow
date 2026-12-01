# Integration Verification

## FastAPI

- **Expected:** versioned routes, Pydantic validation, health route, shared-secret auth.
- **Actual:** implemented in `app/`.
- **Mock test:** passed.
- **Live test:** not performed.
- **Remaining action:** run behind HTTPS/reverse proxy and verify the deployed health and protected routes.

## Airtable

- **Expected:** central source of truth with exact fields and idempotent lookups.
- **Actual:** create/get/list/update implemented with timeout and 429 handling.
- **Mock test:** passed.
- **Live test:** read-only table and metadata access passed; no writes performed.
- **Failure handling:** 429, timeout, HTTP, and missing-record cases map to structured errors.
- **Remaining action:** verify Base ID, table name, field types/select options, token scopes, and live base access.

## Excel

- **Expected:** local OpenPyXL workbook, append/update by Client ID, proposal status sync.
- **Actual:** implemented and header repair was fixed.
- **Mock test:** real temp-workbook tests passed.
- **Live test:** no manual file review.
- **Remaining action:** run on a writable local/shared volume and verify concurrent access constraints.

## Slack

- **Expected:** chat.postMessage with bot token and channel ID.
- **Actual:** implemented with warning-on-failure behavior.
- **Mock test:** passed.
- **Live test:** not performed.
- **Remaining action:** verify bot is in channel and has `chat:write`.

## n8n Intake

- **Expected:** Form Trigger, normalize, idempotency key, HTTP request, success gate, sub-workflow execution.
- **Actual:** JSON implemented with retries and non-waiting sub-workflow option.
- **Mock test:** static JSON tests passed.
- **Live test:** not executed.
- **Remaining action:** import, configure placeholders/secrets, publish, and submit a test form.

## n8n Phase 7

- **Expected:** Execute Sub-workflow Trigger, input mapping, preserved AI proposal logic, callback nodes.
- **Actual:** modified export exists; original Google Sheets trigger removed; existing proposal logic is retained.
- **Mock test:** static JSON tests passed.
- **Live test:** not executed.
- **Remaining action:** re-select credentials and execute with a test client.

## OpenRouter

- **Expected:** primary/fallback model behavior preserved.
- **Actual:** retained in modified export.
- **Live test:** not performed.
- **Remaining action:** verify model availability and fallback behavior.

## HubSpot

- **Expected:** contact create/update.
- **Actual:** preserved in modified export.
- **Live test:** not performed.
- **Remaining action:** verify app token and test contact behavior.

## Google Docs

- **Expected:** copy template and replace placeholders.
- **Actual:** preserved.
- **Live test:** not performed.
- **Remaining action:** verify template file ID and all placeholders.

## Google Drive

- **Expected:** download/copy proposal as PDF.
- **Actual:** copy plus PDF conversion node preserved.
- **Live test:** not performed.
- **Remaining action:** verify PDF binary attachment and permissions.

## Gmail

- **Expected:** send attached proposal, callback Sent only after success.
- **Actual:** Gmail node and success/error branches are present.
- **Live test:** not performed.
- **Remaining action:** send only to an authorized test mailbox.

## FastAPI callbacks

- **Expected:** authenticated lifecycle events, association checks, duplicate/stale protection.
- **Actual:** implemented.
- **Mock test:** passed.
- **Live test:** not performed.
- **Remaining action:** verify callback retries and final Airtable status in live n8n execution.

