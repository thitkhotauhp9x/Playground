#!/usr/bin/env python3
"""Log in to Voice Up with credentials supplied through environment variables."""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright


TARGET_URL = os.getenv(
    "VOICEUP_LOGIN_URL",
    "https://hoc.trungvoice.com/voiceupk12",
).strip()
USERNAME = os.getenv("VOICEUP_USERNAME", "")
PASSWORD = os.getenv("VOICEUP_PASSWORD", "")
TIMEOUT_MS = int(os.getenv("PLAYWRIGHT_TIMEOUT_MS", "20000"))
ARTIFACT_DIR = Path(os.getenv("ARTIFACT_DIR", "artifacts/voiceup"))
ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)


def visible(locator) -> bool:
    try:
        return locator.count() > 0 and locator.first.is_visible()
    except Exception:
        return False


def main() -> int:
    if not PASSWORD:
        print("ERROR: Missing VOICEUP_PASSWORD GitHub secret.")
        return 2

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1440, "height": 1000},
            locale="vi-VN",
        )
        page = context.new_page()
        page.set_default_timeout(TIMEOUT_MS)

        try:
            print(f"Opening Voice Up: {TARGET_URL}")
            page.goto(TARGET_URL, wait_until="domcontentloaded")
            try:
                page.wait_for_load_state("networkidle", timeout=8000)
            except PlaywrightTimeoutError:
                pass

            password_field = page.locator('input[type="password"]').first

            # Some sites show the login form only after clicking a login link/button.
            if not visible(password_field):
                login_trigger = page.get_by_role(
                    "link", name=re.compile(r"đăng nhập|login|sign in", re.I)
                )
                if visible(login_trigger):
                    login_trigger.first.click()
                else:
                    login_trigger = page.get_by_role(
                        "button", name=re.compile(r"đăng nhập|login|sign in", re.I)
                    )
                    if visible(login_trigger):
                        login_trigger.first.click()

                try:
                    password_field.wait_for(state="visible", timeout=7000)
                except PlaywrightTimeoutError:
                    pass

            if not visible(password_field):
                page.screenshot(path=str(ARTIFACT_DIR / "voiceup-login-not-found.png"), full_page=True)
                print("ERROR: Could not find a visible password field.")
                print("The site may require a different login route or selector.")
                return 1

            if USERNAME:
                username_field = page.locator(
                    'input:not([type="password"]):not([type="hidden"])'
                ).filter(
                    has_not=page.locator("input[type=password]")
                )
                # Prefer semantically named fields, then common email/phone/text inputs.
                candidates = [
                    page.get_by_label(re.compile(r"tài khoản|email|số điện thoại|username", re.I)),
                    page.locator('input[type="email"]:visible'),
                    page.locator('input[type="tel"]:visible'),
                    page.locator('input[type="text"]:visible'),
                ]
                for candidate in candidates:
                    if visible(candidate):
                        candidate.first.fill(USERNAME)
                        break

            password_field.fill(PASSWORD)

            submit = page.get_by_role(
                "button", name=re.compile(r"đăng nhập|login|sign in|tiếp tục", re.I)
            )
            if visible(submit):
                submit.first.click()
            else:
                password_field.press("Enter")

            try:
                page.wait_for_load_state("networkidle", timeout=10000)
            except PlaywrightTimeoutError:
                pass
            page.wait_for_timeout(2500)

            password_still_visible = visible(page.locator('input[type="password"]'))
            success_marker = page.get_by_text(
                re.compile(r"đăng xuất|logout|đăng nhập thành công", re.I)
            )
            url_changed = page.url.rstrip("/") != TARGET_URL.rstrip("/")
            success = url_changed or not password_still_visible or visible(success_marker)

            if success:
                print("LOGIN_RESULT=success")
                print(f"Current page: {page.url.split('?')[0]}")
                return 0

            page.screenshot(path=str(ARTIFACT_DIR / "voiceup-login-failed.png"), full_page=True)
            print("LOGIN_RESULT=not_confirmed")
            print("The login form is still visible; check credentials or site-specific selectors.")
            return 1
        finally:
            context.close()
            browser.close()


if __name__ == "__main__":
    sys.exit(main())
