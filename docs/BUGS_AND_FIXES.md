# Bugs and Fixes

| Issue ID | Severity | Component | Root cause | Reproduction | Fix applied | Files changed | Test proving fix |
|---|---|---|---|---|---|---|---|
| BF-001 | Medium | Callback deduplication | Failed callbacks were marked seen before Airtable success, preventing retries | Send proposal_started, return Airtable 500, retry same event ID | Mark event IDs only after accepted or ignored outcomes | `app/services/client_service.py`, `tests/test_webhooks.py` | `test_webhook_update_failure_remains_retryable` |
| BF-002 | Low | Airtable integration | Table names were inserted without URL encoding | Use a table name containing spaces/special characters | URL-encode table name | `app/integrations/airtable.py` | Airtable integration tests |
| BF-003 | Medium | Excel integration | Header repair only checked the first column | Open a workbook with a partial header and append a row | Rebuild each required header column | `app/integrations/excel.py`, `tests/test_integrations.py` | `test_excel_repairs_missing_header_columns` |
| BF-004 | Medium | n8n intake | HTTP retry and sub-workflow wait behavior were not explicit | Inspect/import the intake workflow and verify retry behavior | Enable HTTP retries and set sub-workflow wait to false | `n8n/client_intake_workflow.json`, `tests/test_workflows.py` | Workflow static tests |
| BF-011 | High | Idempotency | Check-then-create allowed cross-worker races | Submit identical key concurrently across workers | Added Airtable `performUpsert` merging on `Idempotency Key` | `app/integrations/airtable.py`, `app/services/airtable_service.py` | `test_upsert_record_merges_idempotency_key` |
| BF-012 | Medium | Callback deduplication | Event deduplication was lost across restarts/workers | Restart backend after accepting callback and retry it | Added SQLite persistent event reservation | `app/utils/persistent_events.py`, `app/services/client_service.py` | Duplicate/retry/stale callback tests |
| BF-013 | Medium | Airtable schema mapping | Live status fields are single-select and use capitalized values | Live metadata differs from lowercase code values | Maps Excel/Slack state to `Success`/`Failed` | `app/services/client_service.py`, Airtable setup docs | Live Airtable metadata check |
| BF-014 | High | Workflow export security | Shared secrets and a temporary tunnel address were embedded in exported workflows and committed history | Inspect current exports and Git history before publishing | Current exports use placeholders; rotate secrets and clean historical values before public release | `n8n/client_intake_workflow.json`, `n8n/phase7_modified_workflow.json` | Secret-pattern scan and workflow JSON tests |

## Remaining issues

| Issue ID | Severity | Component | Limitation | Required action |
|---|---|---|---|---|
| BF-005 | Medium | Callback SQLite sharing | SQLite persistence requires a shared volume for multiple workers | Mount shared persistent storage or replace with Redis |
| BF-006 | Low | Callback dedup | SQLite event table grows indefinitely | Add periodic cleanup for completed event rows |
| BF-007 | Medium | Callback security | Shared secret only; no HMAC or replay window | Add HMAC and timestamp validation if stronger replay protection is required |
| BF-008 | High | Credentials | Local credentials or previously shared workflow secrets may have been exposed | Rotate any value that was committed/shared; keep new values only in protected local/host configuration |
| BF-009 | High | External integrations | Live Airtable, Slack, n8n, Google, HubSpot, OpenRouter, and Gmail access not verified | Perform controlled live tests with credentials |
| BF-010 | Medium | Workflow failure coverage | Some Google/Drive/Google Docs failure branches are not live-proven | Execute failures in n8n and ensure proposal_failed/email_failed callbacks cover every branch |

