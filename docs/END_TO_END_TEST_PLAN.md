# End-to-End Test Plan

## Preconditions

- Use a dedicated Airtable test base or clearly identifiable test records.
- Use an authorized test mailbox and Slack test channel.
- Do not use a real customer recipient.
- Configure separate strong N8N API and webhook secrets.
- Create n8n Header Auth credentials for `X-N8N-Api-Secret` and `X-Webhook-Secret`; do not enter
  secrets in Code nodes.
- Confirm the FastAPI URL is reachable from the n8n runtime. Use a tunnel only if there is no
  private-network or public HTTPS route.
- Use a Google Docs test template with the placeholders expected by `PlaceHolders updated`; verify
  the intended users can access generated documents.

## Procedure

1. Start FastAPI and call `GET /health`.
2. Import `n8n/client_intake_workflow.json` and `n8n/phase7_modified_workflow.json`.
3. Configure `BACKEND_BASE_URL` and `backend_webhook_url` in the two URL config nodes.
4. Assign the API Header Auth credential to `Register Client (HTTP Request)` and the callback
   Header Auth credential to all five `Callback: ...` nodes.
5. Select the imported proposal workflow in `Trigger Phase 7 Proposal`; replace the Slack channel
   placeholders, set the Google Docs template ID, and select your provider credentials.
6. Review the email wording and sender, activate the workflows, and open the intake form's test URL.
7. Submit:
   - Client Name: `Audit Test Client`
   - Company Name: `ClientFlow QA`
   - Email: the authorized test mailbox
   - Project Goals: a clearly identifiable test request
   - Budget: a small test value
8. Inspect the n8n execution/backend response for the returned `client_id` and `airtable_record_id`.
9. Confirm Airtable contains one row with Registered/Pending and the test identifiers.
10. Confirm the Excel workbook has one matching row.
11. Confirm Slack received one new-client notification.
12. Confirm Phase 7 starts once and receives all seven input fields.
13. Confirm HubSpot contact create/update succeeds.
14. Confirm Google Docs copy/placeholder replacement succeeds.
15. Confirm PDF attachment generation succeeds.
16. Confirm Gmail sends only to the test mailbox; inspect the received attachment.
17. Confirm Started, Generated, and Sent callbacks are accepted. They may execute asynchronously;
    verify the final status rather than assuming callback arrival order.
18. Confirm Airtable Proposal Status ends at Sent and Proposal URL is populated. Verify the
    document's sharing is limited to the intended audience.
19. Confirm the Excel row ends at Sent and has the same Proposal URL.
20. Replay the registration HTTP request using the same body and captured `Idempotency-Key`.
21. Confirm the duplicate branch returns a duplicate message, sends no duplicate-failure Slack alert,
    and does not trigger a second proposal execution/email.
22. Submit a form value that the form permits but the backend rejects (for example a one-character
    name or too-short project goal) and verify the backend error reaches the intake failure branch.
23. In test resources, exercise an API non-2xx response, a network timeout, each provider failure
    branch, and callback retries. Confirm exhausted callback retries are visible in n8n execution
    history; there is no callback retry queue after the workflow exhausts its configured attempts.
24. Send a controlled callback failure event and verify it updates Failed.
25. Send a delayed `proposal_failed` event after Sent and verify it is ignored.
26. Retry a callback after a temporary backend/Airtable failure and verify it is accepted once.
27. Archive or delete the test record and test artifacts according to the service's cleanup rules.

The previous controlled live run on 2026-12-10 passed the happy path, but it used the then-active
n8n workflows. The sanitized exports in this repository have since changed and require a fresh
controlled test in the target n8n instance.

