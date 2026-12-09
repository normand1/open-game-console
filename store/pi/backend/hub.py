"""Get Games' sources: the places games come from, and which one the TV shows.

Get Games opens on a choice of sources (itch.io, PortMaster, Motion Tracking, and
whatever comes later).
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
                              row holds). A section may have choices of its own
                              ("choices" in the state's section: id, title, count), as
                              the Internet Archive's A to Z has its letters: `choice`
                              is then one of them, the screens draw them and step
                              through them, and a shelf too long to send whole says so
                              ("total", "more") and is asked for again with how many
                              are wanted ("s:200"). "heading" is a phone's words over
                              it. A row whose install has steps of its own says so in
                              "stages", as Stages.shown() below does (motion.py: the
                              hand tracker, fetched before the game)
    choose_section(section, choice)
    install(id), update(id), cancel(id), remove(id)
    cover_file(key)           a picture it holds, or None
    entry(id) -> Path         an installed game's folder in the menu's games folder
    summary() -> dict         {"installed": how many, "busy": whether a job is on}

A source may also read lists of games that a console's owner adds (Motion Tracking
does: feeds.py has the lists' format). Its state then says "addsLists", the lists it
reads ("lists": id, title, url, games, said, official) and the words to show over the
way to add one ("listsNote"); a phone the TV's code has trusted adds one by its address
(add_list(url) -> {"id", "title", "games"}) and takes one away (remove_list(id)).

Only one job writes to the card at a time, whichever source it is for: they share one
lock (`card`), which main.py hands to each.

A source can be off on a console (GOG and the Internet Archive are, until its owner
says otherwise): an Offer stands for it in the choice of sources, saying what turning
it on means, and a phone the TV's code has trusted turns it on (turn_on). The source
then joins the others as it is, with nothing closed or started again. An Offer may be
closed instead, with words that say why (the Internet Archive is, on a console set for
children): it is listed with them, and nothing turns it on.

The hub also holds what belongs to Get Games as a whole: the secret in the TV's code
that trusts a phone, and the player's wish to go back to the menu, or to play a game
installed here (play()): Get Games then closes and the console starts that game in its
place, with no menu between (main.py hands it to session.py).

The other way round, the menu may start Get Games for one installed game's page
(show()): both screens then open on that game, in the source it came from.
"""
from __future__ import annotations

import json
import re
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


class Offer:
    """A source that is off on this console, and can be turned on from a phone.

    `about` is its line in the choice of sources, and `terms` what turning it on means:
    paragraphs the phone shows before the button, since each is off for a reason its
    owner should read. `setup(tell)` makes the console ready for it (fetches the
    programs it runs games with, and writes the choice down for the next start); it
    returns "" when that worked, else words for the phone. Meanwhile it calls `tell`
    with how far it has got (Stages.shown()), as often as that changes. `make()` then
    returns the source.

    `closed`, when it is not "", says why the source cannot be turned on at all on this
    console, and how that would change: the phone shows it in place of the terms and
    the button."""

    def __init__(self, id: str, title: str, about: str, terms: list[str],
                 setup: Callable[[Callable[[Optional[dict]], None]], str], make: Callable[[], object],
                 closed: str = "") -> None:
        self.id, self.title, self.about, self.terms = id, title, about, list(terms)
        self.setup, self.make = setup, make
        self.closed = closed
        self.busy = False  # being turned on now
        self.said = ""  # what went wrong the last time, for the phone that asked
        self.progress: Optional[dict] = None  # how far turning it on has got, while busy


