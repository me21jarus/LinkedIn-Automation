from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    timezone: str
    db_path: str
    gemini_api_key: str
    gemini_model: str
    linkedin_access_token: str
    linkedin_org_id: str
    telegram_bot_token: str
    telegram_chat_id: str
    pexels_api_key: str
    dry_run: bool


def _required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise ValueError(f"Missing required environment variable: {name}")
    return value


def load_settings() -> Settings:
    return Settings(
        timezone=os.getenv("TIMEZONE", "Asia/Kolkata"),
        db_path=os.getenv("DB_PATH", "daily_tech_news.db"),
        gemini_api_key=_required("GEMINI_API_KEY"),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-1.5-flash"),
        linkedin_access_token=_required("LINKEDIN_ACCESS_TOKEN"),
        linkedin_org_id=_required("LINKEDIN_ORG_ID"),
        telegram_bot_token=_required("TELEGRAM_BOT_TOKEN"),
        telegram_chat_id=_required("TELEGRAM_CHAT_ID"),
        pexels_api_key=os.getenv("PEXELS_API_KEY", "").strip(),
        dry_run=os.getenv("DRY_RUN", "false").lower() == "true",
    )
