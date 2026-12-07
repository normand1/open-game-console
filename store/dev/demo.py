#!/usr/bin/env python3
"""Runs the store on this machine with the stand-in daemon, to look at its page.

    python3 dev/demo.py [--port 18090] [--code] [--keep FOLDER] [--older] [--keep-free BYTES]

Then open http://localhost:18090 . Sign in with the key "demo" (or, with --code, the
code "demo"). Nothing is downloaded from itch.io but the two cover pictures: the
stand-in "installs" a few small files, slowly enough to watch the bar.

Each game has two files on the stand-in's itch.io: the one the index names, and an
older one. With --older the store's list names the older one, and Motion Tracking's
list names version 0.0.1 of each of its games. Install with --older and --keep, then
run again on the same folder without --older, and the games offer an update. --keep-free sets the room an install must leave free (STORE_KEEP_FREE): more
than the disk has, and every install is refused.

It is the real main.py, web server and page; only butler and itch.io are played by
fake_butlerd.py. Its PortMaster source is the real one: it fetches PortMaster's list
from GitHub, and installs a port from there if asked. Its Motion Tracking source is
the real one too, fed stand-ins served from this machine: the console's own list of
games as it ships (../index/motion-tracking.xml) with a small zip for each game, a
second list to add from a phone (its address is printed), and for the hand tracker a
stand-in file, `python3 -m venv` and pip (fake_tracker.py), slow enough to watch each
step's bar. --tracker-pace sets how slow.
Everything it writes goes in a temporary folder, its home folder too, removed at the
end unless --keep names one.
"""
import argparse
import base64
import functools
import hashlib
import http.server
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "pi" / "backend"))

import fake_tracker  # noqa: E402
import feeds  # noqa: E402

