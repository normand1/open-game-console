"""Get Games' Motion Tracking source: games made for the console, most of them played
with the hands and arms in front of a camera, from lists of them. None of them is on
the console's image, and neither is the hand tracker.

Where the games come from. Lists of games, as RSS feeds (feeds.py has the format,
feeds/README.md in the console's repo the standard for whoever makes one). The
console's own list is fetched from opengameconsole.org each time Get Games opens, with
the release key's signature (FEED); until it is, and when it cannot be, the copy saved
last is shown, else the one that shipped beside the store. A console's owner can add
lists of their own from a phone the TV's code has trusted (add_list): any https
address. A game from such a list is badged Not tested, since nobody has checked it for
this console. Each list is kept in ~/store/motion/lists/, and the lists added in
~/store/motion/lists.json; a factory reset erases both.

Versions. Each game in a list has a version (feeds.py: whole numbers with dots, compared
number by number). An installed game notes the version it is; when a list names a
higher one, the game offers an update. A game installed before lists had versions is
the version its list gives the same file, else older than any.

Installing. A game that needs the hand tracker (most do: "tracker" in its list says
which, at the least) fetches it first if it is not there, or is older (tracker.py:
about 45 MB, and 26 seconds on a Pi 5). That wait is told step by step: a row's
"stages" is what a source being turned on says (hub.Stages.shown()): the step, the
thing in hand, how far the step is and how far the whole. Then the game's zip is
downloaded, checked against the size and SHA-256 its list gives, and unpacked.
Each camera game also puts Motion Tracking Test in the menu, even on a console
that already has the tracker (entries.publish).

A game's zip holds the game's folder as the menu takes one (menu/README.md, "Add a
game"): a game.json, with its "command", at the top or in the one folder the zip
holds. A "version" in that game.json, if there is one, must be the list's. It becomes
the menu entry ~/games/motion-<id>/ (motion-<list>-<id> for a list the owner added) as
it is, with a "store" note added to its game.json saying whose entry it is, which list
and file it came from, and its version.

The tracker stays when the last game is removed, as the programs other sources fetch
do: `python3 tracker.py --remove` takes it away.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import threading
import time
import urllib.parse
import urllib.request
import zipfile
from collections import deque
from pathlib import Path, PurePosixPath
from typing import Callable, Optional

import catalogue
import entries
import feeds
import pinned
import tracker as tracking
from store import COVER_KINDS, KEEP_FREE, MAX_COVER, ROOM_PER_BYTE, Refused, _amount

# The console's own list of games, and the most lists an owner may add beside it.
FEED = "https://opengameconsole.org/feeds/motion-tracking.xml"
OFFICIAL = "official"
MOST_LISTS = 20
PREFIX = "motion-"
STEPS = ("Waiting", "Getting the hand tracker", "Downloading", "Unpacking", "Adding it to the menu", "Removing")
UNSTOPPABLE = ("Adding it to the menu", "Removing")
# Of an install that fetches the tracker too, the part of the wait that is the tracker's.
TRACKER_SHARE = 0.9
# The two steps after the tracker's own, in such an install.
GAME_STEPS = ("Downloading the game", "Adding it to the menu")
# The most a game's zip may unpack to, and the most files it may hold.
MOST_BYTES = 2_000_000_000
MOST_FILES = 20_000
FIRST_GAME = ("The hand tracker downloads with your next camera game (about 45 MB, a minute or so). "
              "Look for Motion Tracking Test in Apps.")
# The names a board's own codecs and image processors begin with, which are video
# devices and no cameras: a Raspberry Pi's, then a Rockchip board's (an Orange Pi 5).
# The menu tells a camera the same way (NOT_CAMERAS in launcher.gd).
NOT_CAMERAS = ("bcm2835-", "rpi-", "pispbe", "rockchip", "rkvdec", "rkisp", "rkcif", "hantro")
NO_CAMERA = "No camera is plugged in. These games are played in front of one: a USB webcam, or a camera on the ribbon."
NOT_CHECKED = ("Nobody has checked the games in a list you add for this console. Each is a program "
               "that runs on it: add lists only from people you trust.")


def list_key(url: str) -> str:
    """A list's short name, from its address: the same address, the same name."""
    return hashlib.sha256(url.encode("utf-8")).hexdigest()[:8]


def game_key(list_id: str, game_id: str) -> str:
    """A game's key in this source: its id for the console's own list, the list's name
    and its id for one the owner added (two lists may each have a "snake")."""
    return game_id if list_id == OFFICIAL else f"{list_id}.{game_id}"


def folder_name(key: str) -> str:
    return PREFIX + key.replace(".", "-")


