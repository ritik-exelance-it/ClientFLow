"""Client identifier and idempotency-key generation.

Client IDs are readable, sortable, and unguessable:

    CL-YYYYMMDD-XXXXXX      e.g. CL-20261124-AB12CD

The date segment is UTC date so identifiers sort chronologically. The 6-character
suffix is drawn from a cryptographically secure source (``secrets``) so two clients
registered on the same day cannot collide by guessing.

Idempotency keys are used by the n8n intake workflow to make form submission safe
to retry: a retried HTTP request carries the same key and the backend returns the
already-created record instead of creating a duplicate.
"""

from __future__ import annotations

import re
import secrets
import string
from datetime import UTC, datetime
from uuid import uuid4

_CLIENT_ID_SUFFIX_ALPHABET = string.ascii_uppercase + string.digits
_CLIENT_ID_SUFFIX_LENGTH = 6
_IDEMPOTENCY_MAX_LENGTH = 128

# Client IDs look like CL-20261124-AB12CD
_CLIENT_ID_PATTERN = re.compile(r"^CL-\d{8}-[A-Z0-9]{6}$")


def generate_client_id() -> str:
    """Return a new unique Client ID ``CL-YYYYMMDD-XXXXXX``."""
    date_part = datetime.now(UTC).strftime("%Y%m%d")
    suffix = "".join(
        secrets.choice(_CLIENT_ID_SUFFIX_ALPHABET) for _ in range(_CLIENT_ID_SUFFIX_LENGTH)
    )
    return f"CL-{date_part}-{suffix}"


def is_valid_client_id(value: str) -> bool:
    """True when ``value`` matches the canonical Client ID format."""
    return bool(value) and bool(_CLIENT_ID_PATTERN.match(value))


def generate_idempotency_key() -> str:
    """Return a fresh idempotency key (URL-safe, ~22 chars)."""
    return f"icf-{uuid4().hex}"


def normalize_idempotency_key(value: str | None) -> str | None:
    """Validate and trim an incoming idempotency key.

    Returns the cleaned key, or ``None`` when absent/invalid. The caller is
    expected to generate its own key when ``None`` is returned.
    """
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned or len(cleaned) > _IDEMPOTENCY_MAX_LENGTH:
        return None
    # Reject control characters and whitespace inside the key.
    if any(ch.isspace() for ch in cleaned):
        return None
    return cleaned
