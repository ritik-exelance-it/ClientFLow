# End-to-End Test Plan

## Preconditions

- Use a dedicated Airtable test base or clearly identifiable test records.
- Use an authorized test mailbox and Slack test channel.
- Do not use a real customer recipient.
- Configure separate strong N8N API and webhook secrets.
- Confirm the FastAPI URL is reachable from the n8n runtime. Use a tunnel only if there is no
  private-network or public HTTPS route.

## Procedure

1. Start FastAPI and call `GET /health`.
2. Import `n8n/client_intake_workflow.json` and `n8n/phase7_modified_workflow.json`. The exports
   contain placeholders; configure the backend URL and secrets in their config nodes.
3. Configure `BACKEND_BASE_URL`, both secrets, the Phase 7 workflow ID, and Slack credentials/placeholders.
4. Re-select Google, HubSpot, OpenRouter, Gmail, and Slack credentials in n8n.
5. Activate and open the intake form production/test URL.
6. Submit:
   - Client Name: `Audit Test Client`
   - Company Name: `ClientFlow QA`
   - Email: the authorized test mailbox
   - Project Goals: a clearly identifiable test request
   - Budget: a small test value
7. Record the returned `client_id` and `airtable_record_id`.
8. Confirm Airtable contains one row with Registered/Pending and the test identifiers.
9. Confirm the Excel workbook has one matching row.
10. Confirm Slack received one new-client notification.
11. Confirm Phase 7 starts once and receives all seven input fields.
12. Confirm HubSpot contact create/update succeeds.
13. Confirm Google Docs copy/placeholder replacement succeeds.
14. Confirm PDF attachment generation succeeds.
15. Confirm Gmail sends only to the test mailbox.
16. Confirm callbacks arrive in order: started, generated, sent.
17. Confirm Airtable Proposal Status ends at Sent and Proposal URL is populated.
18. Confirm the Excel row ends at Sent and has the same Proposal URL.
19. Manually re-run the same intake HTTP request with the same idempotency key.
20. Confirm it returns 200 duplicate and does not trigger a second Phase 7 execution or email.
21. Send a controlled callback failure event and verify it updates Failed.
22. Send a delayed proposal_failed event after Sent and verify it is ignored.
23. Retry a callback after a temporary backend/Airtable failure and verify it is accepted once.
24. Archive or delete the test record and test artifacts according to the service's cleanup rules.

