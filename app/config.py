"""Application configuration and environment loading."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()


def _to_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    """Runtime settings loaded from environment variables."""

    app_name: str = os.getenv("APP_NAME", "LinkedIn Daily Tech News Automation Agent")
    environment: str = os.getenv("ENVIRONMENT", "production")
    timezone: str = os.getenv("TIMEZONE", "Asia/Kolkata")
    database_path: str = os.getenv("DATABASE_PATH", "app_data.sqlite3")
    scheduler_enabled: bool = _to_bool(os.getenv("SCHEDULER_ENABLED"), default=True)

    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")

    telegram_bot_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    telegram_chat_id: str = os.getenv("TELEGRAM_CHAT_ID", "")

    linkedin_client_id: str = os.getenv("LINKEDIN_CLIENT_ID", "")
    linkedin_client_secret: str = os.getenv("LINKEDIN_CLIENT_SECRET", "")
    linkedin_redirect_uri: str = os.getenv("LINKEDIN_REDIRECT_URI", "")
    linkedin_org_id: str = os.getenv("LINKEDIN_ORG_ID", "")
    linkedin_scopes: str = os.getenv(
        "LINKEDIN_SCOPES",
        "r_liteprofile r_emailaddress rw_organization_admin w_organization_social offline_access",
    )

    # LinkedIn headers/version knobs can be adjusted without code changes.
    linkedin_api_base_v2: str = os.getenv("LINKEDIN_API_BASE_V2", "https://api.linkedin.com/v2")
    linkedin_auth_base: str = os.getenv("LINKEDIN_AUTH_BASE", "https://www.linkedin.com/oauth/v2")
    linkedin_api_version: str = os.getenv("LINKEDIN_API_VERSION", "202401")

    request_timeout_seconds: int = int(os.getenv("REQUEST_TIMEOUT_SECONDS", "30"))
    news_fetch_limit: int = int(os.getenv("NEWS_FETCH_LIMIT", "20"))

    @property
    def linkedin_org_urn(self) -> str:
        if not self.linkedin_org_id:
            return ""
        return f"urn:li:organization:{self.linkedin_org_id}"

    def linkedin_scope_list(self) -> list[str]:
        return [scope.strip() for scope in self.linkedin_scopes.split() if scope.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached settings object."""

    return Settings()
