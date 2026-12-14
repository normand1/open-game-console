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
against titles (advancedsearch.php, no account). Installed. A to Z: every game of the
collection by its title, a letter at a time (the section's "choices"), a hundred games
of the letter and then a hundred more as a screen asks. The whole list is fetched the
first time somebody opens A to Z (the Archive's scrape API: about 9,000 games in 1.2 MB
and a few seconds), kept in ~/store/archive/all.json, and fetched again when it is a
week old. A game in the index of tested games (an "archive" entry, by its identifier:
catalogue.py) has the badge its tests earn here wherever it is listed, and the others
are Not tested.

What it leaves out. The collection's adult games: strip poker, Leisure Suit Larry, the
pictures of a magazine. None is listed, found by a search or installed (is_adult(),
below, has how one is told). A game installed before 2026-12-06 stays under Installed,
to play or remove.

Installing. The game's record (archive.org/metadata/ID) says how the Archive runs it:
"emulator": "dosbox", a zip that is its C: drive, and "emulator_start", the program
or batch file to start in it ("TrafficD/IAFIX.BAT"). The zip is downloaded and checked
against the MD5 in the record, unpacked into ~/store/archive/games/<id>/emulator/c
(where the Archive's own emulator keeps a game's drive, which some start files name),
and the menu entry ~/games/archive-<id> starts DOSBox in ~/store/archive/games/<id>
with a settings file of the console's (settings()): the TV's whole screen, C: mounted
on emulator/c, the start command run, as many cycles as the console can give a game
from 1990 on, and what the game's own dosbox.conf says of its PC and sound cards.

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
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections import deque
from pathlib import Path, PurePosixPath
from typing import Callable, Optional

import catalogue
import entries
from gog import DOS_KEYS, SCREEN, _link_inside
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
LISTED = ("identifier", "title", "year", "creator", "downloads")  # what a list keeps of a game
# A to Z: every game of the collection, by title. The Archive's scrape API gives a
# list of any length, up to 10,000 games a call and then a cursor for the next (its
# search stops at the 10,000th game).
ALL_COUNT = 10000
ALL_CALLS = 20      # the most calls made for one list: 200,000 games
ALL_DAYS = 7        # how long a saved list stands before it is fetched again
ALL_AGAIN = 60.0    # seconds before a fetch that failed is tried again
PAGE = 100          # games of a letter a screen is given, and with each "more"
LETTERS = "abcdefghijklmnopqrstuvwxyz"
OTHER = "#"         # the choice for titles that begin with a digit, or in another script
# The Archive's tiles kept on the card. A to Z can show thousands of games, and each
# game seen leaves its picture here (about 15 KB): past this many the oldest go.
KEPT_COVERS = 1500
MAX_QUERY = 60
UNSTOPPABLE = ("Adding it to the menu", "Removing")
# The command the Archive starts a game with: a path in its zip, perhaps with words
# after it. Nothing else, and never a second line: DOSBox runs it.
START = re.compile(r"^[A-Za-z0-9_\-.~/\\!#$%()+, ]{1,120}$")
# The menu's line under the game's card (game.json's "info"): one line, beside the
# gamepad's, touchpad's and keyboard's pictures. Many DOS games ask for a number
# before they start (DOOM, Mortal Kombat, Prehistorik 2), which only the Keyboard has.
KEYS = "A Ctrl, B Alt, X Space, Y Shift; the Keyboard types numbers."
CONTROLS = KEYS + " Not tested here."  # for a game not in the index of tested games
# Where the zip is unpacked in a game's folder: its C: drive, at the path the Archive's
# own emulator gives it. DOSBox runs in the game's folder, so a start file that names
# that path finds it: Tomb Raider's run.bat mounts its CD with "mount -t cdrom d
# emulator/c/TOMBENG", and with the zip at the folder's top it closed at once.
DRIVE = ("emulator", "c")
# From this year on a game gets as many cycles as the console can give it, in real mode
# too (cycles=max). DOSBox's "auto" gives a real-mode game 3000 cycles, a slow 286, and
# real-mode games of the 1990s were choppy at it on wizardbox (a Pi 5, 2026-11-29):
# Wolfenstein 3D changed its screen 14 times a second and 26 at max, Aladdin 19 and 39.
# Older games keep "auto": many of them run by the speed of the PC they were made for,
# and Digger (1983) was much too fast even at 3000.
MORE_CYCLES_FROM = 1990
# What a game's own dosbox.conf, one at its zip's top, may set: the PC it is (its cycles,
# memory and machine) and its sound cards. The Archive tuned some games so: Digger runs
# at 400 cycles, and DOOM's turns on the Gravis Ultrasound its first menu choice uses.
# The screen, the joystick, the network, the drives and the commands stay the console's.
# "cycles=auto" there is left out: it is the template's, not a choice for the game.
FROM_THE_GAME = {
    "dosbox": ("machine", "memsize"),
    "cpu": ("core", "cputype", "cycles"),
    "mixer": ("rate", "blocksize", "prebuffer"),
    "sblaster": ("sbtype", "sbbase", "irq", "dma", "hdma", "sbmixer", "oplmode", "oplemu", "oplrate"),
    "gus": ("gus", "gusrate", "gusbase", "gusirq", "gusdma", "ultradir"),
    "speaker": ("pcspeaker", "pcrate", "tandy", "tandyrate", "disney"),
    "dos": ("xms", "ems", "umb"),
}
SETTING = re.compile(r"^[A-Za-z0-9 _.%:\\-]{1,40}$")
MAX_OWN_SETTINGS = 64 * 1024
# The order of the sections in the console's settings file.
SECTIONS = ("sdl", "dosbox", "render", "cpu", "mixer", "sblaster", "gus", "speaker", "dos", "joystick")

# ---- Adult games, which the console leaves out (its owner's ask, 2026-12-06).
#
# The Archive has no switch for them, and its search and its Most played list them
# with the rest: on that day four of the 60 most played were adult games. What says a
# game is one is spread over its record, so is_adult() reads five things, and
# NOT_ADULT asks the Archive's search to leave the same games out, so that a list of
# 60 is 60 games. Over the collection's 8,945 games that day the two left out the same 92.
#
# The Archive's own marks, copied from MobyGames: "Adult" among a game's narrative
# genres (60 games), and the ESRB's "Adults Only" (one of them). "Mature" is not one:
# that is DOOM's rating.
ADULT_NARRATIVE = "adult"
ADULT_RATING = "adults only"
# Tags an uploader gave it (its "subject"), where there is no MobyGames record.
ADULT_TAGS = ("nsfw", "adult", "adults only", "adult content", "erotica", "erotic", "sex", "hentai", "porn",
              "pornography", "nudity", "xxx", "18+")
# Whole words of a title, or of the item's identifier. A word that is part of an
# innocent one is not here ("tit" is in Titanic, "strip" in a comic strip), and nor is
# one that is mostly innocent: "Penthouse" is also a level of RoboMaze II.
ADULT_WORDS = ("sex", "sexy", "sexual", "sexotica", "sexxcapades", "porn", "porno", "softporn", "erotic", "erotica",
               "hentai", "eroge", "xxx", "nude", "nudes", "nudity", "strip poker", "strippoker", "striptease",
               "stripper", "strippers", "lust", "lustful", "fuck", "whore", "whorehouse", "brothel", "bordello",
               "voyeur", "bikini", "bikinis", "centerfold", "playboy", "leisure suit")
# Words of its description, for a game whose uploader wrote what it holds.
ADULT_PHRASES = ("explicit sexual", "sexually explicit", "sexual content", "adult situations", "adults only",
                 "adult game", "adult games", "adult content", "adult themes", "contains nudity", "x-rated",
                 "xxx-rated", "pornographic", "pornography")
# Games that nothing above tells, found by reading the collection's list: two made
# with Penthouse magazine, Infocom's two "Leather Goddesses", and two of JAST's.
ADULT_IDS = ("msdos_Penthouse_-_Hot_Numbers_Deluxe_1993", "msdos_Duke_Nukems_Penthouse_Paradise_1997",
             "msdos_Leather_Goddesses_of_Phobos_1986", "msdos_Leather_Goddesses_of_Phobos_2_1992",
             "msdos_Seasons_of_Sakura_1997", "msdos_Runaway_City_1998")
# What a search asks to be told of each game, so is_adult() can read it.
ADULT_FIELDS = ("subject", "description", "mobygames_narrative", "mobygames_esrb_rating")
# Kept with the saved Most played, and raised when a rule above changes: a list saved
# under other rules is not shown.
FILTER = 1
ADULT = "This console leaves out the Internet Archive's adult games."


def _said(value: object) -> list[str]:
    """A field of the Archive's record as its strings: it gives one value as a string
    and several as a list."""
    values = value if isinstance(value, list) else [value]
    return [str(one) for one in values if one]


def _plain(text: str) -> str:
    """Words as they are compared: small letters and digits, one space between, and a
    space at each end, so that " sex " is a whole word in it."""
    return " " + " ".join(re.sub(r"[\W_]+", " ", re.sub(r"<[^>]*>", " ", text).lower()).split()) + " "


def _holds(text: str, words: tuple) -> bool:
    plain = _plain(text)
    return any(_plain(word) in plain for word in words)


def is_adult(record: dict) -> bool:
    """Whether the Archive's record of a game says it is an adult game: a row of its
    search, or the "metadata" of its own record. A field the record lacks says nothing."""
    if str(record.get("identifier") or "").lower() in {one.lower() for one in ADULT_IDS}:
        return True
    for said in _said(record.get("mobygames_narrative")):
        if ADULT_NARRATIVE in (genre.strip().lower() for genre in said.split(",")):
            return True
    if any(said.strip().lower() == ADULT_RATING for said in _said(record.get("mobygames_esrb_rating"))):
        return True
    for said in _said(record.get("subject")):
        if any(tag.strip().lower() in ADULT_TAGS for tag in re.split(r"[;,]", said)):
            return True
    if any(_holds(said, ADULT_WORDS) for said in _said(record.get("title")) + _said(record.get("identifier"))):
        return True
    return any(_holds(said, ADULT_PHRASES) for said in _said(record.get("description")))


def _one_of(words: tuple) -> str:
    """Words for the Archive's search to match any of, each in quotes: a phrase, or a
    word with a sign in it ("18+"), is otherwise read as several."""
    return "(" + " OR ".join(f'"{word}"' for word in words) + ")"


NOT_ADULT = (f' AND NOT mobygames_narrative:("{ADULT_NARRATIVE}") AND NOT mobygames_esrb_rating:("{ADULT_RATING}")'
             f" AND NOT subject:{_one_of(ADULT_TAGS)} AND NOT title:{_one_of(ADULT_WORDS)}"
             f" AND NOT description:{_one_of(ADULT_PHRASES)} AND NOT identifier:{_one_of(ADULT_IDS)}")


def game_year(*values: object) -> int:
    """The first year among a record's "year", "date" and the like ("1993", "1993-12",
    ["1990"]); 0 when none is."""
    for value in values:
        if isinstance(value, list):
            value = value[0] if value else ""
        found = re.match(r"\s*(19[6-9]\d|20[0-4]\d)\b", str(value or ""))
        if found:
            return int(found.group(1))
    return 0


def own_settings(text: str) -> dict[str, dict[str, str]]:
    """What a game's own dosbox.conf says that the console takes (FROM_THE_GAME)."""
    found: dict[str, dict[str, str]] = {}
    section = ""
    for line in text[:MAX_OWN_SETTINGS].splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip().lower()
            continue
        name, equals, value = line.partition("=")
        name, value = name.strip().lower(), value.strip()
        if not equals or name not in FROM_THE_GAME.get(section, ()) or not SETTING.match(value):
            continue
        if (section, name, value.lower()) == ("cpu", "cycles", "auto"):
            found.get("cpu", {}).pop("cycles", None)  # the last line says, as for DOSBox
            continue
        found.setdefault(section, {})[name] = value
    return {section: values for section, values in found.items() if values}


def ultrasound_folder(drive: Path) -> str:
    """The DOS path of a game's own Gravis Ultrasound files (a folder ULTRASND with MIDI
    in it) in its drive, nearest the top; "" when there are none, or they are where
    DOSBox looks by itself (C:\\ULTRASND). DOOM's zip keeps them in C:\\DOOM\\ULTRASND,
    and its Gravis choice stopped at "configuration file not in $(ULTRADIR)/midi
    directory" and played with no music until DOSBox was told."""
    def folders(folder: Path) -> list[Path]:
        try:
            return sorted(c for c in folder.iterdir() if c.is_dir() and not c.is_symlink())
        except OSError:
            return []

    def named(folder: Path, name: str) -> Optional[Path]:
        return next((c for c in folders(folder) if c.name.lower() == name), None)
    level = [drive]
    for depth in range(3):
        for folder in level:
            found = named(folder, "ultrasnd")
            if found is not None and named(found, "midi") is not None:
                if depth == 0:
                    return ""
                parts = found.relative_to(drive).parts
                if not all(re.fullmatch(r"[A-Za-z0-9_~-]{1,8}", part) for part in parts):
                    return ""  # a long name DOSBox shows by another, short one
                return "C:\\" + "\\".join(part.upper() for part in parts)
        level = [c for folder in level for c in folders(folder)][:200]
    return ""


def settings(title: str, drive: Path, steps: str, year: int, own: dict[str, dict[str, str]]) -> str:
    """DOSBox's settings file for an Archive game. The TV's whole screen; the game's zip
    as C:; cycles by its year (MORE_CYCLES_FROM) unless its own dosbox.conf says; the
    rest of what that file says of its PC and sound; and no joystick. Phones and
    controllers press keys in DOS games (the entry's "keys"), and a controller DOSBox
    made a DOS joystick of read as held down in some games: Traffic Department 2192's
    menu ran through its choices by itself with a pad plugged in (wizardbox,
    2026-11-26), and its setup said "Keyboard Only" once it was off. The picture goes
    to the TV as it is, each pixel made bigger by OpenGL (SCREEN)."""
    console = {
        "sdl": {"fullscreen": "true", "fullresolution": "desktop", "output": SCREEN["output"]},
        "render": {"aspect": "true", "scaler": SCREEN["scaler"]},
        "cpu": {"core": "auto", "cycles": "max" if year >= MORE_CYCLES_FROM else "auto"},
        "joystick": {"joysticktype": "none"},
    }
    why = "its own dosbox.conf" if "cycles" in own.get("cpu", {}) else f"by its year ({year or 'not known'})"
    lines = [f"# Written by the console's store for {title}, from the Internet Archive.", f"# Cycles: {why}."]
    for section in SECTIONS:
        values = dict(console.get(section, {}))
        if section not in ("sdl", "render", "joystick"):
            values.update(own.get(section, {}))
        if values:
            lines += ["", f"[{section}]"] + [f"{name}={value}" for name, value in values.items()]
    # "cls" takes DOSBox's welcome and the mount's words off the screen before the game.
    lines += ["", "[autoexec]", "@echo off", f'mount c "{drive}"', "c:", "cls", steps, "exit", ""]
    return "\n".join(lines)


def filed_as(title: str) -> str:
    """The words a title is filed under in A to Z: small letters without accents, with
    no sign before them, no "MS-DOS:" (277 uploads of 2026-12-06 begin so) and no "The",
    "A" or "An", so that "MS-DOS: Prince of Persia (CGA)" and "The Ultimate Doom" are
    found at P and at U. Most of the collection's titles are written "Oregon Trail,
    The" already."""
    words = "".join(c for c in unicodedata.normalize("NFKD", title) if not unicodedata.combining(c)).casefold()
    for lead in (r"[\W_]+", r"ms-?dos\s*[:\-]\s*", r"[\W_]+", r"(?:the|an?)\s+(?=\S)", r"[\W_]+"):
        words = re.sub("^" + lead, "", words)
    return " ".join(words.split())


def letter_of(filed: str) -> str:
    """The choice of A to Z a title filed so belongs to: its first letter, or OTHER."""
    return filed[0] if filed[:1] in LETTERS and filed else OTHER


def game_id(identifier: str, taken: object) -> str:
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
    collection, less its adult games (NOT_ADULT). Of the player's words only letters,
    digits and spaces reach it."""
    plain = re.sub(r"[^\w ]+", " ", words, flags=re.UNICODE).split()[:8]
    terms = " AND ".join(f"title:({word})" for word in plain)
    return f"collection:{COLLECTION}" + (f" AND {terms}" if terms else "") + NOT_ADULT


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
    # What turning it on means, said on the phone before it is (hub.Offer): it is off
    # on a console until its owner says otherwise (store/README.md, "Internet Archive").
    terms = [
        "Most of the Internet Archive's MS-DOS games are still under their makers' "
        "copyright, and the Archive's terms grant access for scholarship and research only.",
        "It is your choice whether that is how you use it. Turning it on fetches DOSBox, "
        "which takes a minute or two.",
    ]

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
        self._tested: dict[str, dict] = {}      # identifier -> the index's entry for it
        self._popular: list[str] = []
        self._results: list[str] = []
        self.all_saved = self.root / "all.json"
        self._all: dict[str, list[dict]] = {}   # A to Z: a letter -> its games, in order
        self._all_at = 0.0                      # when that list was fetched
        self._all_tried = -ALL_AGAIN            # when a fetch of it last began
        self._all_busy = False
        self._all_said = ""                     # the notice A to Z shows: fetching, or why not
        self._letter = LETTERS[0]               # the letter of A to Z last chosen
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
            # The games tested on a console: their badges, wherever they are listed.
            self._tested = {game["archive"]["id"]: game for game in (loaded or ([], ""))[0] if "archive" in game}
            self._installed = self._ours()
            for gid, noted in self._installed.items():
                self._add(dict(noted.get("item") or {}, identifier=noted["identifier"]), gid)
                self._status[gid] = {"state": "installed", "step": "", "progress": None, "error": ""}
            try:
                saved = json.loads(self.saved.read_text(encoding="utf-8"))
                if saved.get("filter") == FILTER:  # not a list from before adult games were left out
                    self._popular = [self._add(item) for item in saved.get("items") or []
                                     if self._good(item) and not is_adult(item)]
            except (OSError, ValueError, AttributeError):
                pass
        threading.Thread(target=self._fetch_popular, daemon=True).start()
        threading.Thread(target=self._read_all, daemon=True).start()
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
        gid = gid or self._ids.get(identifier) or game_id(identifier, self._items)
        creator = item.get("creator")
        if isinstance(creator, list):
            creator = ", ".join(str(c) for c in creator[:2])
        self._items[gid] = {"identifier": identifier, "title": str(item.get("title") or identifier)[:100],
                            "year": str(item.get("year") or "")[:4], "creator": str(creator or "")[:80],
                            "downloads": int(item.get("downloads") or 0) if str(item.get("downloads") or "0").isdigit() else 0}
        self._ids[identifier] = gid
        return gid  # with no status of its own until it is asked for: A to Z lists thousands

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
        """The games a search finds, most downloaded first, as _add() takes them. An
        adult game the Archive's search let through (query_for() asks it not to) is
        dropped here."""
        fields = "".join(f"&fl[]={name}" for name in LISTED + ADULT_FIELDS)
        url = (f"{self.archive}/advancedsearch.php?q={urllib.parse.quote(query)}{fields}"
               f"&sort[]=downloads+desc&rows={rows}&page=1&output=json")
        docs = [doc for doc in (self._get(url).get("response") or {}).get("docs") or [] if self._good(doc)]
        kept = [{name: doc[name] for name in LISTED if name in doc} for doc in docs if not is_adult(doc)]
        if len(kept) < len(docs):
            self.log(f"archive: {len(docs) - len(kept)} adult games left out of what the search sent")
        return kept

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
            part.write_text(json.dumps({"filter": FILTER, "items": items}) + "\n", encoding="utf-8")
            os.replace(part, self.saved)
            self.log(f"archive: {len(items)} most played games listed")
        except (OSError, ValueError, AttributeError) as error:
            self.log(f"archive: most played: {error!r}")
            with self._lock:
                self._notice = ("Could not reach the Internet Archive. These are the games listed before."
                                if self._popular else "Could not reach the Internet Archive.")
                self._rev += 1

    # ---------------------------------------------------------------- A to Z

    def _file_all(self, items: list[dict], fetched: float) -> None:
        """Every game of the collection, filed under its letter. Call with the lock held."""
        filed = sorted(((filed_as(str(item.get("title") or item["identifier"])), item["identifier"].lower(), item)
                        for item in items), key=lambda one: one[:2])
        self._all = {}
        for words, _, item in filed:
            self._all.setdefault(letter_of(words), []).append(item)
        self._all_at = fetched

    def _read_all(self) -> None:
        """As the source opens: the list saved on the card, if it was made under these
        rules (FILTER), and the oldest of the pictures past KEPT_COVERS taken away."""
        try:
            saved = json.loads(self.all_saved.read_text(encoding="utf-8"))
            items = [item for item in saved.get("items") or [] if self._good(item) and not is_adult(item)]
            if saved.get("filter") == FILTER and items:
                with self._lock:
                    if not self._all:
                        self._file_all(items, float(saved.get("fetched") or 0))
                        self._rev += 1
                self.log(f"archive: A to Z: {len(items)} games, saved {time.strftime('%Y-%m-%d', time.localtime(self._all_at))}")
        except (OSError, ValueError, AttributeError, TypeError):
            pass
        try:
            tiles = sorted((f for f in self.covers.iterdir() if f.name.startswith("ia-") and f.suffix in
                            {suffix for _, suffix in COVER_KINDS}), key=lambda f: f.stat().st_mtime)
            for tile in tiles[:max(0, len(tiles) - KEPT_COVERS)]:
                tile.unlink(missing_ok=True)
        except OSError:
            pass

    def _want_all(self) -> None:
        """A screen is at A to Z: fetch the list if there is none, or it is a week old.
        Call with the lock held."""
        now = time.monotonic()
        stale = time.time() - self._all_at > ALL_DAYS * 86400
        if self._all_busy or not (stale or not self._all) or now - self._all_tried < ALL_AGAIN:
            return
        self._all_busy, self._all_tried = True, now
        if not self._all:
            self._all_said = "Fetching the Internet Archive's list of all its games: a few seconds."
            self._rev += 1
        threading.Thread(target=self._fetch_all, daemon=True).start()

    def _fetch_all(self) -> None:
        """The collection's whole list, less its adult games, from the Archive's scrape
        API: a call for every ALL_COUNT games, each after the first with the cursor
        the one before gave."""
        fields = ",".join(LISTED + tuple(name for name in ADULT_FIELDS if name != "description"))
        try:
            items: list[dict] = []
            cursor = ""
            for _ in range(ALL_CALLS):
                url = (f"{self.archive}/services/search/v1/scrape?q={urllib.parse.quote(query_for(''))}"
                       f"&fields={fields}&count={ALL_COUNT}" + (f"&cursor={urllib.parse.quote(cursor)}" if cursor else ""))
                answer = self._get(url, timeout=120)
                docs = [doc for doc in answer.get("items") or [] if self._good(doc)]
                items += [{name: doc[name] for name in LISTED if doc.get(name) is not None}
                          for doc in docs if not is_adult(doc)]
                cursor = str(answer.get("cursor") or "")
                if not cursor:
                    break
                with self._lock:
                    if not self._all:
                        self._all_said = (f"Fetching the Internet Archive's list of all its games: {len(items):,} "
                                          f"of {int(answer.get('total') or 0) + len(items):,} so far.")
                        self._rev += 1
            if not items:
                raise ValueError("it listed no games")
            fetched = time.time()
            with self._lock:
                self._file_all(items, fetched)
                self._all_said = ""
                self._all_busy = False
                self._rev += 1
            part = self.all_saved.with_name(self.all_saved.name + ".part")
            part.write_text(json.dumps({"filter": FILTER, "fetched": fetched, "items": items}) + "\n", encoding="utf-8")
            os.replace(part, self.all_saved)
            self.log(f"archive: A to Z: {len(items)} games listed")
        except (OSError, ValueError, AttributeError, TypeError) as error:
            self.log(f"archive: A to Z: {error!r}")
            with self._lock:
                self._all_busy = False
                self._all_said = "Could not reach the Internet Archive for the list of all its games."
                if self._all:
                    self._all_said += time.strftime(" This is its list of %-d %B %Y.", time.localtime(self._all_at))
                self._rev += 1

    def _a_to_z(self, choice: object) -> tuple[str, int]:
        """A screen's choice at A to Z, "s" or "s:300": the letter, and how many of its
        games to send. Another choice ("all", from a screen that has just come) is
        the letter chosen last."""
        letter, _, upto = str(choice or "").partition(":")
        if letter not in LETTERS + OTHER or not letter:
            letter = self._letter
        return letter, min(max(int(upto), PAGE), 100000) if upto.isdigit() else PAGE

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
        tested = self._tested.get(item.get("identifier") or str(noted.get("identifier") or ""))
        if tested:
            controls = tested["controls"] or KEYS
            badge = catalogue.fit(tested["tested_on"], self.hardware)
        else:
            controls, badge = CONTROLS, catalogue.fit([], self.hardware, tested=False)
        return {"key": gid, "id": gid, "itch": 0, "title": item.get("title") or str(noted.get("title") or gid),
                "author": item.get("creator", ""), "description": about, "controls": controls,
                "page": f"https://archive.org/details/{item['identifier']}" if item else "",
                "size": int(noted.get("size") or 0), "cover": f"ia-{gid}" if item else "", "free": True,
                "state": state, "step": status["step"], "progress": status["progress"], "error": status["error"],
                "update": False, "why": why, "badge": badge}

    def summary(self) -> dict:
        with self._lock:
            states = [status["state"] for status in self._status.values()]
        return {"installed": states.count("installed"), "busy": any(s in ("queued", "working") for s in states)}

    def snapshot(self) -> dict:
        free = self._free()
        with self._lock:
            games = [self._row(gid) for gid in self._status
                     if self._status[gid]["state"] != "get" or self._status[gid]["error"]]
            at_all = self._chosen_section() == "az"
            return {
                "rev": self._rev, "console": self.console, "address": self.address,
                "signsIn": False, "account": None, "offline": False, "signin": "",
                "searches": True, "query": self._query,
                "ready": True, "notice": self._all_said if at_all else self._notice, "free": free, "games": games,
                "owned": None, "ownedRev": 0, "ownedNote": "",
                "hardware": catalogue.hardware_words(self.hardware["board"], self.hardware["memory"])
                if self.hardware else "",
                "sections": self._sections(), "section": self._chosen_section(),
                "filter": self._letter if at_all else "all",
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
        # Last, since the TV's left and right keys go through its letters one by one.
        out.append({"id": "az", "title": "A to Z", "choices": [
            {"id": letter, "title": letter.upper(), "count": len(self._all.get(letter, []))}
            for letter in LETTERS + OTHER]})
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
            if section == "az":
                letter, _ = self._a_to_z(choice)
                if letter != self._letter:
                    self._letter = letter
                    self._rev += 1
                self._want_all()

    def shelf(self, section: object, choice: object = "all") -> dict:
        with self._lock:
            if section not in {s["id"] for s in self._sections()}:
                section = self._chosen_section()
            if section == "az":
                self._want_all()
                letter, upto = self._a_to_z(choice)
                games = self._all.get(letter, [])
                # What a phone writes over them: "S: 1,021 games", once the list has come.
                heading = f"{letter.upper()}: {len(games):,} game{'' if len(games) == 1 else 's'}"
                return {"rev": self._rev, "section": section, "filter": letter,
                        "rows": [self._row(self._add(item)) for item in games[:upto]],
                        "total": len(games), "more": len(games) > upto,
                        "heading": heading if self._all else "A to Z"}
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
            if is_adult(self._items[gid]):  # one this console had installed, and has removed
                raise Refused(ADULT)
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
        if is_adult(dict(meta, identifier=identifier)):  # its whole record may say what a search's row did not
            raise Refused(ADULT)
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
                "title": str(meta.get("title") or self._items[gid]["title"])[:100],
                "year": game_year(meta.get("year"), meta.get("date"), self._items[gid].get("year"))}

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
            drive = folder.joinpath(*DRIVE)
            drive.parent.mkdir(parents=True)
            os.replace(stage, drive)
        finally:
            shutil.rmtree(stage, ignore_errors=True)

    def _write_entry(self, gid: str, want: dict, folder: Path) -> None:
        drive = folder.joinpath(*DRIVE)
        if '"' in str(drive):
            raise Refused("The game's folder has a name DOSBox cannot mount.")
        own: dict[str, dict[str, str]] = {}
        for child in drive.iterdir():
            if child.name.lower() == "dosbox.conf" and child.is_file() and not child.is_symlink():
                with open(child, encoding="latin-1", errors="replace") as text:
                    own = own_settings(text.read(MAX_OWN_SETTINGS))
        gus = own.get("gus", {})
        if gus.get("gus", "").lower() == "true" and "ultradir" not in gus:
            ultradir = ultrasound_folder(drive)
            if ultradir:
                gus["ultradir"] = ultradir
        year = int(want.get("year") or 0)
        conf = folder / "console-dosbox.conf"
        conf.write_text(settings(want["title"], drive, want["steps"], year, own), encoding="latin-1",
                        errors="replace")
        if own:
            self.log(f"archive: {gid}: from its own dosbox.conf: "
                     + "; ".join(f"{name}={value}" for values in own.values() for name, value in values.items()))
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
                 f"exec {shlex.quote(self.dosbox)} -conf {shlex.quote(str(conf))} {entries.BOARD_DOSBOX}"
                 f" >{shlex.quote(str(log))} 2>&1"]
        (part / "run.sh").write_text("\n".join(lines) + "\n", encoding="utf-8")
        listing = {
            "title": want["title"],
            "description": row["description"],
            "info": row["controls"],
            # The gamepad first, with the touchpad a switch away (pad_host.py).
            "input": ["pad", "mouse", "keyboard"],
            "keys": dict(DOS_KEYS),
            "command": "sh run.sh",
            # Not read by the menu: whose entry this is, and enough to list it again.
            "store": {"source": self.id, "id": gid, "identifier": want["identifier"], "file": want["file"],
                      "md5": want["md5"], "size": want["size"], "start": want["start"], "title": want["title"],
                      "year": year, "item": item},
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
