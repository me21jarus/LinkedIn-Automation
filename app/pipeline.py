from __future__ import annotations

from app.collector import fetch_news, rank_news
from app.config import Settings
from app.image_selector import select_image
from app.publisher_linkedin import publish_to_linkedin
from app.publisher_telegram import publish_to_telegram
from app.storage import Storage
from app.topics import TOPIC_CONFIG
from app.utils import with_retries
from app.writer import generate_post_with_gemini


def build_post_text(headline: str, body: str, hashtags: list[str], sources: list[str]) -> str:
    hash_line = " ".join(dict.fromkeys(hashtags))
    src = "\n".join(f"- {u}" for u in sources[:2])
    return f"{headline}\n\n{body}\n\nSources:\n{src}\n\n{hash_line}".strip()


def run_slot(settings: Settings, storage: Storage, slot: str) -> dict:
    if slot not in TOPIC_CONFIG:
        raise ValueError(f"Invalid slot: {slot}")

    cfg = TOPIC_CONFIG[slot]
    items = rank_news(
        fetch_news(
            cfg["query"],
            limit=20,
            fallback_queries=cfg.get("fallback_queries", []),
        )
    )
    if not items:
        # Last fallback with very broad queries.
        broad_fallback = {
            "morning": ["programming language updates", "software development news"],
            "evening": ["AI news", "LLM updates"],
            "night": ["big tech company news", "global technology company updates"],
        }
        items = rank_news(fetch_news(cfg["label"], limit=20, fallback_queries=broad_fallback.get(slot, [])))
    if not items:
        raise RuntimeError(
            "No news items found for selected slot after all fallbacks. "
            "This is usually due to temporary source/network issues. Please retry in a few minutes."
        )

    selected = None
    for item in items:
        topic_signature = storage.compute_sig(item.title)
        if storage.is_article_seen(item):
            continue
        if storage.is_topic_repeated(topic_signature, lookback=45):
            continue
        selected = item
        break

    if not selected:
        # Graceful fallback: if topic similarity is too strict, choose freshest unseen URL.
        selected = next((item for item in items if not storage.is_article_seen(item)), None)

    if not selected:
        raise RuntimeError(
            "No unique item found after dedup checks (all fetched URLs were already used). "
            "Try clearing old DB records or rerun after some time."
        )

    post_number = storage.get_next_post_number(slot)
    day_index = storage.get_day_from_post_number(post_number)
    image_url = select_image(selected.title, settings.pexels_api_key)

    post = with_retries(
        lambda: generate_post_with_gemini(
            gemini_api_key=settings.gemini_api_key,
            gemini_model=settings.gemini_model,
            post_number=post_number,
            slot=slot,
            label=cfg["label"],
            hashtags=cfg["hashtags"],
            top_item=selected,
            backup_items=items[1:4],
        )
    )
    post.image_url = image_url

    full_text = build_post_text(post.headline, post.body, post.hashtags, post.source_urls)

    linkedin_id = "DRY_RUN"
    telegram_id = "DRY_RUN"

    if not settings.dry_run:
        linkedin_id = with_retries(
            lambda: publish_to_linkedin(
                access_token=settings.linkedin_access_token,
                org_id=settings.linkedin_org_id,
                post_text=full_text,
            )
        )
        telegram_id = with_retries(
            lambda: publish_to_telegram(
                bot_token=settings.telegram_bot_token,
                chat_id=settings.telegram_chat_id,
                text=full_text,
                image_url=post.image_url,
            )
        )

    storage.save_post(
        day_index=day_index,
        post=post,
        topic_signature=storage.compute_sig(selected.title),
        linkedin_id=linkedin_id,
        telegram_id=telegram_id,
    )
    storage.mark_article_seen(selected)

    return {
        "slot": slot,
        "post_number": post.post_number,
        "headline": post.headline,
        "linkedin_id": linkedin_id,
        "telegram_id": telegram_id,
        "dry_run": settings.dry_run,
    }
