"""Get Games' PortMaster source: games ported to small ARM Linux computers by the
PortMaster project (https://portmaster.games), downloaded from its releases on GitHub
when a player asks. None of them is on the console's image, and neither is its list.

What it lists. PortMaster's list of ports (ports.json, from its latest release: fetched
as the source opens, and kept for when it cannot be), narrowed to the ports this console
can run as they come (installable()):

  - ready to run: the game is in the download ("rtr"), not a port that wants the
    player's own copy of a game's files;
  - built for ARM64 ("aarch64" in "arch");
  - no runtime of PortMaster's ("runtime" empty): those are downloads of their own,
    which the console does not have;
  - no analog sticks ("analog_1" or "analog_2" in "reqs"): a phone has none;
  - not marked experimental ("exp").

Sections: Tested here (the index's PortMaster entries), Installed, All games, and one
for each genre PortMaster gives. A port that was tested is listed as its tested entries
(Doom Engines as Freedoom in Crispy Doom and in GZDoom), not as itself.

Installing. The download is checked against its size and MD5 (a tested port's against
the ones it was tested with), and unpacked into ~/store/portmaster/ports, as PortMaster
lays ports out: each port's launch script beside its folder.

Starting. A port tested on the console starts as its test says (the index entry's
"run": a program, the folder to start in, its words and settings). Any other starts
through its own launch script, which expects PortMaster's control folder. The console
has a stand-in for it (../portmaster/PortMaster, copied to ~/.local/share/PortMaster,
where every script looks): the settings and the few helpers the scripts use. A script
that needs what the stand-in lacks is refused when it installs, saying what
(UNSUPPORTED). PortMaster's gptokeyb turns a handheld's buttons into keys; the store
reads the map the script hands it (a .gptk file, or gptokeyb2's .ini) and gives it to
the menu entry as "keys", so a phone's buttons press the same keys.

Menu entries are ~/games/portmaster-<id>/: game.json, whose "store" note says which port
and which of its files are this entry's, run.sh, and the cover.
"""
from __future__ import annotations

import hashlib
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
import zipfile
from collections import deque
from pathlib import Path, PurePosixPath
from typing import Callable, Optional

import catalogue
import entries
from store import COVER_KINDS, KEEP_FREE, MAX_COVER, ROOM_PER_BYTE, Refused, _amount

LIST_URL = "https://github.com/PortsMaster/PortMaster-New/releases/latest/download/ports.json"
# Each port's own files in PortMaster's repository: where its cover is.
RAW = "https://raw.githubusercontent.com/PortsMaster/PortMaster-New/main/ports/"
# Where a download may come from: PortMaster's releases on GitHub (and their files'
# own server, which GitHub sends the download on to).
DOWNLOADS = ("https://github.com/PortsMaster/",)
PREFIX = "portmaster-"
AGENT = "open-game-console-store"
MAX_LIST = 32 * 1024 * 1024
CHUNK = 256 * 1024
TRIES = 3
# What the menu entry says of an untested port's controls.
UNTESTED_KEYED = "Not tested: phones press the keys PortMaster's version of it uses."
UNTESTED_PAD = "Not tested: phones are game controllers in it."
# The keys a map must give for a phone to play the game with it: with keys, a phone's
# gamepad is a keyboard to the game, and no longer a pad.
KEYS_NEEDED = ("dup", "ddown", "dleft", "dright", "a")
# gptokeyb's names for a handheld's buttons, and the phone gamepad's for the same.
BUTTONS = {"a": "a", "b": "b", "x": "x", "y": "y", "back": "select", "start": "start", "l1": "lb", "r1": "rb",
           "up": "dup", "down": "ddown", "left": "dleft", "right": "dright"}
# gptokeyb's names for keys, where they differ from the console's (catalogue.KEY_NAMES).
KEY_ALIASES = {"escape": "esc", "return": "enter", "kp_enter": "enter",
               "leftshift": "shift", "rightshift": "shift", "lshift": "shift", "rshift": "shift",
               "leftctrl": "ctrl", "rightctrl": "ctrl", "lctrl": "ctrl", "rctrl": "ctrl",
               "leftalt": "alt", "rightalt": "alt", "lalt": "alt", "ralt": "alt"}
# What a launch script may ask of PortMaster's control folder that the console's
# stand-in does not give, and the words for a player.
UNSUPPORTED = (
    (re.compile(r"\$\{?controlfolder\}?/runtimes"), "a runtime from PortMaster"),
    (re.compile(r"\$\{?controlfolder\}?/(xdelta3|7zzs|innoextract)"), "PortMaster's tools for unpacking and patching"),
    (re.compile(r"\$\{?controlfolder\}?/(harbourmaster|utils|libs|pylibs|exlibs)"), "PortMaster's own programs"),
    (re.compile(r"\bweston\w*", re.I), "PortMaster's Weston"),
    (re.compile(r"\bmount\b[^\n]*\.squashfs|\$ESUDO\s+mount\b"), "a disk image to mount"),
    (re.compile(r"\$\{?raloc\}?|\bretroarch\b", re.I), "RetroArch"),
)
# Genres as section titles, where PortMaster's own word is not one.
GENRES = {"fps": "Shooters", "rpg": "RPG", "visual novel": "Visual novels"}
STEPS = ("Waiting", "Downloading", "Unpacking", "Adding it to the menu", "Removing")
UNSTOPPABLE = ("Adding it to the menu", "Removing")


