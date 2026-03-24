"""LinkedIn OAuth 2.0 flow and token lifecycle handling."""

from __future__ import annotations

import secrets
import time
from dataclasses import dataclass
from urllib.parse import urlencode

from app.config import Settings
from app.db.database import Database, LinkedInToken
from app.utils.http import request_with_retries


class LinkedInAuthError(RuntimeError):
    """Raised when OAuth flow or token refresh fails."""


@dataclass(slots=True)
class TokenStatus:
    has_token: bool
    expires_at: int
    seconds_left: int
    has_refresh_token: bool


class LinkedInAuthService:
    """Encapsulates LinkedIn OAuth URLs and token exchange/refresh logic."""

    def __init__(self, settings: Settings, database: Database) -> None:
        self._settings = settings
        self._db = database

    def generate_authorization_url(self) -> str:
        """Build authorization URL and persist anti-CSRF state."""

        if not self._settings.linkedin_client_id or not self._settings.linkedin_redirect_uri:
            raise LinkedInAuthError("LinkedIn OAuth config missing: client_id or redirect_uri")

        state = secrets.token_urlsafe(32)
        self._db.save_oauth_state("linkedin", state, ttl_seconds=900)

        query = urlencode(
            {
                "response_type": "code",
                "client_id": self._settings.linkedin_client_id,
                "redirect_uri": self._settings.linkedin_redirect_uri,
                "state": state,
                "scope": " ".join(self._settings.linkedin_scope_list()),
            }
        )
        return f"{self._settings.linkedin_auth_base}/authorization?{query}"

    def _exchange_token(self, payload: dict[str, str]) -> dict:
        token_url = f"{self._settings.linkedin_auth_base}/accessToken"
        response = request_with_retries(
            "POST",
            token_url,
            timeout=self._settings.request_timeout_seconds,
            data=payload,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        body = response.json()
        access_token = body.get("access_token")
        if not access_token:
            raise LinkedInAuthError(f"LinkedIn token exchange failed: {body}")
        return body

    def exchange_code_for_token(self, code: str, state: str) -> LinkedInToken:
        """Validate state and exchange authorization code for tokens."""

        if not self._db.consume_oauth_state("linkedin", state):
            raise LinkedInAuthError("Invalid or expired OAuth state")

        payload = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": self._settings.linkedin_redirect_uri,
            "client_id": self._settings.linkedin_client_id,
            "client_secret": self._settings.linkedin_client_secret,
        }
        body = self._exchange_token(payload)
        return self._db.upsert_linkedin_token(
            access_token=str(body.get("access_token", "")),
            refresh_token=str(body.get("refresh_token", "")),
            expires_in=int(body.get("expires_in", 3600)),
            scope=str(body.get("scope", "")),
            token_type=str(body.get("token_type", "Bearer")),
        )

    def refresh_access_token(self) -> LinkedInToken:
        """Refresh LinkedIn access token using stored refresh token."""

        current = self._db.get_linkedin_token()
        if not current:
            raise LinkedInAuthError("No LinkedIn token found. Complete OAuth authorization first.")
        if not current.refresh_token:
            raise LinkedInAuthError("Refresh token unavailable. Re-authorize with offline_access scope.")

        payload = {
            "grant_type": "refresh_token",
            "refresh_token": current.refresh_token,
            "client_id": self._settings.linkedin_client_id,
            "client_secret": self._settings.linkedin_client_secret,
        }
        body = self._exchange_token(payload)
        refresh_token = str(body.get("refresh_token") or current.refresh_token)

        return self._db.upsert_linkedin_token(
            access_token=str(body.get("access_token", "")),
            refresh_token=refresh_token,
            expires_in=int(body.get("expires_in", 3600)),
            scope=str(body.get("scope", current.scope)),
            token_type=str(body.get("token_type", current.token_type or "Bearer")),
        )

    def get_valid_access_token(self, force_refresh: bool = False) -> str:
        """Return a non-expired access token, refreshing when possible."""

        token = self._db.get_linkedin_token()
        if not token:
            raise LinkedInAuthError("LinkedIn not authorized. Use /auth/linkedin/url first.")

        now_ts = int(time.time())
        if force_refresh or token.expires_at <= now_ts + 120:
            if token.refresh_token:
                token = self.refresh_access_token()
            elif token.expires_at <= now_ts:
                raise LinkedInAuthError("Access token expired and refresh token is unavailable.")

        return token.access_token

    def token_status(self) -> TokenStatus:
        token = self._db.get_linkedin_token()
        if not token:
            return TokenStatus(has_token=False, expires_at=0, seconds_left=0, has_refresh_token=False)

        now_ts = int(time.time())
        seconds_left = max(0, token.expires_at - now_ts)
        return TokenStatus(
            has_token=True,
            expires_at=token.expires_at,
            seconds_left=seconds_left,
            has_refresh_token=bool(token.refresh_token),
        )
