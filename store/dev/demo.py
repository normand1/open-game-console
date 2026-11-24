#!/usr/bin/env python3
"""Runs the store on this machine with the stand-in daemon, to look at its page.

    python3 dev/demo.py [--port 18090] [--code] [--keep FOLDER] [--older] [--keep-free BYTES]

Then open http://localhost:18090 . Sign in with the key "demo" (or, with --code, the
code "demo"). Nothing is downloaded from itch.io but the two cover pictures: the
stand-in "installs" a few small files, slowly enough to watch the bar.

Each game has two files on the stand-in's itch.io: the one the index names, and an
older one. With --older the store's list names the older one. Install with --older and
--keep, then run again on the same folder without --older, and the games offer an
update. --keep-free sets the room an install must leave free (STORE_KEEP_FREE): more
than the disk has, and every install is refused.

It is the real main.py, web server and page; only butler and itch.io are played by
fake_butlerd.py. Its PortMaster source is the real one: it fetches PortMaster's list
from GitHub, and installs a port from there if asked. Everything it writes goes in a
temporary folder, its home folder too, removed at the end unless --keep names one.
"""
import argparse
import base64
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAYER = {"id": 7, "user": {"id": 7, "username": "demo", "displayName": "Demo Player"}}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=18090)
    parser.add_argument("--code", action="store_true", help="sign in with a code from itch.io, as a registered console does")
    parser.add_argument("--keep", help="use this folder and leave it afterwards")
    parser.add_argument("--screen", action="store_true", help="also start the TV screen (needs Godot)")
    parser.add_argument("--older", action="store_true", help="list each game's older file")
    parser.add_argument("--keep-free", type=int, help="bytes an install must leave free")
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
        if options.older:
            game["itch"]["file"] = "older-" + game["itch"]["file"]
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
    (root / "index-older.json").write_text(json.dumps(index))

    env = dict(
        os.environ, STORE_HOME=str(home), GAMES_DIR=str(games), STORE_PORT=str(options.port),
        FAKE_WORLD=str(root / "world.json"), CONSOLE_ADDRESS=f"localhost:{options.port}",
        # A game's first settings, and the stand-in for PortMaster's control folder, go
        # under the home folder: this one, not the Mac's.
        HOME=str(root / "home"),
        STORE_BUTLER=json.dumps([sys.executable, str(HERE / "fake_butlerd.py"), "daemon", "--json",
                                 "--dbpath", str(home / "butler.db")]),
    )
    if not options.screen:
        env["STORE_SCREEN"] = "0"
    if options.older:
        env["STORE_INDEX"] = str(root / "index-older.json")
    if options.keep_free is not None:
        env["STORE_KEEP_FREE"] = str(options.keep_free)
    env["STORE_HARDWARE"] = options.hardware
    print(f"store demo: http://localhost:{options.port}   (files in {root})", flush=True)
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
