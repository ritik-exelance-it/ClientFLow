"""Domain-specific exceptions used across the ClientFlow backend.

The API layer catches these and converts them into structured HTTP error
responses (see ``app/main.py`` exception handlers).
"""

from __future__ import annotations


class ClientFlowError(Exception):
    """Base class for all ClientFlow domain errors."""


class ExternalServiceError(ClientFlowError):
    """An external integration (Airtable, Slack, Excel) failed."""

    def __init__(
        self,
        service: str,
        message: str,
        *,
        status_code: int = 502,
        retry_after: float | None = None,
    ):
        self.service = service
        self.message = message
        self.status_code = status_code
        self.retry_after = retry_after
        super().__init__(f"[{service}] {message}")


class AirtableError(ExternalServiceError):
    def __init__(
        self,
        message: str,
        *,
        status_code: int = 502,
        retry_after: float | None = None,
        airtable_status: int | None = None,
    ):
        super().__init__("airtable", message, status_code=status_code, retry_after=retry_after)
        # The raw HTTP status Airtable returned, preserved for caller branching.
        self.airtable_status = airtable_status


class SlackError(ExternalServiceError):
    def __init__(self, message: str, *, status_code: int = 502):
        super().__init__("slack", message, status_code=status_code)


class ExcelError(ExternalServiceError):
    def __init__(self, message: str, *, status_code: int = 500):
        super().__init__("excel", message, status_code=status_code)


class ClientNotFoundError(ClientFlowError):
    pass


class DuplicateSubmissionError(ClientFlowError):
    pass


class WebhookAuthError(ClientFlowError):
    pass
