"""HTTP helpers with retries and observability-friendly errors."""

from __future__ import annotations

import logging
import time
from typing import Any

import requests

logger = logging.getLogger(__name__)


class HTTPRequestError(RuntimeError):
    """Raised when an HTTP request fails after retries."""


def request_with_retries(
    method: str,
    url: str,
    *,
    timeout: int = 30,
    retries: int = 3,
    backoff_seconds: float = 1.5,
    retry_on_statuses: tuple[int, ...] = (408, 429, 500, 502, 503, 504),
    **kwargs: Any,
) -> requests.Response:
    """Execute an HTTP request with basic exponential backoff retries."""

    last_error: Exception | None = None

    for attempt in range(1, retries + 1):
        try:
            response = requests.request(method=method, url=url, timeout=timeout, **kwargs)

            if response.status_code in retry_on_statuses and attempt < retries:
                sleep_for = backoff_seconds ** attempt
                logger.warning(
                    "HTTP %s %s returned retryable status %s. attempt=%s/%s sleeping=%.2fs",
                    method,
                    url,
                    response.status_code,
                    attempt,
                    retries,
                    sleep_for,
                )
                time.sleep(sleep_for)
                continue

            response.raise_for_status()
            return response
        except requests.RequestException as exc:
            last_error = exc
            if attempt >= retries:
                break

            sleep_for = backoff_seconds ** attempt
            logger.warning(
                "HTTP %s %s failed (%s). attempt=%s/%s sleeping=%.2fs",
                method,
                url,
                str(exc),
                attempt,
                retries,
                sleep_for,
            )
            time.sleep(sleep_for)

    raise HTTPRequestError(f"Request failed: {method} {url}: {last_error}")
