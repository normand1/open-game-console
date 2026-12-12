import sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright
out = Path(sys.argv[1])
with sync_playwright() as p:
    context = p.webkit.launch_persistent_context(str(out / "phone"), headless=True, viewport={"width": 844, "height": 390},
        device_scale_factor=3, is_mobile=True, has_touch=True)
    page = context.pages[0] if context.pages else context.new_page()
    page.goto("http://localhost:18080/")
    page.wait_for_timeout(2500)
    page.mouse.move(198, 260); page.mouse.down(); page.wait_for_timeout(700)
    page.screenshot(path=str(out / "phone-right-test.png"))
    page.wait_for_timeout(300); page.mouse.up()
    page.wait_for_timeout(500)
    context.close()
