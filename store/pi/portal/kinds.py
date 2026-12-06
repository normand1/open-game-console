"""What the files a computer sent are (portal.py): each becomes one thing to put in,
or a file the console has no use for, with the reason in words for that computer.

    a ROM            by its ending (roms.py), alone or inside a zip, with a picture of
                     the same name as its cover
    a GOG installer  a Windows one (an .exe, with the .bin parts sent beside it) or a
                     Linux one (a .sh with a zip on its end, as GOG makes them)
    a console game   a folder or a zip with a game.json at its top: what a USB stick
                     holds in console-games (menu/README.md, "Add a game")

sort_out() looks at names and at a file's first bytes, and into a zip's list of what
it holds. It unpacks nothing and runs nothing.
"""
from __future__ import annotations

import re
import zipfile
from pathlib import Path, PurePosixPath

import roms

# Packed ways a computer may send a game in that the console does not open.
PACKED = (".7z", ".rar", ".tar", ".gz", ".xz", ".bz2", ".dmg", ".iso")
PART = re.compile(r"^(?P<stem>.+)-\d+\.bin$", re.I)  # a Windows installer's further parts
MOST_IN_A_ZIP = 2000


def _head(file: Path) -> bytes:
    try:
        with open(file, "rb") as handle:
            return handle.read(roms.HEAD)
    except OSError:
        return b""


def gog_linux(file: Path) -> bool:
    """Whether a .sh is one of GOG's Linux installers: a script with a zip on its end
    that holds the game in data/noarch."""
    try:
        with zipfile.ZipFile(file) as archive:
            return any(name.startswith("data/noarch/") for name in archive.namelist()[:MOST_IN_A_ZIP])
    except (OSError, zipfile.BadZipFile):
        return False


def _zip(file: Path, name: str) -> list[dict]:
    """What a zip is: a console game, or the ROMs in it."""
    try:
        with zipfile.ZipFile(file) as archive:
            members = [m for m in archive.infolist()[:MOST_IN_A_ZIP] if not m.is_dir()]
            names = [m.filename for m in members]
            tops = {PurePosixPath(n).parts[0] for n in names if PurePosixPath(n).parts}
            # A game: game.json at the top, or at the top of the one folder it holds.
            for inside in [""] + ([tops.pop() + "/"] if len(tops) == 1 else []):
                if inside + "game.json" in names:
                    return [{"kind": "game", "name": name, "files": [name], "zip": name, "inside": inside}]
            found = []
            for member in members:
                short = PurePosixPath(member.filename).name
                if short.startswith(".") or "__MACOSX" in member.filename:
                    continue
                ending = Path(short).suffix.lower()
                head = b""
                if ending in roms.UNSURE:
                    with archive.open(member) as handle:
                        head = handle.read(roms.HEAD)
                system = roms.system_of(short, head)
                if system:
                    found.append({"kind": "rom", "name": short, "files": [name], "zip": name,
                                  "member": member.filename, "system": system})
    except (OSError, zipfile.BadZipFile):
        return [{"kind": "unknown", "name": name, "files": [name], "why": f"{name} is not a zip the console can open."}]
    if found:
        return found
    return [{"kind": "unknown", "name": name, "files": [name],
             "why": f"{name} holds no game the console knows: no ROM, and no game.json at its top."}]


def sort_out(folder: Path, names: list[str]) -> list[dict]:
    """The things to put in from a batch: `names` are its files, as paths inside
    `folder` with forward slashes. Each item is {"kind", "name", "files": the batch's
    files it is made of, ...}; one of kind "unknown" carries "why"."""
    items: list[dict] = []
    left = sorted(names)
    taken: set[str] = set()

    def take(*files: str) -> None:
        taken.update(files)

    # A folder with a game.json at its top is a console game, whatever else it holds.
    tops: dict[str, list[str]] = {}
    for name in left:
        parts = PurePosixPath(name).parts
        if len(parts) > 1:
            tops.setdefault(parts[0], []).append(name)
    for top, inside in sorted(tops.items()):
        if f"{top}/game.json" in inside:
            items.append({"kind": "game", "name": top, "files": inside, "folder": top})
            take(*inside)

    by_lower = {name.lower(): name for name in left}
    for name in left:
        if name in taken:
            continue
        ending = Path(name).suffix.lower()
        if ending == ".exe":
            # Its further parts are beside it: setup_x.exe, setup_x-1.bin, setup_x-2.bin.
            stem = name[:-len(ending)].lower()
            parts = sorted(other for other in left if other not in taken and PART.match(other)
                           and PART.match(other)["stem"].lower() == stem)
            items.append({"kind": "gog", "name": PurePosixPath(name).name, "files": [name] + parts, "os": "windows"})
            take(name, *parts)
        elif ending == ".sh":
            if gog_linux(folder / name):
                items.append({"kind": "gog", "name": PurePosixPath(name).name, "files": [name], "os": "linux"})
            else:
                items.append({"kind": "unknown", "name": PurePosixPath(name).name, "files": [name],
                              "why": f"{PurePosixPath(name).name} is a script, and not one of GOG's Linux installers."})
            take(name)

    for name in left:
        if name in taken:
            continue
        short = PurePosixPath(name).name
        ending = Path(name).suffix.lower()
        if short.startswith("."):  # a computer's own notes about a folder (.DS_Store)
            take(name)
            continue
        if ending == ".zip":
            items.extend(_zip(folder / name, name))
            take(name)
            continue
        system = roms.system_of(short, _head(folder / name) if ending in roms.UNSURE else b"")
        if system:
            item = {"kind": "rom", "name": short, "files": [name], "system": system}
            # A picture sent with it under the same name is its cover.
            for cover in roms.COVERS:
                picture = by_lower.get(name[:-len(ending)].lower() + cover)
                if picture and picture not in taken:
                    item["cover"] = picture
                    item["files"].append(picture)
                    take(picture)
                    break
            items.append(item)
            take(name)

    for name in left:
        if name in taken:
            continue
        short = PurePosixPath(name).name
        ending = Path(name).suffix.lower()
        if PART.match(short):
            why = f"{short} is part of a GOG installer. Send it together with the installer's .exe."
        elif ending == ".bin":
            why = f"The console cannot tell what {short} is. A Genesis game is known by its first lines; other consoles' are not played here yet."
        elif ending in PACKED:
            why = f"The console does not open {ending} files. Unpack {short} on the computer and send what is inside."
        elif ending in roms.COVERS:
            why = f"{short} is a picture with no game of the same name beside it."
        else:
            why = f"The console does not know what {short} is."
        items.append({"kind": "unknown", "name": short, "files": [name], "why": why})
    return items