class Stages:
    """How far a script that turns a source on has got, read from the lines it prints.

    The script says "@progress N M WORDS" as stage N of its M begins, and may say first
    what share of the whole wait each stage is likely to be ("@shares 5 70 12 11 2":
    downloading is most of it). Within a stage apt
    says how far it is, when the script asks it to (APT::Status-Fd):
    "dlstatus:COUNT:PERCENT:WORDS" as it downloads and "pmstatus:PACKAGE:PERCENT:WORDS"
    as it installs. apt's own "Get:" lines name each package as it is fetched, with its
    size.

    shown() is what the screens draw: {"stage", "stages", "words", "detail", "part",
    "overall"}. "words" is the stage and "detail" the thing in hand ("scummvm-data
    (62.8 MB), file 3 of 31, 1min 5s left"). "part" is how far the stage is and
    "overall" how far the whole is, each from 0 to 1; "part" is None for a stage that
    does not say. In "overall" each stage counts for its share, or the same as the
    others when the script gave no shares, or not one for each stage."""

    GET = re.compile(r"^Get:\d+ \S+ \S+ \S+ (\S+) \S+ \S+ \[([\d.,]+ ?\w+)\]$")
    FILE = re.compile(r"(\d+) of (\d+)(?: \((.+?) remaining\))?")
    ARCH = re.compile(r"\s*\([a-z0-9-]+\)$")

    def __init__(self) -> None:
        self.stage, self.stages, self.words = 0, 0, ""
        self.detail = ""
        self.part: Optional[float] = None
        self._name = ""  # the package apt named last
        self._shares: list[float] = []

    def read(self, line: str) -> bool:
        """Takes a line the script printed. True if it was about progress alone, and so
        has no place in the log."""
        if line.split(" ", 1)[0] == "@shares":
            try:
                shares = [float(share) for share in line.split()[1:]]
            except ValueError:
                return True
            if shares and all(share > 0 for share in shares):
                self._shares = shares
            return True
        if line.split(" ", 1)[0] == "@progress":
            said = line.split(" ", 3)
            try:
                stage, stages = int(said[1]), int(said[2])
            except (IndexError, ValueError):
                return True
            if 1 <= stage <= stages:
                self.stage, self.stages = stage, stages
                self.words = said[3].strip() if len(said) > 3 else ""
                self.detail, self.part, self._name = "", None, ""
            return True
        if line.startswith(("dlstatus:", "pmstatus:")):
            said = line.split(":", 3)
            try:
                part = float(said[2]) / 100.0
            except (IndexError, ValueError):
                return True
            self.part = min(max(part, 0.0), 1.0)
            words = said[3].strip() if len(said) > 3 else ""
            if said[0] == "dlstatus":
                found = self.FILE.search(words)
                self.detail = ", ".join(piece for piece in (
                    self._name, f"file {found.group(1)} of {found.group(2)}" if found else "",
                    f"{found.group(3)} left" if found and found.group(3) else "") if piece)
            else:
                self.detail = self.ARCH.sub("", words)
            return True
        found = self.GET.match(line.strip())
        if found:
            self._name = f"{found.group(1)} ({found.group(2)})"
        return False

    def shown(self) -> Optional[dict]:
        if not self.stage:
            return None
        shares = self._shares if len(self._shares) == self.stages else [1.0] * self.stages
        overall = (sum(shares[:self.stage - 1]) + shares[self.stage - 1] * (self.part or 0.0)) / sum(shares)
        return {"stage": self.stage, "stages": self.stages, "words": self.words, "detail": self.detail,
                "part": None if self.part is None else round(self.part, 2), "overall": round(overall, 2)}


