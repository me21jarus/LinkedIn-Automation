from __future__ import annotations

import json

import requests

from app.models import GeneratedPost, NewsItem


def generate_post_with_gemini(
    gemini_api_key: str,
    gemini_model: str,
    post_number: str,
    slot: str,
    label: str,
    hashtags: list[str],
    top_item: NewsItem,
    backup_items: list[NewsItem],
) -> GeneratedPost:
    sources = [top_item.url] + [x.url for x in backup_items[:2]]
    prompt = f"""
Create a clean LinkedIn post in JSON for the page Daily Tech News.
Rules:
- Start headline with: Post #{post_number} | {label}
- Professional and concise tone.
- body must include: hook + 3-5 bullets + why it matters + CTA.
- Keep body under 1200 characters.
- mentions can be empty list if unknown.
- Keep hashtags relevant.

Primary news title: {top_item.title}
Primary summary: {top_item.summary}
Primary source: {top_item.url}
Additional context titles: {[x.title for x in backup_items[:2]]}

Return strict JSON with keys:
headline (string), body (string), hashtags (array of strings), mentions (array of strings)
""".strip()

    endpoint = (
        f"https://generativelanguage.googleapis.com/v1beta/models/{gemini_model}:generateContent"
        f"?key={gemini_api_key}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.5},
    }
    resp = requests.post(endpoint, json=payload, timeout=45)
    resp.raise_for_status()
    data = resp.json()
    text = data["candidates"][0]["content"]["parts"][0]["text"]

    # Attempt robust JSON extraction if model wraps in markdown
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1]
        if text.endswith("```"):
            text = text[:-3]
        text = text.replace("json\n", "", 1).strip()

    parsed = json.loads(text)
    merged_hashtags = parsed.get("hashtags") or hashtags
    if "#DailyTechNews" not in merged_hashtags:
        merged_hashtags.append("#DailyTechNews")

    return GeneratedPost(
        post_number=post_number,
        slot=slot,
        topic=label,
        headline=parsed["headline"],
        body=parsed["body"],
        hashtags=merged_hashtags,
        mentions=parsed.get("mentions", []),
        source_urls=sources,
    )
