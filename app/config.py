from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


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


def _load_dotenv(dotenv_path: str = ".env") -> bool:
    candidates = [
        Path.cwd() / dotenv_path,
        Path(__file__).resolve().parent.parent / dotenv_path,
    ]
    path = next((p for p in candidates if p.exists()), None)
    if path is None:
        return False

    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value
    return True


def _require_all(names: list[str]) -> dict[str, str]:
    values: dict[str, str] = {}
    missing: list[str] = []
    for name in names:
        value = os.getenv(name, "").strip()
        if not value:
            missing.append(name)
        else:
            values[name] = value
    if missing:
        raise ValueError(
            "Missing required environment variables: "
            + ", ".join(missing)
            + ". Create a .env file from .env.example or set these in your deployment provider."
        )
    return values


def _resolve_db_path(raw_path: str) -> str:
    path = Path(raw_path)
    if not path.is_absolute():
        project_root = Path(__file__).resolve().parent.parent
        path = project_root / path
    path.parent.mkdir(parents=True, exist_ok=True)
    return str(path)


def load_settings() -> Settings:
    _load_dotenv()
    dry_run = os.getenv("DRY_RUN", "false").lower() == "true"
    required_names = ["GEMINI_API_KEY"]
    if not dry_run:
        required_names.extend(
            [
                "LINKEDIN_ACCESS_TOKEN",
                "LINKEDIN_ORG_ID",
                "TELEGRAM_BOT_TOKEN",
                "TELEGRAM_CHAT_ID",
            ]
        )
    required = _require_all(required_names)

    return Settings(
        timezone=os.getenv("TIMEZONE", "Asia/Kolkata"),
        db_path=_resolve_db_path(os.getenv("DB_PATH", "data/daily_tech_news.db")),
        gemini_api_key=required["GEMINI_API_KEY"],
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-1.5-flash"),
        linkedin_access_token=os.getenv("LINKEDIN_ACCESS_TOKEN", "").strip(),
        linkedin_org_id=os.getenv("LINKEDIN_ORG_ID", "").strip(),
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
        telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID", "").strip(),
        pexels_api_key=os.getenv("PEXELS_API_KEY", "").strip(),
        dry_run=dry_run,
    )
