# Deployment and connectivity

ClientFlow's backend must be reachable by the n8n instance that sends intake requests and proposal
callbacks. Use an internal service address when both services share a private network, or a protected
HTTPS address when they do not.

## Local development

From the cloned repository root (the directory containing `app/`, `n8n/`, and `.env.example`),
create a virtual environment, install dependencies, and copy `.env.example` to `.env`. The complete
Windows and Ubuntu commands are in the [project README](../README.md#quick-start).

Start the API from the repository root:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Check `GET /health`; use `/docs` for the interactive API reference during development. Do not expose
the interactive docs publicly unless the deployment intentionally protects them.

## Ubuntu or Linux server

Use a process manager (for example systemd or a container runtime) and put the API behind a
reverse proxy with HTTPS. Bind Uvicorn to localhost when the reverse proxy runs on the same host:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

If a container or separate host must connect directly, bind to the appropriate private interface
and restrict access with firewall/network rules. Do not expose an unauthenticated service port to
the public internet.

Set backend secrets through the host's environment/secret manager or a protected `.env` file. Do
not place them in workflow exports, shell history, screenshots, or source control. The checked-in
HTTP Request nodes use n8n's Header Auth credentials; configure separate credentials for
`X-N8N-Api-Secret` and `X-Webhook-Secret`, then select them on the intake registration node and each
callback node. Keep the same reachable backend URL in both workflows. The live n8n workflows were
not changed by this repository update; migrate their secret headers to credentials before using
them again.

## When a tunnel is needed

A tunnel is only required when n8n cannot route to the backend directly. For example, if n8n runs on
a remote Ubuntu/Docker host while FastAPI runs on a developer's laptop, ngrok can temporarily forward
an HTTPS address to the laptop's local port:

```bash
ngrok http 8000
```

Keep the tunnel process running and set the current HTTPS address in both workflow config nodes.
Free tunnel addresses may change after restart. A Cloudflare Tunnel configured for the n8n UI does
not automatically expose a separate FastAPI service; each tunnel must target the service it is
intended to reach. Step-by-step instructions and the security tradeoffs are in the
[README tunnel section](../README.md#does-this-need-a-tunnel).

## Storage and scaling notes

- Airtable is the source of truth; the Excel workbook is a reporting copy stored on the backend
  host. Its file lock is process-local, so keep a single backend instance unless the Excel integration
  is replaced with shared storage.
- Callback event deduplication is persisted in SQLite at `CALLBACK_EVENT_STORE_PATH`. Keep the file
  on persistent storage. Any workers that handle callbacks must share the same database file.
- Registration also uses Airtable upsert on the idempotency key. Still test retries and concurrent
  requests in the target environment before scaling workers.
- Shared-secret headers are not a replacement for TLS, a firewall, or network access controls.
- The callback verifies the shared secret and event/record association, but does not implement an
  HMAC signature or timestamp replay window.
- The activated intake form is public, and the backend has no end-user accounts or rate-limiting
  layer. Add edge-level abuse controls and monitoring before accepting anonymous public submissions.

## Basic operational checks

1. Verify `GET /health` from the backend host.
2. Verify the backend URL from the n8n runtime, not only from a browser on your workstation.
3. Use a test Airtable base, test mailbox, and separate strong API/webhook secrets.
4. Confirm registration, Excel/Slack secondary statuses, all callbacks, and the final proposal URL.
5. Review [the end-to-end test plan](END_TO_END_TEST_PLAN.md) before production use.
