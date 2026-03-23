from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass
class NewsItem:
    title: str
    url: str
    source: str
    published_at: datetime
    summary: str
    image_url: str = ""


@dataclass
class GeneratedPost:
    post_number: str
    slot: str
    topic: str
    headline: str
    body: str
    hashtags: list[str]
    mentions: list[str]
    source_urls: list[str]
    image_url: str = ""