def installable(port: dict) -> str:
    """Why a port in PortMaster's list cannot be run here as it comes, or ""."""
    attr = port.get("attr") or {}
    if not attr.get("rtr"):
        return "it needs your own copy of the game's files"
    if "aarch64" not in (attr.get("arch") or []):
        return "it is not built for this console's processor"
    if attr.get("runtime"):
        return "it needs a runtime from PortMaster"
    if any(str(need).startswith("analog") for need in attr.get("reqs") or []):
        return "it needs analog sticks"
    if attr.get("exp"):
        return "PortMaster marks it experimental"
    return ""


def _port(name: str, port: dict, allowed: tuple[str, ...]) -> Optional[dict]:
    """A port as this source keeps it, or None when the list's record is not usable."""
    attr = port.get("attr") or {}
    source = port.get("source") or {}
    short = name[:-4] if name.endswith(".zip") else name
    url, md5, size = source.get("url"), source.get("md5"), source.get("size")
    items = [str(item).rstrip("/") for item in port.get("items") or [] if isinstance(item, str)]
    if (not catalogue.PORT_NAME.match(short) or not isinstance(url, str) or not url.startswith(allowed)
            or not isinstance(md5, str) or not re.fullmatch(r"[0-9a-f]{32}", md5)
            or not isinstance(size, int) or size <= 0 or not items
            or not all(item and "/" not in item and item not in (".", "..") for item in items)):
        return None
    title = str(attr.get("title") or short).strip()[:80] or short
    image = attr.get("image") or {}
    covers = [c for c in (image.get("covers") or []) if isinstance(c, str)] + [image.get("screenshot")]
    cover = next((c for c in covers if isinstance(c, str) and re.fullmatch(r"[\w.\- ]{1,80}\.(png|jpe?g)", c, re.I)), "")
    porters = [str(p) for p in attr.get("porter") or [] if isinstance(p, str)]
    words = " ".join(str(attr.get("desc") or "").split())
    if porters:
        words = (words + " " if words else "") + "Ported by " + ", ".join(porters[:4]) + "."
    return {
        "name": short, "title": title, "description": words[:400], "url": url, "md5": md5, "size": size,
        "items": items, "script": next((i for i in items if i.endswith(".sh")), ""),
        "folder": next((i for i in items if not i.endswith(".sh")), short),
        "genres": [str(g).lower() for g in attr.get("genres") or [] if isinstance(g, str)],
        "cover": cover, "porters": porters,
    }


def read_map(text: str) -> dict:
    """A gptokeyb map (.gptk) or gptokeyb2's [controls] (.ini), in the console's names:
    the phone gamepad's buttons to the keys they press."""
    keys, section = {}, ""
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("["):
            section = line.strip("[]").strip().lower()
            continue
        if section not in ("", "controls"):
            continue
        name, equals, value = line.partition("=")
        button = BUTTONS.get(name.strip().lower())
        if not equals or button is None:
            continue
        key = value.strip().strip('"').strip().lower()
        key = KEY_ALIASES.get(key, key)
        if key in catalogue.KEY_NAMES:
            keys[button] = key
    return keys


def map_file(script: str, port_dir: Path, control: Path) -> Optional[Path]:
    """The key map a launch script hands gptokeyb: the last `$GPTOKEYB ... -c FILE`,
    with the script's few names for places filled in. None when it hands none."""
    found = None
    for line in script.splitlines():
        if not re.search(r"\$\{?GPTOKEYB2?\}?", line) or "-c" not in line:
            continue
        try:
            words = shlex.split(line.split("&")[0], comments=True)
        except ValueError:
            continue
        if "-c" in words and words.index("-c") + 1 < len(words):
            found = words[words.index("-c") + 1]
    if not found:
        return None
    for name, value in (("GAMEDIR", str(port_dir)), ("controlfolder", str(control)), ("ANALOG_STICKS", "2"),
                        ("ANALOGSTICKS", "2"), ("DEVICE_ARCH", "aarch64")):
        found = found.replace("${" + name + "}", value).replace("$" + name, value)
    if "$" in found:
        return None
    path = Path(found)
    return path if path.is_absolute() else port_dir / path


