# Final Audit Report

## Verification snapshot

- Automated tests: **73 passed** (`python -m pytest -q -o addopts=''`).
- Ruff: **passed** (`ruff check app tests`).
- Both n8n workflow exports parse as JSON and pass the static workflow tests.
- Current workflow exports use placeholders for shared-secret and backend URL settings; a scan
  confirmed no configured shared secrets or old tunnel hostname remain in the working files.
- The tracked Excel and SQLite examples contain synthetic data and were read back successfully.
- Git ignore rules exclude runtime workbooks/databases while leaving the examples trackable.
- The Airtable schema inspector was previously run read-only and its fields/options matched the
  documented schema. A separate controlled live test on 2026-12-10 created one test record and
  exercised the successful proposal path; see [integration verification](INTEGRATION_VERIFICATION.md).

**Public-release blocker:** the local branch history was rewritten to remove the old workflow
export blobs and runtime callback database. The configured GitHub remote and any existing clones or
backups remain unchanged and still contain the prior history. No push was made. Do not make the
remote public until its history is replaced with the sanitized history and collaborators' clones are
addressed.

## Implementation status

| Area | Status |
|---|---|
| FastAPI routes, Pydantic validation, error responses, health check | Implemented and tested |
| Shared-secret authentication for client routes and callbacks | Implemented and unit-tested |
| Airtable create/read/list/update and idempotent registration | Implemented and mock-tested |
| Excel reporting copy and status updates | Implemented and tested with temporary workbooks |
| Slack notification and non-blocking warning handling | Implemented and mock-tested |
| Callback association checks, persistent event deduplication, stale-event protection | Implemented and mock-tested |
| Intake and proposal workflow exports | Sanitized with credential placeholders and statically tested; not yet re-imported or live-tested |
| Synthetic Excel and callback SQLite examples | Created and verified |
| Earlier controlled live n8n happy path | Passed on 2026-12-10 using the then-active workflows; intake registered a test client; proposal sub-workflow completed; HubSpot, document/PDF, Gmail, and three success callbacks reported success |
| Final Airtable/Excel read-back and mailbox receipt | Not independently verified |
| Current sanitized exports, failure branches, duplicate handling, and callback retries | Not live-tested |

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

- The checked-in workflow exports contain no secret values or provider credential IDs. HTTP
  authentication uses n8n Header Auth credentials; configure these after import.
- The active n8n workflows were not changed and still store shared-secret values in Code-node
  source/history and saved execution data. The values were rotated for the controlled run, but move
  the live HTTP headers to protected n8n credentials before production.
- The local history no longer contains the old sensitive blobs. The remote still does until a
  coordinated force update; old clones and backups also need to be treated as unsanitized.
- Shared-secret authentication does not provide per-user authorization, an HMAC signature, or a
  timestamp replay window. Use HTTPS and network access controls, especially when using a temporary
  tunnel.
- The activated intake form is public and the backend has no end-user accounts or rate-limiting
  layer. Add abuse controls and a deployment-appropriate privacy/consent disclosure before
  accepting unrestricted public submissions.
- No license is included by the project owner's choice; public visibility does not grant reuse
  rights. A no-license status cannot guarantee protection from copying or false attribution.

## Remaining live verification

1. Import and test the current sanitized exports with test credentials and resources.
2. Move live shared-secret headers out of Code nodes and confirm separate API/callback secrets.
3. Verify the backend remains reachable from n8n at a stable HTTPS URL.
4. Independently inspect the test Airtable/Excel status and confirm receipt of the proposal PDF.
5. Exercise duplicate intake, failure branches, callback retries, and stale-event handling in test
   resources before production.
6. Replace the remote's old history with the sanitized local history only after coordinating with
   collaborators; retain the no-license status unless the owner later chooses to grant reuse rights.

Use the [end-to-end test plan](END_TO_END_TEST_PLAN.md) for the controlled procedure. Passing local
tests does not certify external credentials, permissions, or a production deployment.
