#!/usr/bin/env python3
"""Take one of the promo: a computer is trusted by the console and sends it a ROM,
while the console records its own TV.

    uv run --with "playwright==1.58.0" python capture/shoot_send.py SSH OUT [--trusted]

SSH is a command that runs its arguments on the console (a script round ssh). OUT is
a folder for the page's pictures, the TV's recording and the times of everything.
The page is the console's own, in Chromium, at the size the hand-made recording of
the drag was taken at. With --trusted the browser is trusted already and only sends.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

SSH, OUT = sys.argv[1], Path(sys.argv[2])
TRUSTED = "--trusted" in sys.argv
CONSOLE = "http://192.168.1.2:4263"
ROM = Path(__file__).resolve().parent.parent / "games" / "Star Catch.nes"
ENV = "export XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0; "
times = {}


def pi(command: str, wait: bool = True) -> str:
    done = subprocess.run([SSH, ENV + command], capture_output=True, text=True, timeout=120 if wait else 10)
    return done.stdout.strip()


def mark(name: str) -> None:
    times[name] = time.time()
    print(f"{times[name] - times['start']:7.2f}  {name}", flush=True)


def portal() -> dict:
    return json.loads(pi("cat $XDG_RUNTIME_DIR/console-portal.json") or "{}")


OUT.mkdir(parents=True, exist_ok=True)
there, here = float(pi("date +%s.%N")), time.time()
times["pi_clock_minus_mac"] = there - here
times["start"] = time.time()

# The menu is woken and left where it was: the console needs 2.5 s to find the keyboard.
pi("python3 ~/console/dev/press.py wait:2.5 left right wait:1")
pi("rm -f ~/promo-rec/take.mp4; nohup ~/promo-rec/root/usr/bin/wf-recorder -f ~/promo-rec/take.mp4 "
   "-c libx264 -p preset=ultrafast -p crf=14 -r 60 >/dev/null 2>~/promo-rec/rec.log & "
   "date +%s.%N > ~/promo-rec/rec.start")
mark("recording")
time.sleep(2.0)

with sync_playwright() as p:
    context = p.chromium.launch_persistent_context(
        str(OUT / "browser"), channel="chromium", headless=True,
        viewport={"width": 1680, "height": 870}, device_scale_factor=2)
    page = context.pages[0] if context.pages else context.new_page()
    page.goto(CONSOLE)
    page.wait_for_timeout(1200)

    def shot(name: str) -> None:
        page.screenshot(path=str(OUT / f"{name}.png"))
        mark("shot " + name)

    if not TRUSTED:
        shot("page-ask")
        page.wait_for_timeout(1500)
        page.click("#ask")
        mark("asked")
        code = ""
        for _ in range(40):
            told = portal().get("pairing") or {}
            code = str(told.get("code") or "")
            if code:
                break
            time.sleep(0.25)
        assert len(code) == 6, f"no code on the TV: {portal()}"
        mark("code on the TV")
        page.wait_for_timeout(600)
        shot("page-code-0")
        page.wait_for_timeout(3500)  # the TV shows the code: time to film it
        page.focus("#code")
        for i, digit in enumerate(code):
            page.keyboard.type(digit)
            mark(f"digit {i + 1}")
            if i < 5:
                page.screenshot(path=str(OUT / f"page-code-{i + 1}.png"))
            page.wait_for_timeout(260)
        page.wait_for_selector("#pickfiles", state="visible", timeout=10000)
        mark("trusted")
        page.wait_for_timeout(700)
        shot("page-trusted")
        page.wait_for_timeout(4500)  # the TV says the computer can send now

    page.set_input_files("#files", str(ROM))
    mark("sent")
    page.wait_for_function("document.body.innerText.includes(\"In the console's menu\")", timeout=30000)
    mark("in the menu, says the page")
    page.wait_for_timeout(400)
    shot("page-sent")
    page.wait_for_timeout(6000)  # the TV says so and the cartridge is on the shelf
    context.close()

pi("pkill -INT -f '[w]f-recorder'; sleep 1.5; ls -la ~/promo-rec/take.mp4")
mark("stopped")
times["rec_start_pi"] = float(pi("cat ~/promo-rec/rec.start"))
(OUT / "times.json").write_text(json.dumps(times, indent=1))
print(pi("cat $XDG_RUNTIME_DIR/console-portal.json; ls ~/promo-stage/games"))