class Hub:
    def __init__(self, sources: list, *, console: str = "open game console", address: str = "",
                 free_space: Optional[Callable[[], Optional[int]]] = None, hardware: str = "",
                 log: Callable[[str], None] = print, offers: Optional[list] = None) -> None:
        if not sources:
            raise ValueError("Get Games needs at least one source")
        self.sources = {source.id: source for source in sources}
        self.order = [source.id for source in sources]
        # The sources that are off. The choice lists them after the others, and each keeps
        # its place there once it is on (_places), so nothing moves under a finger.
        self.offers = {offer.id: offer for offer in offers or [] if offer.id not in self.sources}
        self._places = self.order + list(self.offers)
        self._loaded: tuple[list[dict], str] = ([], "")
        self._opened = False  # no source is turned on before the others have opened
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
        # The game the menu opened Get Games on (show()), until somebody goes elsewhere:
        # {"source", "section", "key", "n"}. And what the hub itself has to say, where a
        # source says nothing: why that game's page could not be opened.
        self._show: Optional[dict] = None
        self._shows = 0
        self._said = ""

    def open(self, loaded: tuple[list[dict], str]) -> None:
        self._loaded = loaded  # kept for a source turned on later
        for source_id in list(self.order):
            self.sources[source_id].open(loaded)
        self._opened = True

    def close(self) -> None:
        for source in list(self.sources.values()):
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

    def show(self, folder: Path) -> bool:
        """The menu started Get Games for one game's page: `folder` is that game's entry in
        the menu's games folder (main.py, from CONSOLE_SHOW). Both screens open on it:
        the source it came from, a section that lists it (Installed, where a source
        has one), and the game itself, which the TV chooses and a phone opens the
        details of (state()'s "show"). They stay free to go anywhere from there.

        Returns whether the game was found. When it was not, Get Games opens as it
        always does, or on the game's source, and says why."""
        try:
            entry = json.loads((folder / "game.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            entry = None
        entry = entry if isinstance(entry, dict) else {}
        title = str(entry.get("title") or "that game")[:80]
        note = entry.get("store")
        # Each source notes its own name and the game's id in the entries it writes;
        # itch.io's name none, as they did before there were others.
        game_id = note.get("id") if isinstance(note, dict) else None
        source_id = note.get("source", "itch") if isinstance(note, dict) else None
        with self._lock:
            offer = self.offers.get(source_id) if isinstance(source_id, str) else None
            source = self.sources.get(source_id) if isinstance(source_id, str) else None
        if offer is not None:
            return self._not_shown(f"{title} is from {offer.title}, which is "
                                   + ("closed while this console is set for children." if offer.closed
                                      else "off on this console."), folder)
        try:
            if source is None or source.entry(game_id).name != folder.name:
                raise Refused("")
        except Refused:
            return self._not_shown(f"Get Games has no page for {title}.", folder)
        state = source.snapshot()
        sections = [section["id"] for section in state["sections"]]
        found = None
        for section in sorted(sections, key=lambda one: one != "installed"):  # Installed first
            row = next((row for row in source.shelf(section, "all")["rows"] if row.get("id") == game_id), None)
            if row is not None:
                found = {"source": source.id, "section": section, "key": row["key"]}
                break
        if found is None:
            # Installed, and in none of its sections now: a game of an account's that
            # nobody is signed in to (itch.io lists those only to their owner).
            self.choose(source.id)
            return self._not_shown(f"Sign in to {source.title} to see {title} here." if state.get("signsIn")
                                   and not state.get("account") else f"Get Games has no page for {title}.", folder)
        source.choose_section(found["section"], "all")
        with self._lock:
            self._shows += 1
            self._show = dict(found, n=self._shows)
            self._source = source.id
            self._said = ""
            self._rev += 1
        self.log(f"show: {title} ({folder.name}), in {source.id}'s {found['section']}")
        return True

    def _not_shown(self, words: str, folder: Path) -> bool:
        with self._lock:
            self._said = words
            self._rev += 1
        self.log(f"show: {folder.name}: {words}")
        return False

    def pressed(self, moved: bool = False) -> None:
        """A phone, or the TV's keys, pressed something: what the hub had to say has been
        read. `moved`: it went to another source or section, so the game Get Games
        opened on is no longer where the screens are, and a phone that comes now is
        not sent to it."""
        with self._lock:
            if self._said or (moved and self._show is not None):
                self._said = ""
                if moved:
                    self._show = None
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
        """The sources, in order, as the choice shows them. One that is off says so
        ("off": true), with what turning it on means ("terms"), whether that is being
        done now ("busy"), how far that has got ("progress": Stages.shown(), or null
        before its script has said) and what went wrong the last time ("said"). One that
        cannot be turned on says why in "closed", which is "" for the rest."""
        with self._lock:
            offers = dict(self.offers)
        out = []
        for source_id in self._places:
            offer = offers.get(source_id)
            if offer is not None:
                out.append({"id": offer.id, "title": offer.title, "about": offer.about, "off": True,
                            "closed": offer.closed,
                            "terms": offer.terms, "busy": offer.busy, "said": offer.said, "installed": 0,
                            "progress": dict(offer.progress) if offer.busy and offer.progress else None})
                continue
            source = self.sources[source_id]
            out.append(dict(source.summary(), id=source.id, title=source.title, about=source.about))
        return out

    def turn_on(self, source_id: object) -> None:
        """A phone asked for a source that is off to be turned on. It returns at once: the
        work (fetching programs can take minutes) goes on a thread, and listing() says
        how it stands. Asked again meanwhile, or for a source that is on, it does nothing."""
        with self._lock:
            offer = self.offers.get(source_id) if isinstance(source_id, str) else None
            if offer is None:
                if isinstance(source_id, str) and source_id in self.sources:
                    return
                raise Refused("There is no such place to get games from.")
            if offer.closed:
                raise Refused(offer.closed)
            if not self._opened:
                raise Refused("Get Games is still opening. Try again in a moment.")
            if offer.busy:
                return
            offer.busy = True
            offer.said = ""
            offer.progress = None
            self._rev += 1
        threading.Thread(target=self._turn_on, args=(offer,), daemon=True).start()

    def _turn_on(self, offer: Offer) -> None:
        self.log(f"{offer.id}: turning it on")
        source = None
        def tell(progress: Optional[dict]) -> None:
            with self._lock:
                if offer.busy and progress != offer.progress:
                    offer.progress = dict(progress) if progress else None
                    self._rev += 1

        try:
            wrong = offer.setup(tell)
            if not wrong:
                source = offer.make()
                source.open(self._loaded)
        except Exception as error:  # say so on the phone, and leave it off
            self.log(f"{offer.id}: could not be turned on: {error!r}")
            wrong = "The console hit a problem turning it on. See its log."
            source = None
        with self._lock:
            offer.busy = False
            offer.progress = None
            if source is None:
                offer.said = wrong or "It could not be turned on."
            else:
                del self.offers[offer.id]
                self.sources[source.id] = source
                self.order.append(source.id)
            self._rev += 1
        self.log(f"{offer.id}: {'on' if source is not None else 'still off: ' + offer.said}")

    def state(self, source_id: Optional[str]) -> dict:
        """What a screen draws. For a source, its own state, with the sources beside it;
        for the choice of sources (""), the sources and what is common to all.

        "rev" moves when anything shown changes; "hubRev" when the TV's source or the
        TV's code does, which a source's own "rev" does not count. "starting" is the
        title of the game Play was pressed on, once Get Games is closing for it, else "".
        "show" is the game the menu opened Get Games on (show()), {"source", "section",
        "key": its row's, "n": which asking this is}, or null; and where that game's
        page could not be opened, "notice" says why, unless the source has words of
        its own.
        """
        with self._lock:
            common = {"sources": None, "source": self._source, "hubRev": self._rev,
                      "starting": self.starting["title"] if self.starting else "",
                      "show": dict(self._show) if self._show else None}
            said = self._said
        common["sources"] = self.listing()
        if source_id:
            state = self.get(source_id).snapshot()
            state.update(common)
            state["notice"] = state.get("notice") or said
            return state
        try:
            free = self.free_space()
        except (OSError, ValueError, TypeError):
            free = None
        revs = sum(self.sources[s].snapshot()["rev"] for s in self.order)
        return dict(common, rev=common["hubRev"] + revs, console=self.console, address=self.address,
                    free=free, hardware=self.hardware, notice=said, ready=True, sections=[], section="",
                    filter="all", games=[], badges=[])

    def cover_file(self, key: str) -> Optional[Path]:
        for source in list(self.sources.values()):  # one may be turned on meanwhile
            found = source.cover_file(key)
            if found is not None:
                return found
        return None
