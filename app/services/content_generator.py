"""Gemini-backed content generation for LinkedIn posts."""

from __future__ import annotations

import logging
import re

from app.services.news_fetcher import NewsItem
from app.utils.http import HTTPRequestError, request_with_retries

logger = logging.getLogger(__name__)


class ContentGeneratorService:
    """Generate structured LinkedIn content using Gemini."""

    def __init__(self, api_key: str, model: str, request_timeout_seconds: int = 30) -> None:
        self._api_key = api_key
        self._model = model
        self._timeout = request_timeout_seconds

    @staticmethod
    def _normalize_whitespace(text: str) -> str:
        text = text.replace("\r\n", "\n")
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    @staticmethod
    def _fallback_post(news: NewsItem, category_label: str, post_number: str) -> str:
        hashtags = {
            "Programming Languages": "#Programming #SoftwareEngineering #Developers #TechNews",
            "AI News": "#AI #MachineLearning #GenAI #TechTrends",
            "MNC News": "#BigTech #BusinessStrategy #Innovation #TechIndustry",
        }
        hashtag_text = hashtags.get(category_label, "#Technology #Innovation #LinkedIn")

        return (
            f"🚀 Hook\n"
            f"Post {post_number} | {category_label}: {news.title}\n\n"
            f"🧠 Explanation\n"
            f"A major update in the {category_label.lower()} space is getting attention today. "
            "This story can influence developers, product teams, and business decisions across the ecosystem.\n\n"
            "📌 Key Points\n"
            f"• Topic: {news.title}\n"
            f"• Source: {news.source or 'Top publication'}\n"
            "• Why it matters: It can impact roadmap, tooling, and future opportunities\n"
            f"• Read more: {news.url}\n\n"
            "💬 CTA\n"
            "What do you think this means for the next 6-12 months? Share your perspective in the comments.\n\n"
            f"{hashtag_text}"
        )

    @staticmethod
    def _extract_text(response_json: dict) -> str:
        candidates = response_json.get("candidates", [])
        if not candidates:
            return ""

        parts = candidates[0].get("content", {}).get("parts", [])
        fragments: list[str] = []
        for part in parts:
            text = str(part.get("text", "")).strip()
            if text:
                fragments.append(text)
        return "\n".join(fragments).strip()

    def generate_post(self, news: NewsItem, category_label: str, post_number: str) -> str:
        """Generate a LinkedIn post with strict section formatting."""

        if not self._api_key:
            logger.warning("GEMINI_API_KEY is missing. Falling back to template content.")
            return self._fallback_post(news, category_label, post_number)

        prompt = f"""
You are an expert tech content strategist.

Create a polished LinkedIn post for this tech news topic.

Hard requirements:
1) Keep the post concise but meaningful (~180 to 280 words).
2) Use this exact section order with clear headings:
   - Hook
   - Explanation
   - Key Points
   - CTA
   - Hashtags
3) Add 4 bullet points under Key Points.
4) Tone: professional, insightful, engaging; avoid clickbait.
5) Mention the post number naturally at the beginning: "Post {post_number}".
6) Include source URL once.
7) Do not include markdown code fences.

Category: {category_label}
News title: {news.title}
Source: {news.source or 'Unknown source'}
Published: {news.published or 'N/A'}
Summary: {news.summary or 'N/A'}
URL: {news.url}
""".strip()

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self._model}:generateContent?key={self._api_key}"
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.7,
                "topP": 0.9,
                "maxOutputTokens": 700,
            },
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
            text = self._extract_text(body)
            if not text:
                logger.warning("Gemini returned empty response body. Using fallback content.")
                return self._fallback_post(news, category_label, post_number)

            normalized = self._normalize_whitespace(text)
            return normalized
        except (HTTPRequestError, ValueError, KeyError) as exc:
            logger.exception("Gemini generation failed. Falling back to template. error=%s", str(exc))
            return self._fallback_post(news, category_label, post_number)
