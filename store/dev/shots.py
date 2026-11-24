#!/usr/bin/env python3
"""Screenshots of the phones' page in WebKit (what iPhones run) and Chromium.

    python3 dev/shots.py OUT_FOLDER

Starts dev/demo.py, walks the page through signing in, installing and removing at a
phone's size, and saves a picture of each step. Needs Playwright with both browsers.
It fails if the page logs an error or a step does not appear.
"""
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
PORT = 18093
BASE = f"http://localhost:{PORT}"


def walk(browser, name: str, out: Path, code: bool) -> None:
    context = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                  has_touch=True, is_mobile=name == "chromium")
    page = context.new_page()
    problems: list = []
    # The wrong key below is refused with a 400, which a browser logs as an error of its own.
    page.on("console", lambda m: problems.append(m.text) if m.type == "error" and "status of 400" not in m.text else None)
    page.on("pageerror", lambda e: problems.append(str(e)))

    def shot(step: str) -> None:
        page.screenshot(path=str(out / f"{name}-{step}.png"))

    page.goto(BASE)
    page.wait_for_selector(".game")
    page.wait_for_function("document.fonts.status === 'loaded'")
    page.wait_for_selector(".game img.cover", timeout=30000)   # the covers come from itch's image host
    time.sleep(0.5)
    shot("1-list")

    page.locator(".game").first.get_by_role("button", name="Install").tap()
    page.wait_for_selector("#sign.on")
    if code:
        page.wait_for_function("document.getElementById('openitch').href.startsWith('https://itch.io/user/oauth?')")
        page.fill("#code", "wrong")
    else:
        page.fill("#key", "wrong")
    page.get_by_role("button", name="Sign in", exact=True).last.tap()
    page.wait_for_function("document.getElementById('signwrong').textContent !== ''")
    shot("2-sign-in-refused")
    page.fill("#code" if code else "#key", "demo")
    page.get_by_role("button", name="Sign in", exact=True).last.tap()
    page.wait_for_selector("#sign", state="hidden")

    # Signing in from Install goes straight on to installing that game.
    page.wait_for_function("/^Downloading [1-9]\\d?%/.test(document.querySelector('.game .state')?.textContent || '')", timeout=20000)
    shot("3-downloading")
    page.wait_for_function("document.querySelector('.game .state').textContent.startsWith('Installed')", timeout=30000)
    shot("4-installed")

    page.locator(".game").first.get_by_role("button", name="Remove").tap()
    page.wait_for_function("[...document.querySelectorAll('.game button')].some(b => b.textContent === 'Tap again to remove')")
    shot("5-remove-asked")
    page.locator(".game").first.get_by_role("button", name="Tap again to remove").tap()
    page.wait_for_function("document.querySelector('.game button')?.textContent === 'Install'", timeout=15000)

    page.set_viewport_size({"width": 844, "height": 390})
    time.sleep(0.4)
    shot("6-sideways")
    page.set_viewport_size({"width": 390, "height": 844})

    page.get_by_role("button", name="Sign out").tap()
    page.wait_for_function("document.querySelector('#who button').textContent === 'Sign in'")
    if problems:
        raise SystemExit(f"{name}: the page logged: {problems}")
    context.close()


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        for code in (False, True):
            demo = subprocess.Popen([sys.executable, str(HERE / "demo.py"), "--port", str(PORT)] + (["--code"] if code else []),
                                    stdout=subprocess.DEVNULL)
            try:
                for _ in range(50):
                    try:
                        urllib.request.urlopen(BASE + "/api/state", timeout=1)
                        break
                    except OSError:
                        time.sleep(0.2)
                for kind in (("webkit", "chromium") if not code else ("webkit",)):
                    try:
                        browser = getattr(playwright, kind).launch()
                    except Exception:
                        if kind != "chromium":
                            raise
                        # Playwright's own Chromium is not installed: use this machine's Chrome.
                        browser = playwright.chromium.launch(channel="chrome")
                    walk(browser, kind + ("-code" if code else ""), out, code)
                    browser.close()
                    print(f"{kind}{' (code sign-in)' if code else ''}: walked", flush=True)
            finally:
                demo.terminate()
                demo.wait()
    return 0


if __name__ == "__main__":
    sys.exit(main())
