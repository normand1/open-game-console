#!/usr/bin/env python3
"""Checks, on the real Pi, that a phone is handed from the menu's remote to the store
and back, with WebKit (what iPhones run) playing the phone.

    python3 dev/handoff.py OUT_FOLDER            (PI=pi@otherbox.local to use another Pi)

It TAKES THE TV: the phone presses OK on the menu, which must be showing with Get Games
chosen (it is after dev/ontv.sh), then Back to the menu in the store. The browser
reaches the Pi through an SSH tunnel, as CLAUDE.md describes. Needs Playwright.
"""
import os
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

PI = os.environ.get("PI", "pi@wizardbox.local")
PORT = 18081
BASE = f"http://localhost:{PORT}"


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    tunnel = subprocess.Popen(["ssh", "-N", "-L", f"{PORT}:127.0.0.1:8080", PI])
    try:
        time.sleep(2.5)
        with sync_playwright() as playwright:
            browser = playwright.webkit.launch()
            # Held sideways, as the remote is laid out.
            page = browser.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=2,
                                       has_touch=True).new_page()
            problems: list = []
            page.on("pageerror", lambda e: problems.append(str(e)))

            page.goto(BASE)
            if page.title() != "Console remote":
                raise SystemExit(f"the menu's remote is not what answers: {page.title()!r}")
            page.wait_for_function("document.getElementById('linkword').textContent === 'connected'", timeout=15000)
            page.wait_for_function("document.getElementById('head').textContent !== ''", timeout=10000)
            print("on the remote, menu showing:", page.inner_text("#head"), flush=True)
            if page.inner_text("#head").strip() != "Get Games":
                raise SystemExit("Get Games is not the game chosen on the menu: choose it and run this again")
            page.screenshot(path=str(out / "1-remote.png"))

            began = time.monotonic()
            page.locator("#ok").tap()
            page.wait_for_function("document.title === 'Get Games'", timeout=30000)
            page.wait_for_selector(".game", timeout=15000)
            print(f"the phone was on the store's page {time.monotonic() - began:.1f} s after OK", flush=True)
            page.wait_for_selector(".game img.cover", timeout=20000)
            page.wait_for_function("document.fonts.status === 'loaded'")
            time.sleep(0.5)
            page.screenshot(path=str(out / "2-store-sideways.png"))

            page.set_viewport_size({"width": 390, "height": 844})
            page.locator(".game").first.get_by_role("button", name="Install").tap()
            page.wait_for_selector("#sign.on")
            time.sleep(0.3)
            page.screenshot(path=str(out / "3-sign-in.png"))
            page.get_by_role("button", name="Not now").tap()
            page.wait_for_selector("#sign", state="hidden")

            began = time.monotonic()
            page.get_by_role("button", name="Back to the menu").tap()
            page.wait_for_function("document.title === 'Console remote'", timeout=40000)
            page.wait_for_function("document.getElementById('linkword').textContent === 'connected'", timeout=20000)
            print(f"the phone was back on the remote {time.monotonic() - began:.1f} s after Back to the menu", flush=True)
            page.set_viewport_size({"width": 844, "height": 390})
            time.sleep(1.0)
            page.screenshot(path=str(out / "4-remote-again.png"))
            if problems:
                raise SystemExit(f"a page raised: {problems}")
            browser.close()
    finally:
        tunnel.terminate()
        tunnel.wait()
    return 0


if __name__ == "__main__":
    sys.exit(main())
