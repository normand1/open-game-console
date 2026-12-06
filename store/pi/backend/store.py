"""The store: the list of tested games, who is signed in, and installing, updating and
removing them.

It holds no itch.io password or key. Signing in hands butler a one-time code (or, on a
console still being set up, an API key), and butler keeps what it gets for it in its own
database. Every download goes through butler too, under the player's own account.

One job runs at a time, on one thread: a Pi has one SD card to write to. The web server
and the TV read `snapshot()`, which never waits for a job.

An update installs the index's new file beside the old one, as a second install of the
game in butler, and takes the old one off only once the new one is in the menu. An
update that fails leaves the old version as it was.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import secrets
import shutil
import socket
import threading
import time
import urllib.parse
import urllib.request
from collections import deque
from pathlib import Path
from typing import Callable, Optional

import catalogue
import entries
import hardware
import untested
from butlerd import Butlerd, ButlerError, ButlerGone

ITCH = "https://itch.io"
# itch.io shows the code on its own page for the player to copy: the console has no
# address itch.io could send a phone back to.
REDIRECT = "urn:ietf:wg:oauth:2.0:oob"
SCOPE = "itch"
LOCATION = "console"  # butler's name for the one folder games are installed in
COVER_KINDS = ((b"\x89PNG\r\n\x1a\n", ".png"), (b"\xff\xd8\xff", ".jpg"))
MAX_COVER = 3 * 1024 * 1024
STEPS = {"download": "Downloading", "install": "Unpacking", "update": "Updating", "heal": "Repairing"}
# The steps a Stop is not taken in: the game's files are on the card by then.
UNSTOPPABLE = ("Removing", "Adding it to the menu")
# The room on the card an install takes, for each byte of the file itch.io sends: the
# download, and its files unpacked beside it until butler deletes it. A guess until a
# real install is measured: the log gives both sizes after each one.
ROOM_PER_BYTE = 3
# What an install must leave free on the card. The console writes its logs, the games
# their saves, and updates their files there, and a full card fails in ways that are
# hard to see.
KEEP_FREE = 1_000_000_000
# What an untested game's menu entry says of its controls.
UNTESTED_CONTROLS = "Not tested: phones are game controllers in it. It may need a keyboard."
# One PortMaster has ported: phones press the keys its port presses (untested.keys_for).
UNTESTED_KEYED = "Not tested: phones press the keys PortMaster's version of it uses."
# The key maps, beside the index that ships (dev/portmaster_keys.py makes it).
KEYMAPS = "portmaster-keys.json"
# The account's own games: as many as a phone's page can list, which is more than most
# libraries hold; a library past it is cut there, and says so.
OWNED_MOST = 1000
# A phone back on the page (from buying a game on itch.io, say) asks for the list again;
# itch.io is asked at most this often, in seconds, however many phones ask.
OWNED_AGAIN = 15
# butler's code for a network that failed ("There is no Internet connection"), and how
# often, and after how long, a download is tried again when it says so.
NETWORK_DOWN = 9000
NETWORK_TRIES = 3
NETWORK_WAIT = 3.0
# What the certified games can be narrowed to.
FILTERS = ("all", "free", "paid")
# The account's games' pictures fetched at most, one after another.
OWNED_COVERS = 300
PLATFORMS = (("windows", "Windows"), ("osx", "macOS"), ("linux", "Linux"))
# The folder inside each install that is butler's own, not the game's.
BUTLERS = ".itch"


class Refused(Exception):
    """Something the store will not do, in words for the player's screen."""


def lan_address() -> str:
    """This machine's address on the local network, or "" when it has none."""
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("10.255.255.255", 1))  # nothing is sent: this only picks a route
        return probe.getsockname()[0]
    except OSError:
        return ""
    finally:
        probe.close()


def _amount(size: int) -> str:
    """A size for the screens: megabytes below a gigabyte, gigabytes to one place above."""
    if size < 999_500_000:
        return f"{max(1, round(size / 1_000_000))} MB"
    return f"{size / 1_000_000_000:.1f}".removesuffix(".0") + " GB"


def _whole(value: object) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 0


def _have(cave: dict, noted: Optional[dict]) -> dict:
    """The file an install holds: butler's record of it, else what its menu entry noted."""
    upload = cave.get("upload") if isinstance(cave.get("upload"), dict) else {}
    noted = noted or {}
    return {
        "file": str(upload.get("filename") or noted.get("file") or ""),
        "upload": _whole(upload.get("id")) or _whole(noted.get("upload")),
        "size": _whole(upload.get("size")) or _whole(noted.get("size")),
    }


def _newer(game: dict, have: Optional[dict]) -> bool:
    """Whether the index names another file than the one installed."""
    if game.get("retired") or game.get("untested") or not have or not have["file"]:
        return False  # nothing to compare with
    want = game["itch"]
    return (have["file"] != want["file"]
            or bool(want["upload"] and have["upload"] and have["upload"] != want["upload"])
            or bool(want["size"] and have["size"] and have["size"] != want["size"]))


def _pick(game: dict, found: list, noted: Optional[dict]) -> Optional[dict]:
    """Of a game's installs, the one to keep: the menu's, else the index's file, else any."""
    for cave in found:
        if noted and str(cave.get("id")) == noted.get("cave"):
            return cave
    for cave in found:
        if not _newer(game, _have(cave, None)):
            return cave
    return found[0] if found else None


def _folder(cave: Optional[dict]) -> Optional[Path]:
    where = ((cave or {}).get("installInfo") or {}).get("installFolder")
    return Path(where) if where else None


def _same_folder(one: Optional[Path], other: Optional[Path]) -> bool:
    """Whether two installs share a folder. Taking one off, files and all, would then
    take the other's files too."""
    return one is not None and other is not None and one.resolve() == other.resolve()


def _contents(folder: Path) -> tuple[list[str], int]:
    """Everything in an install but folders and butler's own, as paths inside it, and
    the bytes of it all."""
    names, total = [], 0
    for top, folders, files in os.walk(folder):
        here = Path(top)
        if here == folder:
            folders[:] = [name for name in folders if name != BUTLERS]
        # A link to a folder is listed as a file of its own, and not followed.
        for name in files + [name for name in folders if (here / name).is_symlink()]:
            path = here / name
            names.append(path.relative_to(folder).as_posix())
            try:
                total += path.lstat().st_size
            except OSError:
                pass
    return sorted(names), total


