"""Lists of games made for the console, as RSS feeds: what Get Games' Motion Tracking
source reads (motion.py). The format is the console's own standard, written up for
whoever makes a list in feeds/README.md at the top of the console's repo.

A list is an RSS 2.0 feed. Each <item> is a game, its <enclosure> the game's zip (its
folder as the menu takes one), and the console's own namespace says what RSS has no
word for: the game's id, its version, the zip's SHA-256, how it is played, and the hand
tracker it needs. Several items of one game are its releases: the highest version is
the one offered.

Versions. A game's version is whole numbers with dots between, one to four of them
("2", "0.3", "1.10.2"), compared number by number, with a missing number counted as 0:
1.10 is newer than 1.9, and 1.2 is 1.2.0. A game installed from a list offers an update
when the list names a higher version than the one installed, and not otherwise: a list
that names a lower one, or another file under the same version, changes nothing on a
console that has the game. version_key() and newer() below are the rule.

The console's own list (feeds/motion-tracking/ in its repo, served from
opengameconsole.org) comes with a signature, as the index of tested games does: the
address with ".sig" added, made with the console's release key for the namespace
open-game-console-feed. A list a console's owner adds is read as it is, from an https
address, and its games carry no badge but Not tested.
"""
from __future__ import annotations

import html
import os
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ElementTree
from pathlib import Path
from typing import Callable, Optional

import catalogue

