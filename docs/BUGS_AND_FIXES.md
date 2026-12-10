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
| BF-014 | High | Workflow export security | Shared secrets, provider credential IDs, personal workflow references, and a temporary tunnel address were carried in exports/history | Inspect current exports and Git history before publishing | Exports use Header Auth credential slots and generic placeholders; local history was rewritten, but the remote and old clones still need coordinated cleanup | `n8n/*.json`, `tests/test_workflows.py` | Secret-pattern scan and workflow JSON tests |
| BF-015 | Medium | n8n intake routing | Duplicate registrations were treated as failures; HTTP non-2xx responses could bypass the Slack failure branch | Return a duplicate registration or a backend validation/auth error | Separate duplicate response path; configure the HTTP node to pass non-2xx responses through the failure gate | `n8n/client_intake_workflow.json`, `tests/test_workflows.py` | Workflow static tests; live failure tests pending |
| BF-016 | Medium | Shared-secret authentication | The default-secret rejection happened after comparing the presented header, so an unset placeholder could return `401` for normal requests | Start with `replace_me` configured and make a protected request | Reject the default placeholder before checking the request header | `app/security/authentication.py`, `tests/test_clients.py` | `test_default_api_secret_is_rejected` |

## Remaining issues

| Issue ID | Severity | Component | Limitation | Required action |
|---|---|---|---|---|
| BF-005 | Medium | Callback SQLite sharing | SQLite persistence requires a shared volume for multiple workers | Mount shared persistent storage or replace with Redis |
| BF-006 | Low | Callback dedup | SQLite event table grows indefinitely | Add periodic cleanup for completed event rows |
| BF-007 | Medium | Callback security | Shared secret only; no HMAC or replay window | Add HMAC and timestamp validation if stronger replay protection is required |
| BF-008 | High | Credentials | The active n8n workflows still store shared-secret values in Code-node source/history and saved execution data | Keep rotated values out of the active workflow source; migrate headers to protected n8n credentials |
| BF-009 | High | External integrations | One controlled live happy path passed on 2026-12-10, but it used the then-active workflows; the sanitized exports have not been tested | Import current exports into a test instance and re-run with controlled credentials |
| BF-010 | Medium | Workflow failure coverage | Provider failure branches and exhausted callback retry behavior are not live-proven | Exercise failures in n8n and verify proposal/email failure callbacks and execution records |

