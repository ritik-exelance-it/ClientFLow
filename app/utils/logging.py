"""Logging configuration with secret redaction.

A redacting :class:`logging.Filter` masks anything that looks like a credential
in log records, so accidental ``log.info(token)`` calls cannot leak secrets.
Real secrets still never be passed to the logger by design; this is defense in
depth.
"""

from __future__ import annotations

import logging
import re
from typing import Any

# Patterns that look like credentials we never want in plaintext logs.
_SECRET_PATTERNS = [
    re.compile(r"(Bearer\s+)([A-Za-z0-9._\-]{8,})", re.IGNORECASE),
    re.compile(r"(xox[bpoa]-[0-9A-Za-z\-]{6,})"),  # Slack tokens
    re.compile(r"(pat[A-Za-z0-9]{10,}\.[A-Za-z0-9_\-]{10,})", re.IGNORECASE),  # Airtable PAT
    re.compile(r"(sk-[A-Za-z0-9]{10,})"),  # generic API keys
]

_REDACTED = "***REDACTED***"


def _redact(value: Any) -> Any:
    """Best-effort redaction of credential-like substrings."""
    if not isinstance(value, str):
        return value
    redacted = value
    for pattern in _SECRET_PATTERNS:
        redacted = pattern.sub(_REDACTED, redacted)
    return redacted


class RedactingFilter(logging.Filter):
    """Redact secret-looking strings from log messages and arguments."""

    def filter(self, record: logging.LogRecord) -> bool:  # noqa: A003
        record.msg = _redact(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = {k: _redact(v) for k, v in record.args.items()}
            else:
                record.args = tuple(_redact(arg) for arg in record.args)
        return True


def setup_logging(level: str = "INFO") -> logging.Logger:
    """Configure root logging once. Safe to call multiple times."""
    root = logging.getLogger()
    if getattr(setup_logging, "_configured", False):
        root.setLevel(getattr(logging, level.upper(), logging.INFO))
        return logging.getLogger("clientflow")

    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%SZ",
        )
    )
    handler.addFilter(RedactingFilter())
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    setup_logging._configured = True  # type: ignore[attr-defined]
    return logging.getLogger("clientflow")


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
