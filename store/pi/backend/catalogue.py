"""The index of tested games: where it is read from, and what a well-formed entry is.

The index is the one thing itch.io cannot supply: which of a game's files was tried on
this console, and how to start it. It is plain JSON (../../index/games.json is the one
that ships with the store), read from a file or fetched from a web address.

A fetched index must come with a signature (the address with ".sig" added), made by
`store/publish-index.sh` with the console's release key and checked against
~/console/release-signers, as an update is (namespace open-game-console-index, so an
index cannot pass for a release or a release for an index). One that fails is not
used: the copy fetched last is, else the one that shipped.

An entry ends up as a shell script on the console, so every field that reaches that
script is checked here and an entry that fails is left out, with the reason logged.
`checked()` returns a copy holding only the fields the store uses.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable

FORMAT = 1
NAMESPACE = "open-game-console-index"
SIGNER = "release@open-game-console"
GAME_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
RUNTIME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,62}$")
ENV_NAME = re.compile(r"^[A-Z_][A-Z0-9_]{0,62}$")
# Where a game's first settings may be written: its own corner of the home folder.
SEED_ROOTS = ("~/.config/", "~/.local/share/")
MAX_SEED = 16 * 1024
# How a game is played, as the menu's game.json says it (menu/README.md, "Add a game").
# "phones" means the game serves its own page for phones on port 8080, "mouse" that the
# console gives phones a touchpad for it (a game played with a mouse and keyboard).
INPUTS = ("phones", "pad", "mouse", "keyboard", "hands")
# For a game that reads only a keyboard, "run.keys" says which key each button of a
# phone's gamepad presses. The buttons are the console's gamepad page's (Home is the
# console's own), and the keys are those its virtual keyboard has (menu/pi/vpad.py).
PAD_BUTTONS = ("a", "b", "x", "y", "lb", "rb", "select", "start", "dup", "ddown", "dleft", "dright")
KEY_NAMES = (tuple("abcdefghijklmnopqrstuvwxyz") + tuple("0123456789")
             + ("esc", "backspace", "tab", "enter", "ctrl", "shift", "alt", "space", "up", "left", "right", "down"))
# The boards a test can be reported on, each with its generation: boards of one
# generation share a processor and graphics, and a later one is faster at both.
BOARDS = {
    "Raspberry Pi 3 Model B": 3, "Raspberry Pi 3 Model B+": 3, "Raspberry Pi 3 Model A+": 3,
    "Raspberry Pi Zero 2 W": 3, "Compute Module 3": 3, "Compute Module 3+": 3,
    "Raspberry Pi 4 Model B": 4, "Raspberry Pi 400": 4, "Compute Module 4": 4,
    "Raspberry Pi 5": 5, "Raspberry Pi 500": 5, "Compute Module 5": 5,
}
# The memory a board is sold with, in GB. A test reports what the game had to run
# with: a Pi held to less than it has (config.txt's total_mem) reports the smaller.
MEMORY_SIZES = (0.5, 1, 2, 4, 8, 16)
DATE = re.compile(r"^20\d\d-[01]\d-[0-3]\d$")
# A port's name in PortMaster's list (its zip's, without .zip), and where a port that
# was tested may be downloaded from: PortMaster's own releases.
PORT_NAME = re.compile(r"^[a-z0-9][a-z0-9._-]{0,62}$")
PORTMASTER_DOWNLOADS = ("https://github.com/PortsMaster/",)
# Where a game played with the camera is downloaded from: a zip in a release on GitHub.
MOTION_URL = re.compile(r"^https://github\.com/[A-Za-z0-9][A-Za-z0-9._-]{0,99}/[A-Za-z0-9._-]{1,100}"
                        r"/releases/download/[A-Za-z0-9._+-]{1,100}/[A-Za-z0-9._+-]{1,200}\.zip$")
VERSION = re.compile(r"^\d{1,4}(\.\d{1,4}){1,3}$")


class BadEntry(ValueError):
    pass


def _text(entry: dict, key: str, limit: int, needed: bool = False) -> str:
    value = entry.get(key, "")
    if not isinstance(value, str) or len(value) > limit or (needed and not value.strip()):
        raise BadEntry(f"\"{key}\" must be text of at most {limit} letters" + (", and not empty" if needed else ""))
    return value.strip()


def _link(entry: dict, key: str) -> str:
    value = _text(entry, key, 400)
    if value and not value.startswith("https://"):
        raise BadEntry(f"\"{key}\" must be an https:// address")
    return value


def _inside(path: str, what: str) -> str:
    """A path that stays inside the folder it is joined to."""
    if (not isinstance(path, str) or not path or path.startswith(("/", "~")) or "\\" in path
            or any(ord(c) < 32 for c in path) or ".." in path.split("/")):
        raise BadEntry(f"{what} must be a plain path inside the game's folder")
    return path


def _plain(value: object, what: str, limit: int = 500) -> str:
    if not isinstance(value, str) or len(value) > limit or any(ord(c) < 32 for c in value):
        raise BadEntry(f"{what} must be one line of text")
    return value


def _keys(run: dict) -> dict:
    """The run's "keys" map, each button and key checked against the console's lists."""
    keys = run.get("keys", {})
    if not isinstance(keys, dict):
        raise BadEntry("\"run.keys\" must map the phone gamepad's buttons to keys")
    for button, key in keys.items():
        if button not in PAD_BUTTONS:
            raise BadEntry(f"\"run.keys\" names {button!r}, not a button of the phone gamepad")
        if not isinstance(key, str) or key not in KEY_NAMES:
            raise BadEntry(f"\"run.keys.{button}\" is {key!r}, not a key the console can press")
    return dict(keys)


def _tested_on(entry: dict) -> list[dict]:
    """The hardware the game was tested on: each a board, the memory it ran with, the
    system, the day, and what was seen. store/index/README.md says how to report one."""
    records = entry.get("tested_on", [])
    if not isinstance(records, list):
        raise BadEntry("\"tested_on\" must be a list of tests")
    out = []
    for record in records:
        if not isinstance(record, dict):
            raise BadEntry("each of \"tested_on\" must be an object")
        if record.get("board") not in BOARDS:
            raise BadEntry(f"\"tested_on.board\" is {record.get('board')!r}, not one of: " + ", ".join(BOARDS))
        memory = record.get("memory")
        if isinstance(memory, bool) or memory not in MEMORY_SIZES:
            raise BadEntry("\"tested_on.memory\" must be the GB it ran with: "
                           + ", ".join(f"{size:g}" for size in MEMORY_SIZES))
        day = record.get("date")
        if not isinstance(day, str) or not DATE.match(day):
            raise BadEntry("\"tested_on.date\" must be the day, as 2026-11-20")
        out.append({
            "board": record["board"], "memory": memory, "date": day,
            "os": _text(record, "os", 80, needed=True), "result": _text(record, "result", 300, needed=True),
            "note": _text(record, "note", 200), "by": _text(record, "by", 80),
        })
    return out


def memory_words(memory: float) -> str:
    return "512 MB" if memory == 0.5 else f"{memory:g} GB"


def hardware_words(board: str, memory: float) -> str:
    return f"a {board} with {memory_words(memory)}"


# Each badge: its label, and what it means in a sentence, for a player who taps it.
BADGES = {
    "certified": ("Certified", "Tested on a console like this one."),
    "likely": ("Should run", "Tested on an older console than this one."),
    "unknown": ("Unknown", "Tested only on a bigger console than this one. It may not run."),
    "untested": ("Not tested", "Nobody has tested it on a console yet. It may not run."),
}


def _badge(level: str, detail: str) -> dict:
    label, meaning = BADGES[level]
    return {"level": level, "label": label, "meaning": meaning, "detail": detail}


def fit(records: list[dict], console: dict | None, tested: bool = True) -> dict:
    """How a game's tests bear on this console: its badge's `level`, `label` and
    `meaning` (BADGES), and a `detail` line saying which tests it rests on. The levels:

    certified  tested on a board of this console's generation, with no more memory
               than it has
    likely     tested only on an earlier generation, with no more memory: should run
    unknown    tested only on more than this console has, or this console is not a
               board the index knows
    untested   nobody has tested it on a console
    """
    if not tested:
        return _badge("untested", "")
    if not records:
        return _badge("unknown", "Tested on a console, but the list does not say which.")

    def best(chosen: list[dict]) -> dict:  # the closest to this console: the most capable
        return max(chosen, key=lambda r: (BOARDS[r["board"]], r["memory"], r["date"]))

    if console is not None:
        mine = BOARDS[console["board"]]
        fits = [r for r in records if r["memory"] <= console["memory"]]
        same = [r for r in fits if BOARDS[r["board"]] == mine]
        if same:
            record = best(same)
            return _badge("certified", f"Tested on {hardware_words(record['board'], record['memory'])}. "
                                       f"{record['result']}")
        older = [r for r in fits if BOARDS[r["board"]] < mine]
        if older:
            record = best(older)
            return _badge("likely", f"Tested on {hardware_words(record['board'], record['memory'])}. This console "
                                    f"is {hardware_words(console['board'], console['memory'])}, a newer model.")
    least = min(records, key=lambda r: (BOARDS[r["board"]], r["memory"]))
    tested_words = hardware_words(least["board"], least["memory"])
    if console is None:
        return _badge("unknown", f"Tested on {tested_words}. This console is not a board the list knows.")
    older = BOARDS[console["board"]] < BOARDS[least["board"]]
    return _badge("unknown", f"Tested only on {tested_words}. This console is "
                             f"{hardware_words(console['board'], console['memory'])}, "
                             + ("an older model." if older else "with less memory."))


def _inputs(entry: dict) -> list[str]:
    """The entry's "input" list, each way once and in the order of INPUTS."""
    value = entry.get("input", [])
    if not isinstance(value, list) or not all(isinstance(way, str) and way in INPUTS for way in value):
        raise BadEntry("\"input\" must be a list of " + ", ".join(INPUTS))
    return [way for way in INPUTS if way in value]


