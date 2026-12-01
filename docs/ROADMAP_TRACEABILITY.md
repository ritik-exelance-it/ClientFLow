# Roadmap Traceability

| Requirement | Expected behavior | Actual implementation | Evidence | Status | Remaining action |
|---|---|---|---|---|---|
| n8n form intake | 5 required fields with validation | Form trigger and required fields implemented | `n8n/client_intake_workflow.json` | JSON-inspected | Live form execution |
| FastAPI startup/routes | App starts and all routes register | App factory and v1 router implemented | `app/main.py`, `app/api/v1/router.py` | Unit-tested | Deployment startup check |
| Pydantic validation | Reject invalid/extra fields | Configured Pydantic v2 models | `app/models/client.py`, `tests/test_validation.py` | Passed | None |
| POST /api/v1/clients | Authenticated registration | Implemented | `app/api/v1/endpoints/clients.py` | Mock-tested | Live Airtable |
| GET/PATCH client routes | Authenticated list/get/update | Implemented | `app/api/v1/endpoints/clients.py` | Mock-tested | Live Airtable |
| Callback route | Authenticated lifecycle callback | Implemented | `app/api/v1/endpoints/webhooks.py` | Mock-tested | Live n8n |
| Health route | Public liveness | Implemented | `app/api/v1/endpoints/health.py` | Mock-tested | Live deployment |
| Airtable source of truth | Create/read/update with exact fields | Implemented | `app/services/airtable_service.py`, `app/constants.py` | Mock-tested | Live schema verification |
| Client ID format | CL-YYYYMMDD-XXXXXX | Implemented | `app/utils/client_id.py` | Unit-tested | None |
| Idempotency | Persistent key and retry duplicate response | Airtable lookup plus process-local lock | `app/services/client_service.py` | Mock-tested | Atomic multi-worker upsert |
| Excel reporting | Local workbook append/update/dedup | Implemented | `app/integrations/excel.py` | Tests passed | Live file review |
| Slack notification | Chat post, mapped fields, warning handling | Implemented | `app/integrations/slack.py`, `app/services/slack_service.py` | Mock-tested | Live Slack |
| n8n intake workflow | Form to FastAPI to sub-workflow | Implemented JSON | `n8n/client_intake_workflow.json` | JSON-inspected | Live n8n execution |
| Phase 7 trigger replacement | Execute sub-workflow trigger | Trigger and map nodes added | `n8n/phase7_modified_workflow.json` | JSON-inspected | Live n8n execution |
| Preserve AI prompt/models/cleaning | Existing nodes retained | Generator starts from original export | `n8n/build_workflows.py` | Preserved, not live-tested | Credential/model run |
| HubSpot/Google/Gmail | Proposal flow | Existing nodes retained | `n8n/phase7_modified_workflow.json` | JSON-inspected | Live authorization/test run |
| Callback lifecycle | Five events and status mapping | Implemented plus stale/association checks | `app/models/webhook.py`, `app/services/client_service.py` | Mock-tested | Live callback execution |
| Security | Secrets, redaction, env isolation | Shared-secret auth and redaction implemented | `app/security/authentication.py`, `app/utils/logging.py` | Unit-tested | Rotate real token; live auth |
| Documentation | Setup/audit/deployment docs | Core docs plus required audit docs | `README.md`, `docs/` | Implemented | Keep updated after live run |