class Store:
    """The itch.io source of Get Games (hub.py has what a source is)."""

    id = "itch"
    title = "itch.io"
    about = "Your itch.io account's games, and the ones tested on this console."

    def __init__(self, *, home: Path, games_dir: Path, butler: Optional[Butlerd], index: str,
                 client_id: str = "", console: str = "open game console", address: str = "",
                 log: Callable[[str], None] = print, keep_free: int = KEEP_FREE,
                 free_space: Optional[Callable[[], int]] = None, bundled: Optional[Path] = None,
                 signers: Optional[Path] = None, keymaps: Optional[Path] = None,
                 card: Optional[threading.Lock] = None) -> None:
        self.home = home
        self.games_dir = games_dir
        self.butler = butler
        self.index = index
        self.bundled = bundled  # the index that shipped, when a fetched one cannot be had
        self.signers = signers  # who may sign a fetched index (catalogue.verify)
        # PortMaster's key maps for the games it has ported (untested.keymaps), read as
        # the store opens: the file given, else the one beside the index that ships.
        self.keymaps = keymaps if keymaps is not None else (bundled.parent / KEYMAPS if bundled else None)
        self._keymaps: dict = {}
        self.client_id = client_id
        self.console = console
        self.address = address
        self.log = log
        self.keep_free = keep_free
        self.installs = home / "installs"
        self.runtimes = home / "runtimes"
        self.covers = home / "covers"
        self.logs = home / "logs"
        # The files each install came with. Whatever else is in its folder later, the
        # game wrote, and an update carries it over.
        self.shipped = home / "shipped"
        # The bytes free where games go. The tests give their own, to play a full card.
        self.free_space = free_space or (lambda: shutil.disk_usage(self.installs).free)
        # Held while a job writes to the card. Every source shares one (hub.py): a Pi has
        # one SD card, and one job at a time on it.
        self.card = card or threading.Lock()
        # The board and memory this console has, to set against what each game was
        # tested on (catalogue.fit). None when it is not a board the index can name.
        self.hardware = hardware.detect()

        self._lock = threading.RLock()
        self._rev = 0
        self._games: list[dict] = []
        self._status: dict[str, dict] = {}
        self._account: Optional[dict] = None
        self._profile = 0
        self._offline = False
        self._verifier = ""
        self._notice = ""
        # The account's own games on itch.io (Fetch.ProfileOwnedKeys): None until itch.io
        # has answered for whoever is signed in. Phones read them from /api/owned, and
        # ask again only when _owned_rev moves.
        self._owned: Optional[list[dict]] = None
        self._owned_note = ""
        self._owned_others = 0  # what else the account owns: asset packs, soundtracks, tools...
        self._collections: list[dict] = []  # the account's collections with games: {id, title}
        # The section of the store last chosen, on a phone or with the TV's keys: the TV
        # shows it ("certified", "purchased", or "c" and a collection's number).
        self._section = "certified"
        # Which of the certified games show: "all", "free" or "paid", as last chosen.
        self._filter = "all"
        self._owned_rev = 0
        self._owned_busy = False  # itch.io is being asked now
        self._owned_asked = -OWNED_AGAIN  # time.monotonic() when it was last asked
        self._signing = threading.Lock()
        self._jobs: deque[tuple[str, str]] = deque()
        self._wake = threading.Condition(self._lock)
        self._tasks: dict[str, str] = {}   # game id -> butler's task, while it installs
        self._cancelled: set[str] = set()
        self._closing = False

    # ---------------------------------------------------------------- opening

    def open(self, loaded: Optional[tuple[list[dict], str]] = None) -> None:
        """`loaded`: the index as hub.load_index read it, (games, a line for the
        player); read here when not given. Its itch.io games are this source's."""
        for folder in (self.installs, self.runtimes, self.covers, self.logs, self.shipped):
            folder.mkdir(parents=True, exist_ok=True)
        self._keymaps = untested.keymaps(self.keymaps)
        self.log("this console: " + (catalogue.hardware_words(self.hardware["board"], self.hardware["memory"])
                                     if self.hardware else "not a board the index knows"))
        if loaded is None:
            loaded = catalogue.load(self.index, self.home / "index-saved.json", self.log,
                                    bundled=self.bundled, signers=self.signers)
        games, note = loaded
        games = [game for game in games if "itch" in game]
        with self._lock:
            self._games = games
            self._notice = note
            self._status = {game["id"]: self._fresh(game) for game in games}
        if self.butler is None:
            self._say("The store's installer is missing from this console.")
        else:
            try:
                self._prepare()
            except (ButlerError, ButlerGone, TimeoutError) as error:
                self.log(f"opening: {error}")
                self._say("The store's installer is not answering.")
        threading.Thread(target=self._work, daemon=True).start()
        threading.Thread(target=self._fetch_covers, daemon=True).start()

    def close(self) -> None:
        with self._lock:
            self._closing = True
            self._wake.notify_all()

    def _fresh(self, game: dict) -> dict:
        absent = entries.missing_runtimes(game, self.runtimes)
        return {
            "state": "blocked" if absent else "get", "step": "", "progress": None, "cave": "",
            "have": None, "update": False,
            "error": "This console is missing " + " and ".join(absent) + "." if absent else "",
        }

    def _prepare(self) -> None:
        assert self.butler is not None
        places = self.butler.call("Install.Locations.List", timeout=20).get("installLocations") or []
        if not any(place.get("id") == LOCATION for place in places):
            self.butler.call("Install.Locations.Add", {"id": LOCATION, "path": str(self.installs)}, timeout=20)

        profiles = self.butler.call("Profile.List", timeout=20).get("profiles") or []
        if profiles:
            last = max(profiles, key=lambda p: str(p.get("lastConnected") or ""))
            try:
                # itch's guide: give this a few seconds, so being offline does not hang us.
                last = self.butler.call("Profile.UseSavedLogin", {"profileId": last.get("id")}, timeout=8).get("profile") or last
                offline = False
            except (ButlerError, TimeoutError) as error:
                self.log(f"saved sign-in not confirmed: {error}")
                offline = True
            self._signed_in(last, offline)
        self._match_installs()

    def _match_installs(self) -> None:
        """Bring the menu's entries into line with what butler has installed."""
        assert self.butler is not None
        caves: dict[int, list[dict]] = {}
        params: dict = {"limit": 200}
        while True:
            page = self.butler.call("Fetch.Caves", params, timeout=30)
            for cave in page.get("items") or []:
                number = (cave.get("game") or {}).get("id")
                if isinstance(number, int):
                    caves.setdefault(number, []).append(cave)
            if not page.get("nextCursor"):
                break
            params = {"limit": 200, "cursor": page["nextCursor"]}

        known = entries.ours(self.games_dir)
        with self._lock:
            listed = {game["id"] for game in self._games}
            for game in self._games:
                found = caves.pop(game["itch"]["game"], [])
                noted = known.get(game["id"])
                cave = _pick(game, found, noted)
                # A second install of one game is an update cut short, or one whose old
                # version could not be taken off. The menu starts the one kept.
                for other in found:
                    if other is cave:
                        continue
                    if cave is not None and _same_folder(_folder(other), _folder(cave)):
                        self.log(f"{game['id']}: a second record of it shares its folder, so is left ({other.get('id')})")
                        continue
                    self.log(f"{game['id']}: taking off a second install of it ({other.get('id')})")
                    self._jobs.append(("tidy", str(other.get("id"))))
                if cave is None:
                    if game["id"] in known:  # its files are gone: so is its menu entry
                        entries.remove(self.games_dir, game["id"])
                    continue
                cave_id = str(cave.get("id"))
                have = _have(cave, noted)
                status = self._status[game["id"]]
                status.update(state="installed", cave=cave_id, have=have, update=_newer(game, have), error="")
                if noted is None or noted.get("cave") != cave_id:
                    # Installed, but not in the menu: a job that was cut short.
                    try:
                        folder = Path((cave.get("installInfo") or {}).get("installFolder") or "")
                        entries.write(game, folder, self.games_dir, self.runtimes, self.logs,
                                      self._cover(game["id"]), cave_id, have)
                    except (ValueError, OSError) as error:
                        self.log(f"{game['id']}: installed but cannot be listed: {error}")
                        status["error"] = "It is installed, but will not start here."
            # Installed from an older list and since dropped from it: still removable.
            by_cave = {str(cave.get("id")): cave for found in caves.values() for cave in found}
            for game_id, noted in known.items():
                if game_id in listed:
                    continue
                if noted.get("cave") not in by_cave:
                    entries.remove(self.games_dir, game_id)
                    continue
                title = ((by_cave[noted["cave"]].get("game") or {}).get("title")) or game_id
                if noted.get("untested"):
                    # Installed untested from the account's games: listed as such again.
                    self._games.append({
                        "id": game_id, "title": str(title), "author": str(noted.get("author") or ""),
                        "page": _https(noted.get("page")), "cover": "", "description": "",
                        "controls": UNTESTED_KEYED if noted.get("keyed") else UNTESTED_CONTROLS,
                        "input": ["pad"], "tested": "", "tested_on": [], "untested": True,
                        "itch": {"game": _whole(noted.get("itch")), "file": str(noted.get("file") or ""),
                                 "size": 0, "upload": 0},
                        "run": {"program": str(noted.get("program") or ""), "with": "", "needs": [], "env": {},
                                "seed": [], "keys": {}, "built": str(noted.get("built") or "")},
                    })
                else:
                    self._games.append({
                        "id": game_id, "title": str(title), "author": "", "page": "", "cover": "",
                        "description": "No longer in the list of tested games.", "controls": "",
                        "input": [],
                        "tested": "", "tested_on": [], "retired": True,
                        "itch": {"game": 0, "file": str(noted.get("file") or ""), "size": 0, "upload": 0},
                        "run": {"program": "", "with": "", "needs": [], "env": {}, "seed": [], "keys": {}},
                    })
                self._status[game_id] = {"state": "installed", "step": "", "progress": None,
                                         "cave": noted["cave"], "have": _have(by_cave[noted["cave"]], noted),
                                         "update": False, "error": ""}
            self._rev += 1

    # --------------------------------------------------------------- reading

    def snapshot(self) -> dict:
        free = self._free()
        with self._lock:
            games = []
            for game in self._games:
                status = self._status[game["id"]]
                games.append({
                    "id": game["id"], "title": game["title"], "author": game["author"],
                    "description": game["description"], "controls": game["controls"],
                    "tested": game["tested"], "page": game["page"],
                    "size": game["itch"]["size"], "cover": self._cover(game["id"]) is not None,
                    "state": status["state"], "step": status["step"],
                    "progress": status["progress"], "error": status["error"],
                    # Installed, and the index names another file now.
                    "update": status["update"],
                    # Its number on itch.io, and how its tests bear on this console
                    # (catalogue.fit; null for one no longer in the list).
                    "itch": game["itch"]["game"], "untested": bool(game.get("untested")),
                    "fit": self._fit(game),
                })
            return {
                "rev": self._rev,
                "console": self.console,
                "address": self.address,
                # Whether this source signs in (itch.io does; hub.py's others may not).
                "signsIn": True,
                "account": dict(self._account) if self._account else None,
                "offline": self._offline,
                "signin": "code" if self.client_id else "key",
                "ready": self.butler is not None and self.butler.alive(),
                "notice": self._notice,
                # Bytes free on the card, or null when that cannot be read.
                "free": free,
                "games": games,
                # The account's own games: how many (null while itch.io is asked, or with
                # nobody signed in), and the rev to fetch /api/owned again at.
                "owned": None if self._owned is None else len(self._owned),
                "ownedRev": self._owned_rev,
                "ownedNote": self._owned_note,
                # What this console is, in words: "a Raspberry Pi 4 Model B with 1 GB".
                "hardware": catalogue.hardware_words(self.hardware["board"], self.hardware["memory"])
                if self.hardware else "",
                # The store's sections, for a phone's sidebar and the TV's, and the one
                # chosen last: GET /api/shelf?section=ID lists one.
                "sections": self._sections(),
                "section": self._chosen_section(),
                "filter": self._filter,
                # What each badge means, for a phone's "what is this" sheet.
                "badges": [{"level": level, "label": label, "meaning": meaning}
                           for level, (label, meaning) in catalogue.BADGES.items()],
            }

    # ------------------------------------------------------------- the sections

    def _sections(self) -> list[dict]:
        """Certified (the tested list), then, signed in, Purchased and each collection
        that holds a game. Call with the lock held."""
        out = [{"id": "certified", "title": "Certified"}]
        if self._account is not None:
            out.append({"id": "purchased", "title": "Purchased"})
            out += [{"id": f"c{shelf['id']}", "title": shelf["title"]} for shelf in self._collections]
        return out

    def _chosen_section(self) -> str:
        ids = {section["id"] for section in self._sections()}
        return self._section if self._section in ids else "certified"

    def summary(self) -> dict:
        """For the choice of sources: how many of its games are installed, and whether
        one is on its way."""
        with self._lock:
            states = [status["state"] for status in self._status.values()]
        return {"installed": states.count("installed"), "busy": any(s in ("queued", "working") for s in states)}

    def choose_section(self, section: object, choice: object = None) -> None:
        """A phone, or the TV's keys, moved to another section, or to free or paid
        certified games (`choice`): the TV shows it."""
        with self._lock:
            if section not in {s["id"] for s in self._sections()}:
                raise Refused("There is no such section.")
            if choice is not None and choice not in FILTERS:
                raise Refused("There is no such choice.")
            if section != self._section or (choice is not None and choice != self._filter):
                self._section = str(section)
                if choice is not None:
                    self._filter = str(choice)
                self._rev += 1

    def shelf(self, section: object, choice: object = "all") -> dict:
        """One section's games, each as a row both screens draw the same way. The
        certified ones are all of them, or the free ones, or the paid ones (`choice`)."""
        with self._lock:
            if section not in {s["id"] for s in self._sections()}:
                section = "certified"
            if choice not in FILTERS:
                choice = "all"
            stocked = {g["itch"]["game"]: g for g in self._games if not g.get("retired") and g["itch"]["game"]}
            rows = []
            if section == "certified":
                rows = [self._row(game, None) for game in self._games if not game.get("untested")
                        and (choice == "all" or game.get("free") is (choice == "free"))]
                if self._account is None:
                    # Nobody is signed in, and no game installs without an account, a free
                    # one either: so none is offered until somebody is, as at GOG. Both
                    # screens say to sign in instead. What is on the console already, or
                    # on its way, stays listed: it can still be played and removed.
                    rows = [row for row in rows if row["state"] not in ("get", "blocked")]
            else:
                shelf = int(str(section)[1:]) if str(section).startswith("c") else None
                mine = [g for g in self._owned or []
                        if (g["owned"] if shelf is None else shelf in g["in"])]
                mine.sort(key=lambda g: g["title"].casefold())
                rows = [self._row(stocked.get(g["game"]), g) for g in mine]
                if section == "purchased":
                    # Installed untested, and gone from the account since: still removable.
                    on_account = {g["game"] for g in self._owned or []}
                    rows += [self._row(game, None) for game in self._games
                             if game.get("untested") and game["itch"]["game"] not in on_account]
            return {"rev": self._rev, "section": section, "filter": choice if section == "certified" else "all",
                    "rows": rows}

    def _row(self, game: Optional[dict], mine: Optional[dict]) -> dict:
        """A game as the screens show it: `game` is one the store lists (tested, or
        untested and installed or on its way), `mine` the account's own record of it.
        `state` is get, queued, working, installed or blocked as for any game, or buy
        or no for one of the account's that cannot be installed here (`why` says why)."""
        mine = mine or {}
        if game is None:
            can, why = _can(mine, False)
            key = f"itch-{mine['game']}"
            return {"key": key, "id": "", "itch": mine["game"], "title": mine["title"], "author": mine["author"],
                    "description": mine.get("about", ""), "controls": "", "page": mine["page"], "size": 0,
                    "cover": key if self._cover(key) is not None else "",
                    "state": "get" if can == "install" else can, "step": "", "progress": None, "error": "",
                    "update": False, "why": why, "badge": catalogue.fit([], self.hardware, tested=False)}
        status = self._status[game["id"]]
        cover = game["id"] if self._cover(game["id"]) is not None else ""
        if not cover and mine and self._cover(f"itch-{mine['game']}") is not None:
            cover = f"itch-{mine['game']}"
        return {"key": game["id"], "id": game["id"], "itch": game["itch"]["game"], "title": game["title"],
                "author": game["author"] or mine.get("author", ""),
                "description": game["description"] or mine.get("about", ""), "controls": game["controls"],
                "page": game["page"] or mine.get("page", ""), "size": game["itch"]["size"], "cover": cover,
                "free": game.get("free"),
                "state": status["state"], "step": status["step"], "progress": status["progress"],
                "error": status["error"], "update": status["update"], "why": "", "badge": self._fit(game)}

    def _fit(self, game: dict) -> Optional[dict]:
        if game.get("retired"):
            return None
        return catalogue.fit(game.get("tested_on") or [], self.hardware, tested=not game.get("untested"))

    def owned(self) -> dict:
        """The account's own games, each marked with the tested game it is, if any, how
        its tests bear on this console, and whether it can be installed here: the tested
        ones first, in the index's order, then the rest by title."""
        with self._lock:
            tested = {game["itch"]["game"]: (n, game) for n, game in enumerate(self._games)
                      if not game.get("retired") and not game.get("untested") and game["itch"]["game"]}
            games = []
            for mine in self._owned or []:
                listed = tested.get(mine["game"], (0, None))[1]
                can, why = _can(mine, listed is not None)
                games.append(dict(mine, listed=listed["id"] if listed else "", can=can, why=why,
                                  fit=self._fit(listed) if listed else catalogue.fit([], self.hardware, tested=False)))
            games.sort(key=lambda g: (0, tested[g["game"]][0], "") if g["listed"] else (1, 0, g["title"].casefold()))
            return {"rev": self._owned_rev,
                    "asking": self._account is not None and (self._owned is None or self._owned_busy),
                    "note": self._owned_note, "games": games, "others": self._owned_others}

    def _free(self) -> Optional[int]:
        try:
            return int(self.free_space())
        except (OSError, ValueError, TypeError):
            return None

    def cover_file(self, game_id: str) -> Optional[Path]:
        """A game's picture: a game the store lists, or one of the account's ("itch-N")."""
        with self._lock:
            known = game_id in self._status or game_id in {f"itch-{g['game']}" for g in self._owned or []}
            return self._cover(game_id) if known else None

    def _cover(self, game_id: str) -> Optional[Path]:
        for _, suffix in COVER_KINDS:
            file = self.covers / (game_id + suffix)
            if file.is_file():
                return file
        return None

    def _set(self, game_id: str, **changes) -> None:
        with self._lock:
            self._status[game_id].update(changes)
            self._rev += 1

    def _say(self, notice: str) -> None:
        with self._lock:
            self._notice = notice
            self._rev += 1

    def _game(self, game_id: object) -> dict:
        with self._lock:
            for game in self._games:
                if game["id"] == game_id:
                    return game
        raise Refused("That game is not in the list.")

    def _butler(self) -> Butlerd:
        if self.butler is None or not self.butler.alive():
            raise Refused("The store's installer is not running.")
        return self.butler

    # -------------------------------------------------------------- signing in

    def signin_start(self) -> dict:
        """The itch.io page that gives the player a code, for a console with an app ID."""
        if not self.client_id:
            raise Refused("This console signs in with an API key.")
        self._butler()
        verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode()
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        with self._lock:
            self._verifier = verifier
        query = urllib.parse.urlencode({
            "client_id": self.client_id, "scope": SCOPE, "redirect_uri": REDIRECT,
            "response_type": "code", "state": secrets.token_urlsafe(12),
            "code_challenge": challenge, "code_challenge_method": "S256",
        })
        return {"url": f"{ITCH}/user/oauth?{query}"}

    def signin_finish(self, *, code: str = "", key: str = "") -> dict:
        butler = self._butler()
        code, key = code.strip(), key.strip()
        with self._signing:
            try:
                if self.client_id:
                    with self._lock:
                        verifier = self._verifier
                    if not code:
                        raise Refused("Type the code itch.io showed you.")
                    if not verifier:
                        raise Refused("Open the itch.io page from here first, then bring its code back.")
                    result = butler.call("Profile.LoginWithOAuthCode", {
                        "code": code, "codeVerifier": verifier, "redirectUri": REDIRECT,
                        "clientId": self.client_id, "deviceInfo": self.console,
                    }, timeout=45)
                else:
                    if not key:
                        raise Refused("Paste an itch.io API key.")
                    result = butler.call("Profile.LoginWithAPIKey", {"apiKey": key}, timeout=45)
            except ButlerError as error:
                self.log(f"sign-in refused: {error} (status {error.status})")
                raise Refused(error.messages[0] if error.messages else "itch.io did not accept that.") from error
            except (TimeoutError, ButlerGone) as error:
                self.log(f"sign-in: {error}")
                raise Refused("itch.io did not answer. Is the console online?") from error
            profile = result.get("profile")
            if not isinstance(profile, dict) or not profile.get("id"):
                raise Refused("itch.io did not say who signed in.")
            with self._lock:
                self._verifier = ""
            self._signed_in(profile, False)
            return {"name": self._account["name"] if self._account else ""}

    def signout(self) -> None:
        butler = self._butler()
        with self._lock:
            profile = self._profile
            if any(status["state"] in ("queued", "working") for status in self._status.values()):
                raise Refused("Wait for the game in hand to finish first.")
        if profile:
            try:
                butler.call("Profile.Forget", {"profileId": profile}, timeout=20)
            except (ButlerError, TimeoutError) as error:
                self.log(f"sign-out: {error}")
                raise Refused("Could not sign out just now.") from error
        with self._lock:
            self._account, self._profile, self._offline = None, 0, False
            self._owned, self._owned_note, self._owned_others = None, "", 0
            self._collections = []
            self._section = "certified"
            self._filter = "all"
            self._owned_rev += 1
            self._rev += 1

    def _signed_in(self, profile: dict, offline: bool) -> None:
        user = profile.get("user") or {}
        name = user.get("displayName") or user.get("username") or "itch.io player"
        with self._lock:
            self._account = {"name": str(name)}
            self._profile = int(profile.get("id") or 0)
            self._offline = offline
            self._owned, self._owned_note, self._owned_others = None, "", 0
            self._collections = []
            self._owned_rev += 1
            self._rev += 1
            asked = self._profile
        self.log(f"signed in{' (not confirmed: offline?)' if offline else ''}")
        threading.Thread(target=self._fetch_owned, args=(asked, not offline), daemon=True).start()

    def refresh_owned(self) -> bool:
        """Asks itch.io for the account's games again, keeping the list shown meanwhile:
        for a phone back on the page, perhaps from buying one. False when it was asked
        too lately, is being asked now, or nobody is signed in."""
        with self._lock:
            profile = self._profile
            if not profile or self._owned_busy or time.monotonic() - self._owned_asked < OWNED_AGAIN:
                return False
        threading.Thread(target=self._fetch_owned, args=(profile, True), daemon=True).start()
        return True

    def _fetch_owned(self, profile: int, fresh: bool) -> None:
        """Asks itch.io, through butler, for the games `profile` owns: bought, claimed or
        given. Offline, butler answers from what it fetched before, if anything."""
        if self.butler is None or not profile:
            return
        with self._lock:
            if self._owned_busy:
                return
            self._owned_busy = True
            self._owned_asked = time.monotonic()
            self._owned_rev += 1  # the page says it is asking
            self._rev += 1
        try:
            self._ask_owned(profile, fresh)
        finally:
            with self._lock:
                self._owned_busy = False
                self._owned_rev += 1
                self._rev += 1

    def _ask_owned(self, profile: int, fresh: bool) -> None:
        """The account's games: what it owns (bought, claimed, given), then the games in
        its collections, where a free game kept without claiming it is. Each game once."""
        found: dict[int, dict] = {}
        others: set[int] = set()  # not games (itch.io's classification): left out
        notes: list[str] = []
        shelves = 0  # collections read

        def full() -> bool:
            return len(found) + len(others) >= OWNED_MOST

        shelved: list[dict] = []  # the collections read, {id, title}

        def take(game: dict, collection: Optional[dict] = None) -> None:
            number = game.get("id")
            if not isinstance(number, int) or number in others:
                return
            if number not in found:
                if str(game.get("classification") or "game") != "game":
                    others.add(number)
                    return
                found[number] = dict(_owned_game(game), owned=collection is None, collections=[], **{"in": []})
            if collection is not None and collection["id"] not in found[number]["in"]:
                found[number]["in"].append(collection["id"])
                found[number]["collections"].append(collection["title"])

        def pages(method: str, params: dict):
            """Each item of every page butler sends, until the list is full."""
            params = dict(params, profileId=profile, fresh=fresh, limit=50)
            while not full():
                page = self.butler.call(method, params, timeout=60)
                yield from page.get("items") or []
                if not page.get("nextCursor"):
                    return
                params = dict(params, cursor=page["nextCursor"])

        try:
            for key in pages("Fetch.ProfileOwnedKeys", {}):
                take((key or {}).get("game") or {})
        except (ButlerError, ButlerGone, TimeoutError) as error:
            self.log(f"your games: {error}")
            notes.append("Could not ask itch.io for your games just now." if not found else
                         "Only some of your games came from itch.io just now.")
        try:
            for collection in list(pages("Fetch.ProfileCollections", {})):
                if not isinstance((collection or {}).get("id"), int):
                    continue
                shelf = {"id": collection["id"],
                         "title": str(collection.get("title") or "").strip()[:60] or "Collection"}
                for item in pages("Fetch.Collection.Games", {"collectionId": collection["id"]}):
                    take((item or {}).get("game") or {}, shelf)
                shelved.append(shelf)
                shelves += 1
        except (ButlerError, ButlerGone, TimeoutError) as error:
            self.log(f"your collections: {error}")
            notes.append("Could not ask itch.io for your collections just now.")
        if full():
            notes.append(f"The first {len(found) + len(others)} things on your account.")
        note = " ".join(notes)
        with self._lock:
            if self._profile != profile:  # signed out, or another account, since
                return
            if note and not found and not others and self._owned is not None:
                self._owned_note = "Could not ask itch.io again just now."  # keep the list
                return
            self._owned = list(found.values())
            self._owned_others = len(others)
            self._owned_note = note
            # A collection is a section of its own once it holds a game.
            self._collections = [c for c in shelved if any(c["id"] in game["in"] for game in found.values())]
        threading.Thread(target=self._fetch_owned_covers, daemon=True).start()
        owned = sum(1 for game in found.values() if game["owned"])
        self.log(f"your games: {owned} owned, {len(found) - owned} more from {shelves} collections, "
                 f"{len(others)} other things left out" + ("" if fresh else " (offline: as fetched before)"))

    # -------------------------------------------- installing, updating, removing

    def install(self, game_id: object) -> None:
        game = self._game(game_id)
        self._butler()
        with self._lock:
            status = self._status[game["id"]]
            if game.get("retired"):
                raise Refused("That game is no longer in the list.")
            if status["state"] == "blocked":
                raise Refused(status["error"])
            if status["state"] != "get":
                raise Refused("That game is already installed, or on its way.")
            if not self._account:
                raise Refused("Sign in to itch.io first.")
            self._queue("install", game)

    def install_untested(self, number: object) -> None:
        """Install a game of the account's that is not in the index: nobody has tested it
        on a console, so the store chooses its file and its program (untested.py)."""
        if not isinstance(number, int) or isinstance(number, bool):
            raise Refused("Say which game.")
        self._butler()
        with self._lock:
            if not self._account:
                raise Refused("Sign in to itch.io first.")
            here = next((g for g in self._games if g["itch"]["game"] == number and not g.get("retired")), None)
            if here is None:
                mine = next((g for g in self._owned or [] if g["game"] == number), None)
                if mine is None:
                    raise Refused("That game is not on your itch.io account.")
                can, why = _can(mine, False)
                if can != "install":
                    raise Refused(why)
                here = self._untested_record(mine)
                self._games.append(here)
                self._status[here["id"]] = self._fresh(here)
                self._rev += 1
        self.install(here["id"])

    def _untested_record(self, mine: dict) -> dict:
        """An index entry for a game of the account's, as far as itch.io describes it.
        Its file and program are chosen when it installs. Call with the lock held."""
        return {
            "id": _slug(mine["page"], mine["game"], {game["id"] for game in self._games}),
            "title": mine["title"][:80], "author": mine["author"][:80], "page": mine["page"],
            "cover": mine["cover"], "description": mine.get("about", "")[:400],
            "controls": UNTESTED_CONTROLS, "input": ["pad"], "tested": "", "tested_on": [], "untested": True,
            "itch": {"game": mine["game"], "file": "", "size": 0, "upload": 0},
            "run": {"program": "", "with": "", "needs": [], "env": {}, "seed": [], "keys": {}},
        }

    def update(self, game_id: object) -> None:
        """Put the file the index names now in place of the one installed."""
        game = self._game(game_id)
        self._butler()
        with self._lock:
            status = self._status[game["id"]]
            if status["state"] != "installed" or not status["update"]:
                raise Refused("That game has no newer version to install.")
            absent = entries.missing_runtimes(game, self.runtimes)
            if absent:
                raise Refused("Its new version needs " + " and ".join(absent) + ", which this console is missing.")
            if not self._account:
                raise Refused("Sign in to itch.io first.")
            self._queue("update", game)

    def _queue(self, kind: str, game: dict) -> None:
        """Queue a job that downloads, if the card has room for it. Call with the lock held."""
        status = self._status[game["id"]]
        try:
            self._check_room(game["id"], game["itch"]["size"])
        except Refused as refusal:
            status["error"] = str(refusal)
            self._rev += 1
            raise
        self._cancelled.discard(game["id"])
        status.update(state="queued", step="Waiting", progress=None, error="")
        self._jobs.append((kind, game["id"]))
        self._rev += 1
        self._wake.notify_all()

    def _check_room(self, game_id: str, size: int) -> None:
        """Refuse an install that would leave less than `keep_free` on the card.

        Asked twice: before the job is queued, with the size the index gives, and again
        before butler is told to download, with the size itch.io gives. An index entry
        may leave the size out, and a job waiting its turn finds less room than it did.
        """
        free = self._free()
        if free is None:
            return  # cannot tell: butler finds out
        need = size * ROOM_PER_BYTE
        if free - need >= self.keep_free:
            return
        self.log(f"{game_id}: not enough room: needs about {need} bytes, {free} free, "
                 f"{self.keep_free} kept free")
        if need:
            raise Refused(f"Not enough room: it needs about {_amount(need)}, the card has "
                          f"{_amount(free)} free, and {_amount(self.keep_free)} must stay free.")
        raise Refused(f"Not enough room: the card has {_amount(free)} free, "
                      f"and {_amount(self.keep_free)} must stay free.")

    def remove(self, game_id: object) -> None:
        game = self._game(game_id)
        self._butler()
        with self._lock:
            status = self._status[game["id"]]
            if status["state"] != "installed":
                raise Refused("That game is not installed.")
            status.update(state="queued", step="Waiting", progress=None, error="")
            self._jobs.append(("remove", game["id"]))
            self._rev += 1
            self._wake.notify_all()

    def entry(self, game_id: object) -> Path:
        """An installed game's menu entry, the folder Play starts (hub.py)."""
        game = self._game(game_id)
        with self._lock:
            if self._status[game["id"]]["state"] != "installed":
                raise Refused("That game is not installed.")
        return entries.entry_dir(self.games_dir, game["id"])

    def cancel(self, game_id: object) -> None:
        game = self._game(game_id)
        with self._lock:
            status = self._status[game["id"]]
            for kind, back in (("install", "get"), ("update", "installed")):
                if (kind, game["id"]) in self._jobs:
                    self._jobs.remove((kind, game["id"]))
                    status.update(state=back, step="", progress=None)
                    self._rev += 1
                    return
            if status["state"] != "working" or status["step"] in UNSTOPPABLE:
                raise Refused("There is nothing to stop.")
            self._cancelled.add(game["id"])
            task = self._tasks.get(game["id"])
            status.update(step="Stopping")
            self._rev += 1
        if task:
            try:
                self._butler().call("Install.Cancel", {"id": task}, timeout=15)
            except (ButlerError, TimeoutError, Refused) as error:
                self.log(f"cancel: {error}")

    def _work(self) -> None:
        while True:
            with self._lock:
                while not self._jobs and not self._closing:
                    self._wake.wait()
                if self._closing:
                    return
                kind, name = self._jobs.popleft()
                game = next((g for g in self._games if g["id"] == name), None)
            if game is None and kind != "tidy":
                continue
            with self.card:
                self._job(kind, name, game)

    def _job(self, kind: str, name: str, game: Optional[dict]) -> None:
        """One job, with the card to itself."""
        if kind == "tidy":  # `name` is an install the menu does not start
            self._take_off(name)
            return
        assert game is not None
        game_id = game["id"]
        # Where a job that fails leaves the game. A failed update leaves the old
        # version installed, and in the menu.
        was = "get" if kind == "install" else "installed"
        try:
            if kind == "install":
                self._install(game)
            elif kind == "update":
                self._update(game)
            else:
                self._remove(game)
        except Refused as error:
            stopped = game_id in self._cancelled
            self._set(game_id, state=was, step="", progress=None, error="" if stopped else str(error))
        except (ButlerError, ButlerGone, TimeoutError, OSError) as error:
            stopped = game_id in self._cancelled
            where = f"{error.method}: " if isinstance(error, ButlerError) else ""
            self.log(f"{kind} {game_id}: {where}{error!r}")
            words = error.messages[0] if isinstance(error, ButlerError) and error.messages else str(error)
            self._set(game_id, state=was, step="", progress=None,
                      error="" if stopped else f"It did not work: {words}")
        except Exception as error:  # a bug here must not leave the game stuck on "working"
            self.log(f"{kind} {game_id}: unexpected {error!r}")
            self._set(game_id, state=was, step="", progress=None, error="It did not work. See the store's log.")
        finally:
            with self._lock:
                self._tasks.pop(game_id, None)
                self._cancelled.discard(game_id)

    def _stop_if_asked(self, game_id: str) -> None:
        if game_id in self._cancelled:
            raise Refused("Stopped.")

    def _tested_upload(self, game: dict, uploads: list) -> dict:
        """The one file of the game's that was tried on this console."""
        want = game["itch"]
        for upload in uploads:
            if not isinstance(upload, dict) or upload.get("filename") != want["file"]:
                continue
            if want["upload"] and upload.get("id") != want["upload"]:
                continue
            if want["size"] and upload.get("size") and upload["size"] != want["size"]:
                continue
            return upload
        names = ", ".join(str(u.get("filename")) for u in uploads if isinstance(u, dict)) or "none"
        self.log(f"{game['id']}: wanted {want['file']} ({want['size'] or 'any size'}); itch.io has: {names}")
        raise Refused("Its files on itch.io have changed since it was tested on this console.")

    def _ask_itch(self, game: dict) -> tuple[dict, dict]:
        """itch.io's record of the game, and its tested file, once the card has room for it."""
        butler = self._butler()
        game_id = game["id"]
        self._set(game_id, state="working", step="Asking itch.io", progress=None, error="")
        record = butler.call("Fetch.Game", {"gameId": game["itch"]["game"], "fresh": True}, timeout=60).get("game")
        if not isinstance(record, dict):
            raise Refused("itch.io no longer has this game.")
        uploads = butler.call("Fetch.GameUploads", {
            "gameId": game["itch"]["game"], "compatible": False, "fresh": True}, timeout=60).get("uploads") or []
        if game.get("untested"):
            try:
                upload = untested.choose_upload(uploads)
            except ValueError as error:
                raise Refused(str(error)) from error
            game["itch"].update(file=str(upload.get("filename") or ""), upload=_whole(upload.get("id")),
                                size=_whole(upload.get("size")))
        else:
            upload = self._tested_upload(game, uploads)
        # Again, with itch.io's size for the file, before anything downloads.
        self._check_room(game_id, _whole(upload.get("size")) or game["itch"]["size"])
        self._stop_if_asked(game_id)
        return record, upload

    def _download(self, game: dict, record: dict, upload: dict) -> tuple[str, Path]:
        """butler downloads the file and unpacks it, as a new install of its own.

        Returns butler's name for the install and its folder.
        """
        butler = self._butler()
        game_id = game["id"]
        queued = butler.call("Install.Queue", {
            "game": record, "upload": upload, "installLocationId": LOCATION,
            "profileId": self._profile}, timeout=120)
        with self._lock:
            self._tasks[game_id] = str(queued.get("id"))
        # A folder that was there before must not be cleared away if this fails.
        target = Path(queued.get("installFolder") or "")
        made = bool(queued.get("installFolder")) and not target.exists()

        def notify(method: str, params: dict) -> None:
            if method == "TaskStarted":
                self._set(game_id, step=STEPS.get(str(params.get("type")), "Working"), progress=0.0)
            elif method == "Progress" and isinstance(params.get("progress"), (int, float)):
                if game_id not in self._cancelled:
                    self._set(game_id, progress=max(0.0, min(1.0, float(params["progress"]))))

        def answer(method: str, params: dict) -> Optional[dict]:
            if method != "PickUpload":
                return None
            offered = params.get("uploads") or []
            for at, one in enumerate(offered):
                if isinstance(one, dict) and one.get("id") == upload.get("id"):
                    return {"index": at}
            return {"index": -1}

        try:
            self._stop_if_asked(game_id)
            done = butler.call("Install.Perform", {
                "id": queued.get("id"), "stagingFolder": queued.get("stagingFolder")},
                notify=notify, answer=answer)
        except Exception:
            self._clear_away(str(queued.get("caveId") or ""), target if made else None)
            self._stop_if_asked(game_id)
            raise
        cave_id = str(done.get("caveId") or queued.get("caveId") or "")
        self._set(game_id, step="Adding it to the menu", progress=None)
        cave = butler.call("Fetch.Cave", {"caveId": cave_id}, timeout=30).get("cave") or {}
        folder = Path((cave.get("installInfo") or {}).get("installFolder") or queued.get("installFolder") or "")
        if game.get("untested"):
            # Nobody has said what to start: the store looks (untested.run_for).
            try:
                game["run"] = untested.run_for(folder, self.runtimes, game["title"])
            except ValueError as error:
                self._take_off(cave_id)
                raise Refused(str(error)) from error
            keys = untested.keys_for(self._keymaps, game["page"])
            if keys:
                game["run"]["keys"] = keys
                game["controls"] = UNTESTED_KEYED
            self.log(f"{game_id}: not tested; starts {game['run']['program']} ({game['run']['built']})"
                     + (f" through {game['run']['with']}" if game["run"]["with"] else "")
                     + ("; Godot on OpenGL ES" if game["run"]["args"] == untested.GODOT_GL else "")
                     + ("; PortMaster's keys" if keys else ""))
        unpacked = self._note_shipped(cave_id, folder, game["run"]["program"])
        self.log(f"{game_id}: installed upload {upload.get('id')} {upload.get('filename')}: "
                 f"{upload.get('size')} bytes to download, {unpacked} bytes unpacked, in {folder}; "
                 f"{self._free()} bytes free now")
        return cave_id, folder

    def _fetch(self, game: dict) -> tuple[dict, dict, str, Path]:
        """Asks itch.io for the game and downloads it, trying again when butler says
        the network failed: on a home network with no IPv6, butler has been seen to
        try a download's IPv6 address first now and then, and fail there."""
        for attempt in range(1, NETWORK_TRIES + 1):
            try:
                record, upload = self._ask_itch(game)
                return (record, upload) + self._download(game, record, upload)
            except ButlerError as error:
                if error.code != NETWORK_DOWN or attempt == NETWORK_TRIES or game["id"] in self._cancelled:
                    raise
                self.log(f"{game['id']}: {error.method}: {error} (try {attempt} of {NETWORK_TRIES}); trying again")
                self._set(game["id"], state="working", step="Trying again", progress=None)
                time.sleep(NETWORK_WAIT * attempt)
        raise AssertionError("not reached")

    def _install(self, game: dict) -> None:
        game_id = game["id"]
        record, upload, cave_id, folder = self._fetch(game)
        have = _have({"upload": upload}, None)
        if game.get("untested") and game["cover"] and self._cover(game_id) is None:
            self._fetch_cover(game_id, game["cover"])  # for the menu's entry
        try:
            entries.write(game, folder, self.games_dir, self.runtimes, self.logs, self._cover(game_id),
                          cave_id, have)
        except (ValueError, OSError) as error:
            # Not what was tested: take it off again, so nothing half-working is left.
            self._take_off(cave_id)
            raise Refused(str(error) if isinstance(error, ValueError) else "Could not add it to the menu.") from error
        self._set(game_id, state="installed", step="", progress=None, cave=cave_id, have=have,
                  update=_newer(game, have), error="")

    def _update(self, game: dict) -> None:
        """The index's file now, installed beside the old one and then swapped in for it."""
        game_id = game["id"]
        with self._lock:
            old_cave = self._status[game_id]["cave"]
            old_have = self._status[game_id]["have"] or {}
        old_folder = self._folder_of(old_cave)
        record, upload, cave_id, folder = self._fetch(game)
        # butler is expected to give a second install of a game a folder of its own, as
        # the stand-in does. If it unpacked over the old version instead, neither may be
        # taken off, files and all, without taking the other.
        apart = not _same_folder(folder, old_folder)
        if not apart:
            self.log(f"{game_id}: butler unpacked the new version in the old one's folder, {folder}")
        have = _have({"upload": upload}, None)
        try:
            carried = self._carry(game, old_cave, old_folder, folder) if apart else []
            # The menu entry is written from the index's entry for the new file, and
            # swapped in whole: until this returns, the menu starts the old version.
            entries.write(game, folder, self.games_dir, self.runtimes, self.logs, self._cover(game_id),
                          cave_id, have)
        except (ValueError, OSError) as error:
            if apart:
                self._take_off(cave_id)
            raise Refused(str(error) if isinstance(error, ValueError) else "Could not add it to the menu.") from error
        shown = ", ".join(carried[:8]) + (f" and {len(carried) - 8} more" if len(carried) > 8 else "")
        self.log(f"{game_id}: updated from {old_have.get('file') or '?'} to {upload.get('filename')}; "
                 f"carried over what the game wrote in its folder: {shown or 'nothing'}")
        # The menu starts the new version now, so the old one can go. If butler cannot
        # take it off, the store does at its next start (_match_installs).
        if old_cave and apart:
            self._take_off(old_cave)
        self._set(game_id, state="installed", step="", progress=None, cave=cave_id, have=have,
                  update=_newer(game, have), error="")

    def _folder_of(self, cave_id: str) -> Optional[Path]:
        """Where an install's files are, or None when butler cannot say."""
        try:
            return _folder(self._butler().call("Fetch.Cave", {"caveId": cave_id}, timeout=30).get("cave"))
        except (ButlerError, ButlerGone, TimeoutError, Refused) as error:
            self.log(f"install {cave_id}: {error}")
            return None

    def _shipped_file(self, cave_id: str) -> Path:
        return self.shipped / (re.sub(r"[^A-Za-z0-9-]", "_", cave_id) + ".json")

    def _note_shipped(self, cave_id: str, folder: Path, program: str) -> int:
        """Keep the list of files an install came with, before the game ever runs.
        Returns their bytes."""
        names, total = _contents(folder)
        root = entries.game_root(folder, program)
        record = {"folder": str(folder), "root": root.relative_to(folder).as_posix() if root else "",
                  "files": names}
        try:
            shipped = self._shipped_file(cave_id)
            part = shipped.with_name(shipped.name + ".part")
            part.write_text(json.dumps(record), encoding="utf-8")
            os.replace(part, shipped)  # whole or not at all, should the power go
        except OSError as error:
            self.log(f"could not keep the list of files in {folder}: {error}")
        return total

    def _carry(self, game: dict, old_cave: str, old_folder: Optional[Path], folder: Path) -> list[str]:
        """Copy what the game wrote inside its own folder into the new version's.

        What it wrote is whatever is in the old folder that the old install did not come
        with. It goes to the same place beside the program, and is copied, not moved, so
        that the old version stays whole until the new one is in the menu. A file the new
        version comes with is not written over: butler would not either. Returns what
        was carried, as paths beside the program.
        """
        if old_folder is None or not old_folder.is_dir():
            return []
        try:
            record = json.loads(self._shipped_file(old_cave).read_text(encoding="utf-8"))
            shipped = set(record["files"])
            old_root = old_folder / record.get("root", "")
        except (OSError, ValueError, KeyError, TypeError):
            self.log(f"{game['id']}: no list of the files its old version came with, so nothing "
                     f"the game wrote in its own folder is carried over")
            return []
        new_root = entries.game_root(folder, game["run"]["program"])
        if new_root is None:
            return []  # the new version is not what was tested: entries.write says so
        carried = []
        for name in _contents(old_folder)[0]:
            if name in shipped:
                continue
            source = old_folder / name
            try:
                inside = source.relative_to(old_root)
            except ValueError:
                self.log(f"{game['id']}: left {name} behind: it is not beside the program")
                continue
            target = new_root / inside
            if target.exists() or target.is_symlink():
                continue
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target, follow_symlinks=False)
            except OSError as error:
                self.log(f"{game['id']}: could not carry {name} over: {error}")
                continue
            carried.append(inside.as_posix())
        return carried

    def _clear_away(self, cave_id: str, made: Optional[Path]) -> None:
        """What a failed install left on the card: butler's record of it, if it kept one,
        and `made`, the folder it made, if it made one."""
        if cave_id and self._known(cave_id) and made is not None:
            self._take_off(cave_id)
        # Only a folder of its own, directly in the install location.
        if made is not None and made.is_dir() and made.parent.resolve() == self.installs.resolve():
            shutil.rmtree(made, ignore_errors=True)
            self.log(f"cleared away {made}, which the failed install left")

    def _known(self, cave_id: str) -> bool:
        """Whether butler keeps a record of this install."""
        try:
            return bool(self._butler().call("Fetch.Cave", {"caveId": cave_id}, timeout=30).get("cave"))
        except (ButlerError, ButlerGone, TimeoutError, Refused):
            return False

    def _take_off(self, cave_id: str) -> bool:
        """Uninstall one install, files and all. False, logged, when butler could not."""
        try:
            self._butler().call("Uninstall.Perform", {"caveId": cave_id, "hard": True}, timeout=300)
        except (ButlerError, ButlerGone, TimeoutError, Refused) as error:
            self.log(f"could not take off install {cave_id}: {error}")
            return False
        self._shipped_file(cave_id).unlink(missing_ok=True)
        self.log(f"took off install {cave_id}")
        return True

    def _remove(self, game: dict) -> None:
        butler = self._butler()
        game_id = game["id"]
        with self._lock:
            cave_id = self._status[game_id]["cave"]
        self._set(game_id, state="working", step="Removing", progress=None, error="")
        if cave_id:
            butler.call("Uninstall.Perform", {"caveId": cave_id, "hard": True}, timeout=300)
            self._shipped_file(cave_id).unlink(missing_ok=True)
        entries.remove(self.games_dir, game_id)
        self.log(f"{game_id}: removed")
        if game.get("retired") or game.get("untested"):  # back to a row of the account's games
            with self._lock:
                self._games = [g for g in self._games if g["id"] != game_id]
                del self._status[game_id]
                self._rev += 1
            return
        with self._lock:
            self._status[game_id] = self._fresh(game)
            self._rev += 1

    # ----------------------------------------------------------------- covers

    def _fetch_covers(self) -> None:
        with self._lock:
            wanted = [(game["id"], game["cover"]) for game in self._games if game["cover"]]
        for game_id, address in wanted:
            if self._cover(game_id) is None:
                self._fetch_cover(game_id, address)

    def _fetch_owned_covers(self) -> None:
        """The account's games' pictures, kept as itch-N, for the TV and the phones."""
        with self._lock:
            wanted = [(f"itch-{g['game']}", g["cover"]) for g in self._owned or [] if g["cover"]][:OWNED_COVERS]
        for key, address in wanted:
            if self._cover(key) is None:
                self._fetch_cover(key, address)

    def _fetch_cover(self, game_id: str, address: str) -> None:
        try:
            request = urllib.request.Request(address, headers={"User-Agent": "open-game-console-store"})
            with urllib.request.urlopen(request, timeout=20) as answer:
                picture = answer.read(MAX_COVER + 1)
        except (OSError, ValueError) as error:
            self.log(f"cover for {game_id}: {error}")
            return
        suffix = next((s for magic, s in COVER_KINDS if picture.startswith(magic)), "")
        if not suffix or len(picture) > MAX_COVER:
            self.log(f"cover for {game_id}: not a PNG or JPEG the menu can show")
            return
        temporary = self.covers / (game_id + ".part")
        temporary.write_bytes(picture)
        os.replace(temporary, self.covers / (game_id + suffix))
        with self._lock:
            self._rev += 1


