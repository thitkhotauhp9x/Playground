"""Shared request pacing and bounded retries for Oxford HTTP lookups."""

import os
import random
import threading
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Callable

import requests
from requests import Response

RETRYABLE_STATUS_CODES = {408, 429, 500, 502, 503, 504}
DEFAULT_MAX_ATTEMPTS = 3
# No artificial delay by default. Set OXFORD_MIN_REQUEST_INTERVAL only when
# an operator has evidence that a lower request rate is required.
DEFAULT_MIN_REQUEST_INTERVAL = 0.0
MAX_BACKOFF_SECONDS = 30.0


class RequestRateLimiter:
    """Optionally pace request starts and coordinate server-requested cooldowns."""

    def __init__(self, min_interval: float = DEFAULT_MIN_REQUEST_INTERVAL) -> None:
        if min_interval < 0:
            raise ValueError("min_interval must not be negative")
        self.min_interval = min_interval
        self._lock = threading.Lock()
        self._next_request_at = 0.0
        self._cooldown_until = 0.0

    def wait_for_slot(self) -> None:
        """Reserve a request slot under lock, then sleep without blocking peers."""
        with self._lock:
            now = time.monotonic()
            slot_at = max(now, self._next_request_at, self._cooldown_until)
            self._next_request_at = slot_at + self.min_interval
        delay = slot_at - now
        if delay > 0:
            time.sleep(delay)

    def defer_for(self, seconds: float) -> None:
        """Pause newly scheduled requests for a shared server-requested cooldown."""
        with self._lock:
            self._cooldown_until = max(
                self._cooldown_until,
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


_SESSION_LOCAL = threading.local()


def _get_session() -> requests.Session:
    """Return a reusable HTTP session owned by the current worker thread."""
    session = getattr(_SESSION_LOCAL, "session", None)
    if session is None:
        session = requests.Session()
        _SESSION_LOCAL.session = session
    return session


_OXFORD_RATE_LIMITER = RequestRateLimiter(_configured_interval())
REQUEST_METRICS = RequestMetrics()


def request_with_retry(
    url: str,
    timeout: int | float | None,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    request_get: Callable[..., Response] | None = None,
) -> Response:
    """Send a request using a thread-local pooled session and bounded retries."""
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1")

    for attempt in range(max_attempts):
        _OXFORD_RATE_LIMITER.wait_for_slot()
        get_request = request_get or _get_session().get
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
        # defer_for coordinates all workers; this worker also waits before retrying.
        _OXFORD_RATE_LIMITER.wait_for_slot()

    raise RuntimeError("Oxford request failed without a response")
