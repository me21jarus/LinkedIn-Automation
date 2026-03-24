"""LinkedIn profile/org helpers and UGC posting service."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from urllib.parse import quote

from app.config import Settings
from app.linkedin_api.auth import LinkedInAuthService
from app.utils.http import request_with_retries

logger = logging.getLogger(__name__)


class LinkedInPostError(RuntimeError):
    """Raised when LinkedIn posting fails."""


@dataclass(slots=True)
class LinkedInPostResult:
    post_urn: str
    activity_urn: str
    share_url: str


class LinkedInPostService:
    """Create LinkedIn UGC posts for an organization page."""

    def __init__(self, settings: Settings, auth_service: LinkedInAuthService) -> None:
        self._settings = settings
        self._auth = auth_service

    def _api_headers(self, access_token: str) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
            "X-Restli-Protocol-Version": "2.0.0",
            "LinkedIn-Version": self._settings.linkedin_api_version,
        }

    def get_authenticated_member_urn(self) -> str:
        """Fetch current authenticated member URN from LinkedIn Profile API."""

        access_token = self._auth.get_valid_access_token()
        url = f"{self._settings.linkedin_api_base_v2}/me"
        response = request_with_retries(
            "GET",
            url,
            timeout=self._settings.request_timeout_seconds,
            headers=self._api_headers(access_token),
        )
        body = response.json()
        member_id = str(body.get("id", "")).strip()
        if not member_id:
            raise LinkedInPostError(f"Unable to fetch member id from /me: {body}")
        return f"urn:li:person:{member_id}"

    def create_ugc_post(self, text: str, owner_urn: str, image_asset_urn: str | None = None) -> LinkedInPostResult:
        """Create organization UGC post with optional image media."""

        if not owner_urn:
            raise LinkedInPostError("owner_urn is required")

        access_token = self._auth.get_valid_access_token()
        share_media_category = "IMAGE" if image_asset_urn else "NONE"

        payload = {
            "author": owner_urn,
            "lifecycleState": "PUBLISHED",
            "specificContent": {
                "com.linkedin.ugc.ShareContent": {
                    "shareCommentary": {"text": text[:3000]},
                    "shareMediaCategory": share_media_category,
                    "media": [],
                }
            },
            "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"},
        }

        if image_asset_urn:
            payload["specificContent"]["com.linkedin.ugc.ShareContent"]["media"] = [
                {
                    "status": "READY",
                    "description": {"text": "Tech news visual"},
                    "media": image_asset_urn,
                    "title": {"text": "Daily tech update"},
                }
            ]

        url = f"{self._settings.linkedin_api_base_v2}/ugcPosts"
        response = request_with_retries(
            "POST",
            url,
            timeout=self._settings.request_timeout_seconds,
            json=payload,
            headers=self._api_headers(access_token),
        )

        body = response.json() if response.content else {}
        post_urn = str(body.get("id") or response.headers.get("x-restli-id", "")).strip()
        if not post_urn:
            raise LinkedInPostError(f"LinkedIn post URN missing in response: {body}")

        activity_urn = self._fetch_activity_urn(post_urn=post_urn)
        share_url = self._to_share_url(activity_urn)
        logger.info("LinkedIn post published. owner=%s post=%s", owner_urn, post_urn)
        return LinkedInPostResult(post_urn=post_urn, activity_urn=activity_urn, share_url=share_url)

    def _fetch_activity_urn(self, post_urn: str) -> str:
        """Fetch UGC post details to map post URN -> activity URN."""

        access_token = self._auth.get_valid_access_token()
        encoded_urn = quote(post_urn, safe="")
        url = f"{self._settings.linkedin_api_base_v2}/ugcPosts/{encoded_urn}"
        response = request_with_retries(
            "GET",
            url,
            timeout=self._settings.request_timeout_seconds,
            headers=self._api_headers(access_token),
        )
        body = response.json()
        activity_urn = str(body.get("activity", "")).strip()
        return activity_urn

    @staticmethod
    def _to_share_url(activity_urn: str) -> str:
        if not activity_urn:
            return ""
        if "urn:li:activity:" not in activity_urn:
            return ""
        encoded = quote(activity_urn, safe="")
        return f"https://www.linkedin.com/feed/update/{encoded}/"
