"""Games sent to the console from a computer: who may send, what has arrived, and
putting each thing in the menu. receiver.py serves this to a computer's page; the
README beside the store has the whole of it (store/README.md, "From a computer").

A computer is trusted once somebody at it has typed a code the TV shows, as a phone
is: pair_start() makes the code and hands it to the menu (the session's
console-portal.json, which launcher.gd reads), pair_finish() swaps the right code for
a token, and the computer's page sends that token with everything that changes the
console. Only what the token hashes to is kept (~/.config/console/computers.json).

Files come in batches. A computer says what it will send (batch_new), sends each file
in pieces that can be taken up where they stopped (batch_write), and says when all are
in (batch_done). The batch is then sorted into things to put in (kinds.py), one job
each:

    a ROM            roms.py: RetroArch and a core, fetched the first time one arrives
    a GOG installer  gogfile.py: unpacked as the GOG source unpacks one, with nobody
                     signed in
    a console game   a folder or zip with a game.json, as a USB stick holds

Jobs run one at a time, and only while the menu shows: a game on the TV has the whole
machine (the session's console-game-running says one is on), and Get Games, which runs
as one, writes the same folders. What arrives meanwhile waits.

What the portal put in is noted in ~/store/sent/sent.json, and only that may be removed
from a computer. Everything it keeps is under ~/store/sent (what is arriving) and
~/store/roms (RetroArch's settings and saves).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import shutil
import stat
import threading
import time
import zipfile
from collections import deque
from pathlib import Path, PurePosixPath
from typing import Callable, Optional

import gogfile
import kinds
import roms

KEEP_FREE = 1_000_000_000       # bytes a batch must leave free on the card (the store's own rule)
ROOM_PER_BYTE = {"": 1, ".exe": 3, ".bin": 3, ".sh": 3, ".zip": 3}  # an installer is unpacked beside itself
PAIR_FOR = 120                  # seconds a code stays on the TV
PAIR_EVERY = 2.0                # seconds between two asks for a code, whoever asks
CODE_TRIES = 5                  # wrong codes before that computer must wait
CODE_WAIT = 60                  # seconds it waits
MOST_COMPUTERS = 50
MOST_FILES = 5000               # in one batch: a game's folder can hold many
MOST_NAME = 240
STALE = 24 * 3600               # a batch nobody finished is forgotten after a day
KEPT_JOBS = 40                  # finished jobs the page still shows
CHUNK = 256 * 1024
INPUTS = ("phones", "pad", "mouse", "keyboard", "hands")
GAME_PREFIX = "sent-"
# Where a game in the menu came from, by how its folder begins.
FROM = (("itch-", "itch.io"), ("gog-", "GOG"), ("archive-", "Internet Archive"), ("portmaster-", "PortMaster"),
        ("usb-", "USB stick"), (roms.PREFIX, "ROM"), (GAME_PREFIX, "Console game"))
SETUP_WORDS = {
    "roms": "Fetching RetroArch, which plays it: about 230 MB, once",
    "gog": "Fetching DOSBox, ScummVM and innoextract: once",
}
HELD = "Waiting for the game on the TV to end"


class Refused(Exception):
    """Something the portal will not do, in words for the computer's screen."""


class Unpaired(Refused):
    """A computer that has not typed the TV's code."""


class Conflict(Refused):
    """A piece of a file sent for the wrong place in it. `have` is where the file
    stands, for the computer to go on from."""

    def __init__(self, have: int) -> None:
        super().__init__("That piece is not the next one.")
        self.have = have


class Later(Exception):
    """A job that could not be done now and can be tried again: what arrived is kept."""


def _amount(size: int) -> str:
    if size < 999_500_000:
        return f"{max(size / 1_000_000, 0.1):.0f} MB" if size >= 950_000 else f"{max(size // 1000, 1)} KB"
    return f"{size / 1_000_000_000:.1f} GB"


def clean_name(name: object) -> str:
    """A file's name in a batch, as a path with forward slashes, or "" for one the
    console will not take: nothing above its own folder, no hidden path tricks."""
    if not isinstance(name, str) or not name or len(name) > MOST_NAME:
        return ""
    parts = [part for part in name.replace("\\", "/").split("/") if part not in ("", ".")]
    if not parts or any(part == ".." or part.startswith("~") or any(ord(c) < 32 for c in part) for part in parts):
        return ""
    return "/".join(parts)


def make_runnable(folder: Path) -> None:
    """Programs and scripts in a game's folder are made runnable: a browser sends a
    file's bytes and not whether it may be run."""
    for file in folder.rglob("*"):
        try:
            if file.is_symlink() or not file.is_file():
                continue
            with open(file, "rb") as handle:
                head = handle.read(4)
            if head == b"\x7fELF" or head[:2] == b"#!":
                file.chmod(file.stat().st_mode | 0o755)
        except OSError:
            continue


