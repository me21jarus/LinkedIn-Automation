from __future__ import annotations

import html
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Iterable
from urllib.parse import quote_plus
from xml.etree import ElementTree as ET

import requests

from app.models import NewsItem
from app.utils import safe_get_json


def _parse_dt_or_now(raw: str | None) -> datetime:
    if not raw:
        return datetime.now(timezone.utc)
    try:
        if "T" in raw:
            return datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return parsedate_to_datetime(raw).astimezone(timezone.utc)
    except Exception:
        return datetime.now(timezone.utc)


def _fetch_hn(query: str, limit: int) -> list[NewsItem]:
    items: list[NewsItem] = []
    endpoints = ["search", "search_by_date"]
    for endpoint in endpoints:
        try:
            url = f"https://hn.algolia.com/api/v1/{endpoint}?query={quote_plus(query)}&tags=story"
            data = safe_get_json(url, headers={"User-Agent": "daily-tech-news-bot/1.0"})
            for hit in data.get("hits", [])[:limit]:
                title = (hit.get("title") or hit.get("story_title") or "").strip()
                link = (hit.get("url") or hit.get("story_url") or "").strip()
                if not title or not link:
                    continue
                items.append(
                    NewsItem(
                        title=title,
                        url=link,
                        source="HackerNews/Algolia",
                        published_at=_parse_dt_or_now(hit.get("created_at")),
                        summary=(
                            hit.get("story_text")
                            or hit.get("comment_text")
                            or hit.get("_highlightResult", {}).get("title", {}).get("value", "")
                            or ""
                        ).strip(),
                    )
                )
        except Exception:
            # Continue with next source/query
            continue
    return items


def _fetch_google_rss(query: str, limit: int) -> list[NewsItem]:
    try:
        url = f"https://news.google.com/rss/search?q={quote_plus(query)}&hl=en-IN&gl=IN&ceid=IN:en"
        response = requests.get(
            url,
            timeout=20,
            headers={"User-Agent": "daily-tech-news-bot/1.0"},
        )
        response.raise_for_status()
        root = ET.fromstring(response.text)
    except Exception:
        return []

    items: list[NewsItem] = []
    for node in root.findall("./channel/item")[:limit]:
        title = (node.findtext("title") or "").strip()
        link = (node.findtext("link") or "").strip()
        desc = (node.findtext("description") or "").strip()
        if not title or not link:
            continue
        items.append(
            NewsItem(
                title=html.unescape(title),
                url=link,
                source="GoogleNews RSS",
                published_at=_parse_dt_or_now(node.findtext("pubDate")),
                summary=html.unescape(desc),
            )
        )
    return items


def _dedupe_by_url(items: Iterable[NewsItem], limit: int) -> list[NewsItem]:
    seen: set[str] = set()
    result: list[NewsItem] = []
    for item in items:
        key = item.url.strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        result.append(item)
        if len(result) >= limit:
            break
    return result


def fetch_news(topic_query: str, limit: int = 12, fallback_queries: list[str] | None = None) -> list[NewsItem]:
    """Collect news from multiple free sources with robust fallbacks."""
    queries = [topic_query]
    if fallback_queries:
        queries.extend(q for q in fallback_queries if q and q not in queries)

    gathered: list[NewsItem] = []
    per_source_limit = max(6, limit)
    for query in queries:
        gathered.extend(_fetch_hn(query, per_source_limit))
        gathered.extend(_fetch_google_rss(query, per_source_limit))
        if len(gathered) >= limit * 2:
            break

    return _dedupe_by_url(gathered, limit)


def rank_news(items: list[NewsItem]) -> list[NewsItem]:
    # Freshness-first ranking
    return sorted(items, key=lambda i: i.published_at, reverse=True)