def _portmaster(entry: dict, game_id: str) -> dict:
    """A game from PortMaster (its "portmaster" table, not "itch"): the port that was
    tested, pinned to the download that was, and how it was started."""
    port = entry["portmaster"]
    if not isinstance(port, dict):
        raise BadEntry("\"portmaster\" must be a table")
    name = port.get("port")
    if not isinstance(name, str) or not PORT_NAME.match(name):
        raise BadEntry("\"portmaster.port\" must be the port's name in PortMaster's list, without .zip")
    url = port.get("url")
    if not isinstance(url, str) or not url.startswith(PORTMASTER_DOWNLOADS) or any(ord(c) <= 32 for c in url):
        raise BadEntry("\"portmaster.url\" must be the port's download from PortMaster's releases on GitHub")
    md5 = port.get("md5")
    if not isinstance(md5, str) or not re.fullmatch(r"[0-9a-f]{32}", md5):
        raise BadEntry("\"portmaster.md5\" must be the download's MD5, as PortMaster's list gives it")
    size = port.get("size")
    if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
        raise BadEntry("\"portmaster.size\" must be the download's size in bytes")

    run = entry.get("run")
    if not isinstance(run, dict):
        raise BadEntry("\"run\" is missing")
    if run.get("with") or run.get("needs"):
        raise BadEntry("a port runs as it is: no \"run.with\" or \"run.needs\"")
    program = _inside(run.get("program", ""), "\"run.program\"")
    start = run.get("dir", "")
    if start:
        _inside(start, "\"run.dir\"")
    args = run.get("args", [])
    if not isinstance(args, list) or len(args) > 40:
        raise BadEntry("\"run.args\" must be a list of at most 40 words")
    for arg in args:
        _plain(arg, "each of \"run.args\"", 300)
    env = run.get("env", {})
    if not isinstance(env, dict):
        raise BadEntry("\"run.env\" must be an object")
    for key, value in env.items():
        if not isinstance(key, str) or not ENV_NAME.match(key):
            raise BadEntry(f"\"run.env\" has a bad name: {key!r}")
        _plain(value, f"\"run.env.{key}\"")
    tested_on = _tested_on(entry)
    return {
        "id": game_id,
        "title": _text(entry, "title", 80, needed=True),
        "author": _text(entry, "author", 80),
        "description": _text(entry, "description", 400),
        "controls": _text(entry, "controls", 80),
        "input": _inputs(entry),
        "tested": _text(entry, "tested", 300) or (tested_on[0]["result"] if tested_on else ""),
        "tested_on": tested_on,
        "free": True,
        "page": _link(entry, "page"),
        "cover": _link(entry, "cover"),
        "portmaster": {"port": name, "url": url, "md5": md5, "size": size},
        "run": {"program": program, "dir": start, "args": list(args), "env": dict(env),
                "seed": _seeds(run), "keys": _keys(run), "with": "", "needs": []},
    }


