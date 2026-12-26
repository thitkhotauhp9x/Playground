from unittest.mock import Mock

import pytest
import requests

from app.libs.dictionaries import request_control


@pytest.fixture(autouse=True)
def no_request_wait(monkeypatch):
    monkeypatch.setattr(request_control, "time", Mock())
    request_control.time.monotonic.return_value = 1.0
    request_control.time.sleep.return_value = None
    monkeypatch.setattr(
        request_control,
        "_OXFORD_RATE_LIMITER",
        request_control.RequestRateLimiter(0.0),
    )
    request_control.REQUEST_METRICS.reset()


def test_retry_after_parses_seconds() -> None:
    assert request_control._retry_after_seconds("3") == 3.0


def test_retry_after_rejects_invalid_value() -> None:
    assert request_control._retry_after_seconds("not-a-date") is None


def test_request_retries_429_and_honors_retry_after() -> None:
    limited = Mock(status_code=429, headers={"Retry-After": "2"})
    success = Mock(status_code=200, headers={})
    calls = Mock(side_effect=[limited, success])

    response = request_control.request_with_retry(
        "https://example.test/word",
        timeout=10,
        request_get=calls,
    )

    assert response is success
    assert calls.call_count == 2
    limited.close.assert_called_once()
    request_control.time.sleep.assert_called_once_with(2.0)
    assert request_control.REQUEST_METRICS.snapshot() == {
        "http_retries": 1,
        "rate_limit_responses": 1,
        "network_retries": 0,
    }


def test_request_retries_transient_server_error(monkeypatch) -> None:
    unavailable = Mock(status_code=503, headers={})
    success = Mock(status_code=200, headers={})
    calls = Mock(side_effect=[unavailable, success])
    monkeypatch.setattr(request_control, "_backoff_seconds", lambda attempt: 0.25)

    response = request_control.request_with_retry(
        "https://example.test/word",
        timeout=10,
        request_get=calls,
    )

    assert response is success
    assert calls.call_count == 2
    unavailable.close.assert_called_once()
    assert request_control.REQUEST_METRICS.snapshot()["http_retries"] == 1


def test_request_does_not_retry_non_transient_client_error() -> None:
    not_found = Mock(status_code=404, headers={})
    not_found.raise_for_status.side_effect = requests.HTTPError("404")
    calls = Mock(return_value=not_found)

    with pytest.raises(requests.HTTPError, match="404"):
        request_control.request_with_retry(
            "https://example.test/word",
            timeout=10,
            request_get=calls,
        )

    assert calls.call_count == 1
    assert request_control.REQUEST_METRICS.snapshot()["http_retries"] == 0


def test_request_retries_connection_error(monkeypatch) -> None:
    success = Mock(status_code=200, headers={})
    calls = Mock(side_effect=[requests.Timeout("temporary timeout"), success])
    monkeypatch.setattr(request_control, "_backoff_seconds", lambda attempt: 0.1)

    response = request_control.request_with_retry(
        "https://example.test/word",
        timeout=10,
        request_get=calls,
    )

    assert response is success
    assert calls.call_count == 2
    assert request_control.REQUEST_METRICS.snapshot()["network_retries"] == 1


def test_rate_limiter_rejects_negative_interval() -> None:
    with pytest.raises(ValueError, match="must not be negative"):
        request_control.RequestRateLimiter(-0.1)


def test_default_request_interval_has_no_artificial_delay(monkeypatch) -> None:
    monkeypatch.delenv("OXFORD_MIN_REQUEST_INTERVAL", raising=False)
    assert request_control.DEFAULT_MIN_REQUEST_INTERVAL == 0.0
    assert request_control._configured_interval() == 0.0


def test_thread_local_session_is_reused_within_a_thread(monkeypatch) -> None:
    created = []

    class FakeSession:
        def get(self, *args, **kwargs):
            return Mock(status_code=200, headers={})

    def make_session():
        session = FakeSession()
        created.append(session)
        return session

    monkeypatch.setattr(request_control, "_SESSION_LOCAL", __import__("threading").local())
    monkeypatch.setattr(request_control.requests, "Session", make_session)

    first = request_control._get_session()
    second = request_control._get_session()

    assert first is second
    assert len(created) == 1


def test_request_uses_thread_local_session_when_no_injected_get(monkeypatch) -> None:
    session = Mock()
    session.get.return_value = Mock(status_code=200, headers={})
    monkeypatch.setattr(request_control, "_get_session", lambda: session)

    response = request_control.request_with_retry(
        "https://example.test/word",
        timeout=10,
    )

    assert response is session.get.return_value
    session.get.assert_called_once_with(
        "https://example.test/word",
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=10,
    )
