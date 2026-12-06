#!/usr/bin/env python3
"""Where the Super Nintendo gamepad's controls are on the phone's glass, in millimetres.

The cover is drawn from what this writes (targets.json), so the page decides where the
printed buttons land, not a list typed by hand. Run it again, then pad_cover.py, after
the layout or the gamepad page changes:

    python3 phone-cover/measure.py            # writes targets.json and preview/page.png
    python3 phone-cover/measure.py --check    # says what has moved, writes nothing

It serves the page with pad_host.py --fake, opens it in WebKit (an iPhone's browser is
WebKit) at the phone's size, upright, as a page on the Home Screen with Portrait
Orientation Lock on is, and reads each control's box. Playwright has no safe areas, so
the phone's are put in the page's own probe. Needs Playwright with its WebKit
(`pip install playwright`, `playwright install webkit`).

Coordinates are the cover's: X from the phone's top end, Y from its right side (the
edge that is up when the page has turned itself), both from the edge of the housing.
"""
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
PI = HERE.parent / "menu" / "pi"
LAYOUT = "gamepads/rom-snes.json"
PORT = 18096
BASE = f"http://localhost:{PORT}"

# iPhone 17 Pro. The lengths are from Apple's dimensional drawing for accessory makers
# (2025-09-09); the points are the display's 2622 x 1206 pixels at 3 to a point.
PHONE = "iPhone 17 Pro"
POINTS = (402, 874)              # wide, long, upright
ACTIVE_LONG = 144.73             # the display's active area, mm
EDGE = 2.64                      # the housing's edge to the active area, all round
# What the page is told to keep clear, upright: the Dynamic Island's end and the Home
# bar's. Not read off a real phone: see the README.
INSET_TOP, INSET_BOTTOM = 62, 34
MM = ACTIVE_LONG / POINTS[1]     # one point

BOXES = """() => {
  const box = (el) => { const r = el.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; };
  const out = {};
  for (const el of document.querySelectorAll('#area > *')) {
    out[el.textContent || 'dpad'] = box(el);
    for (const arm of el.querySelectorAll('[data-d]')) out[arm.dataset.d] = box(arm);
  }
  for (const [name, id] of [['Gamepads', 'pick'], ['Remap', 'cremap'], ['TV', 'ctv'], ['Keyboard', 'ckbd'],
                            ['Home', 'chome'], ['strip', 'say'], ['area', 'area']])
    out[name] = box(document.getElementById(id));
  return {boxes: out, turned: innerHeight > innerWidth,
          low: document.getElementById('stage').classList.contains('low')};
}"""


def to_cover(box: list) -> dict:
    """A box in the upright page's points -> the cover's millimetres."""
    left, top, wide, high = box
    x0, x1 = EDGE + top * MM, EDGE + (top + high) * MM
    y0, y1 = EDGE + (POINTS[0] - left - wide) * MM, EDGE + (POINTS[0] - left) * MM
    return {"x0": round(x0, 2), "x1": round(x1, 2), "y0": round(y0, 2), "y1": round(y1, 2),
            "cx": round((x0 + x1) / 2, 2), "cy": round((y0 + y1) / 2, 2)}


def measure(picture: Path | None) -> dict:
    from playwright.sync_api import sync_playwright
    host = subprocess.Popen([sys.executable, "-u", "pad_host.py", f"--port={PORT}", "--fake", f"--layout={LAYOUT}"],
                            cwd=PI, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    try:
        for _ in range(50):
            try:
                urllib.request.urlopen(BASE, timeout=1).read()
                break
            except OSError:
                time.sleep(0.1)
        else:
            raise SystemExit("the pad host did not start")
        with sync_playwright() as p:
            browser = p.webkit.launch()
            context = browser.new_context(viewport={"width": POINTS[0], "height": POINTS[1]},
                                          device_scale_factor=3, has_touch=True)
            page = context.new_page()
            page.add_init_script(
                "document.addEventListener('DOMContentLoaded', () => { const s = document.createElement('style');"
                f"s.textContent = '#probe {{ padding: {INSET_TOP}px 0px {INSET_BOTTOM}px 0px !important; }}';"
                "document.head.append(s); window.dispatchEvent(new Event('resize')); });")
            page.goto(BASE)
            page.wait_for_function("document.fonts.status === 'loaded'")
            page.wait_for_selector("#stage.linked")
            page.wait_for_selector("#stage.custom")
            page.evaluate("window.dispatchEvent(new Event('resize'))")
            time.sleep(0.5)
            seen = page.evaluate(BOXES)
            if picture:
                page.screenshot(path=str(picture))
            browser.close()
    finally:
        host.terminate()
        host.wait(5)
    if not seen["turned"] or not seen["low"]:
        raise SystemExit("the page did not turn itself, or its strip is not at the foot")
    layout = json.loads((PI / LAYOUT).read_text())
    return {"phone": PHONE, "layout": LAYOUT, "points": list(POINTS), "mm_a_point": round(MM, 5),
            "edge": EDGE, "insets": {"top": INSET_TOP, "bottom": INSET_BOTTOM},
            "controls": layout["controls"],
            "boxes": {name: to_cover(box) for name, box in seen["boxes"].items()}}


def main() -> int:
    check = "--check" in sys.argv
    now = measure(None if check else HERE / "preview" / "page.png")
    path = HERE / "targets.json"
    if check:
        was = json.loads(path.read_text())
        moved = [f"{name}: {was['boxes'].get(name)} -> {box}" for name, box in now["boxes"].items()
                 if was["boxes"].get(name) != box]
        print("\n".join(moved) if moved else "nothing has moved")
        return 1 if moved else 0
    path.write_text(json.dumps(now, indent=1) + "\n")
    for name, b in now["boxes"].items():
        print(f"  {name:8} X {b['x0']:7.2f} to {b['x1']:7.2f}   Y {b['y0']:6.2f} to {b['y1']:6.2f}")
    print("written to", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
