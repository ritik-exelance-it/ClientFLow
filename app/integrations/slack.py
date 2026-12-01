"""Thin async Slack client for ``chat.postMessage``."""

from __future__ import annotations

import logging

import httpx

from app.config import SLACK_POST_MESSAGE_URL
from app.exceptions import SlackError

logger = logging.getLogger("clientflow.integrations.slack")


class SlackClient:
    def __init__(self, bot_token: str, *, timeout: float = 20.0) -> None:
        if not bot_token:
            raise SlackError("Slack bot token is not configured")
        self._token = bot_token
        self._timeout = timeout

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
        }

    async def post_message(self, channel_id: str, text: str) -> dict[str, object]:
        if not channel_id:
            raise SlackError("Slack channel id is not configured")
        body = {"channel": channel_id, "text": text}
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(
                    SLACK_POST_MESSAGE_URL, json=body, headers=self._headers()
                )
        except httpx.TimeoutException as exc:
            raise SlackError(f"Slack request timed out: {exc}", status_code=504) from exc
        except httpx.HTTPError as exc:
            raise SlackError(f"Slack connection error: {exc}", status_code=502) from exc

        if response.status_code != 200:
            logger.error("Slack HTTP %s: %s", response.status_code, response.text)
            raise SlackError(f"Slack HTTP error {response.status_code}", status_code=502)

        data: dict[str, object] = response.json()
        if not data.get("ok"):
            error = data.get("error", "unknown_error")
            logger.error("Slack API error: %s", error)
            raise SlackError(f"Slack API error: {error}", status_code=502)
        return data
