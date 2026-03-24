"""Core orchestration for daily news -> content -> distribution pipeline."""

from __future__ import annotations

import logging
from dataclasses import asdict, dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from app.config import Settings
from app.constants import CATEGORY_SPECS
from app.db.database import Database
from app.linkedin_api.media import LinkedInMediaService
from app.linkedin_api.post import LinkedInPostService
from app.services.content_generator import ContentGeneratorService
from app.services.image_fetcher import ImageFetcherService
from app.services.news_fetcher import NewsFetcherService
from app.services.telegram_sender import TelegramSenderService

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class AutomationResult:
    category_key: str
    category_label: str
    status: str
    post_number: str
    topic_title: str
    news_url: str
    linkedin_share_url: str
    telegram_message_id: str
    detail: str

    def to_dict(self) -> dict:
        return asdict(self)


class DailyAutomationAgent:
    """Runs one full publishing cycle for a category."""

    def __init__(
        self,
        settings: Settings,
        database: Database,
        news_fetcher: NewsFetcherService,
        content_generator: ContentGeneratorService,
        image_fetcher: ImageFetcherService,
        telegram_sender: TelegramSenderService,
        linkedin_media: LinkedInMediaService,
        linkedin_post: LinkedInPostService,
    ) -> None:
        self._settings = settings
        self._db = database
        self._news_fetcher = news_fetcher
        self._content_generator = content_generator
        self._image_fetcher = image_fetcher
        self._telegram_sender = telegram_sender
        self._linkedin_media = linkedin_media
        self._linkedin_post = linkedin_post

    def _current_post_date(self) -> str:
        tz = ZoneInfo(self._settings.timezone)
        return datetime.now(tz).date().isoformat()

    def run_for_category(self, category_key: str) -> AutomationResult:
        """Execute complete workflow for one category."""

        spec = CATEGORY_SPECS.get(category_key)
        if not spec:
            raise ValueError(f"Unsupported category_key: {category_key}")

        post_date = self._current_post_date()
        if self._db.category_posted_on_date(post_date, category_key):
            logger.info("Skipping category=%s date=%s; already posted", category_key, post_date)
            return AutomationResult(
                category_key=spec.key,
                category_label=spec.label,
                status="SKIPPED",
                post_number="",
                topic_title="",
                news_url="",
                linkedin_share_url="",
                telegram_message_id="",
                detail="Category already processed for current date",
            )

        news_items = self._news_fetcher.fetch_news(query=spec.query, limit=self._settings.news_fetch_limit)
        if not news_items:
            raise RuntimeError(f"No news available for category={spec.label}")

        used_hashes = self._db.get_used_topic_hashes(post_date)
        chosen = None
        draft = None

        for item in news_items:
            if item.topic_hash in used_hashes:
                continue
            draft = self._db.create_post_draft(
                post_date=post_date,
                category_key=spec.key,
                category_label=spec.label,
                topic_hash=item.topic_hash,
                topic_title=item.title,
                news_url=item.url,
            )
            if draft:
                chosen = item
                break

        if not chosen or not draft:
            return AutomationResult(
                category_key=spec.key,
                category_label=spec.label,
                status="SKIPPED",
                post_number="",
                topic_title="",
                news_url="",
                linkedin_share_url="",
                telegram_message_id="",
                detail="No unique news topic available for current date",
            )

        post_id = int(draft["id"])
        post_number = str(draft["post_number"])

        try:
            content = self._content_generator.generate_post(
                news=chosen,
                category_label=spec.label,
                post_number=post_number,
            )
            image_url = self._image_fetcher.fetch_image_url(topic=chosen.title, category_label=spec.label)
            self._db.update_post_content(post_id=post_id, content=content, image_url=image_url)

            owner_urn = self._settings.linkedin_org_urn
            if not owner_urn:
                raise RuntimeError("LINKEDIN_ORG_ID is missing; cannot post as organization")

            image_asset_urn = self._linkedin_media.upload_image(
                image_url=image_url,
                owner_urn=owner_urn,
            )
            linkedin_result = self._linkedin_post.create_ugc_post(
                text=content,
                owner_urn=owner_urn,
                image_asset_urn=image_asset_urn,
            )

            telegram_message_id = self._telegram_sender.send_post(
                post_number=post_number,
                content=content,
                image_url=image_url,
            )

            self._db.mark_post_success(
                post_id=post_id,
                linkedin_post_urn=linkedin_result.post_urn,
                linkedin_activity_urn=linkedin_result.activity_urn,
                linkedin_share_url=linkedin_result.share_url,
                telegram_message_id=telegram_message_id,
            )

            return AutomationResult(
                category_key=spec.key,
                category_label=spec.label,
                status="POSTED",
                post_number=post_number,
                topic_title=chosen.title,
                news_url=chosen.url,
                linkedin_share_url=linkedin_result.share_url,
                telegram_message_id=telegram_message_id,
                detail="Post published successfully to LinkedIn and Telegram",
            )

        except Exception as exc:
            logger.exception("Automation run failed category=%s post_id=%s", category_key, post_id)
            self._db.mark_post_failed(post_id=post_id, error_message=str(exc))
            raise
