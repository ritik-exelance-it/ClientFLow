# Roadmap Traceability

| Requirement | Expected behavior | Actual implementation | Evidence | Status | Remaining action |
|---|---|---|---|---|---|
| n8n form intake | 5 required fields with validation | Sanitized Form Trigger; prior active workflow executed successfully, updated export not live-tested | `n8n/client_intake_workflow.json` | JSON/static test; earlier live happy path | Import and test current export |
| FastAPI startup/routes | App starts and all routes register | App factory and v1 router implemented | `app/main.py`, `app/api/v1/router.py` | Unit-tested | Deployment startup check |
| Pydantic validation | Reject invalid/extra fields | Configured Pydantic v2 models | `app/models/client.py`, `tests/test_validation.py` | Passed | None |
| POST /api/v1/clients | Authenticated registration | Implemented | `app/api/v1/endpoints/clients.py` | Mock-tested; one controlled live registration passed | Verify current deployment and failure paths |
| GET/PATCH client routes | Authenticated list/get/update | Implemented | `app/api/v1/endpoints/clients.py` | Mock-tested | Live list/get/patch not verified |
| Callback route | Authenticated lifecycle callback | Implemented | `app/api/v1/endpoints/webhooks.py` | Mock-tested; three success callbacks accepted live | Test duplicate, failure, stale, and retry cases |
| Health route | Public liveness | Implemented | `app/api/v1/endpoints/health.py` | Mock-tested; live `/health` returned 200 | Recheck after deployment |
| Airtable source of truth | Create/read/update with exact fields | Implemented | `app/services/airtable_service.py`, `app/constants.py` | Mock-tested; schema checked and one live write/callback update reported successful | Independently read back the test record |
| Client ID format | CL-YYYYMMDD-XXXXXX | Implemented | `app/utils/client_id.py` | Unit-tested | None |
| Idempotency | Persistent key and retry duplicate response | Airtable lookup, per-key process lock, and Airtable upsert | `app/services/client_service.py`, `app/integrations/airtable.py` | Mock-tested | Verify retry behavior in target deployment |
| Excel reporting | Local workbook append/update/dedup | Implemented | `app/integrations/excel.py` | Tests passed; live registration reported success | Inspect test workbook/status values |
| Slack notification | Chat post, mapped fields, warning handling | Implemented | `app/integrations/slack.py`, `app/services/slack_service.py` | Mock-tested; live registration reported success | Inspect test channel and failure behavior |
| n8n intake workflow | Form to FastAPI to sub-workflow | Sanitized export with Header Auth, duplicate gate, and non-2xx routing | `n8n/client_intake_workflow.json` | JSON/static tests; earlier active workflow live-tested | Import and test current export |
| Phase 7 trigger replacement | Execute sub-workflow trigger | Trigger and map nodes added | `n8n/phase7_modified_workflow.json` | JSON/static tests; earlier active workflow live-tested | Import and test current export |
| Preserve proposal logic | Existing proposal nodes retained in modified workflow | Sanitized export with provider credential slots/placeholders | `n8n/phase7_modified_workflow.json` | JSON/static tests; earlier active workflow live-tested | Re-select credentials and run controlled test |
| HubSpot/Google/Gmail | Proposal flow | Existing nodes retained; source credential IDs and personal branding removed | `n8n/phase7_modified_workflow.json` | Earlier active workflow happy path passed | Verify current export, permissions, and inbox delivery |
| Callback lifecycle | Five events and status mapping | Implemented plus stale/association checks and workflow retries | `app/models/webhook.py`, `app/services/client_service.py`, `n8n/phase7_modified_workflow.json` | Mock-tested; three success callbacks accepted live | Test failure and exhausted-retry paths |
| Security | Secret headers, redaction, env isolation | Separate Header Auth credential slots; placeholder secrets rejected; local history rewritten; remote history remains unchanged | `app/security/authentication.py`, `app/utils/logging.py`, `n8n/*.json` | Unit/static tests and local-history scan | Coordinate remote history replacement and migrate active live workflows before public release |
| Release readiness | Portable setup and safe public reuse | Docs/exports updated; remote history replacement, abuse controls, and fresh live testing remain; project intentionally has no license | `README.md`, `docs/`, `n8n/` | In progress | Complete release blockers before public use |
