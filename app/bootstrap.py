"""Application dependency bootstrap."""

from __future__ import annotations

from dataclasses import dataclass

from app.config import Settings, get_settings
from app.db.database import Database
from app.linkedin_api.auth import LinkedInAuthService
from app.linkedin_api.media import LinkedInMediaService
from app.linkedin_api.post import LinkedInPostService
from app.scheduler import SchedulerService
from app.services.automation_agent import DailyAutomationAgent
from app.services.content_generator import ContentGeneratorService
from app.services.image_fetcher import ImageFetcherService
from app.services.news_fetcher import NewsFetcherService
from app.services.telegram_sender import TelegramSenderService


@dataclass(slots=True)
class AppContainer:
    settings: Settings
    database: Database
    auth_service: LinkedInAuthService
    post_service: LinkedInPostService
    media_service: LinkedInMediaService
    news_fetcher: NewsFetcherService
    content_generator: ContentGeneratorService
    image_fetcher: ImageFetcherService
    telegram_sender: TelegramSenderService
    automation_agent: DailyAutomationAgent
    scheduler: SchedulerService


def build_container() -> AppContainer:
    """Wire all app services together."""

    settings = get_settings()

    database = Database(settings.database_path)
    database.initialize()

    auth_service = LinkedInAuthService(settings=settings, database=database)
    post_service = LinkedInPostService(settings=settings, auth_service=auth_service)
    media_service = LinkedInMediaService(settings=settings, auth_service=auth_service)

    news_fetcher = NewsFetcherService(request_timeout_seconds=settings.request_timeout_seconds)
    content_generator = ContentGeneratorService(
        api_key=settings.gemini_api_key,
        model=settings.gemini_model,
        request_timeout_seconds=settings.request_timeout_seconds,
    )
    image_fetcher = ImageFetcherService()
    telegram_sender = TelegramSenderService(
        bot_token=settings.telegram_bot_token,
        chat_id=settings.telegram_chat_id,
        request_timeout_seconds=settings.request_timeout_seconds,
    )

    automation_agent = DailyAutomationAgent(
        settings=settings,
        database=database,
        news_fetcher=news_fetcher,
        content_generator=content_generator,
        image_fetcher=image_fetcher,
        telegram_sender=telegram_sender,
        linkedin_media=media_service,
        linkedin_post=post_service,
    )

    scheduler = SchedulerService(
        automation_agent=automation_agent,
        timezone=settings.timezone,
    )

    return AppContainer(
        settings=settings,
        database=database,
        auth_service=auth_service,
        post_service=post_service,
        media_service=media_service,
        news_fetcher=news_fetcher,
        content_generator=content_generator,
        image_fetcher=image_fetcher,
        telegram_sender=telegram_sender,
        automation_agent=automation_agent,
        scheduler=scheduler,
    )
