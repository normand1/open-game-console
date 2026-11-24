#!/usr/bin/env python3
"""Makes index/portmaster-keys.json: which key each button of the console's phone
gamepad presses, for itch.io games that PortMaster has ported.

    python3 dev/portmaster_keys.py            # writes ../index/portmaster-keys.json
    python3 dev/portmaster_keys.py --check    # says what it would write, writes nothing

PortMaster (https://portmaster.games) runs games on ARM handhelds, and gives a game
that reads only a keyboard a map from the handheld's buttons to keys: a .gptk file,
read by its gptokeyb. Get Games installs a game nobody has tested with the map of its
port, when there is one (untested.keys_for), so phones can play it.

This reads PortMaster's list of ports (ports.json, from its releases), and for each one
whose store is an itch.io page, the port's launch script and the .gptk file it names,
from raw.githubusercontent.com (its API refuses to list a repository this size in one
call). It keeps a map only when it moves and does: the four directions and A. With
keys, a phone's gamepad is a keyboard to the game and not a pad, so a map that leaves
those to the pad would leave the game without them. Buttons the phone's gamepad does
not have (sticks, triggers, L3 and R3) and keys the console cannot press (the mouse,
F1) are left out.

PortMaster's repository is MIT-licensed; the file carries its notice.
"""
from __future__ import annotations

import concurrent.futures
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pi" / "backend"))
import catalogue  # noqa: E402
import untested  # noqa: E402

PORTS = "https://github.com/PortsMaster/PortMaster-New/releases/latest/download/ports.json"
RAW = "https://raw.githubusercontent.com/PortsMaster/PortMaster-New/main/"
SOURCE = "https://github.com/PortsMaster/PortMaster-New"
OUT = HERE.parent / "index" / "portmaster-keys.json"
AGENT = "open-game-console-keymaps/1"
# gptokeyb's names for a pad's buttons, and the phone gamepad's for the same.
BUTTONS = {"a": "a", "b": "b", "x": "x", "y": "y", "back": "select", "start": "start", "l1": "lb", "r1": "rb",
           "up": "dup", "down": "ddown", "left": "dleft", "right": "dright"}
# gptokeyb's names for keys, where they differ from the console's (catalogue.KEY_NAMES).
KEY_ALIASES = {"escape": "esc", "return": "enter", "kp_enter": "enter",
               "leftshift": "shift", "rightshift": "shift", "lshift": "shift", "rshift": "shift",
               "leftctrl": "ctrl", "rightctrl": "ctrl", "lctrl": "ctrl", "rctrl": "ctrl",
               "leftalt": "alt", "rightalt": "alt", "lalt": "alt", "ralt": "alt"}


def fetch(url: str, tries: int = 3) -> bytes:
    for attempt in range(tries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": AGENT})
            with urllib.request.urlopen(request, timeout=30) as answer:
                return answer.read()
        except urllib.error.HTTPError as error:
            if error.code == 404:
                raise
            time.sleep(2 * (attempt + 1))
        except (urllib.error.URLError, TimeoutError):
            time.sleep(2 * (attempt + 1))
    raise OSError(f"could not fetch {url}")


def read_gptk(text: str) -> dict:
    """A .gptk file's buttons and keys, in the console's names."""
    keys = {}
    for line in text.splitlines():
        name, equals, value = line.partition("=")
        button = BUTTONS.get(name.strip().lower())
        if not equals or button is None:
            continue
        key = value.strip().strip('"').strip().lower()
        key = KEY_ALIASES.get(key, key)
        if key in catalogue.KEY_NAMES:
            keys[button] = key
    return keys


def gptk_names(script: str) -> list[str]:
    """The .gptk files a port's launch script names, the one it sets first."""
    named = re.findall(r'gptk_filename\s*=\s*["\']?([\w.\-]+\.gptk)', script)
    return list(dict.fromkeys(named + re.findall(r"([\w.\-]+\.gptk)", script)))


def one(name: str, port: dict) -> tuple[str, dict, str]:
    """(page key, entry, why not) for one port."""
    attr = port.get("attr") or {}
    pages = [s.get("gameurl") or s.get("url") or "" for s in attr.get("store") or []
             if "itch" in (s.get("name") or "").lower()]
    page = next((untested.page_key(p) for p in pages if ".itch.io/" in p), "")
    if not page:
        return "", {}, "no itch.io page"
    folder = name.removesuffix(".zip")
    items = [str(i).rstrip("/") for i in port.get("items") or []]
    script_name = next((i for i in items if i.endswith(".sh")), "")
    if not script_name:
        return page, {}, "no launch script"
    try:
        script = fetch(RAW + urllib.parse.quote(f"ports/{folder}/{script_name}")).decode("utf-8", "replace")
    except (OSError, urllib.error.HTTPError):
        return page, {}, "launch script not found"
    dirs = [i for i in items if "." not in i]
    for gptk in gptk_names(script):
        for where in [f"ports/{folder}/{d}/{gptk}" for d in dirs] + [f"ports/{folder}/{gptk}"]:
            try:
                keys = read_gptk(fetch(RAW + urllib.parse.quote(where)).decode("utf-8", "replace"))
            except (OSError, urllib.error.HTTPError):
                continue
            if all(button in keys for button in untested.KEYS_NEEDED):
                return page, {"title": str(attr.get("title") or folder), "port": folder, "keys": keys}, ""
            return page, {}, "its map leaves the D-pad or A to the pad"
    return page, {}, "no key map"


def main() -> int:
    check = "--check" in sys.argv[1:]
    ports = json.loads(fetch(PORTS))["ports"]
    itch = {name: port for name, port in ports.items()
            if any("itch" in (s.get("name") or "").lower() for s in (port.get("attr") or {}).get("store") or [])}
    licence = fetch(RAW + "LICENSE").decode("utf-8").strip()
    games, why = {}, {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for page, entry, reason in pool.map(lambda item: one(*item), sorted(itch.items())):
            if entry:
                games[page] = entry
            else:
                why[reason] = why.get(reason, 0) + 1
    out = {
        "about": "Which key each button of the console's phone gamepad presses, for itch.io games that "
                 "PortMaster has ported: from each port's .gptk file, by store/dev/portmaster_keys.py. "
                 "Keyed by the game's itch.io page (untested.page_key).",
        "source": SOURCE,
        "licence": licence,
        "made": time.strftime("%Y-%m-%d"),
        "games": dict(sorted(games.items())),
    }
    print(f"{len(itch)} ports of itch.io games; {len(games)} key maps kept; left out: "
          + ", ".join(f"{count} {reason}" for reason, count in sorted(why.items(), key=lambda kv: -kv[1])))
    if not check:
        OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
