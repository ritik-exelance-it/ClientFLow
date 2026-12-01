"""Slack notification service."""

from __future__ import annotations

import logging

from app.exceptions import SlackError
from app.integrations.slack import SlackClient
from app.models.client import ClientCreateRequest
from app.models.responses import IntegrationDetail, IntegrationResult
from app.utils.client_id import is_valid_client_id

logger = logging.getLogger("clientflow.services.slack")


def format_inr(amount: float) -> str:
    """Format a number using the Indian numbering system, prefixed with the INR sign."""
    n = int(round(amount))
    if n < 0:
        return "-₹" + format_inr(abs(amount)).lstrip("₹")
    s = str(n)
    if len(s) <= 3:
        return f"₹{s}"
    last3 = s[-3:]
    rest = s[:-3]
    groups = []
    while len(rest) > 2:
        groups.insert(0, rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.insert(0, rest)
    return "₹" + ",".join(groups) + "," + last3


def build_new_client_message(
    req: ClientCreateRequest, client_id: str, submission_status: str, proposal_status: str
) -> str:
    return (
        "NEW CLIENT SUBMISSION\n\n"
        f"Client ID: {client_id}\n"
        f"Client Name: {req.client_name}\n"
        f"Company: {req.company_name}\n"
        f"Email: {req.email}\n"
        f"Budget: {format_inr(req.budget)}\n\n"
        f"Project Goals:\n{req.project_goals}\n\n"
        f"Submission Status: {submission_status}\n"
        f"Proposal Status: {proposal_status}"
    )


class SlackService:
    def __init__(self, client: SlackClient, channel_id: str) -> None:
        self._client = client
        self._channel_id = channel_id

    async def notify_new_client(
        self,
        req: ClientCreateRequest,
        client_id: str,
        *,
        submission_status: str = "Registered",
        proposal_status: str = "Pending",
    ) -> IntegrationDetail:
        if not is_valid_client_id(client_id):
            return IntegrationDetail(status=IntegrationResult.warning, message="invalid client id")
        text = build_new_client_message(req, client_id, submission_status, proposal_status)
        try:
            await self._client.post_message(self._channel_id, text)
            return IntegrationDetail(status=IntegrationResult.success)
        except SlackError as exc:
            logger.warning("Slack notification failed for %s: %s", client_id, exc)
            return IntegrationDetail(status=IntegrationResult.warning, message=str(exc))