def _motion(entry: dict, game_id: str) -> dict:
    """A game played with the camera, made for the console (its "motion" table): its
    zip, pinned to the file that was tested, and the hand tracker it needs at the
    least. The zip holds the game's folder as the menu takes one, game.json and all,
    so the entry says nothing of how it is started."""
    pin = entry["motion"]
    if not isinstance(pin, dict):
        raise BadEntry("\"motion\" must be a table")
    url = pin.get("url")
    if not isinstance(url, str) or not MOTION_URL.match(url):
        raise BadEntry("\"motion.url\" must be the game's zip in a release on GitHub: "
                       "https://github.com/OWNER/REPO/releases/download/TAG/FILE.zip")
    sha256 = pin.get("sha256")
    if not isinstance(sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", sha256):
        raise BadEntry("\"motion.sha256\" must be the zip's SHA-256, in lower-case hex")
    size = pin.get("size")
    if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
        raise BadEntry("\"motion.size\" must be the zip's size in bytes")
    tracker = pin.get("tracker")
    if not isinstance(tracker, str) or not VERSION.match(tracker):
        raise BadEntry("\"motion.tracker\" must be the oldest hand tracker the game plays with, as \"0.3.0\"")
    if "run" in entry:
        raise BadEntry("a game for the camera starts as its own game.json says: no \"run\"")
    ways = _inputs(entry)
    if "hands" not in ways:
        raise BadEntry("a game for the camera has \"hands\" in its \"input\"")
    tested_on = _tested_on(entry)
    return {
        "id": game_id,
        "title": _text(entry, "title", 80, needed=True),
        "author": _text(entry, "author", 80),
        "description": _text(entry, "description", 400),
        "controls": _text(entry, "controls", 80),
        "input": ways,
        "tested": _text(entry, "tested", 300) or (tested_on[0]["result"] if tested_on else ""),
        "tested_on": tested_on,
        "free": True,
        "page": _link(entry, "page"),
        "cover": _link(entry, "cover"),
        "motion": {"url": url, "sha256": sha256, "size": size, "tracker": tracker},
    }


def _seeds(run: dict) -> list[dict]:
    seeds = []
    listed = run.get("seed", [])
    if not isinstance(listed, list):
        raise BadEntry("\"run.seed\" must be a list of files")
    for seed in listed:
        if not isinstance(seed, dict):
            raise BadEntry("\"run.seed\" must be a list of files")
        where = seed.get("file", "")
        if (not isinstance(where, str) or not where.startswith(SEED_ROOTS) or ".." in where.split("/")
                or "\\" in where or any(ord(c) < 32 for c in where)):
            raise BadEntry("a seed file must be under ~/.config/ or ~/.local/share/")
        words = seed.get("text", "")
        if not isinstance(words, str) or len(words.encode("utf-8")) > MAX_SEED:
            raise BadEntry("a seed file's text is missing or too long")
        seeds.append({"file": where, "text": words})
    return seeds


def checked(entry: object) -> dict:
    """The entry with only the fields the store uses, or BadEntry saying what is wrong.
    An entry is a game on itch.io ("itch"), a port from PortMaster ("portmaster") or a
    game played with the camera, made for the console ("motion")."""
    if not isinstance(entry, dict):
        raise BadEntry("an entry must be an object")
    game_id = entry.get("id")
    if not isinstance(game_id, str) or not GAME_ID.match(game_id):
        raise BadEntry("\"id\" must be lower-case letters, digits and dashes")
    kinds = [kind for kind in ("itch", "portmaster", "motion") if kind in entry]
    if len(kinds) > 1:
        raise BadEntry("an entry is one of " + ", ".join(kinds) + ", not more than one")
    if "portmaster" in entry:
        return _portmaster(entry, game_id)
    if "motion" in entry:
        return _motion(entry, game_id)

    itch = entry.get("itch")
    if not isinstance(itch, dict):
        raise BadEntry("\"itch\" is missing")
    game_number = itch.get("game")
    if not isinstance(game_number, int) or isinstance(game_number, bool) or game_number <= 0:
        raise BadEntry("\"itch.game\" must be the game's number on itch.io")
    file_name = itch.get("file")
    if not isinstance(file_name, str) or not file_name or "/" in file_name or len(file_name) > 200:
        raise BadEntry("\"itch.file\" must be the name of the file that was tested")
    size = itch.get("size", 0)
    upload = itch.get("upload", 0)
    for name, number in (("size", size), ("upload", upload)):
        if not isinstance(number, int) or isinstance(number, bool) or number < 0:
            raise BadEntry(f"\"itch.{name}\" must be a whole number")

    run = entry.get("run")
    if not isinstance(run, dict):
        raise BadEntry("\"run\" is missing")
    program = _inside(run.get("program", ""), "\"run.program\"")
    wrapper = run.get("with", "")
    if wrapper and (not isinstance(wrapper, str) or not RUNTIME.match(wrapper)):
        raise BadEntry("\"run.with\" must name a runtime")
    needs = run.get("needs", [])
    if not isinstance(needs, list) or not all(isinstance(n, str) and RUNTIME.match(n) for n in needs):
        raise BadEntry("\"run.needs\" must be a list of runtime names")
    env = run.get("env", {})
    if not isinstance(env, dict):
        raise BadEntry("\"run.env\" must be an object")
    for name, value in env.items():
        if not isinstance(name, str) or not ENV_NAME.match(name):
            raise BadEntry(f"\"run.env\" has a bad name: {name!r}")
        _plain(value, f"\"run.env.{name}\"")
    seeds = _seeds(run)
    keys = _keys(run)
    tested_on = _tested_on(entry)
    summary = _text(entry, "tested", 300) or (tested_on[0]["result"] if tested_on else "")
    free = entry.get("free")
    if free is not None and not isinstance(free, bool):
        raise BadEntry("\"free\" must be true or false")

    return {
        "id": game_id,
        "title": _text(entry, "title", 80, needed=True),
        "author": _text(entry, "author", 80),
        "description": _text(entry, "description", 400),
        "controls": _text(entry, "controls", 80),
        "input": _inputs(entry),
        "tested": summary,
        "tested_on": tested_on,
        # Free to download on itch.io (its price is nothing, or pay what you want from
        # nothing), or not; None when the entry does not say.
        "free": free,
        "page": _link(entry, "page"),
        "cover": _link(entry, "cover"),
        "itch": {"game": game_number, "file": file_name, "size": size, "upload": upload},
        "run": {
            "program": program,
            "with": wrapper,
            "needs": sorted(set(needs) | ({wrapper} if wrapper else set())),
            "env": dict(env),
            "seed": seeds,
            "keys": keys,
        },
    }


def parse(text: str, log: Callable[[str], None]) -> list[dict]:
    """The usable games in an index, in its order. Raises ValueError if it is no index."""
    data = json.loads(text)
    if not isinstance(data, dict) or not isinstance(data.get("games"), list):
        raise ValueError("no \"games\" list in it")
    if data.get("format") != FORMAT:
        raise ValueError(f"it is format {data.get('format')!r}, and this store reads format {FORMAT}")
    games, seen = [], set()
    for entry in data["games"]:
        try:
            game = checked(entry)
            if game["id"] in seen:
                raise BadEntry("its id is used twice")
        except BadEntry as error:
            name = entry.get("id", "?") if isinstance(entry, dict) else "?"
            log(f"index: leaving out {name}: {error}")
            continue
        seen.add(game["id"])
        games.append(game)
    return games


def fetch(address: str, most: int) -> bytes:
    request = urllib.request.Request(address, headers={"User-Agent": "open-game-console-store"})
    with urllib.request.urlopen(request, timeout=15) as answer:
        return answer.read(most)


def verify(text: bytes, signature: bytes, signers: Path) -> None:
    """Raises ValueError unless `signature` is the release key's, over `text`."""
    if not signers.is_file():
        raise ValueError(f"{signers} is missing, so no signature can be trusted")
    with tempfile.NamedTemporaryFile(suffix=".sig") as sig:
        sig.write(signature)
        sig.flush()
        try:
            done = subprocess.run(["ssh-keygen", "-Y", "verify", "-f", str(signers), "-I", SIGNER,
                                   "-n", NAMESPACE, "-s", sig.name], input=text, capture_output=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise ValueError(f"ssh-keygen could not check the signature: {error}") from error
    if done.returncode != 0:
        raise ValueError("not signed with the console's release key: "
                         + (done.stderr or done.stdout).decode(errors="replace").strip())


def load(source: str, saved: Path, log: Callable[[str], None], *, bundled: Path | None = None,
         signers: Path | None = None) -> tuple[list[dict], str]:
    """Read the index from a file path or an http(s) address.

    A fetched index is checked against `signers` (None: not checked, for tests), kept in
    `saved`, and read from there when the address does not answer or what it sends
    fails; failing that, `bundled`, the index that shipped. Returns the games and a line
    for the player ("" when all is well).

    An address that answers "not found" with no copy saved has never had a list
    published at it: the one that shipped is then the newest there is, and nothing is
    said. A network that fails, or a list that fails its signature, is still told.
    """
    if not source.startswith(("http://", "https://")):
        try:
            return parse(Path(source).read_text(encoding="utf-8"), log), ""
        except (OSError, ValueError) as error:
            log(f"index: {source}: {error}")
            return [], "The list of games could not be read."
    unpublished = False
    try:
        try:
            raw = fetch(source, 2 * 1024 * 1024)
        except urllib.error.HTTPError as error:
            unpublished = error.code == 404  # the list itself, not its signature
            raise
        if signers is not None:
            verify(raw, fetch(source + ".sig", 64 * 1024), signers)
        text = raw.decode("utf-8")
        games = parse(text, log)
        saved.parent.mkdir(parents=True, exist_ok=True)
        part = saved.with_name(saved.name + ".part")
        part.write_text(text, encoding="utf-8")
        os.replace(part, saved)  # whole, or not at all: a power cut leaves the old one
        log(f"index: {len(games)} games from {source}" + (", signature good" if signers is not None else ""))
        return games, ""
    except (OSError, ValueError) as error:
        log(f"index: {source}: {error}")
    try:
        games = parse(saved.read_text(encoding="utf-8"), log)
        log(f"index: {len(games)} games from the copy fetched earlier ({saved})")
        return games, "Could not fetch the list of games. This is the one saved earlier."
    except (OSError, ValueError):
        pass
    if bundled is not None:
        try:
            games = parse(bundled.read_text(encoding="utf-8"), log)
            log(f"index: {len(games)} games from the one that shipped ({bundled})")
            if unpublished:
                return games, ""
            return games, "Could not fetch the list of games. This is the one the console came with."
        except (OSError, ValueError) as error:
            log(f"index: {bundled}: {error}")
    return [], "Could not fetch the list of games."