class Portal:
    def __init__(self, *, home: Path, games_dir: Path, state_dir: Path, runtime: Path,
                 log: Callable[[str], None] = print, console: str = "open game console", version: str = "",
                 port: int = 0, keep_free: int = KEEP_FREE,
                 free_space: Optional[Callable[[], int]] = None,
                 make_gog: Optional[Callable[[], object]] = None,
                 setup: Optional[Callable[[str], str]] = None,
                 playing: Optional[Callable[[], bool]] = None,
                 code: str = "") -> None:
        self.home, self.games_dir = home, games_dir
        self.root = home / "sent"
        self.inbox = self.root / "inbox"
        self.work = self.root / "work"
        self.sent_file = self.root / "sent.json"
        self.computers_file = state_dir / "computers.json"
        self.for_menu = runtime / "console-portal.json"
        self.log = log
        self.console, self.version, self.port = console, version, port
        self.keep_free = keep_free
        self.free_space = free_space or (lambda: shutil.disk_usage(self.root).free)
        self.make_gog = make_gog
        # Fetches the programs a kind of game needs ("roms", "gog"), saying how far it is
        # as it goes (report(words, detail, progress, overall): _step has what each is);
        # "" when it worked, else words for the computer's screen.
        self.setup = setup or (lambda kind, report: "This console cannot fetch what it needs for that.")
        self.playing = playing or (lambda: (runtime / "console-game-running").exists())
        self._fixed_code = code  # the same code each time, for tests

        self._lock = threading.RLock()
        self._wake = threading.Condition(self._lock)
        self._rev = 0
        self._computers: list[dict] = []
        self._pairing: Optional[dict] = None
        self._pair_asked = 0.0
        self._wrong: dict[str, int] = {}       # address -> wrong codes in a row
        self._locked: dict[str, float] = {}    # address -> when it may try again
        self._batches: dict[str, dict] = {}
        self._batch_locks: dict[str, threading.Lock] = {}
        self._jobs: deque[dict] = deque()      # waiting and being done, oldest first
        self._finished: deque[dict] = deque(maxlen=KEPT_JOBS)
        self._sent: dict[str, dict] = {}
        self._games_stamp = 0
        self._notice: Optional[dict] = None
        self._told_doing = 0.0  # when the menu was last told how far a job is
        self._library: Optional[tuple] = None  # (the games folder's mtime, its rows)
        self._closing = False

    # ---------------------------------------------------------------- opening

    def open(self) -> None:
        for folder in (self.inbox, self.work, self.games_dir):
            folder.mkdir(parents=True, exist_ok=True)
        shutil.rmtree(self.work, ignore_errors=True)  # what a job cut short left behind
        self.work.mkdir(parents=True, exist_ok=True)
        with self._lock:
            data = self._read(self.computers_file) or {}
            self._computers = [c for c in data.get("computers") or []
                               if isinstance(c, dict) and isinstance(c.get("key"), str) and isinstance(c.get("id"), str)]
            noted = (self._read(self.sent_file) or {}).get("entries") or {}
            self._sent = {entry: about for entry, about in noted.items()
                          if isinstance(about, dict) and (self.games_dir / entry).is_dir()}
            self._read_inbox()
            self._tell_menu()
        threading.Thread(target=self._work, name="portal-jobs", daemon=True).start()
        self.log(f"open: {len(self._computers)} computers trusted, {len(self._sent)} games sent, "
                 f"{len(self._jobs)} things waiting to be put in")

    def close(self) -> None:
        with self._lock:
            self._closing = True
            self._wake.notify_all()
        try:
            self.for_menu.unlink()
        except OSError:
            pass

    def _read(self, file: Path) -> Optional[dict]:
        try:
            data = json.loads(file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return data if isinstance(data, dict) else None

    def _write(self, file: Path, data: dict, private: bool = False) -> None:
        file.parent.mkdir(parents=True, exist_ok=True)
        part = file.with_name(file.name + ".part")
        part.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
        if private:
            part.chmod(0o600)
        os.replace(part, file)  # whole, or not at all

    def _read_inbox(self) -> None:
        """The batches a restart found: one still arriving can be gone on with, and one
        that had all arrived is sorted and put in again. Call with the lock held."""
        now = time.time()
        for folder in sorted(self.inbox.iterdir()) if self.inbox.is_dir() else []:
            batch = self._read(folder / "batch.json")
            if not batch or batch.get("id") != folder.name or now - float(batch.get("at") or 0) > STALE:
                shutil.rmtree(folder, ignore_errors=True)
                continue
            self._batches[folder.name] = batch
            if batch.get("state") == "sent":
                self._queue_batch(batch)

    def _tell_menu(self) -> None:
        """What the menu shows of this: the code a computer was asked for, that the
        games in the menu changed and a line to say so, and the thing being put in now
        with how far it is. Call with the lock held."""
        pairing = self._pairing
        doing = next((job for job in self._jobs if job["state"] == "working"), None)
        told = {"port": self.port,
                "pairing": {"id": pairing["id"], "code": pairing["code"], "name": pairing["name"],
                            "until": pairing["until"]} if pairing else None,
                "games": self._games_stamp, "notice": self._notice, "waiting": len(self._jobs),
                "doing": {key: doing[key] for key in ("title", "step", "detail", "progress", "overall", "from")}
                if doing else None}
        try:
            self._write(self.for_menu, told)
        except OSError as error:
            self.log(f"could not tell the menu: {error}")

    # ------------------------------------------------------------------ trust

    def computer(self, token: object) -> Optional[dict]:
        """The computer a token is, or None."""
        if not isinstance(token, str) or not 32 <= len(token) <= 128:
            return None
        key = hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()
        with self._lock:
            for one in self._computers:
                if secrets.compare_digest(one["key"], key):
                    return {"id": one["id"], "name": one.get("name") or "A computer"}
        return None

    def pair_start(self, name: object, address: str) -> dict:
        """A computer asks to be trusted: the TV shows a code for somebody to type
        there. Returns {"pairing", "seconds"}."""
        name = "".join(c for c in re.sub(r"\s+", " ", str(name or "")) if c.isprintable()).strip()[:40] or "A computer"
        now = time.time()
        with self._lock:
            self._check_locked(address, now)
            if self.playing():
                raise Refused("A game is on the TV, so the console cannot show a code. "
                              "Go back to its menu, then ask again.")
            if now - self._pair_asked < PAIR_EVERY:
                raise Refused("The console was asked for a code a moment ago. Try again in a few seconds.")
            self._pair_asked = now
            code = self._fixed_code or f"{secrets.randbelow(10 ** 6):06d}"
            self._pairing = {"id": secrets.token_hex(8), "code": code, "name": name, "address": address,
                             "until": now + PAIR_FOR}
            self._rev += 1
            self._tell_menu()
            self.log(f"{name} at {address} asks to send games: the TV shows a code")
            return {"pairing": self._pairing["id"], "seconds": PAIR_FOR}

    def _check_locked(self, address: str, now: float) -> None:
        until = self._locked.get(address, 0.0)
        if until > now:
            raise Refused(f"Too many wrong codes from this computer. It can try again in {int(until - now) + 1} seconds.")

    def pair_finish(self, pairing: object, code: object, address: str) -> dict:
        """The code typed at the computer. Right, it is trusted from now on: returns
        {"token", "computer": {"id", "name"}}."""
        now = time.time()
        typed = "".join(c for c in str(code or "") if c.isdigit())
        with self._lock:
            self._check_locked(address, now)
            asked = self._pairing
            if asked is None or asked["id"] != pairing or asked["until"] < now:
                raise Refused("That code is no longer on the TV. Ask for a new one.")
            if not secrets.compare_digest(typed, asked["code"]):
                wrong = self._wrong.get(address, 0) + 1
                self._wrong[address] = wrong
                if wrong >= CODE_TRIES:
                    self._wrong.pop(address, None)
                    self._locked[address] = now + CODE_WAIT
                    self._pairing = None
                    self._rev += 1
                    self._tell_menu()
                    self.log(f"{address}: too many wrong codes")
                    raise Refused("Too many wrong codes. This computer can try again in a minute.")
                raise Refused(f"That is not the code on the TV. {CODE_TRIES - wrong} tries left.")
            self._wrong.pop(address, None)
            token = secrets.token_hex(24)
            one = {"id": secrets.token_hex(6), "name": asked["name"], "since": int(now),
                   "key": hashlib.sha256(token.encode()).hexdigest()}
            self._computers = (self._computers + [one])[-MOST_COMPUTERS:]
            self._write(self.computers_file, {"computers": self._computers}, private=True)
            self._pairing = None
            self._notice = {"at": now, "text": f"{one['name']} can send games to this console now."}
            self._rev += 1
            self._tell_menu()
            self.log(f"{one['name']} typed the TV's code, and is trusted")
            return {"token": token, "computer": {"id": one["id"], "name": one["name"]}}

    def pair_stop(self, pairing: object) -> None:
        """The computer gave up on a code: the TV stops showing it."""
        with self._lock:
            if self._pairing is not None and self._pairing["id"] == pairing:
                self._pairing = None
                self._rev += 1
                self._tell_menu()

    def forget(self, who: dict) -> None:
        """A computer that no longer wants to be trusted."""
        with self._lock:
            self._computers = [c for c in self._computers if c["id"] != who["id"]]
            self._write(self.computers_file, {"computers": self._computers}, private=True)
            self._rev += 1
        self.log(f"{who['name']} is no longer trusted, by its own wish")

    # ---------------------------------------------------------------- batches

    def _room_for(self, files: list[dict]) -> None:
        need = sum(f["size"] * ROOM_PER_BYTE.get(Path(f["name"]).suffix.lower(), 1) for f in files)
        try:
            free = self.free_space()
        except OSError:
            return
        if free - need < self.keep_free:
            raise Refused(f"Not enough room: it needs about {_amount(need)}, the console's card has "
                          f"{_amount(free)} free, and {_amount(self.keep_free)} must stay free.")

    def batch_new(self, who: dict, files: object) -> dict:
        """A computer says what it is about to send: [{"name", "size"}]. Returns the
        batch, {"batch", "files": [{"n", "name", "size", "have"}]}."""
        if not isinstance(files, list) or not files:
            raise Refused("Nothing was named to send.")
        if len(files) > MOST_FILES:
            raise Refused(f"That is {len(files)} files at once. Send {MOST_FILES} at most, or a zip of them.")
        named, seen = [], set()
        for one in files:
            name = clean_name(one.get("name")) if isinstance(one, dict) else ""
            size = one.get("size") if isinstance(one, dict) else None
            if not name or not isinstance(size, int) or isinstance(size, bool) or size < 0:
                raise Refused("A file was named in a way the console cannot take.")
            if name.lower() in seen:
                raise Refused(f"{name} was named twice.")
            seen.add(name.lower())
            named.append({"name": name, "size": size})
        self._room_for(named)
        batch = {"id": secrets.token_hex(8), "computer": who["id"], "from": who["name"], "files": named,
                 "state": "open", "at": time.time()}
        folder = self.inbox / batch["id"]
        (folder / "files").mkdir(parents=True)
        with self._lock:
            self._write(folder / "batch.json", batch)
            self._batches[batch["id"]] = batch
            self._rev += 1
        self.log(f"{who['name']}: sending {len(named)} files, {_amount(sum(f['size'] for f in named))}")
        return self._batch_words(batch)

    def _batch(self, who: dict, batch_id: object) -> dict:
        with self._lock:
            batch = self._batches.get(batch_id) if isinstance(batch_id, str) else None
        if batch is None or batch["computer"] != who["id"]:
            raise Refused("The console no longer has that batch. Send the files again.")
        return batch

    def _file(self, batch: dict, n: int) -> Path:
        return self.inbox / batch["id"] / "files" / batch["files"][n]["name"]

    def _have(self, batch: dict, n: int) -> int:
        try:
            return self._file(batch, n).stat().st_size
        except OSError:
            return 0

    def _batch_words(self, batch: dict) -> dict:
        return {"batch": batch["id"], "state": batch["state"],
                "files": [{"n": n, "name": f["name"], "size": f["size"], "have": self._have(batch, n)}
                          for n, f in enumerate(batch["files"])]}

    def batch_get(self, who: dict, batch_id: object) -> dict:
        return self._batch_words(self._batch(who, batch_id))

    def batch_write(self, who: dict, batch_id: object, n: object, offset: object,
                    read: Callable[[int], bytes], length: int) -> dict:
        """A piece of one file: `length` bytes from `read`, to go at `offset`. A piece
        must be the next one (Conflict says where the file stands, to go on from).
        Returns {"have", "size"}."""
        batch = self._batch(who, batch_id)
        if batch["state"] != "open":
            raise Refused("That batch has all arrived already.")
        if not isinstance(n, int) or not 0 <= n < len(batch["files"]) or not isinstance(offset, int) or length < 0:
            raise Refused("There is no such file in that batch.")
        with self._lock:
            lock = self._batch_locks.setdefault(f"{batch['id']}/{n}", threading.Lock())
        if not lock.acquire(blocking=False):
            raise Refused("That file is being sent by another window.")
        try:
            size, file = batch["files"][n]["size"], self._file(batch, n)
            have = self._have(batch, n)
            if offset != have:
                raise Conflict(have)
            if have + length > size:
                raise Refused(f"{batch['files'][n]['name']} is bigger than was said.")
            file.parent.mkdir(parents=True, exist_ok=True)
            left = length
            with open(file, "ab") as out:
                while left > 0:
                    piece = read(min(CHUNK, left))
                    if not piece:
                        break
                    out.write(piece)
                    left -= len(piece)
            batch["at"] = time.time()
            if left:
                raise Refused("The piece was cut short.")
            return {"have": have + length, "size": size}
        finally:
            lock.release()

    def batch_done(self, who: dict, batch_id: object) -> dict:
        """Every file is in: the batch is sorted into things to put in. Returns
        {"jobs": how many}."""
        batch = self._batch(who, batch_id)
        short = [f["name"] for n, f in enumerate(batch["files"]) if self._have(batch, n) != f["size"]]
        if short:
            raise Refused(f"{short[0]} has not all arrived" + (f", nor have {len(short) - 1} more." if len(short) > 1 else "."))
        with self._lock:
            if batch["state"] != "open":
                return {"jobs": 0}
            # An empty file has no piece to send: it is here once it is named. A game's
            # folder may hold some.
            for n, about in enumerate(batch["files"]):
                if about["size"] == 0:
                    file = self._file(batch, n)
                    file.parent.mkdir(parents=True, exist_ok=True)
                    file.touch()
            batch["state"] = "sent"
            self._write(self.inbox / batch["id"] / "batch.json", batch)
            count = self._queue_batch(batch)
            self._rev += 1
            self._wake.notify_all()
        self.log(f"{batch['from']}: {len(batch['files'])} files arrived, {count} things to put in")
        return {"jobs": count}

    def batch_cancel(self, who: dict, batch_id: object) -> None:
        batch = self._batch(who, batch_id)
        with self._lock:
            if batch["state"] != "open":
                raise Refused("That batch has all arrived: stop the things it holds instead.")
            self._batches.pop(batch["id"], None)
            self._rev += 1
        shutil.rmtree(self.inbox / batch["id"], ignore_errors=True)

    def _queue_batch(self, batch: dict) -> int:
        """A job for each thing in a batch that has arrived. Call with the lock held."""
        folder = self.inbox / batch["id"] / "files"
        present = [f["name"] for f in batch["files"] if (folder / f["name"]).is_file()]
        items = kinds.sort_out(folder, present) if present else []
        no_use = []
        for item in items:
            job = {"id": secrets.token_hex(6), "batch": batch["id"], "from": batch["from"], "at": time.time(),
                   "state": "waiting", "step": "", "detail": "", "progress": None, "overall": None,
                   "error": "", "again": False, "entry": "", "item": item,
                   "kind": item["kind"], "name": item["name"],
                   "title": roms.title_of(item["name"])[0] if item["kind"] == "rom" else item["name"]}
            if item["kind"] == "unknown":
                job.update(state="failed", error=item["why"])
                self._finished.append(job)
                no_use.append(job)
            else:
                self._jobs.append(job)
        # Once every job is known: a file goes only when none of them needs it.
        for job in no_use:
            self._drop_files(job)
        if not items:
            self._end_batch(batch["id"])
        return len(items)

    def _drop_files(self, job: dict) -> None:
        """A job's files, once nothing more will be done with them; and its batch, when
        no job needs any of it. A zip of several ROMs stays until the last is in."""
        folder = self.inbox / job["batch"] / "files"
        with self._lock:
            others = [other for other in self._jobs if other is not job and other["batch"] == job["batch"]]
            needed = {name for other in others for name in other["item"]["files"]}
            needed |= {name for other in self._finished if other is not job and other["batch"] == job["batch"]
                       and other.get("again") for name in other["item"]["files"]}
        for name in job["item"]["files"]:
            if name not in needed:
                try:
                    (folder / name).unlink()
                except OSError:
                    pass
        if not needed:
            self._end_batch(job["batch"])

    def _end_batch(self, batch_id: str) -> None:
        with self._lock:
            self._batches.pop(batch_id, None)
        shutil.rmtree(self.inbox / batch_id, ignore_errors=True)

    # ------------------------------------------------------------------- jobs

    def _work(self) -> None:
        while True:
            with self._lock:
                while not self._closing and not self._jobs:
                    self._wake.wait(30)
                    self._forget_stale()
                if self._closing:
                    return
                job = self._jobs[0]
                if self.playing():
                    if job["step"] != HELD:
                        job["step"] = HELD
                        self._rev += 1
                    self._wake.wait(1.0)
                    continue
                job.update(state="working", step="Starting", error="")
                self._rev += 1
                self._tell_menu()
            try:
                self._run(job)
                job.update(state="done", step="", again=False)
            except Later as later:
                job.update(state="failed", step="", error=str(later), again=True)
                self.log(f"{job['name']}: not now: {later}")
            except (Refused, roms.NotARom, gogfile.NotForHere) as refusal:
                job.update(state="failed", step="", error=str(refusal), again=False)
                self.log(f"{job['name']}: refused: {refusal}")
            except Exception as error:  # say so on the computer, and go on with the next
                job.update(state="failed", step="", error="The console hit a problem putting it in. See its log.",
                           again=False)
                self.log(f"{job['name']}: unexpected {error!r}")
            with self._lock:
                job.update(detail="", progress=None, overall=None)
                if self._jobs and self._jobs[0] is job:
                    self._jobs.popleft()
                self._finished.append(job)
                self._rev += 1
                self._tell_menu()
            if not job["again"] and job["kind"] != "remove":
                self._drop_files(job)

    def _forget_stale(self) -> None:
        """Batches nobody finished, a day on. Call with the lock held."""
        now = time.time()
        waiting = {job["batch"] for job in self._jobs}
        for batch_id, batch in list(self._batches.items()):
            if batch_id not in waiting and now - float(batch.get("at") or 0) > STALE:
                self._batches.pop(batch_id, None)
                shutil.rmtree(self.inbox / batch_id, ignore_errors=True)
                for job in self._finished:
                    if job["batch"] == batch_id:
                        job["again"] = False

    def _step(self, job: dict, words: str, detail: str = "", progress: Optional[float] = None,
              overall: Optional[float] = None) -> None:
        """What a job is doing now, in words; the thing in hand; and how far that step
        and the whole wait are, from 0 to 1, where either is known."""
        with self._lock:
            before = job["step"]
            job.update(step=words or job["step"], detail=detail, progress=progress, overall=overall)
            self._rev += 1
            # The menu shows it too, told at each new step and twice a second within one.
            now = time.monotonic()
            if job["step"] != before or now - self._told_doing >= 0.5:
                self._told_doing = now
                self._tell_menu()

    def _run(self, job: dict) -> None:
        kind = job["kind"]
        if kind == "remove":
            self._take_out(job)
            return
        folder = self.inbox / job["batch"] / "files"
        item = job["item"]
        if kind == "rom":
            noted = self._put_rom(job, folder, item)
        elif kind == "gog":
            noted = self._put_gog(job, folder, item)
        else:
            noted = self._put_game(job, folder, item)
        noted.update({"from": job["from"], "at": int(time.time())})
        with self._lock:
            job["entry"], job["title"] = noted["entry"], noted["title"]
            self._sent[noted["entry"]] = {k: v for k, v in noted.items() if k != "entry"}
            self._write(self.sent_file, {"entries": self._sent})
            self._games_changed(f"{noted['title']} is in, sent from {job['from']}.")
        self.log(f"{job['name']}: in the menu as {noted['entry']} ({noted['title']})")

    def _games_changed(self, notice: str) -> None:
        """Call with the lock held."""
        self._games_stamp = time.time_ns()
        self._notice = {"at": time.time(), "text": notice}
        self._library = None
        self._rev += 1
        self._tell_menu()

    def _fetch(self, job: dict, kind: str) -> None:
        """The programs a kind of game needs, fetched: minutes, the first time. The
        job says each stage as it begins, and how far it and the whole fetch are."""
        self._step(job, SETUP_WORDS[kind])
        self.log(f"{job['name']}: {SETUP_WORDS[kind].lower()}")
        wrong = self.setup(kind, lambda words="", detail="", progress=None, overall=None:
                           self._step(job, words, detail, progress, overall))
        if wrong:
            raise Later(wrong)

    def _put_rom(self, job: dict, folder: Path, item: dict) -> dict:
        system = item["system"]
        if not roms.ready(system):
            self._fetch(job, "roms")
            if not roms.ready(system):
                raise Later(f"The console still has nothing to play {roms.SYSTEMS[system]['name']} games with.")
        self._step(job, "Adding it to the menu")
        rom = folder / item["files"][0]
        if item.get("zip"):
            # Out of its zip, which stays for the other games in it.
            rom = self.work / job["id"] / PurePosixPath(item["member"]).name
            rom.parent.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(folder / item["zip"]) as archive:
                member = archive.getinfo(item["member"])
                if member.file_size > roms.LARGEST:
                    raise Refused(f"{item['name']} is too big to be a game for that console.")
                with archive.open(member) as source, open(rom, "wb") as out:
                    shutil.copyfileobj(source, out, CHUNK)
        try:
            return dict(roms.install(rom, item["name"], system, games_dir=self.games_dir, home=self.home,
                                     sender=job["from"], cover=folder / item["cover"] if item.get("cover") else None),
                        kind="rom")
        finally:
            shutil.rmtree(self.work / job["id"], ignore_errors=True)

    def _put_gog(self, job: dict, folder: Path, item: dict) -> dict:
        if self.make_gog is None:
            raise Refused("This console does not take GOG's installers.")
        installer = folder / item["files"][0]
        missing = gogfile.programs_missing(self.make_gog)
        if missing:
            wanted = {"innoextract", "dosbox", "scummvm"} if item["os"] == "windows" \
                else {gogfile.look_linux(installer)["route"]}
            if wanted & set(missing):
                self._fetch(job, "gog")
        done = gogfile.put_in(installer, item["name"], item["os"], make_gog=self.make_gog,
                              step=lambda words: self._step(job, words))
        return {"entry": done["entry"], "title": done["title"], "kind": "gog", "game": done["game"],
                "route": done["route"], "size": gogfile.size_of(self.home / "gog" / "games" / done["game"])}

    def _put_game(self, job: dict, folder: Path, item: dict) -> dict:
        """A console game: a folder with a game.json, as a USB stick holds one."""
        import entries  # Get Games' menu entries, from the backend folder gogfile adds

        self._step(job, "Unpacking" if item.get("zip") else "Adding it to the menu")
        staged = self.work / job["id"]
        shutil.rmtree(staged, ignore_errors=True)
        try:
            if item.get("zip"):
                self._unzip(folder / item["zip"], item["inside"], staged)
                named = PurePosixPath(item["inside"]).name or Path(item["zip"]).stem
            else:
                staged.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(folder / item["folder"]), staged)
                named = item["folder"]
            try:
                listing = json.loads((staged / "game.json").read_text(encoding="utf-8"))
            except (OSError, ValueError) as error:
                raise Refused(f"Its game.json is not valid JSON ({error}).") from error
            if not isinstance(listing, dict) or not isinstance(listing.get("command"), str) or not listing["command"]:
                raise Refused('Its game.json has no "command", so there is nothing to start.')
            ways = listing.get("input")
            if "input" in listing and not (isinstance(ways, list) and all(way in INPUTS for way in ways)):
                raise Refused(f'Its game.json\'s "input" must be a list of {", ".join(INPUTS)}.')
            title = str(listing.get("title") or named)[:80]
            slug = re.sub(r"[^a-z0-9]+", "-", named.lower()).strip("-") or "game"
            entry = self.games_dir / (GAME_PREFIX + slug)[:64].rstrip("-")
            make_runnable(staged)
            size = gogfile.size_of(staged)
            self._step(job, "Adding it to the menu")
            part = self.games_dir / ("." + entry.name + ".part")
            shutil.rmtree(part, ignore_errors=True)
            shutil.move(str(staged), part)
            try:
                entries.publish(part, entry, camera=not listing.get("app") and "hands" in (ways or []))
            except ValueError as error:
                raise Refused(str(error)) from error
            finally:
                shutil.rmtree(part, ignore_errors=True)
            return {"entry": entry.name, "title": title, "kind": "game", "size": size}
        finally:
            shutil.rmtree(staged, ignore_errors=True)

    def _unzip(self, file: Path, inside: str, target: Path) -> None:
        """A game's zip, unpacked: only what is under `inside`, nothing outside the
        game's own folder, and no more than the card has room for."""
        try:
            room = self.free_space() - self.keep_free
        except OSError:
            room = None
        with zipfile.ZipFile(file) as archive:
            members = [m for m in archive.infolist() if m.filename.startswith(inside) and m.filename != inside]
            if room is not None and sum(m.file_size for m in members) > room:
                raise Later("Not enough room on the console's card to unpack it.")
            for member in members:
                parts = PurePosixPath(member.filename[len(inside):]).parts
                if not parts or member.filename.startswith("/") or "\\" in member.filename or ".." in parts:
                    raise Refused("The zip holds a file outside its own folder.")
                if "__MACOSX" in parts:
                    continue
                out = target.joinpath(*parts)
                mode = (member.external_attr >> 16) & 0o177777
                if member.is_dir():
                    out.mkdir(parents=True, exist_ok=True)
                    continue
                if stat.S_ISLNK(mode):
                    raise Refused("The zip holds a link, which the console does not take in a game sent to it.")
                out.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(member) as source, open(out, "wb") as handle:
                    shutil.copyfileobj(source, handle, CHUNK)
                if mode & 0o111:
                    out.chmod(0o755)

    def remove(self, who: dict, entry: object) -> None:
        """A game this portal put in is taken out again, when its turn comes."""
        with self._lock:
            if not isinstance(entry, str) or entry not in self._sent:
                raise Refused("That game was not sent from a computer, so it is not removed from one. "
                              "Get Games removes what it put in.")
            if any(job["kind"] == "remove" and job["entry"] == entry for job in self._jobs):
                return
            about = self._sent[entry]
            self._jobs.append({"id": secrets.token_hex(6), "batch": "", "from": who["name"], "at": time.time(),
                               "state": "waiting", "step": "", "detail": "", "progress": None, "overall": None,
                               "error": "", "again": False, "entry": entry,
                               "item": {"kind": "remove", "name": entry, "files": []}, "kind": "remove",
                               "name": entry, "title": str(about.get("title") or entry)})
            self._rev += 1
            self._wake.notify_all()

    def _take_out(self, job: dict) -> None:
        entry = job["entry"]
        with self._lock:
            about = self._sent.get(entry)
        if about is None:
            return
        self._step(job, "Removing")
        if about.get("kind") == "gog" and self.make_gog is not None and about.get("game"):
            gogfile.take_out(str(about["game"]), make_gog=self.make_gog)
        shutil.rmtree(self.games_dir / entry, ignore_errors=True)
        with self._lock:
            self._sent.pop(entry, None)
            self._write(self.sent_file, {"entries": self._sent})
            self._games_changed(f"{job['title']} was removed, from {job['from']}.")
        self.log(f"{entry}: removed, by {job['from']}")

    def again(self, who: dict, job_id: object) -> None:
        """A job that could not be done is tried once more: what arrived was kept."""
        with self._lock:
            job = next((j for j in self._finished if j["id"] == job_id and j["again"]), None)
            if job is None:
                raise Refused("There is nothing of that to try again. Send it once more.")
            self._finished.remove(job)
            job.update(state="waiting", step="", error="", again=False, at=time.time())
            self._jobs.append(job)
            self._rev += 1
            self._wake.notify_all()

    def dismiss(self, who: dict, job_id: object = None) -> None:
        """Finished jobs leave the page: one, or all. What one kept to try again goes."""
        with self._lock:
            going = [j for j in self._finished if job_id is None or j["id"] == job_id]
            for job in going:
                self._finished.remove(job)
            self._rev += 1
        for job in going:
            if job["again"]:
                job["again"] = False
                self._drop_files(job)

    # ------------------------------------------------------------- what shows

    def _games(self) -> list[dict]:
        """The games in the console's menu, as the page lists them. Call with the lock held."""
        try:
            stamp = self.games_dir.stat().st_mtime_ns
        except OSError:
            return []
        if self._library is not None and self._library[0] == stamp:
            return self._library[1]
        rows = []
        for folder in sorted(self.games_dir.iterdir()):
            if folder.name.startswith(".") or not folder.is_dir():
                continue
            try:
                listing = json.loads((folder / "game.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if not isinstance(listing, dict) or listing.get("app") is True:
                continue
            sent = self._sent.get(folder.name)
            came = next((words for prefix, words in FROM if folder.name.startswith(prefix)), "")
            noted = listing.get("store") if isinstance(listing.get("store"), dict) else {}
            if folder.name.startswith(roms.PREFIX) and noted.get("system") in roms.SYSTEMS:
                came = roms.SYSTEMS[noted["system"]]["name"]
            cover = str(listing.get("cover") or "cover.png")
            rows.append({"entry": folder.name, "title": str(listing.get("title") or folder.name)[:80],
                         "from": came, "sent": sent is not None,
                         "by": str(sent.get("from") or "") if sent else "",
                         "size": int(sent.get("size") or 0) if sent else 0,
                         "cover": "/" not in cover and (folder / cover).is_file()})
        rows.sort(key=lambda row: row["title"].lower())
        self._library = (stamp, rows)
        return rows

    def cover(self, entry: str) -> Optional[Path]:
        if not entry or "/" in entry or entry.startswith("."):
            return None
        folder = self.games_dir / entry
        try:
            listing = json.loads((folder / "game.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        cover = str(listing.get("cover") or "cover.png") if isinstance(listing, dict) else "cover.png"
        file = folder / cover
        return file if "/" not in cover and file.suffix.lower() in roms.COVERS and file.is_file() else None

    def state(self, who: Optional[dict]) -> dict:
        """What a computer's page shows. One that is not trusted is told only what
        console this is, and what it takes."""
        try:
            free = self.free_space()
        except OSError:
            free = None
        told = {"console": {"name": self.console, "version": self.version, "free": free},
                "takes": {"systems": [{"id": system, "name": about["name"], "endings": list(about["endings"])}
                                      for system, about in roms.SYSTEMS.items()],
                          "gog": self.make_gog is not None},
                "paired": who is not None}
        if who is None:
            return told
        with self._lock:
            def words(job: dict) -> dict:
                # "batch": the batch a thing arrived in, for a sender that follows its own.
                return dict({key: job[key] for key in ("id", "kind", "name", "title", "state", "step", "detail",
                                                       "progress", "overall", "error", "again", "entry", "from")},
                            batch=job.get("batch") or "")
            told.update(
                computer=who, rev=self._rev, holding=bool(self._jobs) and self.playing(),
                batches=[self._batch_words(batch) for batch in self._batches.values()
                         if batch["computer"] == who["id"] and batch["state"] == "open"],
                jobs=[words(job) for job in list(self._jobs) + list(self._finished)],
                games=self._games())
        return told
