# ClientFlow documentation

Start with the [project README](../README.md) for the product overview, setup from zero, workflow
imports, authentication, and ngrok/tunnel guidance.

## Guides

| Document | Use it for |
|---|---|
| [Architecture](architecture.md) | Component boundaries, data flow, idempotency, callbacks, and status transitions. |
| [API contracts](api_contracts.md) | Endpoint paths, headers, schemas, examples, and response/error codes. |
| [User scenarios and edge cases](USER_EDGE_CASES.md) | Actual validation behavior, failure responses, status changes, feature implementation, and known limits. |
| [Airtable setup](airtable_setup.md) | Required base/table fields, select options, token scopes, and read-only schema inspection. |
| [Deployment](deployment.md) | Local and Ubuntu deployment, reachable backend URLs, tunnel use, and operational limits. |
| [End-to-end test plan](END_TO_END_TEST_PLAN.md) | A controlled test from intake form through proposal delivery and callbacks. |

## Verification and engineering status

| Document | Use it for |
|---|---|
| [Integration verification](INTEGRATION_VERIFICATION.md) | What was verified with tests/mocks, what was checked live, and remaining live checks. |
| [Final audit report](FINAL_AUDIT_REPORT.md) | Latest automated test/lint results and known limitations. |
| [Roadmap traceability](ROADMAP_TRACEABILITY.md) | Requirements mapped to implementation and evidence. |
| [Bugs and fixes](BUGS_AND_FIXES.md) | Fixed issues and known engineering limitations. |

The verification/status documents separate backend tests from the earlier controlled live happy
path. That live run used the then-active n8n workflows; it does not verify the sanitized workflow
exports currently checked in. Import and test those exports with your own credentials and test
resources before relying on them.
