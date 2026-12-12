"""Installing a game nobody has tested on a console: which of its files to download, and
which program in it to start.

A tested game's index entry names both (catalogue.py). For any other game on the
player's itch.io account the store has to choose, and says in the menu that it is not
tested. The choice follows what third-party-games/README.md found: a Linux build runs,
natively if it is ARM64 and through Box64 if it is x86; Windows builds through Wine
were too slow to play, so they are not offered.

Two things are borrowed from PortMaster, which runs games on small ARM handhelds
(third-party-games/README.md, "PortMaster's list"): a Godot 4.2 or later game is
started on Godot's OpenGL ES renderer, and a game PortMaster has ported is played with
the keys its port presses (index/portmaster-keys.json, made by dev/portmaster_keys.py).
"""
from __future__ import annotations

import json
import os
import re
import tomllib
import urllib.parse
from pathlib import Path
from typing import Optional

import catalogue

# ELF's e_machine values for the processors a download may be built for.
MACHINES = {0xB7: "arm64", 0x3E: "x86_64", 0x03: "x86", 0x28: "arm"}
ARM64_WORDS = re.compile(r"arm64|aarch64|arm[-_ ]64|raspberry|\brpi", re.I)
ARM32_WORDS = re.compile(r"armhf|armv[67]|arm32|\barm\b", re.I)
# Programs that ship beside a game and are not it.
NOT_THE_GAME = re.compile(r"crash|handler|sandbox|uninstall|updater|xdg-|^ld-|\.so(\.|$)|\.py$", re.I)
SKIP_FOLDERS = re.compile(r"^(\.itch|lib|lib32|lib64|libs|locale|.*_Data|jre|java|mono|monobleedingedge|plugins?)$",
                          re.I)
DEEPEST = 3
# A version number in a program's name: Forsworn_1.3_arm64, VertSky-1.0.19.arm64.
VERSION = re.compile(r"\d+(?:\.\d+)+")
# Godot's own renderers on the Pi's V3D: Forsworn's Vulkan Forward+ made 43 to 46 frames
# a second in play with 7,985 of the driver's buffers, and its OpenGL ES one 53 to 57
# with 936. Godot has had OpenGL ES on Linux since 4.2, and desktop OpenGL 3.3, which its
# earlier versions want, is more than this driver gives; those keep their own renderer.
GODOT_GL = ["--rendering-method", "gl_compatibility", "--rendering-driver", "opengl3_es"]
GODOT_GL_SINCE = (4, 2)
PACK_MAGIC = b"GDPC"  # a Godot pack's first four bytes, and its last four when built in
# A port's key map is used only when it moves and does: with keys, a phone's gamepad is
# a keyboard to the game, and no longer a pad (menu/pi/pad_host.py).
KEYS_NEEDED = ("dup", "ddown", "dleft", "dright", "a")


def choose_upload(uploads: list) -> dict:
    """The file to download: a Linux build, ARM64 if there is one, then x86-64, then
    32-bit x86; a full game before a demo; the plain one before a variant ("(Spanish)
    Game.zip"); and the newest. Raises ValueError, in words
    for the player, when there is none this console can use."""
    files = [u for u in uploads if isinstance(u, dict) and (u.get("type") or "default") == "default"
             and not u.get("preorder")]
    linux = [u for u in files if (u.get("platforms") or {}).get("linux")]
    if not linux:
        if any(isinstance(u, dict) and u.get("type") == "html" for u in uploads):
            raise ValueError("It plays in a web browser, which this console does not have.")
        if files:
            raise ValueError("It has no download for Linux, and this console runs only Linux games.")
        raise ValueError("It has no download this console can use.")

    def rank(upload: dict) -> tuple:
        words = " ".join(str(upload.get(key) or "") for key in ("filename", "displayName", "channelName"))
        # "(Spanish) Game.zip" beside "Game.zip": a variant, after the plain one. itch.io
        # puts the words in the file's name as well as the name shown.
        variant = 1 if re.search(r"[(\[]", str(upload.get("displayName") or "") + str(upload.get("filename") or "")) else 0
        if ARM64_WORDS.search(words):
            build = 0
        elif ARM32_WORDS.search(words):
            build = 3  # 32-bit ARM: its libraries are not on the console
        else:
            build = 2 if upload["platforms"]["linux"] == "386" else 1
        return (build, 1 if upload.get("demo") else 0, variant, -int(upload.get("id") or 0))

    return min(linux, key=rank)


def machine(file: Path) -> Optional[str]:
    """What a program is built for, from its ELF header: "arm64", "x86_64", "x86",
    "arm", "script" for a shell script, or None for anything else."""
    try:
        with file.open("rb") as handle:
            head = handle.read(20)
    except OSError:
        return None
    if head.startswith(b"#!"):
        return "script"
    if len(head) < 20 or not head.startswith(b"\x7fELF"):
        return None
    if int.from_bytes(head[16:18], "little") not in (2, 3):  # an executable, or a PIE one
        return None
    return MACHINES.get(int.from_bytes(head[18:20], "little"))


