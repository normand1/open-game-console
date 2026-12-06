#!/usr/bin/env python3
"""Custom gamepads for phones: a layout of buttons made for one game, that its players
may choose in place of the console's standard gamepad (pad_host.py, pad/index.html).

Each layout is one JSON file in gamepads/, and that folder is the index: a layout says
which games it is for, by the folder name each has in ~/games, and session.py hands
pad_host.py the layouts for the game starting. A layout is only data. Each of its
controls presses a key on the console's virtual keyboard, or a button of the phone's
virtual controller, while a finger holds it, and nothing else; this file checks every
field, and a layout that fails is left out and logged.

    {
      "name": "Hoverskid",                     what a player chooses it by (24 letters at most)
      "about": "Steer with the arrows ...",    a line under the name (140 at most; optional)
      "games": ["archive-traffic-department-2192-1994"],
      "by": "who made it",                     optional
      "first": true,                           optional: phones open on it, unasked
      "strip": "bottom",                       optional: the phone's menu buttons at the foot
      "controls": [                            1 to 16
        {"type": "dpad", "x": 0.17, "y": 0.5, "size": 0.7,
         "keys": {"up": "up", "down": "down", "left": "left", "right": "right"}},
        {"type": "button", "label": "Fire", "x": 0.86, "y": 0.6, "size": 0.36, "key": "ctrl", "color": "coral"}
      ]
    }

A control's x and y are where its middle is, from 0 to 1 across and down the space
the phone's strip leaves (held sideways); its size is its height, as a share of that
space's height. The strip is the page's own: Gamepads, Remap, TV, Keyboard and Home,
and a line of words. It is at the top, with the controls below it, unless the layout
says "strip": "bottom": the controls then start at the phone's top edge and the strip
is at the foot. That is for a pad with buttons that belong at the top edge, as a Super
Nintendo's L and R do.

A button is square unless "w" makes it wider ("w": 2 is twice as wide as it is tall).
It presses "key" (a name in vpad.KEYS) or "button" (the gamepad's: a b x y lb rb start
select dup ddown dleft dright), one of the two; "toggle": true keeps it down from one
tap to the next; "color" is "bone" (the default), "coral", "teal" or "dark". A D-pad
presses four keys ("keys") or the gamepad's own D-pad ("pad": true); a thumb between
two arms presses both.

A name in "games" that ends "-*" is a family: "rom-snes-*" is every game whose folder
name starts "rom-snes-". The ROMs a computer sends are such families, as the console
names their folders itself (rom-<system>-<name>). A phone asks once which gamepad to
use for a game, the standard one among them; with "first": true, a phone that has
chosen nothing for the game opens on the layout and is not asked, and Gamepads still
changes it. That is for a layout that is the pad its games were made for.

    python3 custom_gamepads.py [FILE ...]     check layouts: all of gamepads/ when none is given
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Callable, Optional

HERE = Path(__file__).resolve().parent
FOLDER = HERE / "gamepads"
sys.path.insert(0, str(HERE))

import vpad  # noqa: E402

FORMAT_KEYS = {"name", "about", "games", "by", "first", "strip", "controls"}
STRIPS = ("top", "bottom")
GAME_ID = re.compile(r"^[a-z0-9][a-z0-9._-]{0,99}$")
GAME_FAMILY = re.compile(r"^[a-z0-9][a-z0-9._-]{0,97}-\*$")  # the start of its games' names, then a star
BUTTONS = ("a", "b", "x", "y", "lb", "rb", "start", "select", "dup", "ddown", "dleft", "dright")
COLORS = ("bone", "coral", "teal", "dark")
MOST_CONTROLS = 16
DIRECTIONS = ("up", "down", "left", "right")


def _text(data: dict, key: str, most: int, needed: bool = True) -> str:
    value = data.get(key)
    if value is None and not needed:
        return ""
    if not isinstance(value, str) or not value.strip() or len(value) > most or any(ord(c) < 32 for c in value):
        raise ValueError(f'"{key}" must be words, {most} letters at most')
    return value.strip()


def _number(data: dict, key: str, low: float, high: float, default: Optional[float] = None) -> float:
    value = data.get(key, default)
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not low <= value <= high:
        raise ValueError(f'"{key}" must be a number from {low} to {high}')
    return float(value)


def _control(data: object, number: int) -> dict:
    where = f"control {number + 1}"
    if not isinstance(data, dict):
        raise ValueError(f"{where} must be an object")
    kind = data.get("type")
    try:
        out = {"type": kind, "x": _number(data, "x", 0, 1), "y": _number(data, "y", 0, 1),
               "size": _number(data, "size", 0.08, 1)}
        if kind == "button":
            allowed = {"type", "x", "y", "size", "w", "label", "key", "button", "toggle", "color"}
            out["label"] = _text(data, "label", 12)
            out["w"] = _number(data, "w", 0.5, 4, default=1)
            if ("key" in data) == ("button" in data):
                raise ValueError('a button presses a "key" or a "button", one of the two')
            if "key" in data:
                if data["key"] not in vpad.KEYS:
                    raise ValueError(f'"key" {data["key"]!r} is not a key the console has (vpad.KEYS)')
                out["key"] = data["key"]
            else:
                if data["button"] not in BUTTONS:
                    raise ValueError(f'"button" {data["button"]!r} is not one of {" ".join(BUTTONS)}')
                out["button"] = data["button"]
            toggle = data.get("toggle", False)
            if not isinstance(toggle, bool):
                raise ValueError('"toggle" must be true or false')
            out["toggle"] = toggle
            color = data.get("color", "bone")
            if color not in COLORS:
                raise ValueError(f'"color" must be one of {", ".join(COLORS)}')
            out["color"] = color
        elif kind == "dpad":
            allowed = {"type", "x", "y", "size", "keys", "pad"}
            if ("keys" in data) == ("pad" in data):
                raise ValueError('a D-pad presses four "keys", or the gamepad\'s D-pad ("pad": true)')
            if "pad" in data:
                if data["pad"] is not True:
                    raise ValueError('"pad" can only be true')
                out["pad"] = True
            else:
                keys = data["keys"]
                if not isinstance(keys, dict) or set(keys) != set(DIRECTIONS) or \
                        not all(keys[d] in vpad.KEYS for d in DIRECTIONS):
                    raise ValueError('"keys" must give up, down, left and right each a key the console has')
                out["keys"] = {d: keys[d] for d in DIRECTIONS}
        else:
            raise ValueError('"type" must be "button" or "dpad"')
        extra = set(data) - allowed
        if extra:
            raise ValueError(f"it has {', '.join(sorted(extra))}, which a {kind} has not")
    except ValueError as error:
        raise ValueError(f"{where}: {error}") from None
    return out


def check(data: object, name: str = "layout") -> dict:
    """A layout as pad_host.py sends it to phones. Raises ValueError, in words, when it
    is not one."""
    if not isinstance(data, dict):
        raise ValueError("a layout is a JSON object")
    extra = set(data) - FORMAT_KEYS
    if extra:
        raise ValueError(f"it has {', '.join(sorted(extra))}, which a layout has not")
    games = data.get("games")
    if not isinstance(games, list) or not 1 <= len(games) <= 50 or \
            not all(isinstance(g, str) and (GAME_ID.match(g) or GAME_FAMILY.match(g)) for g in games):
        raise ValueError('"games" must list the games it is for: their folder names in ~/games, '
                         'lower-case letters, digits, dots and dashes, or the start of a family\'s and "-*"')
    first = data.get("first", False)
    if not isinstance(first, bool):
        raise ValueError('"first" must be true or false')
    strip = data.get("strip", "top")
    if strip not in STRIPS:
        raise ValueError('"strip" must be "top" or "bottom"')
    controls = data.get("controls")
    if not isinstance(controls, list) or not 1 <= len(controls) <= MOST_CONTROLS:
        raise ValueError(f'"controls" must list 1 to {MOST_CONTROLS} controls')
    return {"id": name, "name": _text(data, "name", 24), "about": _text(data, "about", 140, needed=False),
            "by": _text(data, "by", 60, needed=False), "games": list(games), "first": first,
            "strip": strip,
            "controls": [_control(c, n) for n, c in enumerate(controls)]}


def names(layout: dict, game_id: str) -> int:
    """How a layout names a game: 2 by its own name, 1 as one of a family, 0 not at all."""
    if game_id in layout["games"]:
        return 2
    return int(any(name.endswith("*") and game_id.startswith(name[:-1]) for name in layout["games"]))


def read(file: Path) -> dict:
    """One layout file, checked. Raises ValueError naming what is wrong."""
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,80}\.json", file.name):
        raise ValueError("its file name must be lower-case letters, digits, dots and dashes, ending .json")
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as error:
        raise ValueError(f"it cannot be read: {error}") from None
    except ValueError as error:
        raise ValueError(f"it is not JSON: {error}") from None
    return check(data, file.stem)


def for_game(game_id: str, folder: Optional[Path] = None, log: Callable[[str], None] = print) -> list[dict]:
    """The layouts for one game from `folder` (gamepads/): those made for the game
    itself by name, then those for its family. One that fails its check is logged and
    left out."""
    folder = folder or FOLDER
    found = []
    try:
        files = sorted(folder.glob("*.json"))
    except OSError:
        return []
    for file in files:
        try:
            layout = read(file)
        except ValueError as error:
            log(f"gamepad layout {file.name} left out: {error}")
            continue
        if names(layout, game_id):
            found.append(layout)
    return sorted(found, key=lambda layout: (-names(layout, game_id), layout["name"].casefold()))


def main() -> int:
    files = [Path(arg) for arg in sys.argv[1:]] or sorted(FOLDER.glob("*.json"))
    bad = 0
    for file in files:
        try:
            layout = read(file)
            print(f"{file}: good: {layout['name']!r}, {len(layout['controls'])} controls, for {', '.join(layout['games'])}")
        except ValueError as error:
            bad += 1
            print(f"{file}: {error}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
