"""Turns an installed game into an entry in the console's menu, and takes it out again.

The menu lists every folder in ~/games that holds a game.json (see menu/README.md).
publish() adds a finished game and, for camera games, Motion Tracking Test.
For a game from itch.io that folder is ~/games/itch-<id>/ and holds:

    game.json   title, description, controls line, "input" (how it is played),
                "command": "sh run.sh", and "keys" for a game a phone's gamepad plays
                by pressing keys
    run.sh      written here from the index entry: where the game is, what to set, and
                what to start it with
    cover.*     the game's picture, when one was fetched

The game's own files stay where butler put them, under ~/store/installs.

A runtime is something a game needs that the console may not have: an emulator, a set
of libraries. Each is a folder in ~/store/runtimes, and one that wraps the game (Box64)
says how in its runtime.json:

    {"exec": "{runtime}/box64", "env": {"BOX64_RCFILE": "{runtime}/box64.box64rc"}}
"""
from __future__ import annotations

import json
import os
import re
import shlex
import shutil
from pathlib import Path, PurePosixPath
from typing import Optional

from catalogue import INPUTS

PREFIX = "itch-"
PLACE = re.compile(r"\{(game|runtime)(?::([A-Za-z0-9._-]+))?\}")
MOTION_TEST = Path(__file__).resolve().parent.parent / "motion-tracking"


