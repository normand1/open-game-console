"""A GOG installer sent from a computer (portal.py): what game it is, what would run it
here, and putting it in. Nobody signs in to GOG for it: the player downloaded the
installer from gog.com themselves, and the console only unpacks it.

It goes in as one of the GOG source's own games does (../backend/gog.py, install_file):
on the console's ScummVM or DOSBox, or a Linux build through Box64, with the same menu
entry, ~/games/gog-<id>. So Get Games lists it under GOG's Installed where that source
is on, and either place removes it.

What is learned of an installer, without unpacking it:

    its game    a Windows installer says GOG's number for it (innoextract
                --gog-game-id); a Linux one holds goggame-<number>.info and a
                gameinfo file with its name
    its route   what would run it: "dosbox" or "scummvm" when the installer holds that
                program (GOG packs its own, for PCs: the console starts its own in its
                place), else "linux" for a Linux installer. A Windows installer with
                neither is a Windows game, which nothing here runs.

GOG's public pages give the game's name, its box and its tags (which choose a touchpad
or a gamepad for phones) when the console is online; nothing is asked of them that
needs an account. Without them the name is the file's.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Callable

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "backend"))

NOT_FOR_HERE = ("It is a Windows game. The console plays the DOS and adventure classics GOG packs with DOSBox "
                "or ScummVM, and GOG's Linux games.")
LISTED_MOST = 4 * 1024 * 1024  # of innoextract's list of an installer's files


class NotForHere(Exception):
    """An installer the console cannot put in, in words for the computer's screen."""


def name_from_file(name: str) -> str:
    """A game's name from its installer's: "setup_tyrian_2000_3.0_(28045).exe" and
    "tyrian_2000_en_3_0_20270.sh" are both "Tyrian 2000"."""
    stem = Path(name).stem
    stem = re.sub(r"^setup_", "", stem, flags=re.I)
    stem = re.sub(r"_\(\d+\)$", "", stem)             # GOG's build number
    stem = re.sub(r"_(en|de|fr|es|it|pl|ru)(_.*)?$", "", stem, flags=re.I)  # a Linux installer's language, then its version
    stem = re.sub(r"_v?\d+(\.\d+)+[A-Za-z0-9.]*$", "", stem)  # a version: _3.0, _1.2.3b
    words = [word for word in re.split(r"[_\s]+", stem) if word]
    return " ".join(word if any(c.isupper() for c in word) else word.capitalize() for word in words)[:80] or "A GOG game"


def _route_in(names: str) -> str:
    """"dosbox" or "scummvm" when a list of an installer's files holds that program."""
    lowered = names.lower().replace("\\", "/")
    if re.search(r"(^|[/\"\s])dosbox[^/\n]*/|dosbox[^/\n]*\.conf", lowered):
        return "dosbox"
    if re.search(r"(^|[/\"\s])scummvm[^/\n]*/|scummvm[^/\n]*\.(exe|ini)", lowered):
        return "scummvm"
    return ""


def look_linux(installer: Path) -> dict:
    """{"product", "title", "route"} of a Linux installer, from the zip on its end."""
    try:
        with zipfile.ZipFile(installer) as archive:
            names = [n for n in archive.namelist() if n.startswith("data/noarch/")]
            title, product = "", 0
            if "data/noarch/gameinfo" in names:
                lines = archive.read("data/noarch/gameinfo").decode("utf-8", "replace").splitlines()
                title = lines[0].strip()[:80] if lines else ""
            for name in sorted(names, key=len):
                found = re.search(r"/goggame-(\d+)\.info$", name)
                if found:
                    product = int(found[1])
                    if not title:
                        try:
                            title = str(json.loads(archive.read(name)).get("name") or "")[:80]
                        except (ValueError, AttributeError):
                            pass
                    break
    except (OSError, zipfile.BadZipFile) as error:
        raise NotForHere("It is not one of GOG's Linux installers.") from error
    inside = "\n".join(name[len("data/noarch/"):] for name in names)
    return {"product": product, "title": title, "route": _route_in(inside) or "linux"}


