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
| Airtable source of truth | Create/read/update with exact fields | Implemented | `app/services/airtable_service.py`, `app/constants.py` | Mock-tested; read-only schema previously checked | Live record write/read |
| Client ID format | CL-YYYYMMDD-XXXXXX | Implemented | `app/utils/client_id.py` | Unit-tested | None |
| Idempotency | Persistent key and retry duplicate response | Airtable lookup, per-key process lock, and Airtable upsert | `app/services/client_service.py`, `app/integrations/airtable.py` | Mock-tested | Verify retry behavior in target deployment |
| Excel reporting | Local workbook append/update/dedup | Implemented | `app/integrations/excel.py` | Tests passed | Live file review |
| Slack notification | Chat post, mapped fields, warning handling | Implemented | `app/integrations/slack.py`, `app/services/slack_service.py` | Mock-tested | Live Slack |
| n8n intake workflow | Form to FastAPI to sub-workflow | Ready-to-import JSON with configuration placeholders | `n8n/client_intake_workflow.json` | JSON-inspected | Live n8n execution |
| Phase 7 trigger replacement | Execute sub-workflow trigger | Trigger and map nodes added | `n8n/phase7_modified_workflow.json` | JSON-inspected | Live n8n execution |
| Preserve proposal logic | Existing proposal nodes retained in modified workflow | Ready-to-import modified workflow export | `n8n/phase7_modified_workflow.json` | JSON-inspected | Credential/model run |
| HubSpot/Google/Gmail | Proposal flow | Existing nodes retained | `n8n/phase7_modified_workflow.json` | JSON-inspected | Live authorization/test run |
| Callback lifecycle | Five events and status mapping | Implemented plus stale/association checks | `app/models/webhook.py`, `app/services/client_service.py` | Mock-tested | Live callback execution |
| Security | Secret headers, redaction, env isolation | Separate shared-secret headers; current workflow exports use placeholders | `app/security/authentication.py`, `app/utils/logging.py`, `n8n/*.json` | Unit-tested/static scan | Rotate committed values and clean Git history before public release |
| Documentation | User/developer guides and evidence | Project README, docs index, architecture, API, Airtable, deployment, and verification guides | `README.md`, `docs/` | Implemented | Keep verification current after live run |
