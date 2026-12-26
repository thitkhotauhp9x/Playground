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

RETRYABLE_STATUS_CODES = {408, 429, 500, 502, 503, 504}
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

    def defer_for(self, seconds: float) -> None:
        """Pause all workers until a server-requested cooldown has elapsed."""
        with self._lock:
            self._next_request_at = max(
                self._next_request_at,
                time.monotonic() + max(0.0, seconds),
            )


class RequestMetrics:
    """Thread-safe counters for retries and server rate-limit responses."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self._values = {
                "http_retries": 0,
                "rate_limit_responses": 0,
                "network_retries": 0,
            }

    def record_http_response(self, status_code: int, will_retry: bool) -> None:
        with self._lock:
            if status_code == 429:
                self._values["rate_limit_responses"] += 1
            if will_retry:
                self._values["http_retries"] += 1

    def record_network_retry(self) -> None:
        with self._lock:
            self._values["network_retries"] += 1

    def snapshot(self) -> dict[str, int]:
        with self._lock:
            return dict(self._values)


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


_OXFORD_RATE_LIMITER = RequestRateLimiter(_configured_interval())
REQUEST_METRICS = RequestMetrics()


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
    for attempt in range(max_attempts):
        _OXFORD_RATE_LIMITER.wait_for_slot()
        try:
            response = get_request(
                url,
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=timeout,
            )
        except requests.exceptions.RequestException:
            if attempt == max_attempts - 1:
                raise
            REQUEST_METRICS.record_network_retry()
            time.sleep(_backoff_seconds(attempt))
            continue

        if response.status_code not in RETRYABLE_STATUS_CODES:
            response.raise_for_status()
            return response

        will_retry = attempt < max_attempts - 1
        REQUEST_METRICS.record_http_response(response.status_code, will_retry)
        retry_after = _retry_after_seconds(response.headers.get("Retry-After"))
        response.close()
        if not will_retry:
            response.raise_for_status()

        cooldown = (
            retry_after if retry_after is not None else _backoff_seconds(attempt)
        )
        _OXFORD_RATE_LIMITER.defer_for(cooldown)

    raise RuntimeError("Oxford request failed without a response")
