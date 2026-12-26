"""Shared request pacing and bounded retries for Oxford HTTP lookups."""

import os
import random
import threading
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Callable

import requests
from requests import Response, get

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
DEFAULT_MAX_ATTEMPTS = 3
DEFAULT_MIN_REQUEST_INTERVAL = 0.5
MAX_BACKOFF_SECONDS = 30.0


class RequestRateLimiter:
    """Ensure request starts are separated by at least a configured interval."""

    def __init__(self, min_interval: float = DEFAULT_MIN_REQUEST_INTERVAL) -> None:
        if min_interval < 0:
            raise ValueError("min_interval must not be negative")
        self.min_interval = min_interval
        self._lock = threading.Lock()
        self._next_request_at = 0.0

    def wait_for_slot(self) -> None:
        """Wait until this request is allowed to start."""
        with self._lock:
            now = time.monotonic()
            delay = max(0.0, self._next_request_at - now)
            if delay:
                time.sleep(delay)
            self._next_request_at = time.monotonic() + self.min_interval


def _retry_after_seconds(value: str | None) -> float | None:
    """Parse Retry-After as delta seconds or an HTTP date."""
    if not value:
        return None
    try:
        return max(0.0, float(value.strip()))
    except ValueError:
        try:
            retry_at = parsedate_to_datetime(value)
            if retry_at.tzinfo is None:
                retry_at = retry_at.replace(tzinfo=timezone.utc)
            return max(0.0, (retry_at - datetime.now(timezone.utc)).total_seconds())
        except (TypeError, ValueError, OverflowError):
            return None


def _backoff_seconds(attempt: int) -> float:
    """Return exponential backoff with a small random jitter."""
    base = min(MAX_BACKOFF_SECONDS, 1.0 * (2**attempt))
    return base + random.uniform(0.0, 0.25)


def _configured_interval() -> float:
    raw_value = os.getenv("OXFORD_MIN_REQUEST_INTERVAL")
    if raw_value is None:
        return DEFAULT_MIN_REQUEST_INTERVAL
    try:
        value = float(raw_value)
    except ValueError as error:
        raise ValueError("OXFORD_MIN_REQUEST_INTERVAL must be a number") from error
    if value < 0:
        raise ValueError("OXFORD_MIN_REQUEST_INTERVAL must not be negative")
    return value


_OXFORD_RATE_LIMITER = RequestRateLimiter()


def request_with_retry(
    url: str,
    timeout: int | float | None,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    request_get: Callable[..., Response] | None = None,
) -> Response:
    """Send a paced GET request and retry transient HTTP/network failures."""
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1")

    get_request = request_get or get
    interval = _configured_interval()
    limiter = _OXFORD_RATE_LIMITER
    # The default limiter is shared by all worker threads. Recreate only when
    # an explicit environment override differs from the default setting.
    if interval != limiter.min_interval:
        limiter = RequestRateLimiter(interval)

    last_error: Exception | None = None
    for attempt in range(max_attempts):
        limiter.wait_for_slot()
        try:
            response = get_request(
                url,
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=timeout,
            )
            if response.status_code not in RETRYABLE_STATUS_CODES:
                response.raise_for_status()
                return response

            retry_after = _retry_after_seconds(response.headers.get("Retry-After"))
            response.close()
            if attempt == max_attempts - 1:
                response.raise_for_status()

            time.sleep(
                retry_after if retry_after is not None else _backoff_seconds(attempt)
            )
        except requests.exceptions.RequestException as error:
            last_error = error
            if attempt == max_attempts - 1:
                raise
            time.sleep(_backoff_seconds(attempt))

    if last_error is not None:
        raise last_error
    raise RuntimeError("Oxford request failed without a response")