PLAYER = {"id": 7, "user": {"id": 7, "username": "demo", "displayName": "Demo Player"}}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=18090)
    parser.add_argument("--code", action="store_true", help="sign in with a code from itch.io, as a registered console does")
    parser.add_argument("--keep", help="use this folder and leave it afterwards")
    parser.add_argument("--screen", action="store_true", help="also start the TV screen (needs Godot)")
    parser.add_argument("--older", action="store_true", help="list each game's older file")
    parser.add_argument("--keep-free", type=int, help="bytes an install must leave free")
    parser.add_argument("--tracker-pace", type=float, default=0.6,
                        help="seconds between the lines the stand-in pip prints as the hand tracker is fetched")
    parser.add_argument("--hardware", default="Raspberry Pi 4 Model B:4",
                        help='the console the badges are for, as STORE_HARDWARE: "Raspberry Pi 5:8", or "none"')
    options = parser.parse_args()

    root = Path(options.keep or tempfile.mkdtemp(prefix="store-demo-")).resolve()
    home, games = root / "store", root / "games"
    for folder in (home, games, home / "runtimes" / "x11", home / "runtimes" / "box64-0.4.4"):
        folder.mkdir(parents=True, exist_ok=True)
    (home / "runtimes" / "box64-0.4.4" / "runtime.json").write_text(json.dumps(
        {"exec": "{runtime}/box64", "env": {"BOX64_RCFILE": "{runtime}/box64.box64rc"}}))
    if options.code:
        (home / "config.json").write_text(json.dumps({"oauth_client_id": "demo-app"}))

    # itch.io, as the stand-in plays it: the shipped index's two games, with files to match,
    # and an older file of each.
    index = json.loads((HERE.parent / "index" / "games.json").read_text())
    world = {"keys": {"demo": PLAYER}, "codes": {"demo": PLAYER}, "steps": 40, "pace": 0.15, "games": {}}
    for at, game in enumerate((g for g in index["games"] if "itch" in g), start=1):  # not PortMaster's
        program = game["run"]["program"]
        size = game["itch"].get("size") or 12_302_665
        world["games"][str(game["itch"]["game"])] = {
            "game": {"id": game["itch"]["game"], "title": game["title"], "url": game["page"]},
            "uploads": [{"id": at, "filename": game["itch"]["file"], "size": size},
                        {"id": 100 + at, "filename": "older-" + game["itch"]["file"], "size": size}],
            "files": {str(at): {program: "#!/bin/sh\necho this is the stand-in for " + game["title"] + "\n"},
                      str(100 + at): {program: "#!/bin/sh\necho this is the older " + game["title"] + "\n"}},
        }
    # The account's own games (Your itch.io games): the tested two, and made-up ones that
    # are not, of the kinds an itch.io library holds.
    maker = {"id": 9, "username": "maker", "displayName": "A Maker"}
    world["owned"] = [{"id": game["itch"]["game"], "title": game["title"], "user": {"username": game["author"]},
                       "classification": "game", "platforms": {"linux": "all"}, "url": game["page"]}
                      for game in index["games"] if "itch" in game] + [
        {"id": 9001, "title": "Moon Garden", "url": "https://a-maker.itch.io/moon-garden", "user": maker, "classification": "game",
         "platforms": {"windows": "all", "osx": "all"}},
        {"id": 9002, "title": "Pocket Quest", "url": "https://a-maker.itch.io/pocket-quest", "user": maker, "classification": "game", "type": "html", "platforms": {}},
        {"id": 9003, "title": "Moon Garden soundtrack", "url": "https://a-maker.itch.io/moon-garden-soundtrack", "user": maker, "classification": "soundtrack", "platforms": {}},
        {"id": 9004, "title": "Brick Kit", "url": "https://a-maker.itch.io/brick-kit", "user": maker, "classification": "assets", "platforms": {}},
        {"id": 9005, "title": "Tiny Tactics", "url": "https://a-maker.itch.io/tiny-tactics", "user": maker, "classification": "game",
         "platforms": {"windows": "all", "linux": "amd64", "osx": "all"}},
    ]
    # A collection holding a free game not claimed, and one of the owned ones.
    world["collections"] = [{"id": 31, "title": "Free finds", "games": [
        {"id": 9006, "title": "Lantern Night", "url": "https://b-maker.itch.io/lantern-night",
         "classification": "game", "platforms": {"linux": "all", "windows": "all"}},
        world["owned"][2]]}]
    # Downloads for two of them, not tested: an x86-64 build, run through Box64, and an
    # ARM64 one beside a Windows one.
    def elf(machine: int) -> str:
        head = b"\x7fELF" + bytes([2, 1, 1]) + bytes(9) + (2).to_bytes(2, "little") + machine.to_bytes(2, "little")
        return "base64:" + base64.b64encode(head + bytes(44)).decode()
    world["games"]["9005"] = {
        "game": world["owned"][-1],
        "uploads": [{"id": 951, "filename": "tiny-tactics-linux.zip", "size": 40_000_000, "type": "default",
                     "platforms": {"linux": "amd64"}}],
        "files": {"951": {"TinyTactics/TinyTactics.x86_64": elf(0x3E), "TinyTactics/TinyTactics.pck": "data"}}}
    world["games"]["9006"] = {
        "game": world["collections"][0]["games"][0],
        "uploads": [{"id": 961, "filename": "lantern-night-windows.zip", "size": 30_000_000, "type": "default",
                     "platforms": {"windows": "all"}},
                    {"id": 962, "filename": "lantern-night-linux-arm64.tar.gz", "size": 28_000_000,
                     "type": "default", "platforms": {"linux": "all"}}],
        "files": {"962": {"LanternNight": elf(0xB7)}}}
    (root / "world.json").write_text(json.dumps(world))

    # Motion Tracking, as the stand-ins play it: the console's own list as it ships, with a
    # small zip in place of each game's own and its picture, and a second list, served
    # from this machine with the hand tracker's file (STORE_MOTION_MIRROR). The store
    # reads its own list from a file (STORE_FEED), and takes plain http here.
    def pin(name: str, data: bytes) -> dict:
        (mirror / name).write_bytes(data)
        return {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}
    mirror = root / "mirror"
    mirror.mkdir(exist_ok=True)
    files = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(
        type("Quiet", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *_: None}), directory=str(mirror)))
    threading.Thread(target=files.serve_forever, daemon=True).start()
    served = f"http://127.0.0.1:{files.server_address[1]}"
    picture = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")
    own = feeds.parse((HERE.parent / "index" / "motion-tracking.xml").read_bytes(), print, official=True)
    games_listed = []
    for game in own["games"]:
        version = "0.0.1" if options.older else game["version"]
        name = f"{game['id']}-{version}.zip"
        data = fake_tracker.cartridge(game["title"] + (" (older)" if options.older else ""))
        (mirror / f"{game['id']}-cover.png").write_bytes(picture)
        games_listed.append(dict(game, version=version, url=f"{served}/{name}", cover=f"{served}/{game['id']}-cover.png",
                                 tested=[dict(test, memory=str(test["memory"])) for test in game["tested_on"]],
                                 **pin(name, data)))
    (root / "motion-tracking.xml").write_bytes(fake_tracker.feed(own["title"], games_listed))
    snake = dict(pin("snake-1.0.zip", fake_tracker.cartridge("Snake")), id="snake", title="Snake", version="1.0",
                 url=f"{served}/snake-1.0.zip", author="Robin", input=["pad"],
                 description="A snake that grows. Played with a gamepad.", controls="D-pad turns")
    (mirror / "more-games.xml").write_bytes(fake_tracker.feed("Robin's games", [snake]))
    wheel = "open_game_console_motion-0.3.0-py3-none-any.whl"
    pins = {"wheel": dict(pin(wheel, b"PK the stand-in for the hand tracker"), version="0.3.0",
                          url="https://github.com/normand1/open-game-console-motion/releases/download/v0.3.0/" + wheel),
            "needs": ["litert==2.3.0", "numpy==2.5.5", "pillow==13.0.0"],
            "python": str(fake_tracker.put(root))}
    (root / "index.json").write_text(json.dumps(index))
    if options.older:
        for game in index["games"]:
            if "itch" in game:
                game["itch"]["file"] = "older-" + game["itch"]["file"]
    (root / "index-older.json").write_text(json.dumps(index))

    env = dict(
        os.environ, STORE_HOME=str(home), GAMES_DIR=str(games), STORE_PORT=str(options.port),
        FAKE_WORLD=str(root / "world.json"), CONSOLE_ADDRESS=f"localhost:{options.port}",
        # A game's first settings, and the stand-in for PortMaster's control folder, go
        # under the home folder: this one, not the Mac's.
        HOME=str(root / "home"),
        STORE_BUTLER=json.dumps([sys.executable, str(HERE / "fake_butlerd.py"), "daemon", "--json",
                                 "--dbpath", str(home / "butler.db")]),
        STORE_INDEX=str(root / ("index-older.json" if options.older else "index.json")),
        STORE_MOTION_MIRROR=served, STORE_FEED=str(root / "motion-tracking.xml"), STORE_FEED_HTTP="1",
        STORE_TRACKER=json.dumps(pins), PIP_PACE=str(options.tracker_pace),
    )
    if not options.screen:
        env["STORE_SCREEN"] = "0"
    if options.keep_free is not None:
        env["STORE_KEEP_FREE"] = str(options.keep_free)
    env["STORE_HARDWARE"] = options.hardware
    print(f"store demo: http://localhost:{options.port}   (files in {root})", flush=True)
    print(f"a list of games to add in Motion Tracking: {served}/more-games.xml", flush=True)
    store = subprocess.Popen([sys.executable, str(HERE.parent / "pi" / "backend" / "main.py")], env=env)
    # Stopping the demo stops the store, which closes its daemon in turn.
    signal.signal(signal.SIGTERM, lambda *_: store.terminate())
    try:
        return store.wait()
    except KeyboardInterrupt:
        store.terminate()
        return store.wait()
    finally:
        if not options.keep:
            shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