def _manifest(folder: Path) -> Optional[str]:
    """The first action an .itch.toml beside the game names, if it has one."""
    for root in [folder] + [child for child in _children(folder) if child.is_dir()]:
        try:
            data = tomllib.loads((root / ".itch.toml").read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
            continue
        for action in data.get("actions") or []:
            path = action.get("path") if isinstance(action, dict) else None
            if isinstance(path, str) and path and not path.startswith(("/", "~")) and ".." not in path.split("/"):
                return (root / path).relative_to(folder).as_posix()
    return None


def _children(folder: Path) -> list[Path]:
    try:
        return sorted(folder.iterdir())
    except OSError:
        return []


def candidates(folder: Path) -> list[tuple[Path, str]]:
    """Every program in the download a game could start from, with what it is built
    for, down to DEEPEST folders."""
    found = []
    stack = [(folder, 0)]
    while stack:
        here, depth = stack.pop()
        for child in _children(here):
            if child.is_symlink():
                continue
            if child.is_dir():
                if depth + 1 < DEEPEST and not SKIP_FOLDERS.match(child.name):
                    stack.append((child, depth + 1))
                continue
            if NOT_THE_GAME.search(child.name) or not child.is_file():
                continue
            kind = machine(child)
            if kind is not None:
                found.append((child, kind))
    return found


def renpy(folder: Path) -> Optional[tuple[str, str, list[str]]]:
    """A Ren'Py game: BASE.py beside a renpy/ folder, and Ren'Py's own Python for each
    system in lib/py3-linux-ARCH/BASE (or lib/linux-ARCH/), which its BASE.sh starts.
    Builds for PCs carry only x86-64; an ARM64 one is used when there. Ren'Py 8's
    BASE.sh starts the program with nothing more, and it finds BASE.py itself; older
    ones start it with -EO BASE.py, so the arguments are taken from what BASE.sh does.
    Returns that program, what it is built for, and what it is started with."""
    for root in [folder] + [child for child in _children(folder) if child.is_dir()]:
        for script in sorted(root.glob("*.py")):
            if not (root / "renpy").is_dir():
                continue
            try:
                launcher = (root / f"{script.stem}.sh").read_text(errors="replace")
            except OSError:
                launcher = ""
            for arch, kind in (("aarch64", "arm64"), ("x86_64", "x86_64")):
                for lib in (f"py3-linux-{arch}", f"linux-{arch}"):
                    program = root / "lib" / lib / script.stem
                    if program.is_file() and machine(program) == kind:
                        # As BASE.sh starts it; the path is from the program's folder,
                        # where run.sh starts it.
                        args = ["-EO", f"../../{script.name}"] if "-EO" in launcher else []
                        return program.relative_to(folder).as_posix(), kind, args
    return None


def newest(found: list[tuple[Path, str]]) -> list[tuple[Path, str]]:
    """Of programs side by side whose names differ only in a version number, the newest,
    by number (1.10 after 1.9). Forsworn's download held 1.2's program and pack beside
    1.3's, the same size, and 1.2's closed as play began (third-party-games/README.md,
    "The itch.io games again, on a Pi 5"). Other programs are kept as they are."""
    kept: dict[tuple, tuple[Path, str, tuple[int, ...]]] = {}
    for path, kind in found:
        match = VERSION.search(path.name)
        if match is None:
            kept[(path,)] = (path, kind, ())
            continue
        rest = (path.parent, path.name[:match.start()], path.name[match.end():], kind)
        version = tuple(int(part) for part in match.group().split("."))
        if rest in kept:
            other = kept[rest][2]
            size = max(len(version), len(other))
            if version + (0,) * (size - len(version)) <= other + (0,) * (size - len(other)):
                continue
        kept[rest] = (path, kind, version)
    return [(path, kind) for path, kind, _ in kept.values()]


def choose_program(folder: Path, title: str) -> tuple[str, str]:
    """The program to start, as a path inside `folder`, and what it is built for.
    Raises ValueError, in words for the player, when there is none it can start."""
    named = _manifest(folder)
    if named and (folder / named).is_file():
        kind = machine(folder / named)
        if kind in ("arm64", "x86_64", "x86", "script"):
            return named, kind
    found = newest([(path, kind) for path, kind in candidates(folder) if kind != "arm"])
    if not found:
        if any(kind == "arm" for _, kind in candidates(folder)):
            raise ValueError("It is built for 32-bit ARM, and this console runs 64-bit programs.")
        raise ValueError("The download holds no program this console can start.")
    words = {word for word in re.split(r"[^a-z0-9]+", title.lower()) if len(word) > 2}

    def rank(item: tuple[Path, str]) -> tuple:
        path, kind = item
        inside = path.relative_to(folder)
        name = re.split(r"[^a-z0-9]+", path.stem.lower())
        return ({"arm64": 0, "x86_64": 1, "x86": 2, "script": 3}[kind],
                len(inside.parts),
                0 if words & set(name) else 1,
                -path.stat().st_size)

    path, kind = min(found, key=rank)
    return path.relative_to(folder).as_posix(), kind


def run_for(folder: Path, runtimes: Path, title: str) -> dict:
    """The "run" part of an index entry, for a download nobody has described: what to
    start, and Box64 around it when it is built for x86."""
    found = renpy(folder)
    args: list[str] = []
    env: dict[str, str] = {}
    if found is not None:
        program, kind, args = found
        # Ren'Py's own renderer of today (gl2), and its GLES one, drew black boxes over
        # text on the Pi's V3D through Box64, and a game's scenes in a strip at the foot
        # of the screen; its older GL renderer drew them right (Mushroom Oasis,
        # 2026-11-22).
        env["RENPY_RENDERER"] = "gl"
    else:
        program, kind = choose_program(folder, title)
        if godot_version(folder / program) >= GODOT_GL_SINCE:
            args = list(GODOT_GL)
    run = {"program": program, "with": "", "needs": [], "env": env, "seed": [], "keys": {}, "built": kind,
           "args": args}
    if kind in ("x86_64", "x86"):
        boxes = sorted(child.name for child in _children(runtimes) if child.is_dir() and child.name.startswith("box64-"))
        if not boxes:
            raise ValueError("It is built for PCs, and this console has no Box64 to run it.")
        box = boxes[-1]
        game = "{game}"  # the program's folder, in run.sh (entries.script)
        libraries = [game, f"{game}/lib", f"{game}/lib64" if kind == "x86_64" else f"{game}/lib32"]
        libraries += [f"{{runtime:{box}}}/x64lib", "/usr/x86_64-linux-gnu/lib"] if kind == "x86_64" \
            else [f"{{runtime:{box}}}/x86lib"]
        run.update({"with": box, "needs": [box]})
        run["env"]["BOX64_LD_LIBRARY_PATH"] = ":".join(libraries)
    return run


def godot_version(program: Path) -> tuple[int, int]:
    """The Godot a game was exported with, (major, minor), from its pack's header: a
    .pck beside the program, or one built into the program's end. (0, 0) if neither."""
    beside = program.with_suffix(".pck")
    packs = [beside] + sorted(p for p in _children(program.parent) if p.suffix == ".pck" and p != beside)
    for pack in packs:
        try:
            with open(pack, "rb") as file:
                head = file.read(16)
        except OSError:
            continue
        if len(head) == 16 and head[:4] == PACK_MAGIC:
            return int.from_bytes(head[8:12], "little"), int.from_bytes(head[12:16], "little")
    # Built in: the pack, then its size (8 bytes), then the magic again.
    try:
        with open(program, "rb") as file:
            end = file.seek(0, os.SEEK_END)
            if end < 28:
                return 0, 0
            file.seek(end - 12)
            tail = file.read(12)
            if tail[8:] != PACK_MAGIC:
                return 0, 0
            size = int.from_bytes(tail[:8], "little")
            if not 16 <= size <= end - 12:
                return 0, 0
            file.seek(end - 12 - size)
            head = file.read(16)
    except OSError:
        return 0, 0
    if head[:4] != PACK_MAGIC:
        return 0, 0
    return int.from_bytes(head[8:12], "little"), int.from_bytes(head[12:16], "little")


def page_key(url: object) -> str:
    """An itch.io page's address as the key maps name it: host and path, lower case,
    without the scheme, "www." or a last slash."""
    parts = urllib.parse.urlsplit(str(url or "").strip())
    host = (parts.hostname or "").lower().removeprefix("www.")
    return host + parts.path.rstrip("/").lower() if host else ""


def keymaps(path: Optional[Path]) -> dict:
    """index/portmaster-keys.json's games: page key -> {"title", "port", "keys"}. {} if
    there is no such file, or it cannot be read."""
    if path is None:
        return {}
    try:
        games = json.loads(path.read_text(encoding="utf-8")).get("games")
    except (OSError, ValueError, AttributeError):
        return {}
    return games if isinstance(games, dict) else {}


def keys_for(maps: dict, page: object) -> dict:
    """The keys a phone's gamepad presses for the game at `page`, from PortMaster's port
    of it, as run.keys: each a button of the phone's gamepad and a key the console can
    press. {} when there is no map, or one that leaves the D-pad or A to the pad."""
    found = maps.get(page_key(page))
    keys = found.get("keys") if isinstance(found, dict) else None
    if not isinstance(keys, dict):
        return {}
    keys = {button: key for button, key in keys.items()
            if button in catalogue.PAD_BUTTONS and key in catalogue.KEY_NAMES}
    return keys if all(button in keys for button in KEYS_NEEDED) else {}
