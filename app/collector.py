from __future__ import annotations

from datetime import datetime, timezone
from urllib.parse import quote_plus

from app.models import NewsItem
from app.utils import safe_get_json


def fetch_news(topic_query: str, limit: int = 12) -> list[NewsItem]:
    # Free endpoint from Hacker News Algolia; topic query based matching.
    # For production, you can blend RSS feeds and News APIs.
    url = f"https://hn.algolia.com/api/v1/search_by_date?query={quote_plus(topic_query)}&tags=story"
    data = safe_get_json(url)
    items: list[NewsItem] = []
    for hit in data.get("hits", [])[:limit]:
        title = (hit.get("title") or "").strip()
        link = (hit.get("url") or "").strip()
        if not title or not link:
            continue
        published_raw = hit.get("created_at")
        published_at = datetime.now(timezone.utc)
        if published_raw:
            try:
                published_at = datetime.fromisoformat(published_raw.replace("Z", "+00:00"))
            except ValueError:
                pass
        items.append(
            NewsItem(
                title=title,
                url=link,
                source="HackerNews/Algolia",
                published_at=published_at,
                summary=(hit.get("story_text") or hit.get("_highlightResult", {}).get("title", {}).get("value", "") or "").strip(),
            )
        )
    return items


def rank_news(items: list[NewsItem]) -> list[NewsItem]:
    # Freshness-first ranking
    return sorted(items, key=lambda i: i.published_at, reverse=True)
