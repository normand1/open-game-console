#!/usr/bin/env python3
"""Puts the console back as a new card would be: for the Factory reset row of the
menu's system menu, which session.py runs this for once it has been asked twice.

    python3 reset.py --dry-run     lists what a reset would delete, and deletes nothing
    python3 reset.py               deletes it, then lists what it deleted

What goes:
    every saved Wi-Fi network (nmcli; setup-pi.sh's polkit rule lets the menu's user)
    the itch.io sign-in and what the store keeps of it: ~/store/butler.db*, installs,
    shipped, covers, logs
    the GOG sign-in, with the list of that account's games and the games themselves
    (~/store/gog), the games from the Internet Archive (~/store/archive),
    PortMaster's ports (~/store/portmaster) and what Motion Tracking was fetching
    (~/store/motion)
    ~/store/config.json, which is where a console's owner turned the GOG and Internet
    Archive sources on (setup-gog.sh, setup-archive.sh): a new card has them off
    the games installed from any of those or from a USB stick: ~/games/itch-*, gog-*,
    archive-*, portmaster-*, motion-* and usb-*, and what a stopped install left
    (.*.part)
    the games sent from a computer (~/games/rom-* and sent-*; a GOG installer sent
    from one is a gog-*), what was still arriving (~/store/sent), and what RetroArch
    keeps for the ROMs: their saves and its settings (~/store/roms, ~/.config/retroarch)
    save files: what Godot games keep (~/.local/share/godot/app_userdata), ScummVM's
    saves and settings (the GOG source's games run in it), and the folders the
    store's index names for each game ("saves", and the folders its "seed" files go
    in). A DOSBox game keeps its saves in its own folder, which has gone above.
    what the streaming services keep (~/.local/share/console-streaming, a folder
    each: streaming/browser.sh): the sign-in to each, its cookies and its cache
    what Steam Link keeps (~/.local/share/Valve Corporation and
    ~/.config/Valve Corporation): the computers it is paired with, and its settings
    everything in ~/.config/console: the guide's mark, the time zone's, the screen's
    size, the theme, the games played, the phones and the computers trusted, and the
    Macs it plays from (streaming/stream_client.py)

What stays: the games that came with the console, the console itself, Godot, butler
and its runtimes, the programs setup-gog.sh, setup-archive.sh, setup-portal.sh,
streaming/setup-browser.sh, streaming/setup-steam-link.sh and streaming/setup-stream.sh
installed (ScummVM, DOSBox, innoextract, RetroArch, the web browser, Valve's Steam
Link app in ~/.local/share/SteamLink, the video player), and the hand tracker Motion
Tracking's first game fetched
(~/console-motion).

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


# What each of Get Games' sources puts in ~/games, by how its folders begin (PREFIX in
# store/pi/backend/entries.py, gog.py, archive.py, portmaster.py and motion.py), a USB
# stick's, and what a computer sent (store/pi/portal: roms.py's PREFIX, portal.py's
# GAME_PREFIX).
INSTALLED = ("itch-", "gog-", "archive-", "portmaster-", "motion-", "usb-", "rom-", "sent-")


def paths() -> list[Path]:
    found = sorted(STORE.glob("butler.db*"))
    found += [STORE / name for name in ("installs", "shipped", "covers", "logs",
                                        "gog", "archive", "portmaster", "motion", "sent", "roms",
                                        "config.json")]
    for prefix in INSTALLED:
        found += sorted(GAMES.glob(prefix + "*"))
        found += sorted(GAMES.glob("." + prefix + "*.part"))  # an install that was stopped
    found.append(HOME / ".local/share/godot/app_userdata")
    found += [HOME / ".local/share/scummvm", HOME / ".config/scummvm", HOME / ".config/retroarch"]
    found.append(HOME / ".local/share/console-streaming")  # the streaming services' sign-ins
    # Steam Link's pairing with computers, and its settings (streaming/steam-link/run.sh)
    found += [HOME / ".local/share/Valve Corporation", HOME / ".config/Valve Corporation"]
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