def keys_for(script: str, port_dir: Path, control: Path) -> dict:
    """The keys a phone presses in an untested port: its script's gptokeyb map, when it
    covers the D-pad and A. {} for a game that reads the pad itself, or a map that
    leaves those to it."""
    file = map_file(script, port_dir, control)
    if file is None:
        return {}
    try:
        keys = read_map(file.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return {}
    return keys if all(button in keys for button in KEYS_NEEDED) else {}


def _runnable(file: Path) -> bool:
    """Whether a file is a program (ELF) or a script (#!)."""
    try:
        with open(file, "rb") as handle:
            head = handle.read(4)
    except OSError:
        return False
    return head == b"\x7fELF" or head.startswith(b"#!")


def _program(file: Path) -> bool:
    """Whether a file is an ARM64 program or library (ELF, 64-bit, AArch64)."""
    try:
        with open(file, "rb") as handle:
            head = handle.read(20)
    except OSError:
        return False
    return len(head) == 20 and head[:4] == b"\x7fELF" and head[4] == 2 and int.from_bytes(head[18:20], "little") == 183


def missing_libraries(script: str, port_dir: Path, ldd: Optional[str]) -> list[str]:
    """The libraries the programs a launch script names need and this console lacks,
    with the port's own folders of libraries searched first, as its script does. []
    when nothing is missing, or there is no ldd to ask."""
    if not ldd or not port_dir.is_dir():
        return []
    files = [f for f in port_dir.rglob("*") if f.is_file() and not f.is_symlink()]
    folders = sorted({str(f.parent) for f in files if ".so" in f.name})
    env = dict(os.environ, LD_LIBRARY_PATH=":".join(folders))
    missing: set[str] = set()
    for file in files:
        if ".so" in file.name or file.name not in script or not _program(file):
            continue
        try:
            done = subprocess.run([ldd, str(file)], env=env, capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            continue
        missing |= {line.split()[0] for line in done.stdout.splitlines() if "not found" in line}
    return sorted(missing)


def _link_inside(parts: tuple, link: str) -> bool:
    """Whether a link at `parts` (a path inside the port's items) to `link` stays inside
    the port's own item."""
    if not link or link.startswith("/") or "\\" in link:
        return False
    stack = list(parts[:-1])
    for part in PurePosixPath(link).parts:
        if part == "..":
            if len(stack) <= 1:
                return False
            stack.pop()
        elif part != ".":
            stack.append(part)
    return bool(stack) and stack[0] == parts[0]


def needs(script: str) -> str:
    """What a launch script asks for that the console's stand-in does not give, or ""."""
    for pattern, words in UNSUPPORTED:
        if pattern.search(script):
            return words
    return ""


class PortMaster:
    """The PortMaster source of Get Games (hub.py has what a source is)."""

    id = "portmaster"
    title = "PortMaster"
    about = "Free games ported to small Linux computers by the PortMaster project."

    def __init__(self, *, home: Path, games_dir: Path, shim: Path, control: Optional[Path] = None,
                 log: Callable[[str], None] = print, hardware: Optional[dict] = None,
                 keep_free: int = KEEP_FREE, free_space: Optional[Callable[[], int]] = None,
                 card: Optional[threading.Lock] = None, list_url: str = LIST_URL,
                 downloads: tuple[str, ...] = DOWNLOADS, raw: str = RAW,
                 console: str = "open game console", address: str = "") -> None:
        self.home = home
        self.games_dir = games_dir
        self.root = home / "portmaster"
        self.ports_dir = self.root / "ports"
        self.downloads_dir = self.root / "downloads"
        self.staging = self.root / "staging"
        self.saved = self.root / "ports.json"
        self.covers = home / "covers"
        self.logs = home / "logs"
        self.shim = shim  # the stand-in control folder, as the store ships it
        # Where the launch scripts look for PortMaster's control folder.
        self.control = control or Path.home() / ".local" / "share" / "PortMaster"
        self.log = log
        self.hardware = hardware
        self.keep_free = keep_free
        self.free_space = free_space or (lambda: shutil.disk_usage(self.root).free)
        self.card = card or threading.Lock()
        self.list_url = list_url
        self.allowed = downloads
        self.raw = raw
        self.console = console
        self.address = address
        self.ldd = shutil.which("ldd")  # to find the libraries a port's programs lack

        self._lock = threading.RLock()
        self._rev = 0
        self._ports: dict[str, dict] = {}   # name -> the port, of those installable here
        self._listed = False                # the list has been read, fetched or saved
        self._notice = "Fetching PortMaster's list of games."
        self._tested: dict[str, dict] = {}  # entry id -> the index's PortMaster entry
        self._installed: dict[str, dict] = {}  # entry id -> its menu entry's "store" note
        self._status: dict[str, dict] = {}
        self._section = ""
        self._jobs: deque[tuple[str, str]] = deque()
        self._wake = threading.Condition(self._lock)
        self._cancelled: set[str] = set()
        self._closing = False
        self._cover_locks: dict[str, threading.Lock] = {}
        self._cover_missing: set[str] = set()

    # ---------------------------------------------------------------- opening

    def open(self, loaded: Optional[tuple[list[dict], str]] = None) -> None:
        for folder in (self.ports_dir, self.downloads_dir, self.covers, self.logs):
            folder.mkdir(parents=True, exist_ok=True)
        self._put_shim()
        tested = [game for game in (loaded or ([], ""))[0] if "portmaster" in game]
        with self._lock:
            self._tested = {game["id"]: game for game in tested}
            self._installed = self._ours()
            for game_id in self._installed:
                self._status[game_id] = {"state": "installed", "step": "", "progress": None, "error": ""}
            for game_id in self._tested:
                self._status.setdefault(game_id, self._fresh(game_id))
            self._read_list(self._saved_list(), "the copy fetched earlier")
        threading.Thread(target=self._fetch_list, daemon=True).start()
        threading.Thread(target=self._work, daemon=True).start()

    def close(self) -> None:
        with self._lock:
            self._closing = True
            self._wake.notify_all()

    def _put_shim(self) -> None:
        """The stand-in for PortMaster's control folder, where the scripts look. Put
        there afresh each time, so a new store's stand-in takes over; never over a real
        PortMaster's (one without the stand-in's mark)."""
        mark = "console-stand-in.txt"
        if self.control.exists() and not (self.control / mark).exists():
            self.log(f"portmaster: {self.control} is not the console's stand-in, so is left alone")
            return
        try:
            self.control.mkdir(parents=True, exist_ok=True)
            for file in self.shim.iterdir():
                if file.is_file():
                    shutil.copyfile(file, self.control / file.name)
                    if os.access(file, os.X_OK) or file.suffix == "":
                        (self.control / file.name).chmod(0o755)
        except OSError as error:
            self.log(f"portmaster: could not put the stand-in in {self.control}: {error}")

    def _saved_list(self) -> Optional[dict]:
        try:
            return json.loads(self.saved.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def _fetch_list(self) -> None:
        try:
            request = urllib.request.Request(self.list_url, headers={"User-Agent": AGENT})
            with urllib.request.urlopen(request, timeout=30) as answer:
                raw = answer.read(MAX_LIST + 1)
            if len(raw) > MAX_LIST:
                raise ValueError("the list is too big")
            data = json.loads(raw)
            with self._lock:
                if not self._read_list(data, self.list_url):
                    raise ValueError("it holds no ports")
            part = self.saved.with_name(self.saved.name + ".part")
            part.write_bytes(raw)
            os.replace(part, self.saved)  # whole, or not at all
        except (OSError, ValueError) as error:
            self.log(f"portmaster: list from {self.list_url}: {error}")
            with self._lock:
                self._notice = ("Could not fetch PortMaster's list. This is the one fetched earlier."
                                if self._listed else "Could not fetch PortMaster's list of games.")
                self._rev += 1

    def _read_list(self, data: Optional[dict], where: str) -> bool:
        """Take PortMaster's list. Call with the lock held. False when it is no list."""
        ports = (data or {}).get("ports") if isinstance(data, dict) else None
        if not isinstance(ports, dict):
            return False
        kept, left = {}, {}
        for name, port in ports.items():
            if not isinstance(name, str) or not isinstance(port, dict):
                continue
            why = installable(port)
            record = None if why else _port(name, port, self.allowed)
            if record is None:
                why = why or "its record cannot be read"
                left[why] = left.get(why, 0) + 1
                continue
            kept[record["name"]] = record
        self._ports = kept
        self._listed = True
        self._notice = ""
        for game_id in self._ids():
            self._status.setdefault(game_id, self._fresh(game_id))
        self._rev += 1
        self.log(f"portmaster: {len(kept)} of {len(ports)} ports from {where} run here as they come; left out: "
                 + ", ".join(f"{count} {why}" for why, count in sorted(left.items(), key=lambda kv: -kv[1])))
        return True

    def _fresh(self, game_id: str) -> dict:
        return {"state": "get", "step": "", "progress": None, "error": ""}

    def _ours(self) -> dict[str, dict]:
        """The menu entries this source wrote: entry id -> what its game.json noted."""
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
            if (isinstance(noted, dict) and noted.get("id") == folder.name[len(PREFIX):]
                    and noted.get("source") == self.id and isinstance(noted.get("port"), str)):
                found[noted["id"]] = noted
        return found

    # --------------------------------------------------------------- the games

    def _ids(self) -> list[str]:
        """Every game this source lists, by title: the tested entries, and the ports not
        tested. Call with the lock held."""
        tested_ports = {game["portmaster"]["port"] for game in self._tested.values()}
        ports = [name for name in self._ports if name not in tested_ports and name not in self._tested]
        titles = {**{name: self._ports[name]["title"] for name in ports},
                  **{game_id: game["title"] for game_id, game in self._tested.items()}}
        return sorted(titles, key=lambda game_id: (titles[game_id].casefold(), game_id))

    def _game(self, game_id: object) -> dict:
        """A game this source lists, as one record: its port, and its tested entry if any."""
        with self._lock:
            if isinstance(game_id, str) and game_id in self._tested:
                entry = self._tested[game_id]
                return {"id": game_id, "entry": entry, "port": self._ports.get(entry["portmaster"]["port"]),
                        "name": entry["portmaster"]["port"]}
            if isinstance(game_id, str) and game_id in self._ports:
                return {"id": game_id, "entry": None, "port": self._ports[game_id], "name": game_id}
            noted = self._installed.get(game_id) if isinstance(game_id, str) else None
            if noted is not None:  # installed, and gone from the list since
                return {"id": game_id, "entry": None, "port": None, "name": noted["port"]}
        raise Refused("That game is not in PortMaster's list.")

    def _row(self, game_id: str) -> dict:
        """A game as both screens show it (as the itch.io source's rows). Call with the
        lock held."""
        status = self._status.get(game_id) or self._fresh(game_id)
        entry = self._tested.get(game_id)
        noted = self._installed.get(game_id, {})
        name = entry["portmaster"]["port"] if entry else game_id
        port = self._ports.get(name) or {}
        if entry:
            title, author, words = entry["title"], entry["author"], entry["description"]
            controls, size = entry["controls"], entry["portmaster"]["size"]
            badge = catalogue.fit(entry["tested_on"], self.hardware)
        else:
            title = port.get("title") or str(noted.get("title") or game_id)
            author, words = "", port.get("description", "")
            controls = str(noted.get("controls") or "")
            size = port.get("size", 0)
            badge = catalogue.fit([], self.hardware, tested=False)
        cover = f"pm-{name}" if (port.get("cover") or self._cover(f"pm-{name}")) else ""
        return {"key": game_id, "id": game_id, "itch": 0, "title": title, "author": author, "description": words,
                "controls": controls, "page": "", "size": size, "cover": cover, "free": True,
                "state": status["state"], "step": status["step"], "progress": status["progress"],
                "error": status["error"], "update": False, "why": "", "badge": badge,
                "genres": port.get("genres", [])}

    # --------------------------------------------------------------- reading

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
                "signsIn": False, "account": None, "offline": False, "signin": "",
                "ready": self._listed, "notice": self._notice, "free": free, "games": games,
                "owned": None, "ownedRev": 0, "ownedNote": "",
                "hardware": catalogue.hardware_words(self.hardware["board"], self.hardware["memory"])
                if self.hardware else "",
                "sections": self._sections(), "section": self._chosen_section(), "filter": "all",
                "badges": [{"level": level, "label": label, "meaning": meaning}
                           for level, (label, meaning) in catalogue.BADGES.items()],
                "credit": "From portmaster.games. Each game has its own licence.",
            }

    def _sections(self) -> list[dict]:
        """Tested here, Installed, All games, then each genre, the biggest first. Call
        with the lock held."""
        out = []
        if self._tested:
            out.append({"id": "tested", "title": "Tested here"})
        if any(status["state"] != "get" for status in self._status.values()):
            out.append({"id": "installed", "title": "Installed"})
        out.append({"id": "all", "title": "All games"})
        counts: dict[str, int] = {}
        for name in self._ports:
            for genre in self._ports[name]["genres"]:
                counts[genre] = counts.get(genre, 0) + 1
        for genre, _count in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
            out.append({"id": "g-" + genre, "title": GENRES.get(genre, genre.capitalize())})
        return out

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
            ids = {s["id"] for s in self._sections()}
            if section not in ids:
                section = self._chosen_section()
            if section == "tested":
                chosen = list(self._tested)
            elif section == "installed":
                chosen = [game_id for game_id in self._ids() if self._status.get(game_id, {}).get("state", "get") != "get"]
                chosen += [game_id for game_id in self._installed if game_id not in chosen]
            else:
                genre = str(section)[2:] if str(section).startswith("g-") else ""
                chosen = [game_id for game_id in self._ids()
                          if not genre or genre in (self._ports.get(self._game_port(game_id)) or {}).get("genres", [])]
            return {"rev": self._rev, "section": section, "filter": "all", "rows": [self._row(g) for g in chosen]}

    def _game_port(self, game_id: str) -> str:
        entry = self._tested.get(game_id)
        return entry["portmaster"]["port"] if entry else game_id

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
        """A port's picture, fetched from PortMaster's repository the first time it is
        asked for: a list of hundreds is not fetched all at once."""
        if not key.startswith("pm-"):
            return None
        with self._lock:
            port = self._ports.get(key[3:])
            if port is None or key in self._cover_missing:
                return self._cover(key)
            guard = self._cover_locks.setdefault(key, threading.Lock())
        with guard:
            found = self._cover(key)
            if found is not None or not port["cover"]:
                return found
            # In PortMaster's repository each port's folder is named after the port.
            address = self.raw + urllib.parse.quote(f"{port['name']}/{port['cover']}")
            try:
                request = urllib.request.Request(address, headers={"User-Agent": AGENT})
                with urllib.request.urlopen(request, timeout=20) as answer:
                    picture = answer.read(MAX_COVER + 1)
                suffix = next((s for magic, s in COVER_KINDS if picture.startswith(magic)), "")
                if not suffix or len(picture) > MAX_COVER:
                    raise ValueError("not a PNG or JPEG the menu can show")
            except (OSError, ValueError) as error:
                self.log(f"portmaster: cover for {key}: {error}")
                with self._lock:
                    self._cover_missing.add(key)
                return None
            part = self.covers / (key + ".part")
            part.write_bytes(picture)
            os.replace(part, self.covers / (key + suffix))
            return self.covers / (key + suffix)

    # -------------------------------------------- installing and removing

    def _set(self, game_id: str, **changes) -> None:
        with self._lock:
            self._status.setdefault(game_id, self._fresh(game_id)).update(changes)
            self._rev += 1

    def install(self, game_id: object) -> None:
        game = self._game(game_id)
        with self._lock:
            status = self._status.setdefault(game["id"], self._fresh(game["id"]))
            if status["state"] != "get":
                raise Refused("That game is already installed, or on its way.")
            size = game["entry"]["portmaster"]["size"] if game["entry"] else (game["port"] or {}).get("size", 0)
            try:
                self._check_room(game["id"], 0 if self._files_here(game) else size)
            except Refused as refusal:
                status["error"] = str(refusal)
                self._rev += 1
                raise
            self._cancelled.discard(game["id"])
            status.update(state="queued", step="Waiting", progress=None, error="")
            self._jobs.append(("install", game["id"]))
            self._rev += 1
            self._wake.notify_all()

    def update(self, game_id: object) -> None:
        raise Refused("PortMaster's games have no updates here yet: remove it and install it again.")

    def remove(self, game_id: object) -> None:
        game = self._game(game_id)
        with self._lock:
            status = self._status.get(game["id"])
            if status is None or status["state"] != "installed":
                raise Refused("That game is not installed.")
            status.update(state="queued", step="Waiting", progress=None, error="")
            self._jobs.append(("remove", game["id"]))
            self._rev += 1
            self._wake.notify_all()

    def entry(self, game_id: object) -> Path:
        """An installed game's menu entry, the folder Play starts (hub.py)."""
        game = self._game(game_id)
        with self._lock:
            status = self._status.get(game["id"])
            if status is None or status["state"] != "installed":
                raise Refused("That game is not installed.")
        return self.games_dir / (PREFIX + game["id"])

    def cancel(self, game_id: object) -> None:
        game = self._game(game_id)
        with self._lock:
            status = self._status.get(game["id"]) or {}
            if ("install", game["id"]) in self._jobs:
                self._jobs.remove(("install", game["id"]))
                status.update(state="get", step="", progress=None)
                self._rev += 1
                return
            if status.get("state") != "working" or status.get("step") in UNSTOPPABLE:
                raise Refused("There is nothing to stop.")
            self._cancelled.add(game["id"])
            status.update(step="Stopping")
            self._rev += 1

    def _check_room(self, game_id: str, size: int) -> None:
        free = self._free()
        if free is None:
            return
        need = size * ROOM_PER_BYTE
        if free - need >= self.keep_free:
            return
        self.log(f"portmaster: {game_id}: not enough room: needs about {need} bytes, {free} free")
        if need:
            raise Refused(f"Not enough room: it needs about {_amount(need)}, the card has "
                          f"{_amount(free)} free, and {_amount(self.keep_free)} must stay free.")
        raise Refused(f"Not enough room: the card has {_amount(free)} free, "
                      f"and {_amount(self.keep_free)} must stay free.")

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
                        self._install(self._game(game_id))
                    else:
                        self._remove(self._game(game_id))
                except Refused as error:
                    stopped = game_id in self._cancelled
                    self._set(game_id, state=was, step="", progress=None, error="" if stopped else str(error))
                except (OSError, ValueError, zipfile.BadZipFile) as error:
                    self.log(f"portmaster: {kind} {game_id}: {error!r}")
                    self._set(game_id, state=was, step="", progress=None,
                              error="" if game_id in self._cancelled else f"It did not work: {error}")
                except Exception as error:  # a bug here must not leave the game stuck on "working"
                    self.log(f"portmaster: {kind} {game_id}: unexpected {error!r}")
                    self._set(game_id, state=was, step="", progress=None, error="It did not work. See the store's log.")
                finally:
                    with self._lock:
                        self._cancelled.discard(game_id)

    def _stop_if_asked(self, game_id: str) -> None:
        if game_id in self._cancelled:
            raise Refused("Stopped.")

    def _wanted(self, game: dict) -> dict:
        """The download to install: the tested one for a tested port, else the list's."""
        if not self._listed:
            raise Refused("PortMaster's list has not come yet. Try again in a moment.")
        if game["entry"]:
            pin = game["entry"]["portmaster"]
            port = game["port"] or {}
            if port.get("md5") == pin["md5"]:
                return port
            # PortMaster has a newer version than the one tested: the tested one, from
            # the release it came in, which GitHub keeps.
            items = port.get("items") or []
            return {"name": pin["port"], "url": pin["url"], "md5": pin["md5"], "size": pin["size"],
                    "items": items, "title": game["entry"]["title"], "script": "", "folder": pin["port"]}
        if game["port"] is None:
            raise Refused("That game is no longer in PortMaster's list.")
        return game["port"]

    def _files_here(self, game: dict) -> bool:
        """Whether the port's files are installed already, for another entry of it."""
        with self._lock:
            return any(noted.get("port") == game["name"] for noted in self._installed.values())

    def _install(self, game: dict) -> None:
        game_id = game["id"]
        self._set(game_id, state="working", step="Downloading", progress=0.0, error="")
        shared = next((noted for noted in self._installed.values() if noted.get("port") == game["name"]), None)
        if shared is not None:
            want = {"md5": shared.get("md5", ""), "items": list(shared.get("items") or []),
                    "script": shared.get("script", "")}
            self.log(f"portmaster: {game_id}: the port {game['name']} is installed already, for another entry")
        else:
            want = self._wanted(game)
            if not want.get("items"):
                raise Refused("PortMaster's list no longer says what this port's download holds.")
            self._check_room(game_id, want["size"])
            zip_file = self._download(game_id, want)
            try:
                self._stop_if_asked(game_id)
                self._set(game_id, step="Unpacking", progress=None)
                self._unpack(game_id, zip_file, want["items"])
            finally:
                zip_file.unlink(missing_ok=True)
        self._set(game_id, step="Adding it to the menu", progress=None)
        try:
            run = self._run_for(game, want)
            self._write_entry(game, want, run)
        except (Refused, ValueError, OSError):
            if shared is None:
                self._take_off(want["items"])
            raise
        with self._lock:
            self._installed[game_id] = self._read_note(game_id)
            self._status[game_id] = {"state": "installed", "step": "", "progress": None, "error": ""}
            self._rev += 1
        self.log(f"portmaster: {game_id}: installed ({'tested' if game['entry'] else 'not tested'}); "
                 f"{self._free()} bytes free now")

    def _download(self, game_id: str, want: dict) -> Path:
        """The port's zip, checked against its size and MD5, in the downloads folder."""
        if not want["url"].startswith(self.allowed):
            raise Refused("That download is not from PortMaster.")
        target = self.downloads_dir / (re.sub(r"[^A-Za-z0-9._-]", "_", want.get("name") or game_id) + ".zip")
        part = target.with_name(target.name + ".part")
        for attempt in range(1, TRIES + 1):
            digest, done = hashlib.md5(), 0
            try:
                request = urllib.request.Request(want["url"], headers={"User-Agent": AGENT})
                with urllib.request.urlopen(request, timeout=60) as answer, open(part, "wb") as out:
                    while True:
                        self._stop_if_asked(game_id)
                        chunk = answer.read(CHUNK)
                        if not chunk:
                            break
                        done += len(chunk)
                        if done > want["size"]:
                            raise Refused("The download is bigger than PortMaster's list says.")
                        digest.update(chunk)
                        out.write(chunk)
                        if int(100 * done / want["size"]) != int(100 * (done - len(chunk)) / want["size"]):
                            self._set(game_id, progress=min(1.0, done / want["size"]))  # each 1%
                break
            except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
                part.unlink(missing_ok=True)
                if attempt == TRIES or game_id in self._cancelled:
                    raise Refused(f"Could not download it from PortMaster: {getattr(error, 'reason', error)}") from error
                self.log(f"portmaster: {game_id}: download: {error} (try {attempt} of {TRIES}); trying again")
                time.sleep(3.0 * attempt)
            except Exception:
                part.unlink(missing_ok=True)
                raise
        if done != want["size"] or digest.hexdigest() != want["md5"]:
            part.unlink(missing_ok=True)
            self.log(f"portmaster: {game_id}: got {done} bytes, MD5 {digest.hexdigest()}; "
                     f"wanted {want['size']}, {want['md5']}")
            raise Refused("The download is not the one PortMaster's list names.")
        os.replace(part, target)
        return target

    def _unpack(self, game_id: str, zip_file: Path, items: list[str]) -> None:
        """The port's files into the ports folder, by way of a staging folder of its own,
        so a failure leaves nothing half there. Only its own items are taken."""
        busy = [item for item in items if (self.ports_dir / item).exists() or (self.ports_dir / item).is_symlink()]
        if busy:
            owner = next((noted["id"] for noted in self._installed.values() if set(busy) & set(noted.get("items") or [])), "")
            if owner:
                raise Refused(f"Another game's files have the same names: {owner}.")
            for item in busy:  # left by an install that was cut short
                self.log(f"portmaster: {game_id}: clearing away {item}, which nothing installed owns")
                self._delete(self.ports_dir / item)
        stage = self.staging / game_id
        shutil.rmtree(stage, ignore_errors=True)
        stage.mkdir(parents=True)
        try:
            with zipfile.ZipFile(zip_file) as archive:
                for member in archive.infolist():
                    self._stop_if_asked(game_id)
                    name = member.filename
                    parts = PurePosixPath(name).parts
                    if (not parts or name.startswith("/") or "\\" in name or ".." in parts
                            or parts[0] not in items):
                        if parts and parts[0] not in items:
                            continue  # not one of the port's items: left in the zip
                        raise Refused("The download holds a file outside its own folder.")
                    target = stage.joinpath(*parts)
                    mode = (member.external_attr >> 16) & 0o177777
                    if member.is_dir():
                        target.mkdir(parents=True, exist_ok=True)
                        continue
                    target.parent.mkdir(parents=True, exist_ok=True)
                    if stat.S_ISLNK(mode):
                        link = archive.read(member).decode("utf-8", "replace")
                        if not _link_inside(parts, link):
                            raise Refused("The download holds a link outside its own folder.")
                        os.symlink(link, target)
                        continue
                    with archive.open(member) as source, open(target, "wb") as out:
                        shutil.copyfileobj(source, out, CHUNK)
                    # Handhelds keep ports on FAT cards, where every file runs, so the
                    # zips seldom say which do: a program or a script does.
                    if mode & 0o111 or _runnable(target):
                        target.chmod(0o755)
            for item in items:
                if (stage / item).exists() or (stage / item).is_symlink():
                    os.replace(stage / item, self.ports_dir / item)
        finally:
            shutil.rmtree(stage, ignore_errors=True)

    def _run_for(self, game: dict, want: dict) -> dict:
        """How the entry starts the game: a tested entry's "run", or the port's own
        launch script through the console's stand-in."""
        if game["entry"]:
            run = game["entry"]["run"]
            start = self.ports_dir / (run["dir"] or str(PurePosixPath(run["program"]).parent))
            program = self.ports_dir / run["program"]
            if not program.is_file():
                raise Refused("The download does not hold the program that was tested.")
            program.chmod(program.stat().st_mode | 0o111)
            return {"start": start, "command": ["./" + os.path.relpath(program, start)] + run["args"],
                    "env": run["env"], "keys": run["keys"], "seed": run["seed"], "input": game["entry"]["input"],
                    "controls": game["entry"]["controls"]}
        script_name = want.get("script") or next((i for i in want["items"] if i.endswith(".sh")), "")
        script_file = self.ports_dir / script_name
        if not script_name or not script_file.is_file():
            raise Refused("The download has no launch script.")
        text = script_file.read_text(encoding="utf-8", errors="replace")
        lacking = needs(text)
        if lacking:
            raise Refused(f"It needs {lacking}, which this console does not have yet.")
        folder = next((i for i in want["items"] if not i.endswith(".sh")), "")
        lacking = missing_libraries(text, self.ports_dir / folder, self.ldd)
        if lacking:
            # Libraries the handhelds' own systems have: Debian names them otherwise.
            self.log(f"portmaster: {game['id']}: its programs need {', '.join(lacking)}")
            raise Refused(f"It needs {', '.join(lacking[:3])}" + (" and more" if len(lacking) > 3 else "")
                          + ", which this console does not have.")
        keys = keys_for(text, self.ports_dir / folder, self.control)
        return {"start": self.ports_dir, "command": ["bash", "./" + script_name], "env": {}, "keys": keys,
                "seed": [], "input": ["pad"], "controls": UNTESTED_KEYED if keys else UNTESTED_PAD,
                "gmloader": "gmloader" in text}

    def _script(self, game: dict, title: str, run: dict) -> str:
        def fill(value: str) -> str:
            return value.replace("{dir}", str(run["start"])).replace("{home}", str(Path.home()))
        lines = [
            "#!/bin/sh",
            f"# Written by the console's store for {title!r}, from PortMaster. Changes here are",
            "# lost when it is installed again; remove the game from Get Games to delete it.",
            f"cd {shlex.quote(str(run['start']))} || exit 1",
            # Where the console's stand-in for PortMaster's control folder finds the ports.
            f"export PM_CONSOLE_PORTS={shlex.quote(str(self.root))}",
        ]
        lines += [f"export {name}={shlex.quote(fill(value))}" for name, value in sorted(run["env"].items())]
        # GameMaker's loader makes its window before it asks for OpenGL ES.
        lines += entries.for_the_console(run["env"], es_first=any("gmloader" in word for word in run["command"])
                                         or bool(run.get("gmloader")))
        lines.append(f"mkdir -p {shlex.quote(str(self.logs))}")
        command = " ".join(shlex.quote(fill(word)) for word in run["command"])
        lines.append(f"exec {command} >{shlex.quote(str(self.logs / (PREFIX + game['id'] + '.log')))} 2>&1")
        return "\n".join(lines) + "\n"

    def _write_entry(self, game: dict, want: dict, run: dict) -> None:
        entry = self.games_dir / (PREFIX + game["id"])
        part = self.games_dir / ("." + entry.name + ".part")
        shutil.rmtree(part, ignore_errors=True)
        part.mkdir(parents=True)
        row = self._row(game["id"])
        for seed in run["seed"]:  # first settings, never written over: after the first run, the player's
            target = Path(seed["file"]).expanduser()
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                seeding = target.with_name(target.name + ".part")
                seeding.write_text(seed["text"], encoding="utf-8")
                os.replace(seeding, target)
        (part / "run.sh").write_text(self._script(game, row["title"], run), encoding="utf-8")
        keys = run["keys"]
        listing = {
            "title": row["title"],
            "description": row["description"],
            "info": run["controls"],
            "input": [way for way in catalogue.INPUTS if way in run["input"] or (keys and way == "pad")],
            "command": "sh run.sh",
            # Not read by the menu: whose entry this is, and which port's files it uses.
            "store": {"source": self.id, "id": game["id"], "port": game["name"], "md5": want.get("md5", ""),
                      "items": list(want["items"]), "script": want.get("script", ""), "title": row["title"],
                      "controls": run["controls"], "tested": bool(game["entry"])},
        }
        if keys:
            listing["keys"] = dict(keys)
        cover = self.cover_file(f"pm-{game['name']}") if row["cover"] else None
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

    def _remove(self, game: dict) -> None:
        game_id = game["id"]
        self._set(game_id, state="working", step="Removing", progress=None, error="")
        with self._lock:
            noted = self._installed.get(game_id, {})
            others = [n for other, n in self._installed.items() if other != game_id and n.get("port") == noted.get("port")]
        shutil.rmtree(self.games_dir / (PREFIX + game_id), ignore_errors=True)
        if not others:  # no other entry starts this port: its files go too
            self._take_off(list(noted.get("items") or []))
        with self._lock:
            self._installed.pop(game_id, None)
            if game["port"] is None and game["entry"] is None:
                self._status.pop(game_id, None)  # gone from the list: gone from here
            else:
                self._status[game_id] = self._fresh(game_id)
            self._rev += 1
        self.log(f"portmaster: {game_id}: removed" + (" (its port stays, for " + others[0].get("id", "?") + ")" if others else ""))

    def _take_off(self, items: list[str]) -> None:
        for item in items:
            if item and "/" not in item and item not in (".", ".."):
                self._delete(self.ports_dir / item)

    def _delete(self, path: Path) -> None:
        if path.is_symlink() or path.is_file():
            path.unlink(missing_ok=True)
        elif path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
