#!/usr/bin/env python3
"""Opens the console's phone page in WebKit at an iPhone's size, takes a picture and
lists the keys it shows. The phone keeps its storage between runs, so it keeps its seat."""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
with sync_playwright() as p:
    context = p.webkit.launch_persistent_context(
        str(out / "phone"), headless=True, viewport={"width": 844, "height": 390},
        device_scale_factor=3, is_mobile=True, has_touch=True,
        user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1")
    page = context.pages[0] if context.pages else context.new_page()
    page.goto("http://localhost:18080/")
    page.wait_for_timeout(3000)
    page.screenshot(path=str(out / "phone-probe.png"))
    keys = page.evaluate("""() => [...document.querySelectorAll('.key, [data-b], [data-k], button')].map(e => {
        const r = e.getBoundingClientRect();
        return {id: e.id, b: e.dataset.b || '', text: (e.innerText || '').trim().slice(0, 12), x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height)};
    }).filter(k => k.w > 0 && k.h > 0)""")
    print(page.title())
    for key in keys:
        print(json.dumps(key))
    context.close()
