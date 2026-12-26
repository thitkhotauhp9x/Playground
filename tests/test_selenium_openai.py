"""End-to-end smoke test for the real Selenium + ChatGPT workflow.

Run explicitly with:
    RUN_SELENIUM_SMOKE=1 poetry run pytest -m smoke -s tests/test_selenium_openai.py

This test opens a real Chrome browser and requires an authenticated ChatGPT session.
"""

import os

import pytest

pytestmark = pytest.mark.smoke

if os.getenv("RUN_SELENIUM_SMOKE") != "1":
    pytest.skip(
        "Set RUN_SELENIUM_SMOKE=1 to run the real browser smoke test.",
        allow_module_level=True,
    )

from app.libs.selenium_openai.main import ask  # noqa: E402


def test_ask_returns_a_real_chatgpt_response() -> None:
    """Send a real prompt to ChatGPT and verify that a response is copied."""
    prompt = (
        "Reply with exactly this text and nothing else: "
        "PLAYGROUND_SELENIUM_SMOKE_OK"
    )

    response = ask(prompt=prompt)

    assert isinstance(response, str)
    assert response.strip(), "ChatGPT returned an empty clipboard response."
    assert "PLAYGROUND_SELENIUM_SMOKE_OK" in response
