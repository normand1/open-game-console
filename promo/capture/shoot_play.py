#!/usr/bin/env python3
"""Take two of the promo: the game sent in take one is started from the console's menu
and played from a phone's page, while the console records its own TV.

    uv run --with "playwright==1.58.0" python capture/shoot_play.py SSH OUT

SSH is a command that runs its arguments on the console. OUT is a folder for the
phone's pictures, and the times of every press. The phone is WebKit at an iPhone's
size on its side, on the console's own gamepad page, reached through a tunnel
(localhost:18080 is the console's port 8080). Its presses are a pointer held down on
the page's own buttons, so the game is played by the page and nothing else.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

SSH, OUT = sys.argv[1], Path(sys.argv[2])
PHONE = "http://localhost:18080/"
ENV = "export XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0; "
KEYS = {"left": (74, 260), "right": (198, 260), "home": (801, 27)}  # the middles of the page's buttons
# What the player does: (button, seconds held, seconds before the next).
PLAY = [("right", 0.45, 0.15), ("left", 0.9, 0.1), ("right", 0.35, 0.25), ("right", 0.6, 0.1),
        ("left", 0.3, 0.2), ("left", 0.55, 0.1), ("right", 1.0, 0.15), ("left", 0.4, 0.1),
        ("left", 0.7, 0.2), ("right", 0.5, 0.1), ("left", 0.25, 0.15), ("right", 0.8, 0.1),
        ("left", 1.1, 0.15), ("right", 0.6, 0.2), ("right", 0.45, 0.1), ("left", 0.5, 0.3)]
times = {}
presses = []


def pi(command: str) -> str:
    return subprocess.run([SSH, ENV + command], capture_output=True, text=True, timeout=120).stdout.strip()


def mark(name: str) -> None:
    times[name] = time.time()
    print(f"{times[name] - times['start']:7.2f}  {name}", flush=True)


def playing() -> bool:
    return bool(pi("pgrep -f '[r]etroarch --config'"))


OUT.mkdir(parents=True, exist_ok=True)
times["pi_clock_minus_mac"] = float(pi("date +%s.%N")) - time.time()
times["start"] = time.time()

with sync_playwright() as p:
    context = p.webkit.launch_persistent_context(
        str(OUT / "phone"), headless=True, viewport={"width": 844, "height": 390},
        device_scale_factor=3, is_mobile=True, has_touch=True)
    page = context.pages[0] if context.pages else context.new_page()

    def hold(key: str, seconds: float, picture: str = "") -> None:
        page.mouse.move(*KEYS[key])
        page.mouse.down()
        down = time.time()
        if picture and not (OUT / picture).exists():
            page.wait_for_timeout(120)
            page.screenshot(path=str(OUT / picture))
        left = seconds - (time.time() - down)
        if left > 0:
            page.wait_for_timeout(left * 1000)
        page.mouse.up()
        presses.append({"key": key, "down": down, "up": time.time()})

    if playing():  # a game left running by a rehearsal: Home, held, ends it
        page.goto(PHONE)
        page.wait_for_timeout(2500)
        hold("home", 1.4)
        for _ in range(40):
            if not playing():
                break
            time.sleep(0.25)
        presses.clear()
        time.sleep(6.0)  # the menu comes back, on the game that was played
        mark("the menu is back")

    # Enter lands 2.5 s after the console finds the keyboard: the menu is on film first.
    pi("rm -f ~/promo-rec/take.mp4; nohup ~/promo-rec/root/usr/bin/wf-recorder -f ~/promo-rec/take.mp4 "
       "-c libx264 -p preset=ultrafast -p crf=19 -r 60 >/dev/null 2>~/promo-rec/rec.log & "
       "date +%s.%N > ~/promo-rec/rec.start; "
       "nohup python3 ~/console/dev/press.py wait:4.5 enter >/dev/null 2>&1 &")
    mark("recording")
    for _ in range(80):
        if playing():
            break
        time.sleep(0.25)
    assert playing(), "the game did not start"
    mark("the game is running")
    time.sleep(2.0)
    page.goto(PHONE)
    page.wait_for_selector("text=Star Catch", timeout=15000)
    mark("the phone has the gamepad")
    page.wait_for_timeout(800)
    page.screenshot(path=str(OUT / "phone-idle.png"))
    page.wait_for_timeout(500)

    for key, held, rest in PLAY:
        hold(key, held, f"phone-{key}.png")
        page.wait_for_timeout(rest * 1000)
    mark("played")
    page.wait_for_timeout(1500)
    hold("home", 1.4, "phone-home.png")
    mark("home held")
    for _ in range(40):
        if not playing():
            break
        time.sleep(0.25)
    mark("the game has ended")
    page.wait_for_timeout(5000)
    page.screenshot(path=str(OUT / "phone-after.png"))
    context.close()

pi("pkill -INT -f '[w]f-recorder'; sleep 1.5")
mark("stopped")
times["rec_start_pi"] = float(pi("cat ~/promo-rec/rec.start"))
(OUT / "times.json").write_text(json.dumps({"times": times, "presses": presses}, indent=1))
print(pi("ls -la ~/promo-rec/take.mp4"))
