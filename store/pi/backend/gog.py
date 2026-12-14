"""Get Games' GOG source: the player's own games from GOG.com, downloaded under their
account when they ask, and started with what runs each one here.

It is off unless ~/store/config.json says "gog": true (main.py). GOG has no sign-in for
other launchers, so this one signs in as GOG Galaxy does, with Galaxy's own client ID,
as Heroic, Lutris and Minigalaxy do. GOG's User Agreement (11.1(e)) forbids programs
that do that without its leave, so a console's owner turns it on knowing it, and
config.json's "gog_client_id" and "gog_client_secret" take over if GOG gives the
console a client of its own (backlog TASK-54 has the findings).

Signing in. GOG sends the player back to a page of its own with the code in the
address, and shows nothing else, so the player copies the address it lands on and
pastes it into the console's page. The console swaps the code for tokens (an hour's
access, and a refresh token) and keeps them in ~/store/gog/auth.json, which the page
never reads back.

What it lists. The account's games (embed.gog.com's own list), each with its
installers (api.gog.com, which needs no sign-in) and whether GOG packages it with
DOSBox or ScummVM (api.gog.com/v2/games). Each is sorted by what would run it here:

  - ScummVM: an adventure game ScummVM plays, on the console's own ScummVM.
  - DOSBox: a DOS game, on the console's own DOSBox, with GOG's own settings for it.
  - Linux: a Linux build, through Box64 (GOG's are all for PCs), as itch.io's untested
    games are.
  - anything else (Windows and Mac only) is listed, saying why it cannot be installed.

A DOSBox or ScummVM game comes from its Linux installer if it has one, else from its
Windows one, which innoextract unpacks. What the account holds is kept in
~/store/gog/library.json, so the list is there at once and with no network.

Installing. Each file of the installer is downloaded from the address GOG signs for
it, resumed where a try was cut off, and checked against the size and MD5 GOG gives.
A Linux installer is a shell script with a zip on its end: its data/noarch folder is
the game. A Windows one is unpacked by innoextract. The game goes in
~/store/gog/games/<id>, and its menu entry in ~/games/gog-<id>.
"""
from __future__ import annotations

import concurrent.futures
import hashlib
import http.client
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ElementTree
import zipfile
from collections import deque
from pathlib import Path, PurePosixPath
from typing import Callable, Optional

import catalogue
import entries
import untested
from store import COVER_KINDS, KEEP_FREE, MAX_COVER, ROOM_PER_BYTE, Refused, _amount

AUTH = "https://auth.gog.com"
EMBED = "https://embed.gog.com"
API = "https://api.gog.com"
# GOG Galaxy's own client, which every other GOG launcher uses too (see above).
CLIENT_ID = "46899977096215655"
CLIENT_SECRET = "9d85c43b1482497dbbce61f6e4aa173a433796eeae2ca8c5f6129f2dc4de46d9"
# The only page GOG sends Galaxy's sign-in back to. It shows nothing: the code is in its
# address.
REDIRECT = "https://embed.gog.com/on_login_success?origin=client"
PREFIX = "gog-"
AGENT = "open-game-console-store"
MAX_JSON = 16 * 1024 * 1024
CHUNK = 256 * 1024
TRIES = 3
OWNED_MOST = 2000
PER_ASK = 50              # games in one ask of api.gog.com/products
ASKING_AT_ONCE = 4        # asks of api.gog.com/v2/games at once
STALE = 30 * 24 * 3600    # a game's details are asked for again after a month
AGAIN = 15                # the account's games are asked for at most this often (seconds)
LANGUAGES = ("en",)       # the installer's language, the first of these GOG has
STEPS = ("Waiting", "Downloading", "Unpacking", "Adding it to the menu", "Removing")
UNSTOPPABLE = ("Adding it to the menu", "Removing")
NAMES = {"scummvm": "ScummVM", "dosbox": "DOSBox", "innoextract": "innoextract"}

# A game played with a mouse gets the console's touchpad for phones ("mouse" in its
# menu entry's "input": menu/pi/pad_host.py), and any other its gamepad. ScummVM's games
# always do. Others by GOG's tags for them: these always, ...
POINTER_TAGS = {"pointandclick", "strategy", "rts", "realtime", "turnbased", "4x", "grandstrategy", "citybuilder",
                "managerial", "management", "tactical", "wargame", "card", "board", "visualnovel"}
# ... these when it is no action game too ...
POINTER_LIKELY = {"adventure", "rpg", "roleplaying", "simulation", "economic", "puzzle", "detective", "investigation"}
ACTION_TAGS = {"action", "shooter", "arcade", "platformer", "racing", "fighting", "sports", "shmup", "beatemup",
               "fps", "hackandslash", "runandgun", "bullethell"}
# ... and a Linux build that GOG says plays with a controller does not.
TOUCHPAD = "Touchpad: drag to point, tap to click. Not tested on this console."
# What a menu entry says of how each kind of game is played from a phone: the line under
# its card in the menu, one line beside the pictures of the ways it is played. The
# longer ones first written here were twice the card's width, and the menu showed
# only their middles (measured in its font on wizardbox, 2026-11-29).
CONTROLS = {
    "scummvm": TOUCHPAD,  # its games are all played with a mouse
    "dosbox": "A Ctrl, B Alt, X Space, Y Shift; the Keyboard types numbers. Not tested here.",
    "linux": "Not tested on this console: phones are controllers in it, or a touchpad.",
}
# A DOS game reads a keyboard: which key each button of a phone's gamepad presses. The
# keys most DOS games of GOG's use: Ctrl to fire, Alt to jump or strafe, Space to use,
# Shift to run, Enter and Esc for their menus.
DOS_KEYS = {"dup": "up", "ddown": "down", "dleft": "left", "dright": "right", "a": "ctrl", "b": "alt",
            "x": "space", "y": "shift", "start": "enter", "select": "esc"}
# ScummVM's first settings on this console, added to its settings file where it lacks
# them, and then the player's: the whole screen, and the pointer on the D-pad. A phone's gamepad has no sticks, where
# ScummVM puts its pointer, and a game's own keymap takes the D-pad first, so it is
# let go there.
SCUMMVM_SEED = """\
[scummvm]
fullscreen=true
stretch_mode=fit
aspect_ratio=true
filtering=true

[keymapper]
keymap_global_VMOUSEUP=JOY_UP JOY_LEFT_STICK_Y-
keymap_global_VMOUSEDOWN=JOY_DOWN JOY_LEFT_STICK_Y+
keymap_global_VMOUSELEFT=JOY_LEFT JOY_LEFT_STICK_X-
keymap_global_VMOUSERIGHT=JOY_RIGHT JOY_LEFT_STICK_X+
keymap_engine-default_UP=
keymap_engine-default_DOWN=
keymap_engine-default_LEFT=
keymap_engine-default_RIGHT=
"""
# How DOSBox puts a DOS game on the TV, for GOG's and the Internet Archive's: the DOS
# picture as it is (scaler=none), each pixel made bigger by OpenGL, to the nearest
# (openglnb). DOSBox's own 2x scaler, on unless told, took a fifth of a game's frames
# where the processor was short: Wolfenstein 3D's largest view, turning, with DOSBox
# held to 30% of a Pi 5's core, drew 47.7 frames a second with it and 59.2 without
# (wizardbox, 2026-11-30). OpenGL's smoothing of the undoubled picture blurred it.
SCREEN = {"output": "openglnb", "scaler": "none"}
# DOSBox's settings on this console, read after GOG's: the TV's whole screen, and no
# joystick (archive.py's SETTINGS has why: phones and controllers press keys).
DOSBOX_SCREEN = f"""\
# Written by the console's store: read after GOG's own settings for the game.
[sdl]
fullscreen=true
fullresolution=desktop
output={SCREEN["output"]}

[render]
aspect=true
scaler={SCREEN["scaler"]}

[joystick]
joysticktype=none
"""
DOSBOX_CONF = re.compile(r"^dosbox_?[A-Za-z0-9]+(_single)?\.conf$", re.I)
MOUNT = re.compile(r"^(\s*@?\s*)(mount|imgmount)(\s+)(.*)$", re.I)


class SignedOut(Refused):
    """GOG no longer takes this console's sign-in."""


# ------------------------------------------------------------------- small parts

def code_from(text: str) -> str:
    """The sign-in code in what the player pasted: the address GOG landed on, or the
    code alone. "" when there is none."""
    text = text.strip()
    found = re.search(r"[?&]code=([A-Za-z0-9_\-.~]+)", text)
    if found:
        return found.group(1)
    return text if re.fullmatch(r"[A-Za-z0-9_\-.~]{20,}", text) else ""


def _words(text: str) -> list[str]:
    """A Windows command line in words: double quotes group, a backslash is a backslash."""
    out, word, quoted, had = [], "", False, False
    for ch in text:
        if ch == '"':
            quoted, had = not quoted, True
        elif ch.isspace() and not quoted:
            if word or had:
                out.append(word)
            word, had = "", False
        else:
            word += ch
    if word or had:
        out.append(word)
    return out


