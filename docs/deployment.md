# Deployment

## Local (development)

```bash
cd clientflow
py -3.13 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # then edit values
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- Docs: <http://127.0.0.1:8000/docs>
- Health: <http://127.0.0.1:8000/health>

Run tests: `pytest` (no real credentials needed). Lint/format: `ruff check app tests` / `ruff format app tests`.

## `.env` checklist

- `N8N_API_SECRET` and `N8N_WEBHOOK_SECRET`: generate with
  `python -c "import secrets;print(secrets.token_urlsafe(32))"` and set the **same** values in n8n
  (intake `Config (Backend)` and Phase 7 `Callback Config`).
- `AIRTABLE_API_TOKEN`, `AIRTABLE_BASE_ID`: see `docs/airtable_setup.md`.
- `SLACK_BOT_TOKEN`, `SLACK_CHANNEL_ID`: see `docs/n8n_setup.md` (the backend only sends Slack
  notifications; if Slack is unconfigured, registration still succeeds with a `slack` warning).
- `BACKEND_BASE_URL`: the URL n8n can reach this service at.

## Production notes

- Run behind a reverse proxy (HTTPS) and a process manager. Example with `uvicorn` workers (single
  worker recommended — see idempotency limitations in `docs/architecture.md`):

  ```bash
  uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1
  ```

  If you need multiple workers, enable Airtable upsert (`docs/airtable_setup.md`) for stronger
  idempotency, and move callback dedup to a shared store (e.g. Redis) — the in-process dedup is per
  worker.

- **Excel reporting is single-instance.** The OpenPyXL workbook uses a process-local lock. For
  multi-instance deployments, give each instance its own workbook, or replace the Excel store with a
  shared reporting sink. Airtable remains the source of truth regardless.

- Secrets: load from your secret manager / environment, never committed. `SecretStr` redaction covers
  logs, but do not log raw request bodies.

- CORS: disabled by default. Enable only if a browser client must call the API directly (n8n calls do
  not require CORS).

- **Do not deploy publicly without approval.** Restrict `/clients` and the webhook with the shared
  secrets and put the service behind a private network / VPN that n8n can reach.

## Updating the n8n workflows after code changes

If you change endpoint paths or secrets, regenerate the workflow JSON:

```bash
python n8n/build_workflows.py
```

Then re-import into n8n and reconfigure the `REPLACE_...` values and credentials.
