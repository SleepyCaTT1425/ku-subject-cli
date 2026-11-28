#!/usr/bin/env python3
"""
Headless KU login + token refresh.

Usage:
  python ku_login.py           — refresh if possible, full login as fallback
  python ku_login.py --force   — force full login (username + password + TOTP)
"""

import json
import sys
import time
import base64
from pathlib import Path
import pyotp
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

import ku_paths

PROJECT_DIR = ku_paths.PROJECT_DIR
CONFIG_DIR = ku_paths.config_dir()

AUTH_FILE = CONFIG_DIR / "ku-auth.json"
CREDS_FILE = CONFIG_DIR / "ku-credentials.json"
AUTH_ORIGIN = "https://my.ku.th"


def _auth_file_path() -> Path:
    return ku_paths.prefer_migrated_path(AUTH_FILE.name, CONFIG_DIR)


def _creds_file_path() -> Path:
    return ku_paths.prefer_migrated_path(CREDS_FILE.name, CONFIG_DIR)

SUBJECT_PAGE = "https://my.ku.th/myku/student/std/subject"

# ── Token helpers ─────────────────────────────────────────────────────────────

def token_expires_in(token: str) -> int:
    try:
        payload_b64 = token.split(".")[1]
        payload_b64 += "=" * (-len(payload_b64) % 4)
        payload = json.loads(base64.b64decode(payload_b64))
        return int(payload["exp"]) - int(time.time())
    except Exception:
        return -1

def _read_saved_auth_payload() -> dict:
    auth_file = _auth_file_path()
    if not auth_file.exists():
        return {}
    try:
        data = json.loads(auth_file.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}

def read_saved_auth_state() -> dict[str, str]:
    data = _read_saved_auth_payload()
    state: dict[str, str] = {}
    for origin in data.get("origins", []):
        if AUTH_ORIGIN not in origin.get("origin", ""):
            continue
        for item in origin.get("localStorage", []):
            name = item.get("name")
            value = item.get("value")
            if isinstance(name, str) and isinstance(value, str):
                state[name] = value
    return state

def read_saved_token() -> str | None:
    return read_saved_auth_state().get("accesstoken")

def read_saved_cookies() -> list:
    data = _read_saved_auth_payload()
    cookies = data.get("cookies", [])
    return cookies if isinstance(cookies, list) else []

def save_auth(token: str, cookies: list, extra_local_storage: dict[str, str] | None = None) -> None:
    local_storage = [{"name": "accesstoken", "value": token}]
    for name, value in (extra_local_storage or {}).items():
        if isinstance(value, str) and value and name != "accesstoken":
            local_storage.append({"name": name, "value": value})
    data = {
        "origins": [{"origin": AUTH_ORIGIN, "localStorage": local_storage}],
        "cookies": cookies,
    }
    auth_file = _auth_file_path()
    auth_file.parent.mkdir(parents=True, exist_ok=True)
    auth_file.write_text(json.dumps(data), encoding="utf-8")

def _read_page_auth_state(page) -> dict[str, str]:
    state = page.evaluate("""() => ({
        accesstoken: localStorage.getItem('accesstoken'),
        renewtoken: localStorage.getItem('renewtoken'),
        expiresin: localStorage.getItem('expiresin'),
        renewExpiresin: localStorage.getItem('renewExpiresin')
    })""")
    return state if isinstance(state, dict) else {}

# ── Refresh (fast — no credentials needed) ────────────────────────────────────

