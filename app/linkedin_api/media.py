"""LinkedIn media upload handling for image attachments."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from app.config import Settings
from app.linkedin_api.auth import LinkedInAuthService
from app.utils.http import request_with_retries

logger = logging.getLogger(__name__)


class LinkedInMediaError(RuntimeError):
    """Raised when image upload workflow fails."""


@dataclass(slots=True)
class UploadRegistration:
    asset_urn: str
    upload_url: str


class LinkedInMediaService:
    """Register and upload images to LinkedIn assets API."""

    def __init__(self, settings: Settings, auth_service: LinkedInAuthService) -> None:
        self._settings = settings
        self._auth = auth_service

    def _api_headers(self, access_token: str, include_content_type: bool = True) -> dict[str, str]:
        headers = {
            "Authorization": f"Bearer {access_token}",
            "X-Restli-Protocol-Version": "2.0.0",
            "LinkedIn-Version": self._settings.linkedin_api_version,
        }
        if include_content_type:
            headers["Content-Type"] = "application/json"
        return headers

    def _register_upload(self, owner_urn: str, access_token: str) -> UploadRegistration:
        url = f"{self._settings.linkedin_api_base_v2}/assets?action=registerUpload"
        payload = {
            "registerUploadRequest": {
                "recipes": ["urn:li:digitalmediaRecipe:feedshare-image"],
                "owner": owner_urn,
                "serviceRelationships": [
                    {
                        "relationshipType": "OWNER",
                        "identifier": "urn:li:userGeneratedContent",
                    }
                ],
            }
        }

        response = request_with_retries(
            "POST",
            url,
            timeout=self._settings.request_timeout_seconds,
            json=payload,
            headers=self._api_headers(access_token),
        )
        body = response.json()

        value = body.get("value", {}) or {}
        asset_urn = str(value.get("asset", "")).strip()
        mechanism = value.get("uploadMechanism", {}) or {}
        upload_data = mechanism.get("com.linkedin.digitalmedia.uploading.MediaUploadHttpRequest", {}) or {}
        upload_url = str(upload_data.get("uploadUrl", "")).strip()

        if not asset_urn or not upload_url:
            raise LinkedInMediaError(f"Invalid LinkedIn registerUpload response: {body}")

        return UploadRegistration(asset_urn=asset_urn, upload_url=upload_url)

    def _download_image(self, image_url: str) -> tuple[bytes, str]:
        response = request_with_retries(
            "GET",
            image_url,
            timeout=self._settings.request_timeout_seconds,
            headers={"User-Agent": "linkedin-automation-agent/1.0"},
        )
        content_type = response.headers.get("Content-Type", "image/jpeg")
        return response.content, content_type

    def upload_image(self, image_url: str, owner_urn: str) -> str:
        """Upload remote image to LinkedIn and return asset URN."""

        if not owner_urn:
            raise LinkedInMediaError("Owner URN is required for media upload")

        image_bytes, source_content_type = self._download_image(image_url)
        if not image_bytes:
            raise LinkedInMediaError("Fetched image is empty")

        access_token = self._auth.get_valid_access_token()
        registration = self._register_upload(owner_urn, access_token)

        request_with_retries(
            "PUT",
            registration.upload_url,
            timeout=self._settings.request_timeout_seconds,
            data=image_bytes,
            headers={
                "Content-Type": source_content_type,
            },
        )
        logger.info("LinkedIn image uploaded. asset=%s", registration.asset_urn)
        return registration.asset_urn