def _quoted(word: str) -> str:
    return f'"{word}"' if not word or any(c.isspace() for c in word) else word


def find_case(start: Path, path: str) -> str:
    """`path` (relative to `start`, either slash) as the files are named: a Windows
    installer's settings name its files in any case. As given where nothing matches."""
    parts = [part for part in path.replace("\\", "/").split("/") if part not in ("", ".")]
    here, out = start, []
    for part in parts:
        if part == "..":
            here, out = here.parent, out + [".."]
            continue
        # From the folder's own list, not by asking for the name: a disk that ignores case
        # (a Mac's) would say any spelling is there.
        try:
            names = [child.name for child in here.iterdir()]
        except OSError:
            names = []
        match = part if part in names else next((name for name in names if name.lower() == part.lower()), None)
        if match is None:
            return "/".join(out + parts[len(out):]) if out else path.replace("\\", "/")
        here, out = here / match, out + [match]
    return "/".join(out) or "."


def fix_mount(line: str, start: Path) -> str:
    """A `mount` or `imgmount` line of GOG's DOSBox settings, with its folders and disc
    images as this console names them: forward slashes, and each file's own case. The
    folders are DOSBox's own working folder's (`start`). Other lines are left as they
    are: a path inside DOS keeps its backslashes."""
    found = MOUNT.match(line)
    if not found:
        return line
    lead, command, gap, rest = found.groups()
    words = _words(rest)
    if not words or words[0].startswith("-"):
        return line  # mount -u C and the like
    drive, paths, options = words[0], [], []
    for word in words[1:]:
        if options or word.startswith("-"):
            options.append(word)
        else:
            paths.append(find_case(start, word))
            if command.lower() == "imgmount":
                fix_cue(start / paths[-1])
    return lead + command + gap + " ".join([drive] + [f'"{p}"' for p in paths] + [_quoted(o) for o in options])


def fix_cue(file: Path) -> None:
    """A CD's cue sheet with its tracks' files as this console names them, in place: GOG
    wrote it for Windows, where case and the slash's way do not matter. GOG names some
    .ins (one names FILE "music\\track_01.ogg", in MUSIC). A disc
    image that is no cue sheet is left alone."""
    try:
        if not file.is_file() or file.stat().st_size > 64 * 1024:
            return
        text = file.read_bytes().decode("latin-1")
    except OSError:
        return
    if "\0" in text or not re.search(r"^\s*FILE\s", text, re.I | re.M):
        return
    out, changed = [], False
    for line in text.splitlines():
        found = re.match(r'^(\s*FILE\s+)"?([^"]+?)"?(\s+[A-Za-z0-9]+\s*)$', line, re.I)
        if found:
            name = find_case(file.parent, found.group(2))
            changed = changed or name != found.group(2)
            line = f'{found.group(1)}"{name}"{found.group(3)}'
        out.append(line)
    if changed:
        file.write_text("\r\n".join(out) + "\r\n", encoding="latin-1")


def fix_conf(text: str, start: Path) -> str:
    """GOG's DOSBox settings with every mount line of its [autoexec] made this console's."""
    out, section = [], ""
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            section = stripped[1:-1].strip().lower()
        out.append(fix_mount(line, start) if section == "autoexec" else line)
    return "\n".join(out) + "\n"


def merge_ini(old: str, wanted: str) -> str:
    """`old` (an INI file's text) with each setting of `wanted` it lacks added to its
    section. A setting `old` has is the player's, and stays as it is."""
    def read(text: str) -> tuple[list[str], dict[str, list[str]]]:
        order, lines, section = [""], {"": []}, ""
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("[") and stripped.endswith("]"):
                section = stripped[1:-1].strip()
                if section not in lines:
                    order.append(section)
                    lines[section] = []
                continue
            lines[section].append(line)
        return order, lines

    order, lines = read(old)
    for section, extra in read(wanted)[1].items():
        have = {line.split("=", 1)[0].strip() for line in lines.get(section, []) if "=" in line}
        adding = [line for line in extra if "=" in line and line.split("=", 1)[0].strip() not in have]
        if not adding:
            continue
        if section not in lines:
            order.append(section)
            lines[section] = []
        while lines[section] and not lines[section][-1].strip():
            lines[section].pop()
        lines[section] += adding
    out = []
    for section in order:
        body = [line for line in lines[section]]
        if section:
            if out and out[-1].strip():
                out.append("")
            out.append(f"[{section}]")
        out += body
    return "\n".join(out).strip("\n") + "\n"


def skip_launcher(text: str) -> str:
    """GOG's DOSBox settings with its launcher's menu passed by: many of its DOS games
    start on a menu of its own that waits for a number key (`choice /c12345`), which a
    phone's gamepad has not. Its first entry is the game (`if errorlevel 1 goto game`):
    the first `choice` of [autoexec] becomes a jump there."""
    lines = text.split("\n")
    section = ""
    for number, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            section = stripped[1:-1].strip().lower()
            continue
        if section != "autoexec" or not re.match(r"choice\b", stripped, re.I):
            continue
        for later in lines[number + 1:number + 16]:
            found = re.match(r"\s*if\s+errorlevel\s+1\s+goto\s+(\S+)", later, re.I)
            if found:
                lines[number] = line[:len(line) - len(line.lstrip())] + f"goto {found.group(1)}"
                return "\n".join(lines)
        return text
    return text


def scummvm_games(text: str) -> list[tuple[str, str]]:
    """The games in what `scummvm --detect` printed: (game id, folder) each. Its table's
    columns are as wide as the dashes under its heading."""
    lines = text.splitlines()
    rule = next((n for n, line in enumerate(lines) if re.fullmatch(r"-+( -+)+\s*", line)), None)
    if rule is None:
        return []
    starts = [m.start() for m in re.finditer(r"-+", lines[rule])]
    found = []
    for line in lines[rule + 1:]:
        if not line.strip() or len(starts) < 2:
            continue
        game = line[:starts[1]].strip()
        folder = line[starts[-1]:].strip()
        if game and folder and re.fullmatch(r"[a-z0-9_-]+(:[a-z0-9_-]+)?", game):
            found.append((game, folder))
    return found


def _slug(slug: str, product: int, taken: set) -> str:
    words = re.sub(r"[^a-z0-9-]+", "-", slug.lower().replace("_", "-")).strip("-")[:50]
    if not catalogue.GAME_ID.match(words):
        words = f"game-{product}"
    return words if words not in taken else f"{words}-{product}"


def _text(html: object, most: int = 400) -> str:
    """Words from GOG's HTML, without its tags."""
    words = re.sub(r"<[^>]+>", " ", str(html or ""))
    for named, plain in (("&amp;", "&"), ("&quot;", '"'), ("&#39;", "'"), ("&lt;", "<"), ("&gt;", ">"), ("&nbsp;", " ")):
        words = words.replace(named, plain)
    return re.sub(r"\s+([.,;:!?])", r"\1", " ".join(words.split()))[:most]


def _https(address: object) -> str:
    text = str(address or "")
    if text.startswith("//"):
        text = "https:" + text
    return text if text.startswith("https://") and not any(c in text for c in "\"'<> ") else ""


def _file_name(address: str, fallback: str) -> str:
    """The installer file's name, from the address GOG sends it from: a Windows
    installer's parts must keep their names to be found beside it."""
    name = urllib.parse.unquote(urllib.parse.urlsplit(address).path.rsplit("/", 1)[-1])
    name = re.sub(r"[^A-Za-z0-9._()+-]", "_", name)[:120].lstrip(".")
    return name or fallback


def _link_inside(parts: tuple, link: str) -> bool:
    """Whether a link at `parts` (inside the game's folder) to `link` stays inside it."""
    if not link or link.startswith("/") or "\\" in link:
        return False
    stack = list(parts[:-1])
    for part in PurePosixPath(link).parts:
        if part == "..":
            if not stack:
                return False
            stack.pop()
        elif part != ".":
            stack.append(part)
    return True


# ------------------------------------------------------------------------ the source