def refresh() -> str | None:
    """
    Use saved Keycloak session cookies to re-auth without credentials.
    Navigates to my.ku.th, clicks KU ALL-Login — Keycloak recognizes
    the session and skips username/password/TOTP entirely.
    ~3-4 sec vs ~8 sec for full login. Valid for ~8h Keycloak session.
    """
    cookies = read_saved_cookies()
    if not cookies:
        return None

    print("[auth] Refreshing token via Keycloak session...")
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context()
            context.add_cookies(cookies)
            page = context.new_page()

            page.goto("https://my.ku.th/myku/myku?intent=/", timeout=20000)

            # Click KU ALL-Login — Keycloak will skip credentials if session alive
            try:
                page.click("button:has-text('KU ALL-Login')", timeout=8000)
            except PWTimeout:
                browser.close()
                print("[auth]   Login button not found — session may have expired.")
                return None

            # Wait for redirect back to my.ku.th with token
            try:
                page.wait_for_url("**/my.ku.th/myku/**", timeout=15000)
            except PWTimeout:
                pass

            time.sleep(2)

            # Check we didn't land on credentials page
            if page.locator("input#username").count() > 0:
                browser.close()
                print("[auth]   Keycloak session expired — full login needed.")
                return None

            auth_state = {}
            token = None
            for _ in range(8):
                auth_state = _read_page_auth_state(page)
                token = auth_state.get("accesstoken")
                if token and token.startswith("eyJ"):
                    break
                time.sleep(1)

            new_cookies = context.cookies()
            browser.close()

            if not token:
                return None

            save_auth(token, new_cookies, extra_local_storage=auth_state)
            ttl = token_expires_in(token)
            print(f"[auth]   Refreshed — expires in {ttl//60}m {ttl%60}s")
            return token

    except Exception as e:
        print(f"[auth]   Refresh failed: {e}")
        return None

# ── Full login (slow — credentials + TOTP) ────────────────────────────────────

def login() -> str:
    creds = json.loads(_creds_file_path().read_text(encoding="utf-8"))
    username    = creds["username"]
    password    = creds["password"]
    totp_secret = creds["totp_secret"]

    print("[auth] Starting headless login...")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()

        print("[auth]   Loading my.ku.th...")
        page.goto("https://my.ku.th/myku/myku?intent=/", timeout=30000)

        print("[auth]   Clicking KU ALL-Login...")
        page.click("button:has-text('KU ALL-Login')", timeout=10000)

        print("[auth]   Filling credentials...")
        page.wait_for_selector("input#username", timeout=15000)
        page.fill("input#username", username)
        page.fill("input#password", password)
        page.click("input#kc-login")

        # TOTP step
        try:
            page.wait_for_selector("input#otp", timeout=8000)
            page.evaluate("""() => {
                const divs = [...document.querySelectorAll('[id^=kc-otp-credential-]')];
                const target = divs.find(d => d.textContent.includes('ku-subject-api')) || divs[divs.length - 1];
                if (target) target.click();
            }""")
            code = pyotp.TOTP(totp_secret).now()
            print(f"[auth]   Filling TOTP {code}...")
            page.fill("input#otp", code)
            page.click("button#kc-login")
        except PWTimeout:
            pass

        print("[auth]   Waiting for token...")
        page.wait_for_url("**/my.ku.th/**", timeout=30000)
        time.sleep(2)

        auth_state = {}
        token = None
        for _ in range(10):
            auth_state = _read_page_auth_state(page)
            token = auth_state.get("accesstoken")
            if token and token.startswith("eyJ"):
                break
            time.sleep(1)

        cookies = context.cookies()
        browser.close()

        if not token:
            sys.exit("[auth] Login succeeded but no token found in localStorage.")

        save_auth(token, cookies, extra_local_storage=auth_state)
        return token


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    force = "--force" in sys.argv

    # If token still valid, do nothing
    if not force:
        token = read_saved_token()
        if token and token_expires_in(token) > 60:
            ttl = token_expires_in(token)
            print(f"[auth] Token still valid — expires in {ttl//60}m {ttl%60}s")
            return

    # Try fast refresh first
    if not force:
        token = refresh()
        if token:
            return

    # Fall back to full login
    token = login()
    ttl = token_expires_in(token)
    print(f"[auth] Done — expires in {ttl//60}m {ttl%60}s")


if __name__ == "__main__":
    main()
