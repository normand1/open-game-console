#!/usr/bin/env python3
"""Puts the console back as a new card would be: for the Factory reset row of the
menu's system menu, which session.py runs this for once it has been asked twice.

    python3 reset.py --dry-run     lists what a reset would delete, and deletes nothing
    python3 reset.py               deletes it, then lists what it deleted

What goes:
    every saved Wi-Fi network (nmcli; setup-pi.sh's polkit rule lets the menu's user)
    the itch.io sign-in and what the store keeps of it: ~/store/butler.db*, installs,
    covers, logs; and the games installed from it or from a USB stick (~/games/itch-*,
    ~/games/usb-*)
    save files: what Godot games keep (~/.local/share/godot/app_userdata) and the
    folders the store's index names for each game ("saves", and the folders its
    "seed" files go in)
    everything in ~/.config/console: the guide's mark, the time zone's, the screen's
    size, the theme, the games played, the phones trusted

What stays: the games that came with the console, the console itself, Godot, butler
and its runtimes.

CONSOLE_HOME stands in for the home folder and NMCLI for nmcli, for tests
(dev/test_reset.py). Each line of output is one thing, "wifi NAME" or "path PATH".
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HOME = Path(os.environ.get("CONSOLE_HOME") or Path.home())
NMCLI = os.environ.get("NMCLI", "nmcli")
GAMES = HOME / "games"
STORE = HOME / "store"
INDEX = GAMES / "get-games" / "index" / "games.json"


def wifi_networks() -> list[tuple[str, str]]:
    """(uuid, name) of each saved Wi-Fi network."""
    try:
        listing = subprocess.run([NMCLI, "-t", "-f", "UUID,TYPE,NAME", "connection", "show"],
                                 capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    found = []
    for line in listing.splitlines():
        uuid, _, rest = line.partition(":")
        kind, _, name = rest.partition(":")
        if kind == "802-11-wireless":
            found.append((uuid, name.replace("\\:", ":")))
    return found


def save_folders() -> list[Path]:
    """The folders the store's index says its games keep saves in."""
    try:
        index = json.loads(INDEX.read_text())
    except (OSError, ValueError):
        return []
    folders = []
    for game in index.get("games", []) if isinstance(index, dict) else []:
        run = game.get("run", {}) if isinstance(game, dict) else {}
        named = list(game.get("saves", [])) + [Path(seed.get("file", "")).parent.as_posix()
                                                  for seed in run.get("seed", []) if seed.get("file")]
        for name in named:
            if name.startswith("~/"):
                folder = Path(os.path.normpath(HOME / name[2:]))  # "~/../x" is not the home's
                # Only somewhere of the user's own, and never the home folder itself.
                if folder != HOME and HOME in folder.parents:
                    folders.append(folder)
    return folders


def paths() -> list[Path]:
    found = sorted(STORE.glob("butler.db*")) + [STORE / "installs", STORE / "covers", STORE / "logs"]
    found += sorted(GAMES.glob("itch-*")) + sorted(GAMES.glob("usb-*"))
    found.append(HOME / ".local/share/godot/app_userdata")
    found += save_folders()
    found.append(HOME / ".config/console")
    unique = []
    for path in found:
        if path not in unique and (path.exists() or path.is_symlink()):
            unique.append(path)
    return unique


def main() -> int:
    dry = "--dry-run" in sys.argv[1:]
    failed = False
    for uuid, name in wifi_networks():
        print(f"wifi {name}", flush=True)
        if not dry:
            done = subprocess.run([NMCLI, "connection", "delete", "uuid", uuid],
                                  capture_output=True, text=True, timeout=30)
            if done.returncode != 0:
                print(f"failed wifi {name}: {done.stderr.strip()}", flush=True)
                failed = True
    for path in paths():
        print(f"path {path}", flush=True)
        if dry:
            continue
        try:
            if path.is_dir() and not path.is_symlink():
                shutil.rmtree(path)
            else:
                path.unlink()
        except OSError as error:
            print(f"failed path {path}: {error}", flush=True)
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
