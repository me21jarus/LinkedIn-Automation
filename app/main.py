"""FastAPI entrypoint for LinkedIn Daily Tech News Automation Agent."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse

from app.bootstrap import AppContainer, build_container
from app.constants import CATEGORY_SPECS
from app.linkedin_api.auth import LinkedInAuthError


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


configure_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    container = build_container()
    app.state.container = container

    if container.settings.scheduler_enabled:
        container.scheduler.start()
        logger.info("Scheduler enabled and started")
    else:
        logger.info("Scheduler disabled by SCHEDULER_ENABLED env var")

    try:
        yield
    finally:
        container.scheduler.shutdown()
        container.database.close()


app = FastAPI(
    title="LinkedIn Daily Tech News Automation Agent",
    version="1.0.0",
    lifespan=lifespan,
)


def get_container(request: Request) -> AppContainer:
    return request.app.state.container


@app.get("/")
def root(request: Request) -> dict:
    container = get_container(request)
    tz = ZoneInfo(container.settings.timezone)
    return {
        "app": container.settings.app_name,
        "timezone": container.settings.timezone,
        "server_time": datetime.now(tz).isoformat(),
        "categories": list(CATEGORY_SPECS.keys()),
    }


@app.get("/health")
def health(request: Request) -> dict:
    container = get_container(request)
    token_status = container.auth_service.token_status()
    return {
        "status": "ok",
        "scheduler_enabled": container.settings.scheduler_enabled,
        "scheduler_jobs": [job.to_dict() for job in container.scheduler.list_jobs()],
        "linkedin_authorized": token_status.has_token,
        "linkedin_token_seconds_left": token_status.seconds_left,
    }


@app.get("/auth/linkedin/url")
def linkedin_auth_url(request: Request) -> dict:
    container = get_container(request)
    try:
        url = container.auth_service.generate_authorization_url()
        return {"authorization_url": url}
    except LinkedInAuthError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/auth/linkedin/callback")
def linkedin_callback(
    request: Request,
    code: str = Query(default=""),
    state: str = Query(default=""),
    error: str = Query(default=""),
    error_description: str = Query(default=""),
):
    container = get_container(request)

    if error:
        return JSONResponse(
            status_code=400,
            content={
                "status": "error",
                "error": error,
                "error_description": error_description,
            },
        )

    if not code or not state:
        raise HTTPException(status_code=400, detail="Missing OAuth callback parameters: code/state")

    try:
        token = container.auth_service.exchange_code_for_token(code=code, state=state)
        return {
            "status": "authorized",
            "token_expires_at": token.expires_at,
            "has_refresh_token": bool(token.refresh_token),
        }
    except LinkedInAuthError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/auth/linkedin/refresh")
def linkedin_refresh_token(request: Request) -> dict:
    container = get_container(request)
    try:
        token = container.auth_service.refresh_access_token()
        return {
            "status": "refreshed",
            "token_expires_at": token.expires_at,
        }
    except LinkedInAuthError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/auth/linkedin/status")
def linkedin_auth_status(request: Request) -> dict:
    container = get_container(request)
    status = container.auth_service.token_status()
    return {
        "has_token": status.has_token,
        "expires_at": status.expires_at,
        "seconds_left": status.seconds_left,
        "has_refresh_token": status.has_refresh_token,
    }


@app.get("/linkedin/profile/me")
def linkedin_profile(request: Request) -> dict:
    container = get_container(request)
    try:
        person_urn = container.post_service.get_authenticated_member_urn()
        return {
            "member_urn": person_urn,
            "organization_urn": container.settings.linkedin_org_urn,
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Unable to fetch LinkedIn profile: {exc}") from exc


@app.post("/posts/run/{category_key}")
def run_category_now(request: Request, category_key: str) -> dict:
    container = get_container(request)
    if category_key not in CATEGORY_SPECS:
        raise HTTPException(status_code=404, detail=f"Unknown category: {category_key}")

    try:
        return container.scheduler.trigger_now(category_key)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Automation failed: {exc}") from exc


@app.get("/posts/recent")
def recent_posts(request: Request, limit: int = Query(default=20, ge=1, le=100)) -> dict:
    container = get_container(request)
    return {"items": container.database.get_recent_posts(limit=limit)}


@app.get("/scheduler/jobs")
def scheduler_jobs(request: Request) -> dict:
    container = get_container(request)
    return {"jobs": [job.to_dict() for job in container.scheduler.list_jobs()]}
