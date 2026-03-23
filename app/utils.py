from __future__ import annotations

import time
from typing import Callable, TypeVar

import requests

T = TypeVar("T")


def with_retries(func: Callable[[], T], retries: int = 3, delay: float = 1.5) -> T:
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            return func()
        except Exception as exc:  # pragma: no cover - generic retry helper
            last_error = exc
            if attempt == retries:
                break
            time.sleep(delay * attempt)
    raise RuntimeError(f"Operation failed after {retries} retries: {last_error}")


def safe_get_json(url: str, headers: dict | None = None, timeout: int = 20) -> dict:
    resp = requests.get(url, headers=headers or {}, timeout=timeout)
    resp.raise_for_status()
    return resp.json()
