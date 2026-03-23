from __future__ import annotations

from urllib.parse import quote_plus

from app.utils import safe_get_json


def select_image(query: str, pexels_api_key: str) -> str:
    if not pexels_api_key:
        return ""
    url = f"https://api.pexels.com/v1/search?query={quote_plus(query)}&per_page=1"
    data = safe_get_json(url, headers={"Authorization": pexels_api_key})
    photos = data.get("photos", [])
    if not photos:
        return ""
    return photos[0].get("src", {}).get("large", "")
