"""Header-based shared-secret authentication for n8n <-> FastAPI requests.

Two independent secrets (both configurable, see .env.example):

* ``N8N_API_SECRET``  -> ``X-N8N-Api-Secret`` header  (Client Intake -> /clients)
* ``N8N_WEBHOOK_SECRET`` -> ``X-Webhook-Secret`` header (Phase 7 -> callback)

Comparison uses :func:`secrets.compare_digest` (constant-time) to avoid timing
attacks. Secrets are never logged.
"""

from __future__ import annotations

import secrets

from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader

from app.config import get_settings

_N8N_API_HEADER = APIKeyHeader(name="X-N8N-Api-Secret", auto_error=False)
_WEBHOOK_SECRET_HEADER = APIKeyHeader(name="X-Webhook-Secret", auto_error=False)


def _check(provided: str | None, expected: str) -> None:
    if not expected:
        # No secret configured: refuse all authenticated traffic (fail closed).
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Service secret not configured"
        )
    if not provided or not secrets.compare_digest(provided, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or missing secret"
        )
    # Mitigate trivial default secret in non-development environments.
    if expected == "replace_me":
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Default secret in use; configure N8N_API_SECRET / N8N_WEBHOOK_SECRET",
        )


def verify_n8n_secret(provided: str | None = Security(_N8N_API_HEADER)) -> None:
    """Dependency: validate the Client Intake -> backend shared secret."""
    _check(provided, get_settings().n8n_api_secret_value)


def verify_webhook_secret(provided: str | None = Security(_WEBHOOK_SECRET_HEADER)) -> None:
    """Dependency: validate the Phase 7 -> webhook shared secret."""
    _check(provided, get_settings().n8n_webhook_secret_value)
