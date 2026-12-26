"""Guest-mode Selenium smoke test for the ChatGPT web interface.

Run explicitly with:
    RUN_SELENIUM_SMOKE=1 poetry run pytest -m smoke -s tests/test_selenium_openai.py

This test does not use a ChatGPT account or a pre-authenticated browser profile.
"""

import os

import pytest

pytestmark = pytest.mark.smoke

if os.getenv("RUN_SELENIUM_SMOKE") != "1":
    pytest.skip(
        "Set RUN_SELENIUM_SMOKE=1 to run the real ChatGPT guest browser smoke test.",
        allow_module_level=True,
    )

from app.libs.selenium_openai.main import GuestAccessUnavailableError, ask  # noqa: E402


def test_ask_returns_a_real_chatgpt_guest_response() -> None:
    """Send a prompt through the public guest UI and verify the response."""
    expected = "PLAYGROUND_SELENIUM_GUEST_SMOKE_OK"
    try:
        response = ask(
            "Reply with exactly this text and nothing else: "
            f"{expected}"
        )
    except GuestAccessUnavailableError as exc:
        pytest.skip(str(exc))

    assert isinstance(response, str)
    assert response.strip(), "ChatGPT returned an empty response."
    assert expected in response
