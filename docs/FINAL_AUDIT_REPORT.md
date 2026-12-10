# Final Audit Report

## Verification snapshot

- Automated tests: **71 passed** (`python -m pytest`).
- Ruff: **passed** (`ruff check app tests`).
- Both n8n workflow exports parse as JSON and pass the static workflow tests.
- Current workflow exports use placeholders for shared-secret and backend URL settings; a scan
  confirmed no configured shared secrets or old tunnel hostname remain in the working files.
- The tracked Excel and SQLite examples contain synthetic data and were read back successfully.
- Git ignore rules exclude runtime workbooks/databases while leaving the examples trackable.
- The Airtable schema inspector was previously run read-only and its fields/options matched the
  documented schema. No live Airtable write was performed for this audit.

**Public-release blocker:** the committed versions of both workflow exports contain configured
shared-secret values and a temporary tunnel address. Rotate the secrets and clean the old values from
Git history before making this repository public. A runtime callback SQLite database was also
tracked; its removal is staged while the local file is preserved, but its historical blob remains.
Clean both kinds of historical data before publishing. Sanitizing current files does not remove
earlier committed blobs.

## Implementation status

| Area | Status |
|---|---|
| FastAPI routes, Pydantic validation, error responses, health check | Implemented and tested |
| Shared-secret authentication for client routes and callbacks | Implemented and unit-tested |
| Airtable create/read/list/update and idempotent registration | Implemented and mock-tested |
| Excel reporting copy and status updates | Implemented and tested with temporary workbooks |
| Slack notification and non-blocking warning handling | Implemented and mock-tested |
| Callback association checks, persistent event deduplication, stale-event protection | Implemented and mock-tested |
| Ready-to-import intake and proposal workflow exports | Present, sanitized, and statically tested |
| Synthetic Excel and callback SQLite examples | Created and verified |
| Live n8n, Slack, proposal-provider execution, and end-to-end email delivery | Not verified in this environment |

## Data flow and reliability

- Airtable is the source of truth. If Airtable registration fails, the request fails.
- Excel and Slack are secondary integrations; their failures are returned as warnings rather than
  rolling back an accepted Airtable record.
- Intake requests use an idempotency key and Airtable upsert so retries do not create an additional
  client record. The intake workflow gates proposal execution on a new successful registration.
- Callback event IDs are persisted in SQLite. Callback failures that can be retried release their
  reservation; accepted and intentionally ignored callbacks are completed. A bounded in-process set
  supplements the persistent store.
- `Sent` is terminal success. Stale callbacks cannot regress a successful sent state.

## Security notes

- The current workflow exports use placeholders for `N8N_API_SECRET` and `N8N_WEBHOOK_SECRET`, and
  for the backend URL. Earlier committed versions still contain configured values.
- Configure two independent strong secrets in the backend `.env` and matching n8n config nodes.
- Rotate both committed shared-secret values before continuing to use the service. Remove their old
  Git history before publishing; updating the current files does not revoke exposed secrets.
- Shared-secret authentication does not provide per-user authorization, an HMAC signature, or a
  timestamp replay window. Use HTTPS and network access controls, especially when using a temporary
  tunnel.

## Remaining live verification

1. Import both workflow exports into the target n8n instance and re-select its credentials.
2. Verify that n8n can reach the configured backend URL.
3. Use a test Airtable base, test Slack channel, and authorized test mailbox.
4. Submit one test client and verify Airtable, the local Excel workbook, and Slack.
5. Exercise proposal success and failure branches; verify callbacks, statuses, and the final URL.

Use the [end-to-end test plan](END_TO_END_TEST_PLAN.md) for the controlled procedure. Passing local
tests does not certify external credentials, permissions, or a production deployment.
