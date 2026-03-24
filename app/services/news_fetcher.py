"""News ingestion service using Google News RSS search."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from urllib.parse import quote_plus

import feedparser

from app.utils.http import request_with_retries


@dataclass(slots=True)
class NewsItem:
    title: str
    url: str
    summary: str
    published: str
    source: str
    topic_hash: str


class NewsFetcherService:
    """Fetch trending news entries for a category query."""

    _GOOGLE_NEWS_RSS_URL = "https://news.google.com/rss/search"

    def __init__(self, request_timeout_seconds: int = 30) -> None:
        self._timeout = request_timeout_seconds

    @staticmethod
    def _normalize_title(title: str) -> str:
        return re.sub(r"\s+", " ", re.sub(r"[^a-zA-Z0-9\s]", "", title.lower())).strip()

    def _topic_hash(self, title: str) -> str:
        normalized = self._normalize_title(title)
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]

    def fetch_news(self, query: str, limit: int = 15) -> list[NewsItem]:
        """Get top stories for a query from Google News RSS."""

        url = (
            f"{self._GOOGLE_NEWS_RSS_URL}?q={quote_plus(query)}"
            "&hl=en-IN&gl=IN&ceid=IN:en"
        )
        response = request_with_retries(
            "GET",
            url,
            timeout=self._timeout,
            headers={"User-Agent": "linkedin-automation-agent/1.0"},
        )
        parsed = feedparser.parse(response.content)

        items: list[NewsItem] = []
        for entry in parsed.entries[:limit]:
            title = str(entry.get("title", "")).strip()
            link = str(entry.get("link", "")).strip()
            if not title or not link:
                continue

            source_obj = entry.get("source", {}) or {}
            source_title = ""
            if isinstance(source_obj, dict):
                source_title = str(source_obj.get("title", "")).strip()

            item = NewsItem(
                title=title,
                url=link,
                summary=str(entry.get("summary", "")).strip(),
                published=str(entry.get("published", "")).strip(),
                source=source_title,
                topic_hash=self._topic_hash(title),
            )
            items.append(item)

        return items