def has_camera(folder: Path = Path("/sys/class/video4linux")) -> bool:
    """Whether a camera is plugged in, as the menu tells (launcher.gd's has_camera): any
    video device that is not one of the board's own decoders. True where there is no
    such folder, so a computer running the store says nothing."""
    try:
        devices = list(folder.iterdir())
    except OSError:
        return True
    for device in devices:
        try:
            with open(device / "name", encoding="utf-8", errors="replace") as file:
                name = file.readline().strip()
        except OSError:
            continue
        if name and not name.startswith(NOT_CAMERAS):
            return True
    return False


class Motion:
    """The Motion Tracking source of Get Games (hub.py has what a source is)."""

    id = "motion"
    title = "Motion Tracking"
    about = "Games played with your hands and arms, in front of a camera."

    def __init__(self, *, home: Path, games_dir: Path, tracker: tracking.Tracker,
                 log: Callable[[str], None] = print, hardware: Optional[dict] = None,
                 keep_free: int = KEEP_FREE, free_space: Optional[Callable[[], int]] = None,
                 card: Optional[threading.Lock] = None, feed: str = FEED, bundled: Optional[Path] = None,
                 signers: Optional[Path] = None, http: bool = False, camera: Callable[[], bool] = has_camera,
                 console: str = "open game console", address: str = "") -> None:
        self.home = home
        self.games_dir = games_dir
        self.root = home / "motion"
        self.downloads_dir = self.root / "downloads"
        self.lists_dir = self.root / "lists"
        self.lists_file = self.root / "lists.json"
        self.covers = home / "covers"
        self.tracker = tracker
        self.log = log
        self.hardware = hardware
        self.keep_free = keep_free
        self.free_space = free_space or (lambda: shutil.disk_usage(self.root).free)
        self.card = card or threading.Lock()
        self.feed = feed          # the console's own list: an address, or a file read as it is
        self.bundled = bundled    # the copy of it that shipped beside the store
        self.signers = signers    # who may sign it (None: not checked, for tests)
        self.http = http          # lists and games at plain http addresses too (tests, the demo)
        self.allowed = ("https://", "http://") if http else ("https://",)
        self.camera = camera
        self.console = console
        self.address = address

        self._lock = threading.RLock()
        self._rev = 0
        # The lists, the console's own first: name -> {"id", "url", "title", "link",
        # "official", "said", "games": [game, ...], "left_out"}.
        self._lists: dict[str, dict] = {}
        self._games: dict[str, dict] = {}      # key -> a list's game, with "list": the list's name
        self._installed: dict[str, dict] = {}  # key -> its menu entry's "store" note
        self._status: dict[str, dict] = {}
        self._section = ""
        self._fetching = False
        self._jobs: deque[tuple[str, str]] = deque()
        self._wake = threading.Condition(self._lock)
        self._cancelled: set[str] = set()
        self._closing = False
        self._cover_locks: dict[str, threading.Lock] = {}
        self._cover_missing: set[str] = set()
        self._seen_camera = (0.0, True)
        self._tracker_there = (0.0, "")

    # ---------------------------------------------------------------- opening

    def open(self, loaded: Optional[tuple[list[dict], str]] = None) -> None:
        """Shows the lists as they were saved last (no network yet), then fetches each
        again on a thread. `loaded`, the index, is not read: the lists are this
        source's."""
        for folder in (self.downloads_dir, self.lists_dir, self.covers):
            folder.mkdir(parents=True, exist_ok=True)
        lists = {OFFICIAL: self._blank(OFFICIAL, self.feed, official=True)}
        for url in self._added():
            lists.setdefault(list_key(url), self._blank(list_key(url), url))
        with self._lock:
            self._lists = lists
            self._installed = self._ours()
            for key in self._installed:
                self._status[key] = self._fresh("installed")
        for one in lists.values():
            name = self._name(one["id"])
            feed = feeds.read(self._saved(one["id"]), self.log, official=one["official"], http=self.http, name=name)
            if feed is None and one["official"]:
                feed = feeds.read(self.bundled, self.log, official=True, http=self.http, name=name)
            if feed is not None:
                self._take(one["id"], feed, "")
        with self._lock:
            self._rebuild()
            self._fetching = True
        self.log(f"motion: {len(self._games)} games in {len(lists)} list{'' if len(lists) == 1 else 's'}, "
                 f"{len(self._installed)} installed; "
                 f"the tracker here is {self.tracker.version() or 'not installed'}")
        threading.Thread(target=self._refresh, daemon=True).start()
        threading.Thread(target=self._work, daemon=True).start()

    def close(self) -> None:
        with self._lock:
            self._closing = True
            self._wake.notify_all()

    def _fresh(self, state: str = "get") -> dict:
        return {"state": state, "step": "", "progress": None, "stages": None, "error": ""}

    def _blank(self, list_id: str, url: str, official: bool = False) -> dict:
        return {"id": list_id, "url": url, "title": "Motion Tracking" if official else urllib.parse.urlsplit(url).hostname
                or url, "link": "", "official": official, "said": "", "games": [], "left_out": 0, "read": False}

    def _name(self, list_id: str) -> str:
        return "motion" if list_id == OFFICIAL else f"motion list {list_id}"

    def _saved(self, list_id: str) -> Path:
        return self.lists_dir / f"{list_id}.xml"

    def _added(self) -> list[str]:
        """The addresses of the lists the owner added, in the order they were added."""
        try:
            data = json.loads(self.lists_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        urls = data.get("lists") if isinstance(data, dict) else None
        return [one["url"] for one in urls or [] if isinstance(one, dict) and isinstance(one.get("url"), str)]

    def _write_added(self, urls: list[str]) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        part = self.lists_file.with_name(self.lists_file.name + ".part")
        part.write_text(json.dumps({"lists": [{"url": url} for url in urls]}, indent=1) + "\n", encoding="utf-8")
        os.replace(part, self.lists_file)

    def _take(self, list_id: str, feed: Optional[dict], said: str) -> None:
        """A list as it was read, in place of what was there."""
        with self._lock:
            one = self._lists.get(list_id)
            if one is None:  # removed meanwhile
                return
            one["said"] = said
            if feed is not None:
                one.update(title=feed["title"], link=feed["link"], games=feed["games"], left_out=feed["left_out"],
                           read=True)
            self._rebuild()

    def _rebuild(self) -> None:
        """Every list's games, keyed, the console's own list first. Call with the lock held."""
        games: dict[str, dict] = {}
        for one in self._lists.values():
            for game in one["games"]:
                key = game_key(one["id"], game["id"])
                games.setdefault(key, dict(game, key=key, list=one["id"]))
        self._games = games
        for key in games:
            self._status.setdefault(key, self._fresh())
        for key in [k for k, status in self._status.items() if k not in games and k not in self._installed
                    and status["state"] == "get"]:
            del self._status[key]
        self._rev += 1

    def _refresh(self) -> None:
        """Every list, fetched again: the console's own with its signature."""
        with self._lock:
            lists = [dict(one) for one in self._lists.values()]
        for one in lists:
            if self._closing:
                return
            name = self._name(one["id"])
            if one["official"]:
                feed, said = feeds.load(self.feed, self._saved(OFFICIAL), self.log, official=True, http=self.http,
                                        signers=self.signers, bundled=self.bundled, name=name)
            else:
                feed, said = feeds.load(one["url"], self._saved(one["id"]), self.log, http=self.http, name=name)
            self._take(one["id"], feed, said)
        with self._lock:
            self._fetching = False
            self._rev += 1

    def _ours(self) -> dict[str, dict]:
        """The menu entries this source wrote: key -> what its game.json noted."""
        found: dict[str, dict] = {}
        try:
            folders = [child for child in self.games_dir.iterdir() if child.name.startswith(PREFIX)]
        except OSError:
            return found
        for folder in folders:
            try:
                listing = json.loads((folder / "game.json").read_text(encoding="utf-8"))
                noted = listing.get("store")
            except (OSError, ValueError, AttributeError):
                continue
            if (isinstance(noted, dict) and isinstance(noted.get("id"), str) and noted.get("source") == self.id
                    and folder_name(noted["id"]) == folder.name):
                found[noted["id"]] = dict(noted, title=str(noted.get("title") or listing.get("title") or noted["id"]))
        return found

    # --------------------------------------------------------------- the games

    def _ids(self) -> list[str]:
        """Every game this source lists, by title, then what is installed and no longer
        listed. Call with the lock held."""
        listed = sorted(self._games, key=lambda key: (self._games[key]["title"].casefold(), key))
        return listed + sorted(key for key in self._installed if key not in self._games)

    def _game(self, key: object) -> dict:
        """A game this source lists or has installed: {"id": its key, "entry"}, the entry
        None for one that has gone from every list since."""
        with self._lock:
            if isinstance(key, str) and key in self._games:
                return {"id": key, "entry": self._games[key]}
            if isinstance(key, str) and key in self._installed:
                return {"id": key, "entry": None}
        raise Refused("That game is in none of the lists here.")

    def _have(self, key: str) -> str:
        """The version of the game that is installed: "" for none, or for one installed
        before lists had versions whose file is not the list's. Call with the lock held."""
        noted = self._installed.get(key)
        if noted is None:
            return ""
        version = noted.get("version")
        if isinstance(version, str) and feeds.VERSION.match(version):
            return version
        game = self._games.get(key)
        return game["version"] if game and noted.get("sha256") == game["sha256"] else ""

    def _newer(self, key: str) -> bool:
        """Whether a list names a higher version of an installed game than it is. Call
        with the lock held."""
        game = self._games.get(key)
        return bool(game) and key in self._installed and feeds.newer(game["version"], self._have(key) or "0")

    def _tracker_version(self) -> str:
        """The tracker that is there, looked for at most once a second."""
        at, version = self._tracker_there
        if time.monotonic() - at > 1.0:
            version = self.tracker.version()
            self._tracker_there = (time.monotonic(), version)
        return version

    def _needs_tracker(self, game: dict) -> bool:
        if not game["tracker"]:
            return False
        have = self._tracker_version()
        return not have or tracking.numbers(have) < tracking.numbers(game["tracker"])

    def _row(self, key: str) -> dict:
        """A game as both screens show it (as the itch.io source's rows), with "stages"
        while its install is fetching the tracker too, and its versions: "version", the
        list's, and "installed", the one installed. Call with the lock held."""
        status = self._status.get(key) or self._fresh()
        game = self._games.get(key)
        noted = self._installed.get(key, {})
        state, why, update = status["state"], "", False
        if game:
            one = self._lists[game["list"]]
            title, author, words = game["title"], game["author"], game["description"]
            controls, size, page, version = game["controls"], game["size"], game["page"], game["version"]
            badge = catalogue.fit(game["tested_on"], self.hardware, tested=one["official"])
            if state == "get" and game["tracker"] and not self.tracker.can(game["tracker"]):
                state = "no"
                why = "It needs a newer hand tracker than this console's Get Games fetches. Update the console first."
            update = state == "installed" and self._newer(key)
            from_list, official = one["title"], one["official"]
        else:
            title, author, words = str(noted.get("title") or key), "", ""
            controls, size, page, version = "", 0, "", ""
            badge = catalogue.fit([], self.hardware, tested=False)
            from_list, official = "", False
        cover = PREFIX + key if (game and game["cover"]) or self._cover(PREFIX + key) else ""
        return {"key": key, "id": key, "itch": 0, "title": title, "author": author, "description": words,
                "controls": controls, "page": page, "size": size, "cover": cover, "free": True,
                "state": state, "step": status["step"], "progress": status["progress"],
                "stages": dict(status["stages"]) if status["stages"] else None,
                "error": status["error"], "update": update, "why": why, "badge": badge, "genres": [],
                "version": version, "installed": self._have(key), "list": from_list, "official": official}

    # --------------------------------------------------------------- reading

    def summary(self) -> dict:
        with self._lock:
            states = [status["state"] for status in self._status.values()]
        return {"installed": states.count("installed"), "busy": any(s in ("queued", "working") for s in states)}

    def _has_camera(self) -> bool:
        at, seen = self._seen_camera
        if time.monotonic() - at > 5.0:
            seen = bool(self.camera())
            self._seen_camera = (time.monotonic(), seen)
        return seen

    def _notice(self) -> str:
        with self._lock:
            own = self._lists.get(OFFICIAL, {})
            if own.get("said") and not self._fetching:
                return own["said"]
            if not own.get("read") and not self._fetching:
                return "The list of games could not be read."
            hands = any(game["tracker"] for game in self._games.values())
        if hands and not self._has_camera():
            return NO_CAMERA
        with self._lock:
            states = {key: status["state"] for key, status in self._status.items()}
            if any(state in ("queued", "working") for state in states.values()):
                return ""  # the rows say what is being fetched
            if any(states.get(key) == "get" and game["tracker"] and self.tracker.can(game["tracker"])
                   and self._needs_tracker(game) for key, game in self._games.items()):
                return FIRST_GAME
        return ""

    def _listed(self) -> list[dict]:
        """The lists, as a phone shows them to be added to or taken away. Call with the
        lock held."""
        return [{"id": one["id"], "title": one["title"], "url": one["url"] if not one["official"] else "",
                 "link": one["link"], "official": one["official"], "games": len(one["games"]),
                 "leftOut": one["left_out"], "said": one["said"]} for one in self._lists.values()]

    def snapshot(self) -> dict:
        free = self._free()
        notice = self._notice()
        with self._lock:
            games = [self._row(key) for key in self._status
                     if self._status[key]["state"] != "get" or self._status[key]["error"]]
            added = len(self._lists) - 1
            return {
                "rev": self._rev, "console": self.console, "address": self.address,
                "signsIn": False, "account": None, "offline": False, "signin": "",
                "ready": True, "notice": notice, "free": free, "games": games,
                "owned": None, "ownedRev": 0, "ownedNote": "",
                "hardware": catalogue.hardware_words(self.hardware["board"], self.hardware["memory"])
                if self.hardware else "",
                "sections": self._sections(), "section": self._chosen_section(), "filter": "all",
                "badges": [{"level": level, "label": label, "meaning": meaning}
                           for level, (label, meaning) in catalogue.BADGES.items()],
                "credit": ("Made with Open Game Console Motion. Each needs a camera." if not added else
                           f"From the console's own list and {added} added. Most need a camera."),
                # A phone may add lists of games here, and take them away (add_list).
                "addsLists": True, "lists": self._listed(), "listsBusy": self._fetching,
                "listsNote": NOT_CHECKED,
            }

    def _sections(self) -> list[dict]:
        out = [{"id": "all", "title": "All games"}]
        if any(status["state"] != "get" for status in self._status.values()):
            out.append({"id": "installed", "title": "Installed"})
        if len(self._lists) > 1:  # a section for each list, once there is more than one
            out += [{"id": "list-" + one["id"], "title": one["title"]} for one in self._lists.values()]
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
            if section not in {s["id"] for s in self._sections()}:
                section = self._chosen_section()
            chosen = self._ids()
            if section == "installed":
                chosen = [key for key in chosen if self._status.get(key, {}).get("state", "get") != "get"]
            elif isinstance(section, str) and section.startswith("list-"):
                chosen = [key for key in chosen if self._games.get(key, {}).get("list") == section[len("list-"):]]
            return {"rev": self._rev, "section": section, "filter": "all", "rows": [self._row(k) for k in chosen]}

    def _free(self) -> Optional[int]:
        try:
            return int(self.free_space())
        except (OSError, ValueError, TypeError):
            return None

    # ------------------------------------------------------------------ lists

    def add_list(self, url: object) -> dict:
        """A list of games the owner adds, from a phone: read once, here and now, and
        kept if it lists a game. Returns {"id", "title", "games"}."""
        url = url.strip() if isinstance(url, str) else ""
        if not url:
            raise Refused("Type the list's address: it begins https://")
        if not feeds._address(url, http=self.http):
            raise Refused("That is not the whole address of a list. It is written as "
                          "https://example.com/games.xml")
        list_id = list_key(url)
        with self._lock:
            if list_id in self._lists or url == self.feed:
                raise Refused("That list is here already.")
            if len(self._lists) > MOST_LISTS:
                raise Refused(f"There are {MOST_LISTS} lists here already. Take one away first.")
        try:
            data = feeds.fetch(url)
            feed = feeds.parse(data, self.log, http=self.http, name=self._name(list_id))
        except (OSError, ValueError) as error:
            self.log(f"motion: adding {url}: {error!r}")
            raise Refused(f"That list could not be read. {feeds.why(error)}") from error
        if not feed["games"]:
            raise Refused("That address is a feed, but it lists no games made for the console."
                          + (f" {feed['left_out']} of its items were left out: the console's log says why."
                             if feed["left_out"] else ""))
        feeds._keep(data, self._saved(list_id))
        with self._lock:
            if list_id in self._lists:
                raise Refused("That list is here already.")
            self._lists[list_id] = self._blank(list_id, url)
            self._write_added([one["url"] for one in self._lists.values() if not one["official"]])
        self._take(list_id, feed, "")
        self.log(f"motion: added the list {url} ({list_id}): {feed['title']}, {len(feed['games'])} games")
        return {"id": list_id, "title": feed["title"], "games": len(feed["games"])}

    def remove_list(self, list_id: object) -> None:
        """Takes away a list the owner added. Games installed from it stay in the menu,
        and in Installed here, with no list to update them from."""
        with self._lock:
            one = self._lists.get(list_id) if isinstance(list_id, str) else None
            if one is None:
                raise Refused("There is no such list here.")
            if one["official"]:
                raise Refused("The console's own list cannot be taken away.")
            if any(self._games.get(key, {}).get("list") == list_id
                   for key, status in self._status.items() if status["state"] in ("queued", "working")):
                raise Refused("A game from that list is being installed. Wait for it, or stop it, first.")
            del self._lists[list_id]
            self._write_added([other["url"] for other in self._lists.values() if not other["official"]])
            self._rebuild()
            if self._section == "list-" + list_id:
                self._section = ""
        self._saved(list_id).unlink(missing_ok=True)
        self.log(f"motion: took away the list {one['url']} ({list_id})")

    # ----------------------------------------------------------------- covers

    def _cover(self, key: str) -> Optional[Path]:
        for _, suffix in COVER_KINDS:
            file = self.covers / (key + suffix)
            if file.is_file():
                return file
        return None

    def cover_file(self, key: str) -> Optional[Path]:
        """A game's picture, fetched from the address its entry gives the first time it
        is asked for, and kept."""
        if not key.startswith(PREFIX) or "/" in key or "\\" in key:
            return None
        with self._lock:
            entry = self._games.get(key[len(PREFIX):])
            if entry is None or not entry["cover"] or key in self._cover_missing:
                return self._cover(key)
            guard = self._cover_locks.setdefault(key, threading.Lock())
        with guard:
            found = self._cover(key)
            if found is not None:
                return found
            try:
                if not entry["cover"].startswith(self.allowed):
                    raise ValueError("not at an address the console fetches from")
                request = urllib.request.Request(entry["cover"], headers={"User-Agent": pinned.AGENT})
                with urllib.request.urlopen(request, timeout=20) as answer:
                    picture = answer.read(MAX_COVER + 1)
                kind = next((s for magic, s in COVER_KINDS if picture.startswith(magic)), "")
                if not kind or len(picture) > MAX_COVER:
                    raise ValueError("not a PNG or JPEG the menu can show")
            except (OSError, ValueError) as error:
                self.log(f"motion: cover for {key}: {error}")
                with self._lock:
                    self._cover_missing.add(key)
                return None
            part = self.covers / (key + ".part")
            part.write_bytes(picture)
            os.replace(part, self.covers / (key + kind))
            with self._lock:
                self._rev += 1
            return self.covers / (key + kind)

    # -------------------------------------------- installing and removing

    def _set(self, game_id: str, **changes) -> None:
        with self._lock:
            self._status.setdefault(game_id, self._fresh()).update(changes)
            self._rev += 1

    def install(self, game_id: object) -> None:
        self._ask("install", game_id)

    def update(self, game_id: object) -> None:
        self._ask("update", game_id)

    def _ask(self, kind: str, game_id: object) -> None:
        game = self._game(game_id)
        entry = game["entry"]
        with self._lock:
            status = self._status.setdefault(game["id"], self._fresh())
            if kind == "install" and status["state"] != "get":
                raise Refused("That game is already installed, or on its way.")
            if kind == "update" and (status["state"] != "installed" or not self._newer(game["id"])):
                raise Refused("There is no newer version of that game to fetch.")
            if entry is None:
                raise Refused("That game is in none of the lists here now.")
            if folder_name(game["id"]) == entries.MOTION_TEST.name:
                raise Refused("That game's folder is reserved for Motion Tracking Test.")
            if entry["tracker"] and not self.tracker.can(entry["tracker"]):
                raise Refused("It needs a newer hand tracker than this console's Get Games fetches. "
                              "Update the console first.")
            try:
                self._check_room(game["id"], entry)
            except Refused as refusal:
                status["error"] = str(refusal)
                self._rev += 1
                raise
            self._cancelled.discard(game["id"])
            status.update(state="queued", step="Waiting", progress=None, stages=None, error="")
            self._jobs.append((kind, game["id"]))
            self._rev += 1
            self._wake.notify_all()

    def remove(self, game_id: object) -> None:
        game = self._game(game_id)
        with self._lock:
            status = self._status.get(game["id"])
            if status is None or status["state"] != "installed":
                raise Refused("That game is not installed.")
            status.update(state="queued", step="Waiting", progress=None, stages=None, error="")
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
        return self.games_dir / folder_name(game["id"])

    def cancel(self, game_id: object) -> None:
        game = self._game(game_id)
        with self._lock:
            status = self._status.get(game["id"]) or {}
            for kind, back in (("install", "get"), ("update", "installed")):
                if (kind, game["id"]) in self._jobs:
                    self._jobs.remove((kind, game["id"]))
                    status.update(state=back, step="", progress=None, stages=None)
                    self._rev += 1
                    return
            if status.get("state") != "working" or status.get("step") in UNSTOPPABLE:
                raise Refused("There is nothing to stop.")
            self._cancelled.add(game["id"])
            status.update(step="Stopping", stages=None)
            self._rev += 1

    def _check_room(self, game_id: str, entry: dict) -> None:
        """Room for the game's zip and what it unpacks to, and for the tracker when the
        install will fetch that too."""
        free = self._free()
        if free is None:
            return
        need = entry["size"] * ROOM_PER_BYTE + (tracking.ROOM if self._needs_tracker(entry) else 0)
        if free - need >= self.keep_free:
            return
        self.log(f"motion: {game_id}: not enough room: needs about {need} bytes, {free} free")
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
                    if kind == "remove":
                        self._remove(self._game(game_id))
                    else:
                        self._install(self._game(game_id), kind)
                except Refused as error:
                    stopped = game_id in self._cancelled
                    self._set(game_id, state=was, step="", progress=None, stages=None,
                              error="" if stopped else str(error))
                except (OSError, ValueError, zipfile.BadZipFile) as error:
                    self.log(f"motion: {kind} {game_id}: {error!r}")
                    self._set(game_id, state=was, step="", progress=None, stages=None,
                              error="" if game_id in self._cancelled else f"It did not work: {error}")
                except Exception as error:  # a bug here must not leave the game stuck on "working"
                    self.log(f"motion: {kind} {game_id}: unexpected {error!r}")
                    self._set(game_id, state=was, step="", progress=None, stages=None,
                              error="It did not work. See the store's log.")
                finally:
                    with self._lock:
                        self._cancelled.discard(game_id)
                        self._tracker_there = (0.0, "")

    def _stop_if_asked(self, game_id: str) -> None:
        if game_id in self._cancelled:
            raise Refused("Stopped.")

    def _install(self, game: dict, kind: str) -> None:
        game_id, entry = game["id"], game["entry"]
        if entry is None:
            raise Refused("That game is in none of the lists here now.")
        pin = entry
        self._tracker_there = (0.0, "")
        with_tracker = self._needs_tracker(entry)
        self._check_room(game_id, entry)
        count = 0  # the tracker's own steps, once it has said: the game's two come after

        def tell(now: Optional[dict]) -> None:
            nonlocal count
            if now and game_id not in self._cancelled:
                count = now["stages"]
                self._set(game_id, step=STEPS[1], progress=round(now["overall"] * TRACKER_SHARE, 2),
                          stages=dict(now, stages=count + len(GAME_STEPS),
                                      overall=round(now["overall"] * TRACKER_SHARE, 2)))

        def game_step(step: int, part: Optional[float], overall: float, detail: str = "") -> None:
            """A step of the game's own, of an install that fetched the tracker first."""
            whole = round(TRACKER_SHARE + (1.0 - TRACKER_SHARE) * overall, 2)
            self._set(game_id, step=STEPS[2] if step == 1 else STEPS[4], progress=whole if step == 1 else None,
                      stages={"stage": count + step, "stages": count + len(GAME_STEPS), "words": GAME_STEPS[step - 1],
                              "detail": detail, "part": None if part is None else round(part, 2), "overall": whole})

        if with_tracker:
            self._set(game_id, state="working", step=STEPS[1], progress=None, stages=None, error="")
            self.log(f"motion: {game_id}: fetching the tracker first (here: {self.tracker.version() or 'none'}, "
                     f"needed: {pin['tracker']})")
            self.tracker.install(tell, lambda: game_id in self._cancelled)
            self._tracker_there = (0.0, "")
            count = count or len(tracking.STEPS)
            thing = f"{entry['title']} ({_amount(pin['size'])})"
            game_step(1, 0.0, 0.0, thing)
            said = lambda part: game_step(1, part, part * 0.9, thing)  # noqa: E731
        else:
            self._set(game_id, state="working", step=STEPS[2], progress=0.0, stages=None, error="")
            said = lambda part: self._set(game_id, progress=part)  # noqa: E731
        self._stop_if_asked(game_id)
        entry_dir = self.games_dir / folder_name(game_id)
        theirs = self._ours_at(entry_dir)
        if theirs is not None and theirs != game_id:
            raise Refused("Another game's entry in the menu has the folder this one would have.")
        zip_file = pinned.fetch(pin["url"], self.downloads_dir / (folder_name(game_id) + ".zip"), size=pin["size"],
                                sha256=pin["sha256"], allowed=self.allowed, log=self.log, what=f"motion: {game_id}",
                                part=said, stopped=lambda: game_id in self._cancelled)
        part = self.games_dir / ("." + folder_name(game_id) + ".part")
        try:
            self._stop_if_asked(game_id)
            if not with_tracker:
                self._set(game_id, step=STEPS[3], progress=None)
            self._unpack(game_id, zip_file, part)
            listing = self._listing(part, entry["version"])
            self._stop_if_asked(game_id)
            if with_tracker:
                game_step(2, None, 0.95)
            else:
                self._set(game_id, step=STEPS[4], progress=None)
            # Not read by the menu: whose entry this is, the list and file it was made
            # from, and its version, which a list's is set against for an update.
            listing["store"] = {"source": self.id, "id": game_id, "list": self._lists[entry["list"]]["url"]
                                if entry["list"] in self._lists else "", "version": entry["version"],
                                "sha256": pin["sha256"], "url": pin["url"], "title": entry["title"],
                                "tracker": pin["tracker"]}
            (part / "game.json").write_text(json.dumps(listing, indent=2) + "\n", encoding="utf-8")
            # A list may omit the inputs. The game itself can still name the camera.
            ways = entry["input"] or listing.get("input", [])
            entries.publish(part, entry_dir, camera=bool(entry["tracker"]) or "hands" in ways)
        finally:
            zip_file.unlink(missing_ok=True)
            shutil.rmtree(part, ignore_errors=True)
        with self._lock:
            self._installed[game_id] = dict(listing["store"])
            self._status[game_id] = self._fresh("installed")
            self._rev += 1
        self.log(f"motion: {game_id}: {'updated to' if kind == 'update' else 'installed'} {entry['version']}"
                 f"{', with the tracker' if with_tracker else ''}; {self._free()} bytes free now")

    def _unpack(self, game_id: str, zip_file: Path, target: Path) -> None:
        """The zip's files into `target`: nothing outside it, no links, and no more
        than the card has room for. A zip that holds one folder and nothing else is
        that folder's contents."""
        shutil.rmtree(target, ignore_errors=True)
        free = self._free()
        with zipfile.ZipFile(zip_file) as archive:
            members = [m for m in archive.infolist() if "__MACOSX" not in PurePosixPath(m.filename).parts]
            total = sum(m.file_size for m in members)
            if len(members) > MOST_FILES or total > MOST_BYTES:
                raise Refused("The download unpacks to more than a game here may be.")
            if free is not None and free - total < self.keep_free:
                raise Refused(f"Not enough room to unpack it: it is {_amount(total)}, the card has "
                              f"{_amount(free)} free, and {_amount(self.keep_free)} must stay free.")
            tops = {PurePosixPath(m.filename).parts[0] for m in members if PurePosixPath(m.filename).parts}
            inside = 1 if len(tops) == 1 and not any(m.filename == "game.json" for m in members) else 0
            target.mkdir(parents=True)
            for member in members:
                self._stop_if_asked(game_id)
                name = member.filename
                parts = PurePosixPath(name).parts
                if not parts or name.startswith("/") or "\\" in name or ".." in parts:
                    raise Refused("The download holds a file outside its own folder.")
                parts = parts[inside:]
                if not parts:
                    continue
                out = target.joinpath(*parts)
                mode = (member.external_attr >> 16) & 0o177777
                if member.is_dir():
                    out.mkdir(parents=True, exist_ok=True)
                    continue
                if stat.S_ISLNK(mode):
                    raise Refused("The download holds a link, which a game here may not.")
                out.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(member) as source, open(out, "wb") as handle:
                    shutil.copyfileobj(source, handle, pinned.CHUNK)
                if mode & 0o111:
                    out.chmod(0o755)

    def _ours_at(self, folder: Path) -> Optional[str]:
        """The key of the game of this source's whose entry `folder` is, if it is one."""
        try:
            noted = json.loads((folder / "game.json").read_text(encoding="utf-8")).get("store")
        except (OSError, ValueError, AttributeError):
            return None
        return noted["id"] if isinstance(noted, dict) and noted.get("source") == self.id \
            and isinstance(noted.get("id"), str) else None

    def _listing(self, folder: Path, version: str) -> dict:
        """The unpacked game's own game.json, checked for what the menu needs of it, and
        for its version, where it says one: the list's."""
        try:
            listing = json.loads((folder / "game.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise Refused("The download is not a game for the console: it has no game.json the menu can read.") from error
        if not isinstance(listing, dict) or not isinstance(listing.get("command"), str) or not listing["command"]:
            raise Refused('The download\'s game.json has no "command", so there is nothing to start.')
        ways = listing.get("input")
        if "input" in listing and not (isinstance(ways, list) and all(way in catalogue.INPUTS for way in ways)):
            raise Refused('The download\'s game.json has an "input" the menu does not know.')
        said = listing.get("version")
        if said is not None:
            try:
                matches = feeds.same(str(said), version)
            except ValueError:
                matches = False
            if not matches:
                raise Refused(f"The download says it is version {str(said)[:20]}, and the list says {version}.")
        return listing

    def _remove(self, game: dict) -> None:
        game_id = game["id"]
        self._set(game_id, state="working", step=STEPS[5], progress=None, stages=None, error="")
        shutil.rmtree(self.games_dir / folder_name(game_id), ignore_errors=True)
        with self._lock:
            self._installed.pop(game_id, None)
            if game["entry"] is None:
                self._status.pop(game_id, None)  # gone from every list: gone from here
            else:
                self._status[game_id] = self._fresh()
            self._rev += 1
        self.log(f"motion: {game_id}: removed (the tracker stays)")
