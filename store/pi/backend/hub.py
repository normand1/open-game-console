"""Get Games' sources: the places games come from, and which one the TV shows.

Get Games opens on a choice of sources (itch.io, PortMaster, and whatever comes later).
Each is kept apart: its own sections, its own games, its own actions. Both screens draw
any source the same way, from its state and its shelves, so a new source needs no new
screen: one object here with the calls below, added to the list main.py makes.

A source has:

    id, title, about          its name in addresses and requests ("itch"), its name for
                              players ("itch.io"), and a line for the choice of sources
    open(loaded), close()     `loaded` is the index as load_index read it
    snapshot() -> dict        what both screens draw: "rev", "notice", "ready",
                              "sections", "section", "filter", "games" (those installed
                              or on their way at least), "free", "hardware", "badges"
    shelf(section, choice)    one section's games, as rows (store.py's _row says what a
                              row holds)
    choose_section(section, choice)
    install(id), update(id), cancel(id), remove(id)
    cover_file(key)           a picture it holds, or None
    entry(id) -> Path         an installed game's folder in the menu's games folder
    summary() -> dict         {"installed": how many, "busy": whether a job is on}

Only one job writes to the card at a time, whichever source it is for: they share one
lock (`card`), which main.py hands to each.

The hub also holds what belongs to Get Games as a whole: the secret in the TV's code
that trusts a phone, and the player's wish to go back to the menu, or to play a game
installed here (play()): Get Games then closes and the console starts that game in its
place, with no menu between (main.py hands it to session.py).
"""
from __future__ import annotations

import json
import secrets
import threading
from pathlib import Path
from typing import Callable, Optional

import catalogue
from store import Refused


def load_index(index: str, saved: Path, log: Callable[[str], None], *, bundled: Optional[Path],
               signers: Optional[Path]) -> tuple[list[dict], str]:
    """The index of tested games, once, for every source: each takes its own entries."""
    return catalogue.load(index, saved, log, bundled=bundled, signers=signers)


class Hub:
    def __init__(self, sources: list, *, console: str = "open game console", address: str = "",
                 free_space: Optional[Callable[[], Optional[int]]] = None, hardware: str = "",
                 log: Callable[[str], None] = print) -> None:
        if not sources:
            raise ValueError("Get Games needs at least one source")
        self.sources = {source.id: source for source in sources}
        self.order = [source.id for source in sources]
        self.console = console
        self.address = address
        self.free_space = free_space or (lambda: None)
        self.hardware = hardware
        self.log = log
        self.leave = threading.Event()  # set when the player asks for the menu, or to play
        # The game Play was pressed on, {"entry": its folder's name, "title"}: the one the
        # console starts once Get Games has closed. None for the menu.
        self.starting: Optional[dict] = None
        # The secret in the TV's code for phones: a phone that opens the page from it has
        # scanned the TV, so it is trusted, as one that typed the menu's code is. Only
        # the TV is told it (web.py serves it to this machine alone), and a new one is
        # made each time a phone pairs.
        self.pairing = secrets.token_hex(8)
        self._lock = threading.Lock()
        self._rev = 0
        # The source the TV shows: "" for the choice of sources, where Get Games opens.
        # A phone keeps its own, and says so each time it moves (POST /api/source): the
        # TV follows whichever moved last.
        self._source = ""

    def open(self, loaded: tuple[list[dict], str]) -> None:
        for source_id in self.order:
            self.sources[source_id].open(loaded)

    def close(self) -> None:
        for source in self.sources.values():
            source.close()

    def get(self, source_id: object) -> object:
        source = self.sources.get(source_id) if isinstance(source_id, str) else None
        if source is None:
            raise Refused("There is no such place to get games from.")
        return source

    def choose(self, source_id: object) -> None:
        """A phone, or the TV's keys, opened a source, or went back to the choice ("")."""
        if source_id != "":
            self.get(source_id)
        with self._lock:
            if source_id != self._source:
                self._source = str(source_id)
                self._rev += 1

    def play(self, source_id: object, game_id: object) -> dict:
        """Play, on an installed game: Get Games closes and the console starts the game.

        Refused while any game is being installed, updated or removed, which closing
        would cut short. Returns {"title"}."""
        folder = self.get(source_id).entry(game_id)
        try:
            entry = json.loads((folder / "game.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            entry = None
        if not isinstance(entry, dict) or not entry.get("command"):
            raise Refused("That game's menu entry is missing. Remove the game and install it again.")
        if any(self.sources[s].summary()["busy"] for s in self.order):
            raise Refused("Another game is still being installed. Wait for it to finish, or stop it.")
        title = str(entry.get("title") or folder.name)
        with self._lock:
            if self.starting is None:
                self.starting = {"entry": folder.name, "title": title}
                self._rev += 1
            title = self.starting["title"]  # two phones at once: the first press wins
        self.log(f"play: {title} ({folder.name})")
        self.leave.set()
        return {"title": title}

    def paired(self, secret: object) -> bool:
        """Whether `secret` is the one in the TV's code now. If so, the code changes, so a
        picture of the TV cannot pair another phone."""
        with self._lock:
            if not isinstance(secret, str) or not self.pairing or not secrets.compare_digest(secret, self.pairing):
                return False
            self.pairing = secrets.token_hex(8)
            self._rev += 1
            return True

    def listing(self) -> list[dict]:
        """The sources, in order, as the choice shows them."""
        out = []
        for source_id in self.order:
            source = self.sources[source_id]
            out.append(dict(source.summary(), id=source.id, title=source.title, about=source.about))
        return out

    def state(self, source_id: Optional[str]) -> dict:
        """What a screen draws. For a source, its own state, with the sources beside it;
        for the choice of sources (""), the sources and what is common to all.

        "rev" moves when anything shown changes; "hubRev" when the TV's source or the
        TV's code does, which a source's own "rev" does not count. "starting" is the
        title of the game Play was pressed on, once Get Games is closing for it, else "".
        """
        with self._lock:
            common = {"sources": None, "source": self._source, "hubRev": self._rev,
                      "starting": self.starting["title"] if self.starting else ""}
        common["sources"] = self.listing()
        if source_id:
            state = self.get(source_id).snapshot()
            state.update(common)
            return state
        try:
            free = self.free_space()
        except (OSError, ValueError, TypeError):
            free = None
        revs = sum(self.sources[s].snapshot()["rev"] for s in self.order)
        return dict(common, rev=common["hubRev"] + revs, console=self.console, address=self.address,
                    free=free, hardware=self.hardware, notice="", ready=True, sections=[], section="",
                    filter="all", games=[], badges=[])

    def cover_file(self, key: str) -> Optional[Path]:
        for source in self.sources.values():
            found = source.cover_file(key)
            if found is not None:
                return found
        return None
