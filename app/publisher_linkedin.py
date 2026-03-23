from __future__ import annotations

import requests


def publish_to_linkedin(
    access_token: str,
    org_id: str,
    post_text: str,
) -> str:
    url = "https://api.linkedin.com/rest/posts"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
        "X-Restli-Protocol-Version": "2.0.0",
        "LinkedIn-Version": "202401",
    }
    payload = {
        "author": f"urn:li:organization:{org_id}",
        "commentary": post_text,
        "visibility": "PUBLIC",
        "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [], "thirdPartyDistributionChannels": []},
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }
    resp = requests.post(url, headers=headers, json=payload, timeout=35)
    resp.raise_for_status()
    return resp.headers.get("x-restli-id", "")
