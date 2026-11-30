"""Get Games' Internet Archive source: the MS-DOS games of the Internet Archive's
Software Library (archive.org/details/softwarelibrary_msdos_games, 8,945 of them on
2026-11-26), searched and downloaded when a player asks, and started on the console's
own DOSBox as the Archive starts them in a browser.

It is off unless ~/store/config.json says "archive": true (main.py; setup-archive.sh).
The Archive offers these games for anyone to play in a browser or download, and most
are still under their makers' copyright; its terms grant access "for scholarship and
research purposes only". A console's owner turns it on knowing that.

What it lists. Most played: the collection's games by downloads, fetched as the source
opens and kept for when the Archive cannot be reached. Search: a phone's words, matched
against titles (advancedsearch.php, no account). Installed.

Installing. The game's record (archive.org/metadata/ID) says how the Archive runs it:
"emulator": "dosbox", a zip that is its C: drive, and "emulator_start", the program
or batch file to start in it ("TrafficD/IAFIX.BAT"). The zip is downloaded and checked
against the MD5 in the record, unpacked into ~/store/archive/games/<id>, and the menu
entry ~/games/archive-<id> starts DOSBox with a settings file of the console's: the
TV's whole screen, C: mounted on the game's folder, and the start command run.

Phones. The Archive does not say whether a game is played with a mouse, so phones get
the gamepad (its buttons press the keys most DOS games use) and can switch to the
console's touchpad (menu/pi/pad_host.py): "input": ["pad", "mouse", "keyboard"].
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import shutil
import stat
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
from gog import DOS_KEYS, _link_inside
from store import COVER_KINDS, KEEP_FREE, MAX_COVER, ROOM_PER_BYTE, Refused, _amount

ARCHIVE = "https://archive.org"
COLLECTION = "softwarelibrary_msdos_games"
PREFIX = "archive-"
AGENT = "open-game-console-store"
MAX_JSON = 8 * 1024 * 1024
CHUNK = 256 * 1024
TRIES = 3
POPULAR = 60   # games in Most played
RESULTS = 60   # the most a search shows
MAX_QUERY = 60
UNSTOPPABLE = ("Adding it to the menu", "Removing")
# The command the Archive starts a game with: a path in its zip, perhaps with words
# after it. Nothing else, and never a second line: DOSBox runs it.
START = re.compile(r"^[A-Za-z0-9_\-.~/\\!#$%()+, ]{1,120}$")
CONTROLS = ("Phone: the gamepad's D-pad presses the arrows, A Ctrl, B Alt, X Space, Y Shift, Start Enter, "
            "Select Esc; switch it to the touchpad for a game played with a mouse. Not tested on this console.")
# DOSBox's settings for an Archive game: the TV's whole screen, the game's zip as C:,
# and no joystick. Phones and controllers press keys in DOS games (the entry's "keys"),
# and a controller DOSBox made a DOS joystick of read as held down in some games:
# Traffic Department 2192's menu ran through its choices by itself with a pad plugged
# in (wizardbox, 2026-11-26), and its setup said "Keyboard Only" once it was off.
SETTINGS = """\
# Written by the console's store for {title}, from the Internet Archive.
[sdl]
fullscreen=true
fullresolution=desktop
output=opengl

[render]
aspect=true

[cpu]
core=auto
cycles=auto

[joystick]
joysticktype=none

[autoexec]
@echo off
mount c "{folder}"
c:
{steps}
exit
"""


def game_id(identifier: str, taken: set) -> str:
    """A menu entry's id for an Archive item: its identifier in the console's letters,
    without the collection's "msdos_" ("traffic-department-2192-1994")."""
    words = re.sub(r"^msdos[_-]", "", identifier, flags=re.I)
    words = re.sub(r"[^a-z0-9-]+", "-", words.lower()).strip("-")
    if len(words) > 50:
        words = words[:43].rstrip("-") + "-" + hashlib.md5(identifier.encode()).hexdigest()[:6]
    if not catalogue.GAME_ID.match(words):
        words = "game-" + hashlib.md5(identifier.encode()).hexdigest()[:10]
    return words if words not in taken else words[:56] + "-" + hashlib.md5(identifier.encode()).hexdigest()[:5]