def _add_motion_test(games_dir: Path) -> Optional[Path]:
    """Link the test in Apps to the copy that updates with Get Games. Return only
    a link made here. A test installed by hand keeps its own files."""
    test = games_dir / MOTION_TEST.name
    if not (MOTION_TEST / "game.json").is_file():
        raise ValueError("Motion Tracking Test is missing from Get Games. Update the console first.")
    try:
        test.symlink_to(os.path.relpath(MOTION_TEST, games_dir.resolve()), target_is_directory=True)
    except FileExistsError:
        # A USB copy and a game sent from a computer can finish together.
        try:
            existing = json.loads((test / "game.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            existing = None
        if isinstance(existing, dict) and existing.get("app") is True and existing.get("command"):
            return None
        raise ValueError("The folder for Motion Tracking Test is already in use.") from None
    return test


def publish(part: Path, entry: Path, *, camera: bool) -> None:
    """Put a finished game in the menu, together with the test for a camera game."""
    added = _add_motion_test(entry.parent) if camera else None
    try:
        if entry.exists():
            shutil.rmtree(entry)
        part.rename(entry)
    except OSError:
        if added is not None:
            added.unlink(missing_ok=True)
        raise


def entry_dir(games_dir: Path, game_id: str) -> Path:
    return games_dir / (PREFIX + game_id)


def missing_runtimes(game: dict, runtimes: Path) -> list[str]:
    return [name for name in game["run"]["needs"] if not (runtimes / name).is_dir()]


def find_program(folder: Path, program: str) -> Optional[Path]:
    """The program inside an installed folder.

    An archive with one folder at its top may be unpacked with or without it, so the
    program is looked for as the index gives it, then one folder down.
    """
    direct = folder / program
    if direct.is_file():
        return direct
    try:
        inner = [child for child in folder.iterdir() if child.is_dir() and child.name != ".itch"]
    except OSError:
        return None
    if len(inner) == 1 and (inner[0] / program).is_file():
        return inner[0] / program
    return None


def game_root(folder: Path, program: str) -> Optional[Path]:
    """The folder the program's path is read from: the installed folder, or the one
    folder inside it. None when the program is not there."""
    found = find_program(folder, program)
    if found is None:
        return None
    return found.parents[len(PurePosixPath(program).parts) - 1]


def _fill(text: str, game_dir: Path, runtimes: Path, own: Optional[Path] = None) -> str:
    def place(match: re.Match) -> str:
        kind, name = match.group(1), match.group(2)
        if kind == "game":
            return str(game_dir)
        if name:
            return str(runtimes / name)
        return str(own) if own is not None else match.group(0)
    return PLACE.sub(place, text)


def _wrapper(runtimes: Path, name: str) -> dict:
    """What a wrapping runtime says about itself. Raises ValueError if it does not."""
    file = runtimes / name / "runtime.json"
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ValueError(f"{file} cannot be read: {error}") from error
    if not isinstance(data, dict) or not isinstance(data.get("exec"), str):
        raise ValueError(f"{file} has no \"exec\"")
    env = data.get("env", {})
    if not isinstance(env, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in env.items()):
        raise ValueError(f"{file}: \"env\" must be text values")
    return {"exec": data["exec"], "env": env}


# For the line that starts DOSBox, after the console's own settings file: the board's
# own, where its image names one (CONSOLE_DOSBOX_CONF in /etc/console/game-env), and
# nothing on a Raspberry Pi. DOSBox reads its files in order, a later one having the
# last word. An Orange Pi 4 Pro's says "surface" for OpenGL: its graphics driver has
# OpenGL ES alone, and DOSBox's OpenGL was drawn by the processor there, DOOM's demo
# at 5.6 pictures a second (os-image/orangepi4pro/dosbox.conf has the rest).
BOARD_DOSBOX = '${CONSOLE_DOSBOX_CONF:+-conf "$CONSOLE_DOSBOX_CONF"}'


def for_the_console(env: dict, es_first: bool = False) -> list[str]:
    """Lines for a start script, after its exports, for a console whose screen is an X
    server's and whose graphics driver has OpenGL ES through EGL and nothing else: an
    Orange Pi 4 Pro. The script decides as it starts, by what the session gave it, so
    the same script starts the game on any console.

    - A game told to draw for Wayland (SDL_VIDEODRIVER, as the tested ports are, so that
      Xwayland is not chosen for them) draws for X11 where there is no Wayland.
    - A game that names where its libraries are still finds the driver's own first
      (CONSOLE_LIBS_FIRST, from the board's /etc/console/game-env): the system's EGL,
      found before them, draws with the processor.
    - `es_first`, for a program that makes its window before it asks for OpenGL ES: it
      is started with the library that asks first (CONSOLE_ES_FIRST, from the same
      file), or it too is drawn by the processor."""
    lines = []
    if env.get("SDL_VIDEODRIVER") == "wayland":
        lines.append('[ -n "${WAYLAND_DISPLAY:-}" ] || [ -z "${DISPLAY:-}" ] || export SDL_VIDEODRIVER=x11')
    if "LD_LIBRARY_PATH" in env:
        lines.append('[ -z "${CONSOLE_LIBS_FIRST:-}" ] || export LD_LIBRARY_PATH="$CONSOLE_LIBS_FIRST:$LD_LIBRARY_PATH"')
    if es_first:
        lines.append('[ -z "${CONSOLE_ES_FIRST:-}" ] || export LD_PRELOAD="$CONSOLE_ES_FIRST${LD_PRELOAD:+:$LD_PRELOAD}"')
    return lines


def script(game: dict, program: Path, runtimes: Path, logs: Path) -> str:
    """The run.sh that starts `program`. Every value in it is quoted."""
    run = game["run"]
    game_dir = program.parent
    env: dict[str, str] = {}
    start = "./" + shlex.quote(program.name)
    if run["with"]:
        own = runtimes / run["with"]
        wrapper = _wrapper(runtimes, run["with"])
        for name, value in wrapper["env"].items():
            env[name] = _fill(value, game_dir, runtimes, own)
        start = shlex.quote(_fill(wrapper["exec"], game_dir, runtimes, own)) + " " + start
    # What it is started with: only for a game the store chose the program of (untested.py).
    for arg in run.get("args") or []:
        start += " " + shlex.quote(arg)
    for name, value in run["env"].items():
        env[name] = _fill(value, game_dir, runtimes)

    lines = [
        "#!/bin/sh",
        f"# Written by the console's store for {game['title']!r}. Changes here are lost when",
        "# the game is installed again; remove the game from Get Games to delete it.",
        f"cd {shlex.quote(str(game_dir))} || exit 1",
    ]
    lines += [f"export {name}={shlex.quote(value)}" for name, value in sorted(env.items())]
    lines += for_the_console(env)
    lines.append(f"mkdir -p {shlex.quote(str(logs))}")
    lines.append(f"exec {start} >{shlex.quote(str(logs / (game['id'] + '.log')))} 2>&1")
    return "\n".join(lines) + "\n"


def write(game: dict, folder: Path, games_dir: Path, runtimes: Path, logs: Path,
          cover: Optional[Path], cave: str, have: Optional[dict] = None) -> Path:
    """Put the game in the menu. `folder` is where butler installed it, `cave` butler's
    name for the install, and `have` the file it holds ({"file", "upload", "size"}).

    Raises ValueError, in words for the player's screen, when what was installed is not
    what the index describes. An entry already there is left as it was until the new
    one is whole.
    """
    program = find_program(folder, game["run"]["program"])
    if program is None:
        raise ValueError("The download does not hold the program that was tested."
                         if not game.get("untested") else "The download's program could not be found.")
    absent = missing_runtimes(game, runtimes)
    if absent:
        raise ValueError("This console is missing " + " and ".join(absent) + ".")
    program.chmod(program.stat().st_mode | 0o111)

    # A game's first settings, where the tested ones differ from its own. Never written
    # over: after the first run they are the player's.
    for seed in game["run"]["seed"]:
        target = Path(seed["file"]).expanduser()
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            # Whole or not at all: a half-written one would be kept as the player's.
            part = target.with_name(target.name + ".part")
            part.write_text(seed["text"], encoding="utf-8")
            os.replace(part, target)

    have = have or {}
    keys = game["run"]["keys"]
    entry = entry_dir(games_dir, game["id"])
    # Written beside the entry and swapped in whole, so that a failure here leaves the
    # one before it. The name starts with a dot, which the menu passes over.
    part = games_dir / ("." + entry.name + ".part")
    if part.exists():
        shutil.rmtree(part)
    part.mkdir(parents=True)
    (part / "run.sh").write_text(script(game, program, runtimes, logs), encoding="utf-8")
    listing = {
        "title": game["title"],
        "description": game["description"],
        "info": game["controls"],
        # How it is played. Without "phones" in it, the console gives phones a gamepad
        # of its own while the game runs. With keys, that gamepad plays it, so it is
        # played with a pad too.
        "input": [way for way in INPUTS if way in game["input"] or (keys and way == "pad")],
        "command": "sh run.sh",
        # Not read by the menu: how the store knows this entry is its own, and which of
        # the game's files on itch.io it holds.
        "store": {"id": game["id"], "cave": cave, "file": have.get("file") or game["itch"]["file"],
                  "upload": have.get("upload") or 0, "size": have.get("size") or 0},
    }
    if game.get("untested"):
        # Not in the index: what the store needs to list it again after a restart.
        listing["store"].update(untested=True, itch=game["itch"]["game"], author=game["author"],
                                page=game["page"], program=game["run"]["program"],
                                built=game["run"].get("built", ""))
        if keys:
            listing["store"]["keyed"] = True  # played with PortMaster's keys (untested.keys_for)
    if keys:
        # Which key each button of a phone's gamepad presses (menu/README.md, "keys").
        listing["keys"] = dict(keys)
    if cover is not None and cover.is_file():
        shutil.copyfile(cover, part / ("cover" + cover.suffix))
        listing["cover"] = "cover" + cover.suffix
    (part / "game.json").write_text(json.dumps(listing, indent=2) + "\n", encoding="utf-8")
    publish(part, entry, camera="hands" in listing["input"])
    return entry


def remove(games_dir: Path, game_id: str) -> None:
    shutil.rmtree(entry_dir(games_dir, game_id), ignore_errors=True)


def ours(games_dir: Path) -> dict[str, dict]:
    """The menu entries the store wrote: game id -> what it noted in game.json."""
    found: dict[str, dict] = {}
    try:
        folders = [child for child in games_dir.iterdir() if child.name.startswith(PREFIX)]
    except OSError:
        return found
    for folder in folders:
        try:
            noted = json.loads((folder / "game.json").read_text(encoding="utf-8")).get("store")
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(noted, dict) and noted.get("id") == folder.name[len(PREFIX):]:
            found[noted["id"]] = noted
    return found
