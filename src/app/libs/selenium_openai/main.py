"""Selenium client for the public, unauthenticated ChatGPT web experience.

This module intentionally does not use a saved browser profile, cookies, clipboard,
or authentication credentials. ChatGPT may still restrict guest access or present
anti-bot checks; those conditions are reported rather than bypassed.
"""

from __future__ import annotations

from time import monotonic

from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

CHATGPT_URL = "https://chatgpt.com/"
PAGE_LOAD_TIMEOUT = 30
RESPONSE_TIMEOUT = 90
RESPONSE_STABLE_SECONDS = 2.5

COMPOSER_SELECTORS = (
    (By.CSS_SELECTOR, "textarea#prompt-textarea"),
    (By.CSS_SELECTOR, 'textarea[data-testid="prompt-textarea"]'),
    (By.CSS_SELECTOR, 'div#prompt-textarea[contenteditable="true"]'),
    (By.CSS_SELECTOR, 'div[contenteditable="true"][data-testid="prompt-textarea"]'),
    (By.CSS_SELECTOR, 'textarea[placeholder]'),
    (By.CSS_SELECTOR, 'div[contenteditable="true"]'),
    (By.CSS_SELECTOR, '[role="textbox"][contenteditable="true"]'),
)

SEND_BUTTON_SELECTORS = (
    (By.CSS_SELECTOR, 'button[data-testid="send-button"]'),
    (By.CSS_SELECTOR, 'button[aria-label="Send prompt"]'),
    (By.CSS_SELECTOR, 'button[aria-label="Send message"]'),
    (By.CSS_SELECTOR, 'button[aria-label="Gửi tin nhắn"]'),
)

ASSISTANT_SELECTOR = '[data-message-author-role="assistant"]'
STOP_SELECTOR = (
    'button[data-testid="stop-button"], '
    'button[aria-label*="Stop"], '
    'button[aria-label*="Dừng"]'
)


class GuestAccessUnavailableError(RuntimeError):
    """Raised when ChatGPT does not expose its guest composer to this browser."""


def _create_driver() -> WebDriver:
    """Create an isolated Chrome session suitable for local and CI headless runs."""
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1440,1200")
    options.add_argument("--lang=en-US")
    driver = webdriver.Chrome(options=options)
    driver.set_page_load_timeout(PAGE_LOAD_TIMEOUT)
    return driver


def _first_visible(driver: WebDriver, selectors: tuple[tuple[str, str], ...]) -> WebElement | bool:
    for by, selector in selectors:
        elements = driver.find_elements(by, selector)
        for element in elements:
            if element.is_displayed() and element.is_enabled():
                return element
    return False


def _wait_for_response(driver: WebDriver, previous_count: int) -> str:
    """Wait for a new assistant response and for its text to stop changing."""
    state = {"text": "", "changed_at": monotonic()}

    def response_is_ready(current_driver: WebDriver) -> str | bool:
        messages = current_driver.find_elements(By.CSS_SELECTOR, ASSISTANT_SELECTOR)
        if len(messages) <= previous_count:
            return False

        text = messages[-1].text.strip()
        if not text:
            return False

        if text != state["text"]:
            state["text"] = text
            state["changed_at"] = monotonic()
            return False

        is_generating = any(
            element.is_displayed()
            for element in current_driver.find_elements(By.CSS_SELECTOR, STOP_SELECTOR)
        )
        if not is_generating and monotonic() - state["changed_at"] >= RESPONSE_STABLE_SECONDS:
            return text
        return False

    try:
        return WebDriverWait(driver, RESPONSE_TIMEOUT, poll_frequency=0.25).until(
            response_is_ready
        )
    except TimeoutException as exc:
        raise TimeoutError(
            "Timed out waiting for a completed ChatGPT guest response. "
            "Guest access may be unavailable, the page may have changed, "
            "or ChatGPT may require a human verification step."
        ) from exc


def ask(prompt: str) -> str:
    """Submit a prompt to ChatGPT as a guest and return the assistant response.

    A fresh browser is created and closed for each call. No login, persistent
    profile, clipboard integration, or stored credentials are used.
    """
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("prompt must be a non-empty string")

    driver = _create_driver()
    try:
        driver.get(CHATGPT_URL)
        wait = WebDriverWait(driver, 30)

        try:
            composer = wait.until(lambda current: _first_visible(current, COMPOSER_SELECTORS))
        except TimeoutException as exc:
            body_text = ""
            try:
                body_text = driver.find_element(By.TAG_NAME, "body").text.strip()
            except Exception:  # noqa: BLE001
                body_text = "<body text unavailable>"

            visible_inputs = []
            for element in driver.find_elements(
                By.CSS_SELECTOR, "textarea, input, [contenteditable='true'], [role='textbox']"
            ):
                if element.is_displayed():
                    visible_inputs.append(
                        {
                            "tag": element.tag_name,
                            "id": element.get_attribute("id"),
                            "placeholder": element.get_attribute("placeholder"),
                            "aria_label": element.get_attribute("aria-label"),
                            "role": element.get_attribute("role"),
                        }
                    )

            title = driver.title
            challenge_text = f"{title} {body_text}".lower()
            if any(
                marker in challenge_text
                for marker in ("just a moment", "cloudflare", "verify you are human")
            ):
                raise GuestAccessUnavailableError(
                    "ChatGPT guest access is temporarily unavailable to this automated "
                    "browser because the site presented an anti-bot/human-verification "
                    "challenge. No attempt was made to bypass it."
                ) from exc

            raise RuntimeError(
                "ChatGPT guest composer was not available. "
                f"Page title={title!r}; URL={driver.current_url!r}; "
                f"visible inputs={visible_inputs!r}; "
                f"body excerpt={body_text[:1800]!r}. "
                "The guest experience may require sign-in or updated selectors."
            ) from exc

        previous_count = len(driver.find_elements(By.CSS_SELECTOR, ASSISTANT_SELECTOR))
        composer.send_keys(prompt)

        send_button = _first_visible(driver, SEND_BUTTON_SELECTORS)
        if send_button:
            wait.until(EC.element_to_be_clickable(send_button))
            send_button.click()
        else:
            composer.send_keys(Keys.ENTER)

        return _wait_for_response(driver, previous_count)
    finally:
        driver.quit()