def query_for(words: str) -> str:
    """The Archive's search for a player's words: every word in the title, within the
    collection. Only letters, digits and spaces reach it."""
    plain = re.sub(r"[^\w ]+", " ", words, flags=re.UNICODE).split()[:8]
    terms = " AND ".join(f"title:({word})" for word in plain)
    return f"collection:{COLLECTION}" + (f" AND {terms}" if terms else "")


def start_steps(start: str) -> str:
    """The [autoexec] lines that start a game, from the Archive's "emulator_start": the
    folder to go into, then the program (a batch file through `call`, so the lines
    after it still run)."""
    if not START.match(start) or ".." in re.split(r"[\\/]", start):
        raise Refused("The Internet Archive does not say how to start it in a way this console takes.")
    path, _, words = start.strip().partition(" ")
    parts = [p for p in re.split(r"[\\/]", path) if p]
    if not parts:
        raise Refused("The Internet Archive does not say how to start it.")
    steps = ["cd \\" + "\\".join(parts[:-1])] if len(parts) > 1 else ["cd \\"]
    program = parts[-1] + (" " + words.strip() if words.strip() else "")
    steps.append(("call " if parts[-1].lower().endswith(".bat") else "") + program)
    return "\n".join(steps)


class Archive:
    """The Internet Archive source of Get Games (hub.py has what a source is)."""

    id = "archive"
    title = "Internet Archive"
    about = "MS-DOS games from the Internet Archive's software library: search, and play in DOSBox."

    def __init__(self, *, home: Path, games_dir: Path, log: Callable[[str], None] = print,
                 hardware: Optional[dict] = None, keep_free: int = KEEP_FREE,
                 free_space: Optional[Callable[[], int]] = None, card: Optional[threading.Lock] = None,
                 console: str = "open game console", address: str = "", archive: str = ARCHIVE,
                 dosbox: Optional[str] = None) -> None:
        self.home = home
        self.games_dir = games_dir
        self.root = home / "archive"
        self.games_root = self.root / "games"
        self.downloads_dir = self.root / "downloads"
        self.staging = self.root / "staging"
        self.saved = self.root / "popular.json"
        self.covers = home / "covers"
        self.logs = home / "logs"
        self.log = log
        self.hardware = hardware
        self.keep_free = keep_free
        self.free_space = free_space or (lambda: shutil.disk_usage(self.root).free)
        self.card = card or threading.Lock()
        self.console = console
        self.address = address
        self.archive = archive.rstrip("/")
        self._given_dosbox = dosbox
        self.dosbox = ""

        self._lock = threading.RLock()
        self._rev = 0
        self._notice = ""
        self._items: dict[str, dict] = {}       # game id -> the Archive's record of it
        self._ids: dict[str, str] = {}          # identifier -> game id
        self._popular: list[str] = []
        self._results: list[str] = []
        self._query = ""
        self._installed: dict[str, dict] = {}   # game id -> its menu entry's "store" note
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
        for folder in (self.games_root, self.downloads_dir, self.covers, self.logs):
            folder.mkdir(parents=True, exist_ok=True)
        if self._given_dosbox is not None:
            self.dosbox = self._given_dosbox
        else:
            path = os.pathsep.join([os.environ.get("PATH") or "/usr/bin:/bin", "/usr/games", "/usr/local/games"])
            self.dosbox = shutil.which("dosbox", path=path) or ""
        self.log(f"archive: DOSBox {'at ' + self.dosbox if self.dosbox else 'missing'}")
        with self._lock:
            self._installed = self._ours()
            for gid, noted in self._installed.items():
                self._add(dict(noted.get("item") or {}, identifier=noted["identifier"]), gid)
                self._status[gid] = {"state": "installed", "step": "", "progress": None, "error": ""}
            try:
                saved = json.loads(self.saved.read_text(encoding="utf-8"))
                self._popular = [self._add(item) for item in saved.get("items") or [] if self._good(item)]
            except (OSError, ValueError, AttributeError):
                pass
        threading.Thread(target=self._fetch_popular, daemon=True).start()
        threading.Thread(target=self._work, daemon=True).start()

    def close(self) -> None:
        with self._lock:
            self._closing = True
            self._wake.notify_all()

    def _ours(self) -> dict[str, dict]:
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
            if (isinstance(noted, dict) and noted.get("source") == self.id and isinstance(noted.get("identifier"), str)
                    and noted.get("id") == folder.name[len(PREFIX):]):
                found[noted["id"]] = noted
        return found

    @staticmethod
    def _good(item: object) -> bool:
        return isinstance(item, dict) and isinstance(item.get("identifier"), str) and \
            re.fullmatch(r"[A-Za-z0-9._-]{1,100}", item["identifier"]) is not None

    def _add(self, item: dict, gid: str = "") -> str:
        """An item the Archive listed, kept under its game id. Call with the lock held."""
        identifier = item["identifier"]
        gid = gid or self._ids.get(identifier) or game_id(identifier, set(self._items))
        creator = item.get("creator")
        if isinstance(creator, list):
            creator = ", ".join(str(c) for c in creator[:2])
        self._items[gid] = {"identifier": identifier, "title": str(item.get("title") or identifier)[:100],
                            "year": str(item.get("year") or "")[:4], "creator": str(creator or "")[:80],
                            "downloads": int(item.get("downloads") or 0) if str(item.get("downloads") or "0").isdigit() else 0}
        self._ids[identifier] = gid
        self._status.setdefault(gid, self._fresh())
        return gid

    def _fresh(self) -> dict:
        return {"state": "get", "step": "", "progress": None, "error": ""}

    # -------------------------------------------------------- asking the Archive

    def _get(self, url: str, *, raw: bool = False, most: int = MAX_JSON, timeout: float = 20) -> object:
        request = urllib.request.Request(url, headers={"User-Agent": AGENT})
        with urllib.request.urlopen(request, timeout=timeout) as answer:
            body = answer.read(most + 1)
        if len(body) > most:
            raise ValueError("the Archive's answer is too big")
        return body if raw else json.loads(body)

    def _search(self, query: str, rows: int) -> list[dict]:
        fields = "".join(f"&fl[]={name}" for name in ("identifier", "title", "year", "creator", "downloads"))
        url = (f"{self.archive}/advancedsearch.php?q={urllib.parse.quote(query)}{fields}"
               f"&sort[]=downloads+desc&rows={rows}&page=1&output=json")
        docs = (self._get(url).get("response") or {}).get("docs") or []
        return [doc for doc in docs if self._good(doc)]

    def _fetch_popular(self) -> None:
        try:
            items = self._search(query_for(""), POPULAR)
            if not items:
                raise ValueError("it listed no games")
            with self._lock:
                self._popular = [self._add(item) for item in items]
                self._notice = ""
                self._rev += 1
            part = self.saved.with_name(self.saved.name + ".part")
            part.write_text(json.dumps({"items": items}) + "\n", encoding="utf-8")
            os.replace(part, self.saved)
            self.log(f"archive: {len(items)} most played games listed")
        except (OSError, ValueError, AttributeError) as error:
            self.log(f"archive: most played: {error!r}")
            with self._lock:
                self._notice = ("Could not reach the Internet Archive. These are the games listed before."
                                if self._popular else "Could not reach the Internet Archive.")
                self._rev += 1

    def search(self, words: object) -> dict:
        """A phone's search: its results become the Search section, on both screens."""
        text = " ".join(str(words or "").split())[:MAX_QUERY]
        if not re.search(r"\w", text):
            raise Refused("Type a word of the game's name.")
        try:
            items = self._search(query_for(text), RESULTS)
        except (OSError, ValueError, AttributeError) as error:
            self.log(f"archive: search {text!r}: {error!r}")
            raise Refused("Could not reach the Internet Archive to search.") from error
        with self._lock:
            self._results = [self._add(item) for item in items]
            self._query = text
            self._section = "search"
            self._rev += 1
        self.log(f"archive: search {text!r}: {len(items)} found")
        return {"found": len(items)}

    # --------------------------------------------------------------- the rows

    def _row(self, gid: str) -> dict:
        """A game as both screens show it (as the other sources' rows). Call with the
        lock held."""
        item = self._items.get(gid, {})
        status = self._status.get(gid) or self._fresh()
        noted = self._installed.get(gid, {})
        state, why = status["state"], ""
        if state == "get" and not self.dosbox:
            state, why = "no", "It needs DOSBox, which this console does not have yet."
        words = ", ".join(w for w in (item.get("year"), item.get("creator")) if w)
        about = (words + ". " if words else "") + "An MS-DOS game from the Internet Archive's software library."
        return {"key": gid, "id": gid, "itch": 0, "title": item.get("title") or str(noted.get("title") or gid),
                "author": item.get("creator", ""), "description": about, "controls": CONTROLS,
                "page": f"https://archive.org/details/{item['identifier']}" if item else "",
                "size": int(noted.get("size") or 0), "cover": f"ia-{gid}" if item else "", "free": True,
                "state": state, "step": status["step"], "progress": status["progress"], "error": status["error"],
                "update": False, "why": why, "badge": catalogue.fit([], self.hardware, tested=False)}

    def summary(self) -> dict:
        with self._lock:
            states = [status["state"] for status in self._status.values()]
        return {"installed": states.count("installed"), "busy": any(s in ("queued", "working") for s in states)}

    def snapshot(self) -> dict:
        free = self._free()
        with self._lock:
            games = [self._row(gid) for gid in self._status
                     if self._status[gid]["state"] != "get" or self._status[gid]["error"]]
            return {
                "rev": self._rev, "console": self.console, "address": self.address,
                "signsIn": False, "account": None, "offline": False, "signin": "",
                "searches": True, "query": self._query,
                "ready": True, "notice": self._notice, "free": free, "games": games,
                "owned": None, "ownedRev": 0, "ownedNote": "",
                "hardware": catalogue.hardware_words(self.hardware["board"], self.hardware["memory"])
                if self.hardware else "",
                "sections": self._sections(), "section": self._chosen_section(), "filter": "all",
                "badges": [{"level": level, "label": label, "meaning": meaning}
                           for level, (label, meaning) in catalogue.BADGES.items()],
                "credit": "From the Internet Archive's software library. Each game belongs to its makers.",
            }

    def _sections(self) -> list[dict]:
        out = []
        if self._query:
            out.append({"id": "search", "title": f"Search: {self._query}"})
        out.append({"id": "popular", "title": "Most played"})
        if any(status["state"] != "get" for status in self._status.values()):
            out.append({"id": "installed", "title": "Installed"})
        return out

    def _chosen_section(self) -> str:
        ids = [section["id"] for section in self._sections()]
        return self._section if self._section in ids else "popular"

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
            if section == "search":
                chosen = list(self._results)
            elif section == "installed":
                chosen = sorted((gid for gid, s in self._status.items() if s["state"] != "get"),
                                key=lambda gid: str(self._items.get(gid, {}).get("title", gid)).casefold())
            else:
                chosen = list(self._popular)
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
        """A game's picture, the Archive's tile for it, fetched the first time a screen
        asks for it."""
        if not key.startswith("ia-"):
            return None
        with self._lock:
            item = self._items.get(key[3:])
            if item is None or key in self._cover_missing:
                return self._cover(key)
            guard = self._cover_locks.setdefault(key, threading.Lock())
        with guard:
            found = self._cover(key)
            if found is not None:
                return found
            try:
                picture = self._get(f"{self.archive}/services/img/{urllib.parse.quote(item['identifier'])}",
                                    raw=True, most=MAX_COVER)
                suffix = next((s for magic, s in COVER_KINDS if picture.startswith(magic)), "")
                if not suffix:
                    raise ValueError("not a PNG or JPEG the menu can show")
            except (OSError, ValueError) as error:
                self.log(f"archive: cover for {key}: {error}")
                with self._lock:
                    self._cover_missing.add(key)
                return None
            part = self.covers / (key + ".part")
            part.write_bytes(picture)
            os.replace(part, self.covers / (key + suffix))
            return self.covers / (key + suffix)

    # ------------------------------------------------------ installing and removing

    def _set(self, gid: str, **changes) -> None:
        with self._lock:
            self._status.setdefault(gid, self._fresh()).update(changes)
            self._rev += 1

    def _known(self, gid: object) -> str:
        with self._lock:
            if isinstance(gid, str) and gid in self._items:
                return gid
        raise Refused("That game is not in the Internet Archive's list here.")

    def install(self, gid: object) -> None:
        gid = self._known(gid)
        if not self.dosbox:
            raise Refused("It needs DOSBox, which this console does not have yet.")
        with self._lock:
            status = self._status.setdefault(gid, self._fresh())
            if status["state"] != "get":
                raise Refused("That game is already installed, or on its way.")
            try:
                self._check_room(gid, 0)
            except Refused as refusal:
                status["error"] = str(refusal)
                self._rev += 1
                raise
            self._cancelled.discard(gid)
            status.update(state="queued", step="Waiting", progress=None, error="")
            self._jobs.append(("install", gid))
            self._rev += 1
            self._wake.notify_all()

    def update(self, gid: object) -> None:
        raise Refused("The Internet Archive's games have no updates here: remove it and install it again.")

    def remove(self, gid: object) -> None:
        gid = self._known(gid)
        with self._lock:
            status = self._status.get(gid)
            if status is None or status["state"] != "installed":
                raise Refused("That game is not installed.")
            status.update(state="queued", step="Waiting", progress=None, error="")
            self._jobs.append(("remove", gid))
            self._rev += 1
            self._wake.notify_all()

    def entry(self, gid: object) -> Path:
        """An installed game's menu entry, the folder Play starts (hub.py)."""
        gid = self._known(gid)
        with self._lock:
            status = self._status.get(gid)
            if status is None or status["state"] != "installed":
                raise Refused("That game is not installed.")
        return self.games_dir / (PREFIX + gid)

    def cancel(self, gid: object) -> None:
        gid = self._known(gid)
        with self._lock:
            status = self._status.get(gid) or {}
            if ("install", gid) in self._jobs:
                self._jobs.remove(("install", gid))
                status.update(state="get", step="", progress=None)
                self._rev += 1
                return
            if status.get("state") != "working" or status.get("step") in UNSTOPPABLE:
                raise Refused("There is nothing to stop.")
            self._cancelled.add(gid)
            status.update(step="Stopping")
            self._rev += 1

    def _check_room(self, gid: str, size: int) -> None:
        free = self._free()
        if free is None:
            return
        need = size * ROOM_PER_BYTE
        if free - need >= self.keep_free:
            return
        self.log(f"archive: {gid}: not enough room: needs about {need} bytes, {free} free")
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
                kind, gid = self._jobs.popleft()
            with self.card:
                was = "get" if kind == "install" else "installed"
                try:
                    if kind == "install":
                        self._install(gid)
                    else:
                        self._remove(gid)
                except Refused as error:
                    stopped = gid in self._cancelled
                    self.log(f"archive: {kind} {gid}: {'stopped' if stopped else error}")
                    self._set(gid, state=was, step="", progress=None, error="" if stopped else str(error))
                except (OSError, ValueError, zipfile.BadZipFile) as error:
                    self.log(f"archive: {kind} {gid}: {error!r}")
                    self._set(gid, state=was, step="", progress=None,
                              error="" if gid in self._cancelled else f"It did not work: {error}")
                except Exception as error:  # a bug here must not leave the game stuck on "working"
                    self.log(f"archive: {kind} {gid}: unexpected {error!r}")
                    self._set(gid, state=was, step="", progress=None, error="It did not work. See the store's log.")
                finally:
                    with self._lock:
                        self._cancelled.discard(gid)

    def _stop_if_asked(self, gid: str) -> None:
        if gid in self._cancelled:
            raise Refused("Stopped.")

    def _wanted(self, gid: str) -> dict:
        """What the Archive's record says to download and start."""
        identifier = self._items[gid]["identifier"]
        try:
            record = self._get(f"{self.archive}/metadata/{urllib.parse.quote(identifier)}")
        except (OSError, ValueError) as error:
            raise Refused("Could not reach the Internet Archive.") from error
        meta = record.get("metadata") or {}
        if str(meta.get("emulator") or "").lower() != "dosbox" or str(meta.get("emulator_ext") or "zip").lower() != "zip":
            raise Refused("The Internet Archive does not run it in DOSBox, so this console cannot yet.")
        start = str(meta.get("emulator_start") or "")
        steps = start_steps(start)
        zips = [f for f in record.get("files") or [] if isinstance(f, dict) and str(f.get("name", "")).lower().endswith(".zip")
                and f.get("source") == "original" and "/" not in str(f.get("name"))]
        if not zips:
            raise Refused("The Internet Archive has no zip of it to download.")
        stem = re.sub(r"^msdos_", "", identifier, flags=re.I).lower()
        chosen = min(zips, key=lambda f: (str(f["name"]).lower()[:-4] != stem, -int(f.get("size") or 0)))
        md5 = str(chosen.get("md5") or "").lower()
        return {"identifier": identifier, "file": str(chosen["name"]), "size": int(chosen.get("size") or 0),
                "md5": md5 if re.fullmatch(r"[0-9a-f]{32}", md5) else "", "start": start, "steps": steps,
                "title": str(meta.get("title") or self._items[gid]["title"])[:100]}

    def _install(self, gid: str) -> None:
        self._set(gid, state="working", step="Downloading", progress=0.0, error="")
        want = self._wanted(gid)
        self._check_room(gid, want["size"])
        target = self.downloads_dir / (gid + ".zip")
        try:
            self._download(gid, want, target)
            self._stop_if_asked(gid)
            self._set(gid, step="Unpacking", progress=None)
            folder = self.games_root / gid
            self._unpack(gid, target, folder)
        finally:
            target.unlink(missing_ok=True)
        self._set(gid, step="Adding it to the menu", progress=None)
        try:
            self._write_entry(gid, want, folder)
        except (Refused, ValueError, OSError):
            shutil.rmtree(folder, ignore_errors=True)
            raise
        with self._lock:
            self._installed[gid] = self._read_note(gid)
            self._status[gid] = {"state": "installed", "step": "", "progress": None, "error": ""}
            self._rev += 1
        self.log(f"archive: {gid}: installed ({want['identifier']}, {want['file']}, starts {want['start']}); "
                 f"{self._free()} bytes free now")

    def _download(self, gid: str, want: dict, target: Path) -> None:
        url = f"{self.archive}/download/{urllib.parse.quote(want['identifier'])}/{urllib.parse.quote(want['file'])}"
        size = want["size"] or None
        part = target.with_name(target.name + ".part")
        for attempt in range(1, TRIES + 1):
            digest, done = hashlib.md5(), 0
            try:
                request = urllib.request.Request(url, headers={"User-Agent": AGENT})
                with urllib.request.urlopen(request, timeout=60) as answer, open(part, "wb") as out:
                    while True:
                        self._stop_if_asked(gid)
                        chunk = answer.read(CHUNK)
                        if not chunk:
                            break
                        done += len(chunk)
                        if size is not None and done > size:
                            raise Refused("The download is bigger than the Internet Archive says.")
                        digest.update(chunk)
                        out.write(chunk)
                        if size and int(100 * done / size) != int(100 * (done - len(chunk)) / size):
                            self._set(gid, progress=min(1.0, done / size))
                break
            except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
                part.unlink(missing_ok=True)
                if attempt == TRIES or gid in self._cancelled:
                    raise Refused(f"Could not download it from the Internet Archive: {getattr(error, 'reason', error)}") from error
                self.log(f"archive: {gid}: download: {error} (try {attempt} of {TRIES}); trying again")
                time.sleep(3.0 * attempt)
            except Exception:
                part.unlink(missing_ok=True)
                raise
        if (size is not None and done != size) or (want["md5"] and digest.hexdigest() != want["md5"]):
            part.unlink(missing_ok=True)
            self.log(f"archive: {gid}: got {done} bytes, MD5 {digest.hexdigest()}; wanted {size}, {want['md5']}")
            raise Refused("The download is not the one the Internet Archive names.")
        os.replace(part, target)

    def _unpack(self, gid: str, zip_file: Path, folder: Path) -> None:
        """The zip, which is the game's C: drive, into its folder, by way of a staging
        folder so a failure leaves nothing half there."""
        stage = self.staging / gid
        shutil.rmtree(stage, ignore_errors=True)
        stage.mkdir(parents=True)
        try:
            with zipfile.ZipFile(zip_file) as archive:
                for member in archive.infolist():
                    self._stop_if_asked(gid)
                    name = member.filename.replace("\\", "/")
                    parts = PurePosixPath(name).parts
                    if not parts:
                        continue
                    if name.startswith("/") or ".." in parts or ":" in parts[0]:
                        raise Refused("The download holds a file outside its own folder.")
                    target = stage.joinpath(*parts)
                    mode = (member.external_attr >> 16) & 0o177777
                    if member.is_dir() or name.endswith("/"):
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
            if folder.exists():
                shutil.rmtree(folder)
            os.replace(stage, folder)
        finally:
            shutil.rmtree(stage, ignore_errors=True)

    def _write_entry(self, gid: str, want: dict, folder: Path) -> None:
        if '"' in str(folder):
            raise Refused("The game's folder has a name DOSBox cannot mount.")
        conf = folder / "console-dosbox.conf"
        conf.write_text(SETTINGS.format(title=want["title"], folder=folder, steps=want["steps"]), encoding="latin-1",
                        errors="replace")
        entry = self.games_dir / (PREFIX + gid)
        part = self.games_dir / ("." + entry.name + ".part")
        shutil.rmtree(part, ignore_errors=True)
        part.mkdir(parents=True)
        with self._lock:
            row = self._row(gid)
            item = dict(self._items.get(gid, {}))
        log = self.logs / (PREFIX + gid + ".log")
        lines = ["#!/bin/sh",
                 f"# Written by the console's store for {want['title']!r}, from the Internet Archive. Changes",
                 "# here are lost when it is installed again; remove the game from Get Games to delete it.",
                 f"cd {shlex.quote(str(folder))} || exit 1",
                 f"mkdir -p {shlex.quote(str(self.logs))}",
                 f"exec {shlex.quote(self.dosbox)} -conf {shlex.quote(str(conf))} >{shlex.quote(str(log))} 2>&1"]
        (part / "run.sh").write_text("\n".join(lines) + "\n", encoding="utf-8")
        listing = {
            "title": want["title"],
            "description": row["description"],
            "info": CONTROLS,
            # The gamepad first, with the touchpad a switch away (pad_host.py).
            "input": ["pad", "mouse", "keyboard"],
            "keys": dict(DOS_KEYS),
            "command": "sh run.sh",
            # Not read by the menu: whose entry this is, and enough to list it again.
            "store": {"source": self.id, "id": gid, "identifier": want["identifier"], "file": want["file"],
                      "md5": want["md5"], "size": want["size"], "start": want["start"], "title": want["title"],
                      "item": item},
        }
        cover = self.cover_file(f"ia-{gid}")
        if cover is not None:
            shutil.copyfile(cover, part / ("cover" + cover.suffix))
            listing["cover"] = "cover" + cover.suffix
        (part / "game.json").write_text(json.dumps(listing, indent=2) + "\n", encoding="utf-8")
        if entry.exists():
            shutil.rmtree(entry)
        part.rename(entry)

    def _read_note(self, gid: str) -> dict:
        try:
            return json.loads((self.games_dir / (PREFIX + gid) / "game.json").read_text(encoding="utf-8"))["store"]
        except (OSError, ValueError, KeyError):
            return {"id": gid}

    def _remove(self, gid: str) -> None:
        self._set(gid, step="Removing", state="working", progress=None, error="")
        shutil.rmtree(self.games_dir / (PREFIX + gid), ignore_errors=True)
        shutil.rmtree(self.games_root / gid, ignore_errors=True)
        with self._lock:
            self._installed.pop(gid, None)
            self._status[gid] = self._fresh()
            self._rev += 1
        self.log(f"archive: {gid}: removed")