NS = "https://opengameconsole.org/feeds/1"
DC = "http://purl.org/dc/elements/1.1/"
MEDIA = "http://search.yahoo.com/mrss/"
C = "{" + NS + "}"
NAMESPACE = "open-game-console-feed"
AGENT = "open-game-console-store"
VERSION = re.compile(r"^\d{1,6}(\.\d{1,6}){0,3}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
MOST_BYTES = 4 * 1024 * 1024       # a list
MOST_GAMES = 2000                  # the items read of one list
MOST_ZIP = 8 * 1024 * 1024 * 1024  # a game's zip


class FeedError(ValueError):
    """Why a list cannot be read, in words for a player."""


def version_key(version: str) -> tuple[int, int, int, int]:
    """A version as four numbers to compare: "1.2" is (1, 2, 0, 0). Raises ValueError
    for one that does not keep to the rule above."""
    if not isinstance(version, str) or not VERSION.match(version):
        raise ValueError(f"{version!r} is not a version: whole numbers with dots between, as 1.2.0")
    numbers = [int(piece) for piece in version.split(".")]
    return tuple(numbers + [0] * (4 - len(numbers)))  # type: ignore[return-value]


def newer(version: str, than: str) -> bool:
    """Whether `version` is higher than `than` (either may be "" for none: nothing is
    newer than nothing, and anything is newer than none)."""
    if not version:
        return False
    if not than:
        return True
    return version_key(version) > version_key(than)


def same(one: str, other: str) -> bool:
    return version_key(one) == version_key(other)


def _plain(text: Optional[str], limit: int) -> str:
    """Words to show: tags taken out (a feed's description may be HTML), entities read,
    spaces closed up, and cut at `limit` letters."""
    words = html.unescape(re.sub(r"<[^>]*>", " ", text or ""))
    words = " ".join(words.split())
    return words if len(words) <= limit else words[:limit - 1].rstrip() + "…"


def _address(value: Optional[str], *, http: bool) -> str:
    """An address a player's console may fetch: https (or http, where allowed), with a
    host, no name or password in it, and nothing unprintable. "" for anything else."""
    value = (value or "").strip()
    if not value or len(value) > 1000 or any(ord(c) <= 32 for c in value):
        return ""
    parts = urllib.parse.urlsplit(value)
    if parts.scheme not in (("https", "http") if http else ("https",)) or not parts.hostname:
        return ""
    if parts.username or parts.password:
        return ""
    return value


def _child(element: ElementTree.Element, tag: str) -> str:
    found = element.find(tag)
    return (found.text or "").strip() if found is not None else ""


def _tested(item: ElementTree.Element) -> list[dict]:
    """The item's <console:tested> lines, as the index's "tested_on" (catalogue.py)."""
    records = []
    for line in item.findall(C + "tested"):
        memory = line.get("memory", "")
        try:
            memory_number: object = float(memory)
            if float(memory_number).is_integer():
                memory_number = int(float(memory_number))
        except ValueError:
            memory_number = memory
        records.append({"board": line.get("board", ""), "memory": memory_number, "date": line.get("date", ""),
                        "os": line.get("os", ""), "result": " ".join((line.text or "").split()),
                        "note": line.get("note", ""), "by": line.get("by", "")})
    return catalogue._tested_on({"tested_on": records})


def _game(item: ElementTree.Element, *, official: bool, http: bool) -> dict:
    """One item as a game, or a ValueError saying what is wrong with it."""
    game_id = _child(item, C + "id")
    if not catalogue.GAME_ID.match(game_id):
        raise ValueError("<console:id> must be lower-case letters, digits and dashes")
    version = _child(item, C + "version")
    version_key(version)
    enclosure = item.find("enclosure")
    if enclosure is None:
        raise ValueError("it has no <enclosure>, the game's zip")
    url = _address(enclosure.get("url"), http=http)
    if not url:
        raise ValueError("its <enclosure>'s url must be an https address")
    try:
        size = int(enclosure.get("length", ""))
    except ValueError:
        size = 0
    if not 0 < size <= MOST_ZIP:
        raise ValueError("its <enclosure>'s length must be the zip's size in bytes")
    sha256 = _child(item, C + "sha256").lower()
    if not SHA256.match(sha256):
        raise ValueError("<console:sha256> must be the zip's SHA-256, in hex")
    title = _plain(_child(item, "title"), 80)
    if not title:
        raise ValueError("it has no <title>")
    ways = re.split(r"[\s,]+", _child(item, C + "input")) if _child(item, C + "input") else []
    if any(way not in catalogue.INPUTS for way in ways):
        raise ValueError("<console:input> must be words from: " + ", ".join(catalogue.INPUTS))
    tracker = _child(item, C + "tracker")
    if tracker:
        version_key(tracker)
    thumbnail = item.find("{" + MEDIA + "}thumbnail")
    tested_on: list[dict] = []
    if official:  # a badge is the console's word, so only its own list's tests count
        try:
            tested_on = _tested(item)
        except catalogue.BadEntry as error:
            raise ValueError(str(error)) from error
    return {
        "id": game_id, "version": version, "title": title,
        "author": _plain(_child(item, "{" + DC + "}creator"), 80),
        "description": _plain(_child(item, "description"), 400),
        "controls": _plain(_child(item, C + "controls"), 80),
        "input": [way for way in catalogue.INPUTS if way in ways],
        "page": _address(_child(item, "link"), http=http),
        "cover": _address(thumbnail.get("url") if thumbnail is not None else "", http=http),
        "url": url, "size": size, "sha256": sha256, "tracker": tracker, "tested_on": tested_on,
    }


def parse(data: bytes, log: Callable[[str], None], *, official: bool = False, http: bool = False,
          name: str = "list") -> dict:
    """A list's games: {"title", "link", "description", "games", "left_out"}. A game
    listed more than once is its highest version. Raises FeedError if it is no list."""
    if len(data) > MOST_BYTES:
        raise FeedError("It is bigger than a list of games may be.")
    if re.search(rb"<!\s*(DOCTYPE|ENTITY)", data[:200_000], re.IGNORECASE):
        raise FeedError("It is not a list of games: it declares things of its own (a DOCTYPE).")
    try:
        root = ElementTree.fromstring(data)
    except ElementTree.ParseError as error:
        raise FeedError(f"It is not a list of games: it is not XML ({error}).") from error
    channel = root.find("channel") if root.tag == "rss" else None
    if channel is None:
        raise FeedError("It is not a list of games: it is not an RSS feed.")
    title = _plain(_child(channel, "title"), 60)
    if not title:
        raise FeedError("It is not a list of games: the feed has no title.")
    games: dict[str, dict] = {}
    left_out = 0
    for item in channel.findall("item")[:MOST_GAMES]:
        try:
            game = _game(item, official=official, http=http)
        except ValueError as error:
            left_out += 1
            log(f"{name}: leaving out {_child(item, C + 'id') or _child(item, 'title') or 'an item'}: {error}")
            continue
        known = games.get(game["id"])
        if known is None or newer(game["version"], known["version"]):
            games[game["id"]] = game
    return {"title": title, "link": _address(_child(channel, "link"), http=http),
            "description": _plain(_child(channel, "description"), 200),
            "games": sorted(games.values(), key=lambda g: (g["title"].casefold(), g["id"])), "left_out": left_out}


def fetch(address: str, most: int = MOST_BYTES) -> bytes:
    request = urllib.request.Request(address, headers={"User-Agent": AGENT, "Accept": "application/rss+xml, */*"})
    with urllib.request.urlopen(request, timeout=15) as answer:
        data = answer.read(most + 1)
    if len(data) > most:
        raise FeedError("It is bigger than a list of games may be.")
    return data


def why(error: BaseException) -> str:
    """What went wrong fetching a list, in a player's words."""
    if isinstance(error, FeedError):
        return str(error)
    if isinstance(error, urllib.error.HTTPError):
        if error.code in (401, 403, 404, 410):
            return f"There is no list at that address ({error.code})."
        return f"The site that holds it answered {error.code}."
    if isinstance(error, (urllib.error.URLError, OSError)):
        return "The console could not reach the site that holds it."
    return f"It could not be read: {error}"


def _keep(data: bytes, saved: Path) -> None:
    saved.parent.mkdir(parents=True, exist_ok=True)
    part = saved.with_name(saved.name + ".part")
    part.write_bytes(data)
    os.replace(part, saved)  # whole, or not at all: a power cut leaves the old one


def load(address: str, saved: Path, log: Callable[[str], None], *, official: bool = False, http: bool = False,
         signers: Optional[Path] = None, bundled: Optional[Path] = None,
         name: str = "list") -> tuple[Optional[dict], str]:
    """A list from its address, kept in `saved` when it is good, with a line for the
    player ("" when all is well). An address that is a file path is read as it is.

    With `signers`, a fetched list must come with the release key's signature for
    NAMESPACE (the console's own list). When the address does not answer, or what it
    sends fails, the copy saved last is read, then `bundled` (the one that shipped);
    and None if there is neither.
    """
    if not address.startswith(("http://", "https://")):
        try:
            return parse(Path(address).read_bytes(), log, official=official, http=http, name=name), ""
        except (OSError, FeedError) as error:
            log(f"{name}: {address}: {error}")
            return None, "The list of games could not be read."
    said = ""
    unpublished = False
    try:
        if not _address(address, http=http):
            raise FeedError("A list of games must be at an https address.")
        try:
            data = fetch(address)
        except urllib.error.HTTPError as error:
            unpublished = error.code == 404
            raise
        if signers is not None:
            catalogue.verify(data, fetch(address + ".sig", 64 * 1024), signers, namespace=NAMESPACE)
        feed = parse(data, log, official=official, http=http, name=name)
        _keep(data, saved)
        log(f"{name}: {len(feed['games'])} games from {address}" + (", signature good" if signers is not None else ""))
        return feed, ""
    except (OSError, ValueError) as error:
        log(f"{name}: {address}: {error!r}")
        said = why(error)
    for copy, words in ((saved, "the copy saved earlier"), (bundled, "the one the console came with")):
        if copy is None:
            continue
        try:
            feed = parse(copy.read_bytes(), log, official=official, http=http, name=name)
        except (OSError, FeedError):
            continue
        log(f"{name}: {len(feed['games'])} games from {words} ({copy})")
        if copy == bundled and unpublished and official:
            return feed, ""  # nothing published at the address yet: the shipped one is the newest
        return feed, f"Could not fetch the list: {said} This is {words}."
    return None, f"Could not fetch the list: {said}"


def read(copy: Optional[Path], log: Callable[[str], None], *, official: bool = False, http: bool = False,
         name: str = "list") -> Optional[dict]:
    """A list from a copy on the card, with no network: None if there is none."""
    if copy is None:
        return None
    try:
        return parse(copy.read_bytes(), log, official=official, http=http, name=name)
    except (OSError, FeedError):
        return None