def read_config(home: Path, log: Callable[[str], None]) -> dict:
    """~/store/config.json: {"oauth_client_id": "...", "index_url": "...", "gog": true,
    "gog_client_id": "...", "gog_client_secret": "..."}, all optional."""
    try:
        data = json.loads((home / "config.json").read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as error:
        log(f"config.json: {error}")
        return {}


def _owned_game(game: dict) -> dict:
    """What a phone shows of one of the account's own games: no more than itch.io's page
    for it says."""
    user = game.get("user") or {}
    platforms = game.get("platforms") or {}
    made_for = [words for key, words in PLATFORMS if platforms.get(key)]
    # itch.io's list of owned games leaves out who made each (seen 2026-11-22: no user on
    # any of an account's 19); its page's address names them, maker.itch.io/game.
    host = urllib.parse.urlsplit(str(game.get("url") or "")).hostname or ""
    maker = host[:-len(".itch.io")] if host.endswith(".itch.io") else ""
    return {
        "game": game["id"],
        "title": str(game.get("title") or "Untitled"),
        "author": str(user.get("displayName") or user.get("username") or maker),
        "page": _https(game.get("url")),
        "cover": _https(game.get("stillCoverUrl") or game.get("coverUrl")),
        "about": str(game.get("shortText") or "")[:400],
        "price": _whole(game.get("minPrice")),  # in cents; 0 for a free game
        "for": made_for,
        "browser": game.get("type") == "html",  # played on its itch.io page
    }


def _can(game: dict, listed: bool) -> tuple[str, str]:
    """Whether one of the account's games can be installed from its own row, and why
    not: "install", "listed" (it installs from the tested list), "buy" or "no"."""
    if listed:
        return "listed", "It is in the list of tested games."
    if not game["owned"] and game.get("price", 0) > 0:
        return "buy", "It is in your collection but not bought: buy it on itch.io to install it."
    if "Linux" not in game["for"]:
        if game["browser"] and not game["for"]:
            return "no", "It plays in a web browser, which this console does not have."
        return "no", "It has no download for Linux, and this console runs only Linux games."
    return "install", ""


def _slug(page: str, number: int, taken: set) -> str:
    """An id for a game not in the index, from its page's address: mushroom-oasis."""
    words = urllib.parse.urlsplit(page).path.strip("/").split("/")[-1].lower() if page else ""
    slug = re.sub(r"[^a-z0-9-]+", "-", words).strip("-")[:50]
    if not catalogue.GAME_ID.match(slug):
        slug = f"game-{number}"
    return slug if slug not in taken else f"{slug}-{number}"


def _https(address: object) -> str:
    """An itch.io address for a phone to open or show, or "": nothing but https."""
    text = str(address or "")
    return text if text.startswith("https://") and not any(c in text for c in "\"'<> ") else ""
