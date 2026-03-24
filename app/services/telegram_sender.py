"""Telegram delivery service for mirroring LinkedIn posts."""

from __future__ import annotations

import logging

from app.utils.http import HTTPRequestError, request_with_retries

logger = logging.getLogger(__name__)


class TelegramSenderService:
    """Send text + image posts to Telegram chats."""

    def __init__(self, bot_token: str, chat_id: str, request_timeout_seconds: int = 30) -> None:
        self._bot_token = bot_token
        self._chat_id = chat_id
        self._timeout = request_timeout_seconds

    def is_configured(self) -> bool:
        return bool(self._bot_token and self._chat_id)

    def send_post(self, post_number: str, content: str, image_url: str) -> str:
        """Send post mirror message to Telegram and return message id."""

        if not self.is_configured():
            logger.warning("Telegram not configured. Skipping telegram send.")
            return ""

        caption = f"Post {post_number}\n\n{content}"
        caption = caption[:1020]

        url = f"https://api.telegram.org/bot{self._bot_token}/sendPhoto"
        payload = {
            "chat_id": self._chat_id,
            "photo": image_url,
            "caption": caption,
        }

        try:
            response = request_with_retries(
                "POST",
                url,
                timeout=self._timeout,
                json=payload,
                headers={"Content-Type": "application/json"},
            )
            body = response.json()
            if not body.get("ok"):
                logger.error("Telegram API error response: %s", body)
                return ""

            message = body.get("result", {}) or {}
            message_id = message.get("message_id")
            return str(message_id) if message_id is not None else ""
        except (HTTPRequestError, ValueError) as exc:
            logger.exception("Failed sending Telegram message: %s", str(exc))
            return ""
