"""Application configuration loaded from environment variables / .env.

Uses pydantic-settings v2. Secret values are wrapped in :class:`SecretStr` so
they are never accidentally printed in repr/log output.
"""

from __future__ import annotations

from functools import lru_cache
from urllib.parse import quote

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

AIRTABLE_BASE_URL = "https://api.airtable.com/v0"
SLACK_POST_MESSAGE_URL = "https://slack.com/api/chat.postMessage"


class Settings(BaseSettings):
    """Strongly-typed settings sourced from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Application ---
    app_name: str = "ClientFlow"
    app_env: str = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"

    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    backend_base_url: str = "http://127.0.0.1:8000"

    # --- Security ---
    n8n_api_secret: SecretStr = Field(default=SecretStr("replace_me"))
    n8n_webhook_secret: SecretStr = Field(default=SecretStr("replace_me"))

    # --- Airtable ---
    airtable_api_token: SecretStr = Field(default=SecretStr(""))
    airtable_base_id: str = ""
    airtable_table_name: str = "Clients"
    airtable_request_timeout: float = 30.0
    airtable_max_retries: int = 3

    # --- Excel reporting ---
    excel_file_path: str = "data/clientflow_reports.xlsx"

    # --- Slack ---
    slack_bot_token: SecretStr = Field(default=SecretStr(""))
    slack_channel_id: str = ""
    slack_request_timeout: float = 20.0

    # --- n8n ---
    n8n_base_url: str = ""
    n8n_intake_webhook_url: str = ""
    n8n_proposal_workflow_id: str = ""
    callback_event_store_path: str = "data/callback_events.sqlite3"

    # ---- Derived helpers -------------------------------------------------
    @property
    def airtable_token(self) -> str:
        return self.airtable_api_token.get_secret_value()

    @property
    def airtable_table_url(self) -> str:
        """Per-table endpoint, URL-encoding the table name."""
        return f"{AIRTABLE_BASE_URL}/{self.airtable_base_id}/{quote(self.airtable_table_name, safe='')}"

    @property
    def slack_token(self) -> str:
        return self.slack_bot_token.get_secret_value()

    @property
    def n8n_api_secret_value(self) -> str:
        return self.n8n_api_secret.get_secret_value()

    @property
    def n8n_webhook_secret_value(self) -> str:
        return self.n8n_webhook_secret.get_secret_value()

    # ---- Capability flags ------------------------------------------------
    @property
    def airtable_configured(self) -> bool:
        return bool(self.airtable_base_id and self.airtable_api_token.get_secret_value())

    @property
    def slack_configured(self) -> bool:
        return bool(self.slack_bot_token.get_secret_value() and self.slack_channel_id)


@lru_cache
def get_settings() -> Settings:
    """Cached singleton settings."""
    return Settings()