class Gog:
    """The GOG source of Get Games (hub.py has what a source is)."""

    id = "gog"
    title = "GOG"
    about = "Your own games from GOG.com: DOS and adventure classics, and Linux games."
    # What turning it on means, said on the phone before it is (hub.Offer): it is off
    # on a console until its owner says otherwise (store/README.md, "GOG").
    terms = [
        "GOG has no sign-in for other launchers, so the console signs in the way GOG's own "
        "launcher, GOG Galaxy, does. GOG's User Agreement (11.1(e)) does not allow that "
        "without GOG's leave, and breaking it can cost the account that signed in.",
        "It is your account, and your choice. Turning it on fetches ScummVM, DOSBox and "
        "innoextract, which takes a few minutes.",
    ]

    def __init__(self, *, home: Path, games_dir: Path, log: Callable[[str], None] = print,
                 hardware: Optional[dict] = None, keep_free: int = KEEP_FREE,
                 free_space: Optional[Callable[[], int]] = None, card: Optional[threading.Lock] = None,
                 console: str = "open game console", address: str = "",
                 client_id: str = CLIENT_ID, client_secret: str = CLIENT_SECRET,
                 auth: str = AUTH, embed: str = EMBED, api: str = API, downloads: tuple[str, ...] = ("https://",),
                 images: tuple[str, ...] = ("https://",), programs: Optional[dict] = None) -> None:
        self.home = home
        self.games_dir = games_dir
        self.root = home / "gog"
        self.games_root = self.root / "games"
        self.downloads_dir = self.root / "downloads"
        self.staging = self.root / "staging"
        self.auth_file = self.root / "auth.json"
        self.library_file = self.root / "library.json"
        self.covers = home / "covers"
        self.logs = home / "logs"
        self.runtimes = home / "runtimes"
        self.log = log
        self.hardware = hardware
        self.keep_free = keep_free
        self.free_space = free_space or (lambda: shutil.disk_usage(self.root).free)
        self.card = card or threading.Lock()
        self.console = console
        self.address = address
        self.client = (client_id, client_secret)
        self.auth, self.embed, self.api = auth.rstrip("/"), embed.rstrip("/"), api.rstrip("/")
        self.allowed = downloads
        self.images = images
        self._given_programs = programs

        self._lock = threading.RLock()
        self._token_lock = threading.Lock()
        self._rev = 0
        self._token: Optional[dict] = None
        self._account: Optional[dict] = None
        self._offline = False
        self._notice = ""
        self._products: dict[int, dict] = {}   # product -> what GOG says of it
        self._owned: list[int] = []             # the account's products, by title
        self._ids: dict[str, int] = {}          # game id -> product
        self._asking = False
        self._asked_at = 0.0
        self._installed: dict[str, dict] = {}   # game id -> its menu entry's "store" note
        self._status: dict[str, dict] = {}
        self._section = ""
        self._jobs: deque[tuple[str, str]] = deque()
        self._wake = threading.Condition(self._lock)
        self._cancelled: set[str] = set()
        self._closing = False
        self._cover_locks: dict[str, threading.Lock] = {}
        self._cover_missing: set[str] = set()
        self.programs: dict[str, str] = {}

    # ---------------------------------------------------------------- opening

    def open(self, loaded: Optional[tuple[list[dict], str]] = None, ask: bool = True) -> None:
        """`ask`: ask GOG for the account's games. Off for a tool beside a running store,
        which would otherwise refresh the sign-in under it: GOG gives a new refresh
        token each time, and the store's would be spent."""
        for folder in (self.games_root, self.downloads_dir, self.covers, self.logs):
            folder.mkdir(parents=True, exist_ok=True)
        self.programs = self._find_programs()
        self.log("gog: " + ", ".join(f"{NAMES[n]} {'at ' + p if p else 'missing'}" for n, p in self.programs.items()))
        with self._lock:
            self._token = self._read_json(self.auth_file)
            if self._token and not self._token.get("refresh_token"):
                self._token = None
            if self._token:
                self._account = {"name": str(self._token.get("name") or "GOG")}
            self._read_library()
            self._installed = self._ours()
            for game_id, noted in self._installed.items():
                self._status[game_id] = {"state": "installed", "step": "", "progress": None, "error": ""}
                product = noted.get("product")
                if isinstance(product, int) and game_id not in self._ids:
                    self._ids[game_id] = product
        threading.Thread(target=self._work, daemon=True).start()
        if self._token and ask:
            self._ask_library()

    def close(self) -> None:
        with self._lock:
            self._closing = True
            self._wake.notify_all()

    def _find_programs(self) -> dict[str, str]:
        if self._given_programs is not None:
            return {name: str(self._given_programs.get(name) or "") for name in NAMES}
        # Debian puts ScummVM in /usr/games, which a program the menu starts has not on
        # its PATH (seen on wizardbox: "ScummVM missing" from the menu, found over SSH).
        path = os.pathsep.join([os.environ.get("PATH") or "/usr/bin:/bin", "/usr/games", "/usr/local/games"])
        found = {"scummvm": shutil.which("scummvm", path=path) or "", "dosbox": shutil.which("dosbox", path=path) or ""}
        # innoextract: the console's own (setup-runtimes.sh), newer than Debian's, else Debian's.
        try:
            own = sorted(p / "innoextract" for p in self.runtimes.iterdir()
                         if p.name.startswith("innoextract-") and (p / "innoextract").is_file())
        except OSError:
            own = []
        found["innoextract"] = str(own[-1]) if own else shutil.which("innoextract") or ""
        return found

    def _read_json(self, file: Path) -> Optional[dict]:
        try:
            data = json.loads(file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return data if isinstance(data, dict) else None

    def _write_json(self, file: Path, data: dict, private: bool = False) -> None:
        part = file.with_name(file.name + ".part")
        part.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
        if private:
            part.chmod(0o600)
        os.replace(part, file)  # whole, or not at all

    def _read_library(self) -> None:
        """The account's games as fetched last. Call with the lock held."""
        data = self._read_json(self.library_file) if self._token else None
        if not data:
            return
        products = data.get("products") or {}
        for key, record in products.items():
            if isinstance(record, dict) and str(key).isdigit():
                self._products[int(key)] = record
        self._owned = [p for p in data.get("owned") or [] if isinstance(p, int) and p in self._products]
        self._name_games()

    def _name_games(self) -> None:
        """A game id for each product: its GOG name in the console's letters. Call with
        the lock held."""
        taken = set(self._installed)
        mine = {noted.get("product"): game_id for game_id, noted in self._installed.items()}
        self._ids = {game_id: product for product, game_id in mine.items() if isinstance(product, int)}
        for product in sorted(self._products):
            if product in mine:
                game_id = mine[product]
            else:
                game_id = _slug(self._products[product].get("slug") or "", product, taken)
            taken.add(game_id)
            self._ids[game_id] = product
            self._products[product]["id"] = game_id
            self._status.setdefault(game_id, self._fresh())

    def _fresh(self) -> dict:
        return {"state": "get", "step": "", "progress": None, "error": ""}

    def _ours(self) -> dict[str, dict]:
        """The menu entries this source wrote: game id -> what its game.json noted."""
        found: dict[str, dict] = {}
        try:
            folders = [child for child in self.games_dir.iterdir() if child.name.startswith(PREFIX)]
        except OSError:
            return found
        for folder in folders:
            try:
                noted = json.loads((folder / "game.json").read_text(encoding="utf-8")).get("store")
            except (OSError, ValueError, AttributeError):
                continue
            if isinstance(noted, dict) and noted.get("source") == self.id and noted.get("id") == folder.name[len(PREFIX):]:
                found[noted["id"]] = noted
        return found

    # -------------------------------------------------------------- asking GOG

    def _get(self, url: str, *, signed: bool = False, raw: bool = False, most: int = MAX_JSON,
             timeout: float = 30) -> object:
        """GOG's answer to a GET, as JSON (or bytes). Signed in: once more with fresh
        tokens if GOG says the access token is spent."""
        for attempt in (1, 2):
            headers = {"User-Agent": AGENT}
            if signed:
                headers["Authorization"] = "Bearer " + self._access(renew=attempt == 2)
            request = urllib.request.Request(url, headers=headers)
            try:
                with urllib.request.urlopen(request, timeout=timeout) as answer:
                    body = answer.read(most + 1)
            except urllib.error.HTTPError as error:
                if signed and error.code == 401 and attempt == 1:
                    continue
                raise
            if len(body) > most:
                raise ValueError("GOG's answer is too big")
            return body if raw else json.loads(body)
        raise SignedOut("GOG no longer takes this console's sign-in. Sign in again.")

    def _token_call(self, params: dict) -> dict:
        query = urllib.parse.urlencode(dict({"client_id": self.client[0], "client_secret": self.client[1]}, **params))
        request = urllib.request.Request(f"{self.auth}/token?{query}", headers={"User-Agent": AGENT})
        with urllib.request.urlopen(request, timeout=30) as answer:
            data = json.loads(answer.read(64 * 1024))
        if not isinstance(data, dict) or not data.get("access_token") or not data.get("refresh_token"):
            raise ValueError("GOG's answer holds no tokens")
        return {"access_token": str(data["access_token"]), "refresh_token": str(data["refresh_token"]),
                "expires_at": time.time() + float(data.get("expires_in") or 3600),
                "user_id": str(data.get("user_id") or "")}

    def _access(self, renew: bool = False) -> str:
        """An access token that works now: refreshed when it is spent, or nearly."""
        with self._token_lock:
            token = self._token
            if not token:
                raise SignedOut("Sign in to GOG first.")
            if not renew and float(token.get("expires_at") or 0) - 120 > time.time():
                return token["access_token"]
            try:
                fresh = self._token_call({"grant_type": "refresh_token", "refresh_token": token["refresh_token"]})
            except urllib.error.HTTPError as error:
                if error.code in (400, 401, 403):
                    self.log(f"gog: GOG refused the refresh token ({error.code}): signed out")
                    self._forget()
                    raise SignedOut("GOG has signed this console out. Sign in again.") from error
                raise
            fresh["name"] = token.get("name") or ""
            self._token = fresh
            self._write_json(self.auth_file, fresh, private=True)
            return fresh["access_token"]

    def _forget(self) -> None:
        with self._lock:
            self._token = None
            self._account = None
            self._owned = []
            self._rev += 1
        self.auth_file.unlink(missing_ok=True)

    # --------------------------------------------------------------- signing in

    def signin_start(self) -> dict:
        query = urllib.parse.urlencode({"client_id": self.client[0], "redirect_uri": REDIRECT,
                                        "response_type": "code", "layout": "client2"})
        return {"url": f"{self.auth}/auth?{query}"}

    def signin_finish(self, *, code: str = "", key: str = "") -> dict:
        if "error=" in code and not code_from(code):
            raise Refused("GOG did not sign you in. Open GOG from here again.")
        found = code_from(code)
        if not found:
            raise Refused("Paste the whole address of the page GOG showed after you signed in.")
        try:
            token = self._token_call({"grant_type": "authorization_code", "code": found, "redirect_uri": REDIRECT})
        except urllib.error.HTTPError as error:
            self.log(f"gog: sign-in refused ({error.code})")
            raise Refused("GOG did not take that code. Codes work once, for a few minutes: "
                          "open GOG from here again.") from error
        except (OSError, ValueError) as error:
            self.log(f"gog: sign-in: {error!r}")
            raise Refused("Could not reach GOG to sign in.") from error
        with self._token_lock:
            self._token = token
        name = "GOG"
        try:
            user = self._get(f"{self.embed}/userData.json", signed=True)
            name = str((user or {}).get("username") or name)[:60]
        except (OSError, ValueError) as error:
            self.log(f"gog: who signed in: {error!r}")
        token["name"] = name
        self._write_json(self.auth_file, token, private=True)
        with self._lock:
            self._account = {"name": name}
            self._offline = False
            self._notice = ""
            self._rev += 1
        self.log("gog: signed in")
        self._ask_library(force=True)
        return {"ok": True, "account": {"name": name}}

    def signout(self) -> None:
        self._forget()
        with self._lock:
            for game_id in list(self._status):
                if game_id not in self._installed and self._status[game_id]["state"] == "get":
                    self._status.pop(game_id, None)
            self._products = {p: r for p, r in self._products.items() if r.get("id") in self._installed}
            self._ids = {g: p for g, p in self._ids.items() if g in self._installed}
            self._rev += 1
        self.library_file.unlink(missing_ok=True)
        self.log("gog: signed out")

    # ----------------------------------------------------------- the account's games

    def refresh_owned(self) -> bool:
        """A phone came back to the page: ask GOG again, at most every 15 seconds."""
        if not self._token:
            return False
        return self._ask_library()

    def _ask_library(self, force: bool = False) -> bool:
        with self._lock:
            if self._asking or (not force and time.monotonic() - self._asked_at < AGAIN):
                return False
            self._asking = True
            self._asked_at = time.monotonic()
            if not self._owned:
                self._notice = "Asking GOG for your games."
            self._rev += 1
        threading.Thread(target=self._fetch_library, daemon=True).start()
        return True

    def _fetch_library(self) -> None:
        try:
            owned, listed = self._fetch_owned()
            self._fetch_details(owned, listed)
            with self._lock:
                for product, record in listed.items():
                    old = self._products.get(product, {})
                    self._products[product] = dict(old, **record)
                self._owned = sorted(owned, key=lambda p: (str(self._products[p].get("title", "")).casefold(), p))
                self._name_games()
                self._offline = False
                self._notice = ""
                self._rev += 1
                keep = {str(p): self._products[p] for p in self._owned}
                data = {"format": 1, "owned": list(self._owned), "products": keep, "fetched": time.time()}
            self._write_json(self.library_file, data)
            runs = sum(1 for p in self._owned if not self._route(self._products[p])[2])
            self.log(f"gog: {len(self._owned)} games on the account, {runs} of them can be installed here")
        except SignedOut as error:
            with self._lock:
                self._notice = str(error)
                self._rev += 1
        except (OSError, ValueError, KeyError, TypeError) as error:
            self.log(f"gog: asking for the account's games: {error!r}")
            with self._lock:
                self._offline = True
                self._notice = ("Could not reach GOG. These are your games as fetched before."
                                if self._owned else "Could not ask GOG for your games.")
                self._rev += 1
        finally:
            with self._lock:
                self._asking = False
                self._rev += 1

    def _fetch_owned(self) -> tuple[list[int], dict[int, dict]]:
        """The account's games, from GOG's own list of them (a page at a time)."""
        owned: list[int] = []
        listed: dict[int, dict] = {}
        page, pages = 1, 1
        while page <= pages and len(owned) < OWNED_MOST:
            data = self._get(f"{self.embed}/account/getFilteredProducts?mediaType=1&sortBy=title&page={page}",
                             signed=True)
            pages = int(data.get("totalPages") or 1)
            for product in data.get("products") or []:
                if not isinstance(product, dict) or not isinstance(product.get("id"), int):
                    continue
                if product["id"] in listed:
                    continue
                slug = str(product.get("slug") or str(product.get("url") or "").rstrip("/").rsplit("/", 1)[-1])
                owned.append(product["id"])
                listed[product["id"]] = {"title": str(product.get("title") or "Untitled")[:120], "slug": slug,
                                         "tile": _https(product.get("image"))}
            page += 1
        return owned, listed

    def _fetch_details(self, owned: list[int], listed: dict[int, dict]) -> None:
        """For each game not asked about this month: its installers, and what GOG
        packages it with."""
        with self._lock:
            # A game asked about before its tags were kept is asked again (2026-11-26).
            known = {p: r for p, r in self._products.items() if time.time() - float(r.get("checked") or 0) < STALE
                     and "installers" in r and "tags" in r}
        wanted = [p for p in owned if p not in known]
        for start in range(0, len(wanted), PER_ASK):
            ids = ",".join(str(p) for p in wanted[start:start + PER_ASK])
            for product in self._get(f"{self.api}/products?ids={ids}&expand=downloads,description"):
                if isinstance(product, dict) and product.get("id") in listed:
                    listed[product["id"]].update(self._installers(product))
        with concurrent.futures.ThreadPoolExecutor(ASKING_AT_ONCE) as pool:
            for product, more in zip(wanted, pool.map(self._packaging, wanted)):
                if more is not None:  # asked again next time when GOG did not answer
                    listed[product].update(more, checked=time.time())
        for product in owned:
            if product in known:
                listed[product] = dict(known[product], **listed[product])

    def _installers(self, product: dict) -> dict:
        installers = []
        for one in (product.get("downloads") or {}).get("installers") or []:
            if not isinstance(one, dict) or one.get("os") not in ("linux", "windows", "mac"):
                continue
            files = [{"id": str(f.get("id") or ""), "size": int(f.get("size") or 0), "downlink": str(f.get("downlink") or "")}
                     for f in one.get("files") or [] if isinstance(f, dict) and f.get("downlink")]
            if files:
                installers.append({"os": one["os"], "language": str(one.get("language") or ""),
                                   "version": str(one.get("version") or "")[:60],
                                   "size": int(one.get("total_size") or sum(f["size"] for f in files)), "files": files})
        return {"installers": installers, "about": _text((product.get("description") or {}).get("lead")),
                "page": _https((product.get("links") or {}).get("product_card"))}

    def _packaging(self, product: int) -> Optional[dict]:
        """Whether GOG packages a game with DOSBox or ScummVM, who made it, and its box.
        None when GOG did not say."""
        try:
            data = self._get(f"{self.api}/v2/games/{product}?locale=en-US")
        except urllib.error.HTTPError as error:
            if error.code == 404:  # a game GOG no longer describes: nothing to learn
                return {}
            self.log(f"gog: details of {product}: {error!r}")
            return None
        except (OSError, ValueError) as error:
            self.log(f"gog: details of {product}: {error!r}")
            return None
        if not isinstance(data, dict):
            return None
        embedded = data.get("_embedded") or {}
        words = [str(data.get("additionalRequirements") or "")]
        for system in embedded.get("supportedOperatingSystems") or []:
            words += [str(r.get("description") or "") for r in system.get("systemRequirements") or [] if isinstance(r, dict)]
        tech = [str(t.get("slug") or t.get("name") or "") for t in data.get("technologies") or [] if isinstance(t, dict)]
        scummvm = "scummvm" in " ".join(words).lower().replace(" ", "") or any("scumm" in t.lower() for t in tech)
        box = str(((data.get("_links") or {}).get("boxArtImage") or {}).get("href") or "")
        if not box.startswith(self.images) or any(c in box for c in "\"'<> "):
            box = ""
        if box.endswith(".jpg"):
            box = box[:-4] + "_glx_vertical_cover.jpg"
        developers = [str(d.get("name")) for d in embedded.get("developers") or [] if isinstance(d, dict) and d.get("name")]
        tags = [str(t.get("slug") or "") for t in embedded.get("tags") or [] if isinstance(t, dict) and t.get("slug")]
        features = [str(f.get("id") or "") for f in embedded.get("features") or [] if isinstance(f, dict) and f.get("id")]
        return {"dosbox": bool(data.get("isUsingDosBox")), "scummvm": scummvm and not data.get("isUsingDosBox"),
                "author": ", ".join(developers[:2])[:80], "cover": box, "tags": tags[:20], "features": features[:20]}

    # ------------------------------------------------------------ what runs here

    def _pick(self, installers: list[dict], system: str) -> Optional[dict]:
        mine = [one for one in installers if one["os"] == system]
        for language in LANGUAGES:
            for one in mine:
                if one["language"] == language:
                    return one
        return mine[0] if mine else None

    def _route(self, record: dict) -> tuple[str, Optional[dict], str]:
        """What would run a game here, the installer to download for it, and why it
        cannot be installed ("" when it can)."""
        installers = record.get("installers")
        if installers is None:
            return "", None, "GOG has not said yet what downloads it has."
        engine = "dosbox" if record.get("dosbox") else "scummvm" if record.get("scummvm") else ""
        linux = self._pick(installers, "linux")
        if engine:
            chosen = linux or self._pick(installers, "windows")
            if chosen is None:
                return engine, None, "GOG has no download of it for Linux or Windows."
            if not self.programs.get(engine):
                return engine, None, f"It needs {NAMES[engine]}, which this console does not have yet."
            if chosen["os"] == "windows" and not self.programs.get("innoextract"):
                return engine, None, "This console cannot unpack GOG's Windows installers yet (innoextract)."
            return engine, chosen, ""
        if linux:
            if not any(p.name.startswith("box64-") for p in self._runtime_folders()):
                return "linux", None, "It is built for PCs, and this console has no Box64 to run it."
            return "linux", linux, ""
        if installers:
            return "", None, ("It has only Windows and Mac versions. This console runs Linux games, "
                              "and the DOS and adventure classics GOG packages with DOSBox or ScummVM.")
        return "", None, "GOG has no download of it."

    def _touchpad(self, record: dict, route: str) -> bool:
        """Whether phones get the touchpad for a game: see POINTER_TAGS."""
        if route == "scummvm":
            return True
        tags = set(record.get("tags") or [])
        if route == "linux" and "controller_support" in (record.get("features") or []):
            return False
        return bool(tags & POINTER_TAGS) or bool(tags & POINTER_LIKELY and not tags & ACTION_TAGS)

    def _controls(self, record: dict, route: str) -> str:
        if not route:
            return ""
        return TOUCHPAD if self._touchpad(record, route) else CONTROLS[route]

    def _runtime_folders(self) -> list[Path]:
        try:
            return [p for p in self.runtimes.iterdir() if p.is_dir()]
        except OSError:
            return []

    # --------------------------------------------------------------- the rows

    def _row(self, game_id: str) -> dict:
        """A game as both screens show it (as the other sources' rows). Call with the
        lock held."""
        status = self._status.get(game_id) or self._fresh()
        product = self._ids.get(game_id)
        record = self._products.get(product, {}) if product is not None else {}
        noted = self._installed.get(game_id, {})
        route, chosen, why = self._route(record) if record else (noted.get("route", ""), None, "")
        state = status["state"]
        if state == "get" and (why or chosen is None):
            state = "no"
            why = why or "It is no longer on your GOG account."
        cover = f"gog-{product}" if product is not None and (record.get("cover") or record.get("tile")
                                                             or self._cover(f"gog-{product}")) else ""
        return {"key": game_id, "id": game_id, "itch": 0,
                "title": record.get("title") or str(noted.get("title") or game_id),
                "author": record.get("author") or str(noted.get("author") or ""),
                "description": record.get("about", ""),
                "controls": str(noted.get("controls") or "") if noted or not record else self._controls(record, route),
                "page": record.get("page") or str(noted.get("page") or ""),
                "size": (chosen or {}).get("size", 0), "cover": cover, "free": True,
                "state": state, "step": status["step"], "progress": status["progress"], "error": status["error"],
                "update": False, "why": why if state == "no" else "",
                "badge": catalogue.fit([], self.hardware, tested=False)}

    def summary(self) -> dict:
        with self._lock:
            states = [status["state"] for status in self._status.values()]
        return {"installed": states.count("installed"), "busy": any(s in ("queued", "working") for s in states)}

    def snapshot(self) -> dict:
        free = self._free()
        with self._lock:
            games = [self._row(game_id) for game_id in self._status
                     if self._status[game_id]["state"] != "get" or self._status[game_id]["error"]]
            return {
                "rev": self._rev, "console": self.console, "address": self.address,
                "signsIn": True, "account": dict(self._account) if self._account else None,
                "offline": self._offline, "signin": "address",
                "ready": True, "notice": self._notice, "free": free, "games": games,
                "owned": None if not self._account or self._asking and not self._owned else len(self._owned),
                "ownedRev": 0, "ownedNote": "",
                "hardware": catalogue.hardware_words(self.hardware["board"], self.hardware["memory"])
                if self.hardware else "",
                "sections": self._sections(), "section": self._chosen_section(), "filter": "all",
                "badges": [{"level": level, "label": label, "meaning": meaning}
                           for level, (label, meaning) in catalogue.BADGES.items()],
                "credit": "Your games on GOG.com. GOG does not support this console: it signs in as GOG's own app.",
            }

    def _sections(self) -> list[dict]:
        """Runs here and All your games, signed in; Installed whenever a game is. Call
        with the lock held."""
        out = []
        if self._account:
            out.append({"id": "runs", "title": "Runs here"})
        if any(status["state"] != "get" for status in self._status.values()):
            out.append({"id": "installed", "title": "Installed"})
        if self._account:
            out.append({"id": "all", "title": "All your games"})
        return out or [{"id": "runs", "title": "Runs here"}]

    def _chosen_section(self) -> str:
        ids = [section["id"] for section in self._sections()]
        return self._section if self._section in ids else ids[0]

    def choose_section(self, section: object, choice: object = None) -> None:
        with self._lock:
            if section not in {s["id"] for s in self._sections()}:
                raise Refused("There is no such section.")
            if section != self._section:
                self._section = str(section)
                self._rev += 1

    def shelf(self, section: object, choice: object = "all") -> dict:
        with self._lock:
            if section not in {s["id"] for s in self._sections()}:
                section = self._chosen_section()
            mine = [self._products[p]["id"] for p in self._owned if "id" in self._products.get(p, {})]
            if section == "installed":
                chosen = [g for g in mine if self._status.get(g, {}).get("state", "get") != "get"]
                chosen += sorted((g for g in self._installed if g not in chosen),
                                 key=lambda g: str(self._installed[g].get("title", g)).casefold())
            elif section == "all":
                chosen = mine
            else:
                chosen = [g for g in mine if self._account and (self._status.get(g, {}).get("state") != "get"
                                                                or not self._route(self._products[self._ids[g]])[2])]
            return {"rev": self._rev, "section": section, "filter": "all", "rows": [self._row(g) for g in chosen]}

    def _free(self) -> Optional[int]:
        try:
            return int(self.free_space())
        except (OSError, ValueError, TypeError):
            return None

    # ----------------------------------------------------------------- covers

    def _cover(self, key: str) -> Optional[Path]:
        for _, suffix in COVER_KINDS:
            file = self.covers / (key + suffix)
            if file.is_file():
                return file
        return None

    def cover_file(self, key: str) -> Optional[Path]:
        """A game's box, fetched from GOG the first time a screen asks for it."""
        if not key.startswith("gog-") or not key[4:].isdigit():
            return None
        product = int(key[4:])
        with self._lock:
            record = self._products.get(product) or {}
            if key in self._cover_missing:
                return self._cover(key)
            guard = self._cover_locks.setdefault(key, threading.Lock())
        with guard:
            found = self._cover(key)
            address = record.get("cover") or (record.get("tile") + "_392.jpg" if record.get("tile") else "")
            if found is not None or not address:
                return found
            try:
                picture = self._get(address, raw=True, most=MAX_COVER, timeout=20)
                suffix = next((s for magic, s in COVER_KINDS if picture.startswith(magic)), "")
                if not suffix:
                    raise ValueError("not a PNG or JPEG the menu can show")
            except (OSError, ValueError) as error:
                self.log(f"gog: cover for {key}: {error}")
                with self._lock:
                    self._cover_missing.add(key)
                return None
            part = self.covers / (key + ".part")
            part.write_bytes(picture)
            os.replace(part, self.covers / (key + suffix))
            return self.covers / (key + suffix)

    # ------------------------------------------------------ installing and removing

    def _set(self, game_id: str, **changes) -> None:
        with self._lock:
            self._status.setdefault(game_id, self._fresh()).update(changes)
            self._rev += 1

    def _record(self, game_id: object) -> tuple[str, dict]:
        with self._lock:
            if isinstance(game_id, str) and game_id in self._ids:
                return game_id, self._products.get(self._ids[game_id], {})
            if isinstance(game_id, str) and game_id in self._installed:
                return game_id, {}
        raise Refused("That game is not on your GOG account.")

    def install(self, game_id: object) -> None:
        game_id, record = self._record(game_id)
        if not self._token:
            raise Refused("Sign in to GOG first.")
        route, chosen, why = self._route(record)
        if why or chosen is None:
            raise Refused(why or "That game cannot be installed here.")
        with self._lock:
            status = self._status.setdefault(game_id, self._fresh())
            if status["state"] != "get":
                raise Refused("That game is already installed, or on its way.")
            try:
                self._check_room(game_id, chosen["size"])
            except Refused as refusal:
                status["error"] = str(refusal)
                self._rev += 1
                raise
            self._cancelled.discard(game_id)
            status.update(state="queued", step="Waiting", progress=None, error="")
            self._jobs.append(("install", game_id))
            self._rev += 1
            self._wake.notify_all()

    def update(self, game_id: object) -> None:
        raise Refused("GOG's games have no updates here yet: remove it and install it again.")

    def remove(self, game_id: object) -> None:
        game_id, _record = self._record(game_id)
        with self._lock:
            status = self._status.get(game_id)
            if status is None or status["state"] != "installed":
                raise Refused("That game is not installed.")
            status.update(state="queued", step="Waiting", progress=None, error="")
            self._jobs.append(("remove", game_id))
            self._rev += 1
            self._wake.notify_all()

    def entry(self, game_id: object) -> Path:
        """An installed game's menu entry, the folder Play starts (hub.py)."""
        game_id, _record = self._record(game_id)
        with self._lock:
            status = self._status.get(game_id)
            if status is None or status["state"] != "installed":
                raise Refused("That game is not installed.")
        return self.games_dir / (PREFIX + game_id)

    def cancel(self, game_id: object) -> None:
        game_id, _record = self._record(game_id)
        with self._lock:
            status = self._status.get(game_id) or {}
            if ("install", game_id) in self._jobs:
                self._jobs.remove(("install", game_id))
                status.update(state="get", step="", progress=None)
                self._rev += 1
                return
            if status.get("state") != "working" or status.get("step") in UNSTOPPABLE:
                raise Refused("There is nothing to stop.")
            self._cancelled.add(game_id)
            status.update(step="Stopping")
            self._rev += 1

    def _check_room(self, game_id: str, size: int) -> None:
        free = self._free()
        if free is None:
            return
        need = size * ROOM_PER_BYTE
        if free - need >= self.keep_free:
            return
        self.log(f"gog: {game_id}: not enough room: needs about {need} bytes, {free} free")
        raise Refused(f"Not enough room: it needs about {_amount(need)}, the card has "
                      f"{_amount(free)} free, and {_amount(self.keep_free)} must stay free.")

    def _work(self) -> None:
        while True:
            with self._lock:
                while not self._jobs and not self._closing:
                    self._wake.wait()
                if self._closing:
                    return
                kind, game_id = self._jobs.popleft()
            with self.card:
                was = "get" if kind == "install" else "installed"
                try:
                    if kind == "install":
                        self._install(game_id)
                    else:
                        self._remove(game_id)
                except Refused as error:
                    stopped = game_id in self._cancelled
                    self.log(f"gog: {kind} {game_id}: {'stopped' if stopped else error}")
                    self._set(game_id, state=was, step="", progress=None, error="" if stopped else str(error))
                except (OSError, ValueError, zipfile.BadZipFile, subprocess.SubprocessError) as error:
                    self.log(f"gog: {kind} {game_id}: {error!r}")
                    self._set(game_id, state=was, step="", progress=None,
                              error="" if game_id in self._cancelled else f"It did not work: {error}")
                except Exception as error:  # a bug here must not leave the game stuck on "working"
                    self.log(f"gog: {kind} {game_id}: unexpected {error!r}")
                    self._set(game_id, state=was, step="", progress=None, error="It did not work. See the store's log.")
                finally:
                    with self._lock:
                        self._cancelled.discard(game_id)

    def _stop_if_asked(self, game_id: str) -> None:
        if game_id in self._cancelled:
            raise Refused("Stopped.")

    def _install(self, game_id: str) -> None:
        _, record = self._record(game_id)
        route, chosen, why = self._route(record)
        if why or chosen is None:
            raise Refused(why or "That game cannot be installed here.")
        self._set(game_id, state="working", step="Downloading", progress=0.0, error="")
        self._check_room(game_id, chosen["size"])
        folder = self.downloads_dir / game_id
        folder.mkdir(parents=True, exist_ok=True)
        try:
            files = self._download(game_id, chosen, folder)
            self._stop_if_asked(game_id)
            self._put_in_place(game_id, files[0], chosen["os"], record, route, chosen)
        finally:
            shutil.rmtree(folder, ignore_errors=True)  # GOG's installers are big: not kept

    def install_file(self, installer: Path, route: str, title: str, product: int = 0) -> str:
        """Installs a GOG installer already on this machine (its .sh, or its .exe with
        any .bin parts beside it), as one of the account's would be: for a test, or a
        game downloaded from gog.com on a computer. `route` is scummvm, dosbox or linux.
        Returns the game id."""
        if route not in CONTROLS:
            raise Refused("The route is scummvm, dosbox or linux.")
        system = "linux" if installer.suffix == ".sh" else "windows"
        record = {"title": title, "slug": re.sub(r"[^a-z0-9]+", "_", title.lower()), "installers": [],
                  "about": "", "author": "", "page": ""}
        if product > 0 and "tags" not in self._products.get(product, {}):
            # What GOG says of it, from its public details (no sign-in): its tags choose
            # the phones' touchpad or gamepad, and a game not on the account has none.
            details = self._packaging(product) or {}
            with self._lock:
                self._products[product] = dict(self._products.get(product) or record, **details)
        with self._lock:
            if product in self._products:  # one of the account's: listed as GOG lists it
                record = dict(self._products[product], title=title or self._products[product].get("title"))
            # A file's game gets a number below 0, which no game of GOG's has, and below
            # any an installed game has (seen on wizardbox: a second file took the first's).
            taken = list(self._products) + [n.get("product") for n in self._installed.values()
                                            if isinstance(n.get("product"), int)]
            product = product or (min(taken + [0]) - 1)
            self._products[product] = record
            self._owned = sorted(set(self._owned) | {product})
            self._name_games()
            game_id = record["id"]
        chosen = {"os": system, "version": "a file on this machine", "size": installer.stat().st_size}
        with self.card:
            self._set(game_id, state="working", step="Unpacking", progress=None, error="")
            try:
                self._put_in_place(game_id, installer, system, record, route, chosen)
            except Exception:
                self._set(game_id, state="get", step="", progress=None)
                raise
        return game_id

    def _put_in_place(self, game_id: str, installer: Path, system: str, record: dict, route: str,
                      chosen: dict) -> None:
        """The game unpacked from its installer, and in the menu."""
        self._set(game_id, step="Unpacking", progress=None)
        stage = self.staging / game_id
        shutil.rmtree(stage, ignore_errors=True)
        stage.mkdir(parents=True)
        try:
            if system == "linux":
                self._unpack_linux(game_id, installer, stage)
                top = stage
            else:
                top = self._unpack_windows(game_id, installer, stage)
            target = self.games_root / game_id
            if target.exists():
                shutil.rmtree(target)
            os.replace(top, target)
        finally:
            shutil.rmtree(stage, ignore_errors=True)
        self._set(game_id, step="Adding it to the menu", progress=None)
        try:
            run = self._run_for(route, target, record)
            self._write_entry(game_id, record, route, chosen, run)
        except (Refused, ValueError, OSError):
            shutil.rmtree(target, ignore_errors=True)
            raise
        with self._lock:
            self._installed[game_id] = self._read_note(game_id)
            self._status[game_id] = {"state": "installed", "step": "", "progress": None, "error": ""}
            self._rev += 1
        self.log(f"gog: {game_id}: installed ({route}, from the {chosen['os']} installer {chosen['version']}); "
                 f"{self._free()} bytes free now")

    def _download(self, game_id: str, chosen: dict, folder: Path) -> list[Path]:
        """Each file of the installer, checked against what GOG says of it."""
        total = sum(f["size"] for f in chosen["files"]) or 1
        done_before, out = 0, []
        for number, one in enumerate(chosen["files"]):
            link = one["downlink"]
            if not link.startswith(self.api + "/"):
                raise Refused("That download is not from GOG.")
            try:
                signed = self._get(link, signed=True)
            except urllib.error.HTTPError as error:
                self.log(f"gog: {game_id}: download link: {error.code}")
                raise Refused("GOG would not give this console the download. Is the game still on your account?") from error
            address = str(signed.get("downlink") or "")
            if not address.startswith(self.allowed) or any(c in address for c in "\"'<> "):
                raise Refused("GOG gave no address for the download.")
            md5, size = self._checksum(str(signed.get("checksum") or ""))
            target = folder / _file_name(address, f"{game_id}-{number}.bin")
            self._fetch(game_id, address, target, md5, size or None, done_before, total)
            done_before += target.stat().st_size
            out.append(target)
        return out

    def _checksum(self, address: str) -> tuple[str, int]:
        """The MD5 and size GOG's checksum file gives for a download, or ("", 0)."""
        if not address or not address.startswith(self.allowed):
            return "", 0
        try:
            root = ElementTree.fromstring(self._get(address, raw=True, most=4 * 1024 * 1024))
        except (OSError, ValueError, ElementTree.ParseError) as error:
            self.log(f"gog: checksum: {error!r}")
            return "", 0
        md5 = str(root.attrib.get("md5") or "").lower()
        size = str(root.attrib.get("total_size") or "")
        return (md5 if re.fullmatch(r"[0-9a-f]{32}", md5) else ""), (int(size) if size.isdigit() else 0)

    def _fetch(self, game_id: str, address: str, target: Path, md5: str, size: Optional[int],
               done_before: int, total: int) -> None:
        part = target.with_name(target.name + ".part")
        for attempt in range(1, TRIES + 1):
            have = part.stat().st_size if part.exists() else 0
            headers = {"User-Agent": AGENT}
            if have:
                headers["Range"] = f"bytes={have}-"
            try:
                request = urllib.request.Request(address, headers=headers)
                with urllib.request.urlopen(request, timeout=60) as answer:
                    if have and answer.status != 206:
                        have = 0  # the server sent it whole
                    with open(part, "ab" if have else "wb") as out:
                        done = have
                        while True:
                            self._stop_if_asked(game_id)
                            chunk = answer.read(CHUNK)
                            if not chunk:
                                break
                            done += len(chunk)
                            if size is not None and done > size:
                                raise Refused("The download is bigger than GOG says it is.")
                            out.write(chunk)
                            before = done_before + done - len(chunk)
                            if int(100 * (done_before + done) / total) != int(100 * before / total):
                                self._set(game_id, progress=min(1.0, (done_before + done) / total))
                if size is not None and done < size:
                    # The server stopped sending before the end, without a word.
                    raise ConnectionError(f"the download stopped at {done} of {size} bytes")
                break
            except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException) as error:
                if attempt == TRIES or game_id in self._cancelled:
                    part.unlink(missing_ok=True)
                    raise Refused(f"Could not download it from GOG: {getattr(error, 'reason', error)}") from error
                self.log(f"gog: {game_id}: download: {error} (try {attempt} of {TRIES}); going on from where it stopped")
                time.sleep(3.0 * attempt)
            except Exception:
                part.unlink(missing_ok=True)
                raise
        got = part.stat().st_size
        digest = hashlib.md5()
        with open(part, "rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        if (size is not None and got != size) or (md5 and digest.hexdigest() != md5):
            part.unlink(missing_ok=True)
            self.log(f"gog: {game_id}: got {got} bytes, MD5 {digest.hexdigest()}; wanted {size}, {md5 or 'no MD5'}")
            raise Refused("The download is not the one GOG names.")
        if not md5:
            self.log(f"gog: {game_id}: GOG gave no MD5 for {target.name}; only its size was checked")
        os.replace(part, target)

    def _unpack_linux(self, game_id: str, installer: Path, stage: Path) -> None:
        """A Linux installer's game: the data/noarch folder of the zip on its end."""
        prefix = ("data", "noarch")
        with zipfile.ZipFile(installer) as archive:
            for member in archive.infolist():
                self._stop_if_asked(game_id)
                parts = PurePosixPath(member.filename).parts
                if parts[:2] != prefix or len(parts) == 2:
                    continue
                inside = parts[2:]
                if member.filename.startswith("/") or "\\" in member.filename or ".." in inside:
                    raise Refused("The installer holds a file outside its own folder.")
                target = stage.joinpath(*inside)
                mode = (member.external_attr >> 16) & 0o177777
                if member.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                if stat.S_ISLNK(mode):
                    link = archive.read(member).decode("utf-8", "replace")
                    if not _link_inside(inside, link):
                        raise Refused("The installer holds a link outside its own folder.")
                    os.symlink(link, target)
                    continue
                with archive.open(member) as source, open(target, "wb") as out:
                    shutil.copyfileobj(source, out, CHUNK)
                if mode & 0o111:
                    target.chmod(0o755)
        if not any(stage.iterdir()):
            raise Refused("The installer holds no game.")

    def _unpack_windows(self, game_id: str, installer: Path, stage: Path) -> Path:
        """A Windows installer's game, by innoextract: the folder that holds GOG's
        description of it (goggame-*.info)."""
        inno = self.programs.get("innoextract")
        if not inno:
            raise Refused("This console cannot unpack GOG's Windows installers yet (innoextract).")
        command = [inno, "--extract", "--gog", "--exclude-temp", "--silent", "--output-dir", str(stage), str(installer)]
        with open(self.logs / f"{PREFIX}{game_id}-unpack.log", "w", encoding="utf-8") as log:
            process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, cwd=installer.parent)
            while process.poll() is None:
                if game_id in self._cancelled:
                    process.kill()
                    process.wait()
                    raise Refused("Stopped.")
                time.sleep(0.2)
        if process.returncode != 0:
            self.log(f"gog: {game_id}: innoextract exited {process.returncode}")
            raise Refused("innoextract could not unpack GOG's installer. The store's logs have why.")
        infos = sorted(stage.rglob("goggame-*.info"), key=lambda f: len(f.parts))
        if infos:
            top = infos[0].parent
        else:
            children = [child for child in stage.iterdir()]
            only_app = len(children) == 1 and children[0].is_dir() and children[0].name.lower() == "app"
            top = children[0] if only_app else stage
        self._support(game_id, top)
        return top

    def _support(self, game_id: str, top: Path) -> None:
        """What GOG's own installer does after unpacking, and innoextract does not: the
        `supportData` steps of its goggame-*.script, which copy files kept in
        __support (a DOSBox game's settings, among them) into the game's folder, and
        make folders it wants (cloud_saves). Without a script, __support/app is copied.
        Then the Windows redistributables (DirectX and the like) are taken off."""
        support = top / "__support"
        steps = []
        for script in sorted(top.glob("goggame-*.script")):
            try:
                actions = json.loads(script.read_text(encoding="utf-8", errors="replace")).get("actions") or []
            except (OSError, ValueError, AttributeError):
                continue
            for action in actions:
                install = action.get("install") if isinstance(action, dict) else None
                if isinstance(install, dict) and install.get("action") == "supportData":
                    steps.append(install.get("arguments") or {})
        if not steps and (support / "app").is_dir():
            steps = [{"source": "{supportDir}/app", "target": "{app}", "type": "folder", "overwrite": True}]

        def place(text: object, base: str, root: Path) -> Optional[Path]:
            text = str(text or "").replace("\\", "/")
            if not text.startswith(base):
                return None
            parts = [p for p in text[len(base):].split("/") if p not in ("", ".")]
            if ".." in parts:
                return None
            return root.joinpath(*parts) if parts else root

        for step in steps:
            target = place(step.get("target"), "{app}", top)
            if target is None:
                self.log(f"gog: {game_id}: passed over a step of GOG's script: {step!r}")
                continue
            source = place(step.get("source"), "{supportDir}", support) if step.get("source") else None
            if source is None:
                target.mkdir(parents=True, exist_ok=True)
            elif source.is_dir():
                shutil.copytree(source, target, dirs_exist_ok=step.get("overwrite", True) is not False)
            elif source.is_file():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
        for extra in ("__redist", "commonappdata"):
            shutil.rmtree(top / extra, ignore_errors=True)

    # ------------------------------------------------------------- starting it

    def _run_for(self, route: str, folder: Path, record: dict) -> dict:
        """How the menu entry starts the game: a folder to start in, a command, its
        settings, how phones play it (the keys they press, or a touchpad), and first
        settings to write."""
        run = self._game_run(route, folder, record)
        run["controls"] = self._controls(record, route)
        # Phones get the console's touchpad and its gamepad, a switch apart, and open on
        # the first named here (menu/pi/pad_host.py).
        both = ["mouse", "pad"] if self._touchpad(record, route) else ["pad", "mouse"]
        run["input"] = both + (["keyboard"] if route == "dosbox" else [])
        return run

    def _game_run(self, route: str, folder: Path, record: dict) -> dict:
        if route == "scummvm":
            return self._scummvm(folder)
        if route == "dosbox":
            return self._dosbox(folder)
        game = folder / "game" if (folder / "game").is_dir() else folder
        try:
            run = untested.run_for(game, self.runtimes, str(record.get("title") or ""))
        except ValueError as error:
            raise Refused(str(error)) from error
        program = game / run["program"]
        program.chmod(program.stat().st_mode | 0o111)
        start = program.parent
        command = ["./" + program.name] + list(run.get("args") or [])
        env: dict[str, str] = {}
        if run["with"]:
            own = self.runtimes / run["with"]
            wrapper = entries._wrapper(self.runtimes, run["with"])
            env.update({k: entries._fill(v, start, self.runtimes, own) for k, v in wrapper["env"].items()})
            command = [entries._fill(wrapper["exec"], start, self.runtimes, own)] + command
        env.update({k: entries._fill(v, start, self.runtimes) for k, v in run["env"].items()})
        return {"start": start, "command": command, "env": env, "keys": {}, "seed": [], "input": ["pad"]}

    def _scummvm(self, folder: Path) -> dict:
        program = self.programs.get("scummvm")
        if not program:
            raise Refused("This console does not have ScummVM.")
        try:
            done = subprocess.run([program, "--detect", "--recursive", f"--path={folder}"], capture_output=True,
                                  text=True, timeout=120, env=dict(os.environ, SDL_VIDEODRIVER="dummy"))
        except (OSError, subprocess.TimeoutExpired) as error:
            raise Refused(f"ScummVM could not look at the game's files: {error}") from error
        found = scummvm_games(done.stdout)
        if not found:
            self.log(f"gog: scummvm --detect found nothing in {folder}: {done.stdout[-400:]!r} {done.stderr[-400:]!r}")
            raise Refused("ScummVM does not know this game's files.")
        game, path = min(found, key=lambda item: len(Path(item[1]).parts))
        # Merged into what is there: any run of ScummVM (--detect above, even --version)
        # makes the file, so one written only when absent would never be written.
        seed = [{"file": "~/.config/scummvm/scummvm.ini", "text": SCUMMVM_SEED, "merge": True}]
        return {"start": folder, "command": [program, "--fullscreen", f"--path={path}", game], "env": {},
                "keys": {}, "seed": seed, "input": ["pad"]}

    def _dosbox(self, folder: Path) -> dict:
        """GOG's own way of starting DOSBox for the game, with the console's DOSBox, its
        mount lines made this console's, and the TV's whole screen."""
        program = self.programs.get("dosbox")
        if not program:
            raise Refused("This console does not have DOSBox.")
        start, confs = folder, []
        for info in sorted(folder.glob("goggame-*.info")):
            try:
                tasks = json.loads(info.read_text(encoding="utf-8", errors="replace")).get("playTasks") or []
            except (OSError, ValueError, AttributeError):
                continue
            task = next((t for t in tasks if isinstance(t, dict) and t.get("isPrimary")
                         and "dosbox" in str(t.get("path", "")).lower()), None)
            if task is None:
                continue
            start = folder / find_case(folder, str(task.get("workingDir") or "."))
            words = _words(str(task.get("arguments") or ""))
            confs = [words[n + 1] for n, word in enumerate(words[:-1]) if word.lower() == "-conf"]
            break
        if not confs:  # a Linux installer: GOG's two settings files beside the game
            found = sorted((f for f in folder.iterdir() if DOSBOX_CONF.match(f.name)),
                           key=lambda f: (f.stem.lower().endswith("_single"), f.name.lower()))
            confs = [f.name for f in found]
        if not confs:
            raise Refused("GOG's installer does not say how to start DOSBox for it.")
        if not start.is_dir():
            start = folder
        mine = folder / "console-dosbox"
        mine.mkdir(exist_ok=True)
        args: list[str] = []
        for number, conf in enumerate(confs):
            source = start / find_case(start, conf)
            if not source.is_file():
                raise Refused(f"GOG's settings for DOSBox are missing a file ({conf}).")
            fixed = mine / f"{number}-{source.name}"
            fixed.write_text(skip_launcher(fix_conf(source.read_text(encoding="latin-1"), start)), encoding="latin-1")
            args += ["-conf", str(fixed)]
        (mine / "screen.conf").write_text(DOSBOX_SCREEN, encoding="utf-8")
        args += ["-conf", str(mine / "screen.conf"), "-c", "exit"]
        return {"start": start, "command": [program] + args, "env": {}, "keys": dict(DOS_KEYS), "seed": [],
                "input": ["keyboard"], "dosbox": True}

    def _script(self, game_id: str, title: str, run: dict) -> str:
        lines = [
            "#!/bin/sh",
            f"# Written by the console's store for {title!r}, from GOG. Changes here are",
            "# lost when it is installed again; remove the game from Get Games to delete it.",
            f"cd {shlex.quote(str(run['start']))} || exit 1",
        ]
        lines += [f"export {name}={shlex.quote(value)}" for name, value in sorted(run["env"].items())]
        lines.append(f"mkdir -p {shlex.quote(str(self.logs))}")
        words = [shlex.quote(word) for word in run["command"]]
        if run.get("dosbox"):
            # The board's own settings after the console's, and before "-c exit".
            words.insert(len(words) - 2, entries.BOARD_DOSBOX)
        command = " ".join(words)
        lines.append(f"exec {command} >{shlex.quote(str(self.logs / (PREFIX + game_id + '.log')))} 2>&1")
        return "\n".join(lines) + "\n"

    def _write_entry(self, game_id: str, record: dict, route: str, chosen: dict, run: dict) -> None:
        entry = self.games_dir / (PREFIX + game_id)
        part = self.games_dir / ("." + entry.name + ".part")
        shutil.rmtree(part, ignore_errors=True)
        part.mkdir(parents=True)
        with self._lock:
            row = self._row(game_id)
        for seed in run["seed"]:  # first settings: after that, the player's
            target = Path(seed["file"]).expanduser()
            if target.exists() and not seed.get("merge"):
                continue
            try:
                old = target.read_text(encoding="utf-8") if target.exists() else ""
            except (OSError, UnicodeDecodeError):
                continue  # not a file of settings that can be read: left as it is
            text = merge_ini(old, seed["text"]) if seed.get("merge") else seed["text"]
            if text != old:
                target.parent.mkdir(parents=True, exist_ok=True)
                seeding = target.with_name(target.name + ".part")
                seeding.write_text(text, encoding="utf-8")
                os.replace(seeding, target)
        (part / "run.sh").write_text(self._script(game_id, row["title"], run), encoding="utf-8")
        keys = run["keys"]
        listing = {
            "title": row["title"],
            "description": row["description"],
            "info": run["controls"],
            # In its order: of "mouse" and "pad", phones open on the first.
            "input": list(dict.fromkeys([way for way in run["input"] if way in catalogue.INPUTS]
                                        + (["pad"] if keys else []))),
            "command": "sh run.sh",
            # Not read by the menu: whose entry this is, and enough to list it again.
            "store": {"source": self.id, "id": game_id, "product": self._ids.get(game_id), "route": route,
                      "os": chosen["os"], "version": chosen["version"], "title": row["title"],
                      "author": row["author"], "page": row["page"], "controls": run["controls"]},
        }
        if keys:
            listing["keys"] = dict(keys)
        cover = self.cover_file(row["cover"]) if row["cover"] else None
        if cover is not None:
            shutil.copyfile(cover, part / ("cover" + cover.suffix))
            listing["cover"] = "cover" + cover.suffix
        (part / "game.json").write_text(json.dumps(listing, indent=2) + "\n", encoding="utf-8")
        if entry.exists():
            shutil.rmtree(entry)
        part.rename(entry)

    def _read_note(self, game_id: str) -> dict:
        try:
            return json.loads((self.games_dir / (PREFIX + game_id) / "game.json").read_text(encoding="utf-8"))["store"]
        except (OSError, ValueError, KeyError):
            return {"id": game_id}

    def _remove(self, game_id: str) -> None:
        self._set(game_id, state="working", step="Removing", progress=None, error="")
        shutil.rmtree(self.games_dir / (PREFIX + game_id), ignore_errors=True)
        shutil.rmtree(self.games_root / game_id, ignore_errors=True)
        with self._lock:
            self._installed.pop(game_id, None)
            if game_id in self._ids and self._ids[game_id] in self._owned:
                self._status[game_id] = self._fresh()
            else:
                self._status.pop(game_id, None)  # gone from the account: gone from here
                self._ids.pop(game_id, None)
            self._rev += 1
        self.log(f"gog: {game_id}: removed")
