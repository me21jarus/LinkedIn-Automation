"""Image retrieval service for post illustrations."""

from __future__ import annotations

import random
from urllib.parse import quote_plus


class ImageFetcherService:
    """Return royalty-free image URLs for a given topic."""

    _fallback_seeds = [
        "technology",
        "artificial-intelligence",
        "software-development",
        "coding",
        "innovation",
    ]

    def fetch_image_url(self, topic: str, category_label: str) -> str:
        """
        Build a deterministic-ish Unsplash source URL.

        Using source.unsplash.com avoids API keys for free-tier friendly deployment.
        """

        query = topic.strip() or category_label.strip()
        if not query:
            query = random.choice(self._fallback_seeds)

        keyword = quote_plus(query)
        return f"https://source.unsplash.com/1600x900/?{keyword},technology"