def look_windows(installer: Path, innoextract: str) -> dict:
    """{"product", "title", "route"} of a Windows installer, as innoextract reads it.
    "route" is "" for a game with neither DOSBox nor ScummVM in it."""
    if not innoextract:
        raise NotForHere("This console cannot unpack GOG's Windows installers yet (innoextract).")

    def ask(*words: str) -> subprocess.CompletedProcess:
        try:
            return subprocess.run([innoextract, *words, str(installer)], capture_output=True, text=True,
                                  errors="replace", timeout=300, cwd=installer.parent)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise NotForHere(f"innoextract could not read the installer: {error}") from error

    said = ask("--gog-game-id")
    if said.returncode != 0:
        raise NotForHere("It is not an installer the console can unpack. GOG's own (setup_....exe, with any "
                         ".bin parts beside it) are what it takes.")
    found = re.search(r"\b(\d{6,})\b", said.stdout)
    listed = ask("--list", "--gog")
    return {"product": int(found[1]) if found else 0, "title": "",
            "route": _route_in(listed.stdout[:LISTED_MOST]) if listed.returncode == 0 else ""}


def put_in(installer: Path, name: str, system: str, *, make_gog: Callable[[], object],
           step: Callable[[str], None] = lambda words: None) -> dict:
    """Puts the game of a GOG installer in the menu. `installer` is the .sh, or the
    .exe with its parts beside it; `name` what it was sent as; `system` "linux" or
    "windows". `make_gog` makes the GOG source (gog.Gog), opened here without asking
    GOG for anything of an account's. Returns {"entry", "title", "game", "route"}.

    Raises NotForHere, in words for the computer's screen."""
    import gog  # here, so that a console sent only ROMs never loads the store's sources

    source = make_gog()
    source.open(ask=False)
    try:
        step("Looking at the installer")
        about = look_linux(installer) if system == "linux" else look_windows(installer, source.programs.get("innoextract", ""))
        product, title, route = about["product"], about["title"], about["route"]
        # What GOG says of the game in public: how it packs it, when the files did not
        # say, and its name. A console that is offline goes by the files alone.
        said = source._packaging(product) if product else None
        if not route and said:
            route = "dosbox" if said.get("dosbox") else "scummvm" if said.get("scummvm") else ""
        if not route:
            raise NotForHere(NOT_FOR_HERE)
        if route in ("dosbox", "scummvm") and not source.programs.get(route):
            raise NotForHere(f"It needs {gog.NAMES[route]}, which this console does not have yet.")
        if not title and product:
            try:
                listed = source._get(f"{source.api}/products?ids={product}")
                title = str(listed[0].get("title") or "")[:80]
            except (OSError, ValueError, AttributeError, IndexError, KeyError, TypeError):
                title = ""
        title = title or name_from_file(name)
        step("Unpacking")
        try:
            game = source.install_file(installer, route, title, product)
        except gog.Refused as refusal:
            raise NotForHere(str(refusal)) from refusal
        return {"entry": gog.PREFIX + game, "title": title, "game": game, "route": route}
    finally:
        source.close()


def take_out(game: str, *, make_gog: Callable[[], object]) -> None:
    """Removes a GOG game that was sent: its menu entry and its files."""
    source = make_gog()
    source.open(ask=False)
    try:
        source._remove(game)
    finally:
        source.close()


def programs_missing(make_gog: Callable[[], object]) -> list[str]:
    """The programs a sent GOG installer may need that this console lacks: ScummVM,
    DOSBox, innoextract."""
    source = make_gog()
    found = source._find_programs()
    return [name for name in ("scummvm", "dosbox", "innoextract") if not found.get(name)]


def size_of(folder: Path) -> int:
    total = 0
    try:
        for file in folder.rglob("*"):
            if file.is_file() and not file.is_symlink():
                total += file.stat().st_size
    except OSError:
        pass
    return total
