#!/usr/bin/env python3
"""The hand tracker: what a game played with the camera finds the player's hands and
arms with. It is Open Game Console Motion's `console-motion`
(https://github.com/normand1/open-game-console-motion), kept in a Python environment
of its own at ~/console-motion/venv, which is where those games look for it. It is not
on the console's image: Get Games' Motion Tracking source (motion.py) fetches it the
first time a game needs it, and a console's owner can by hand:

    python3 tracker.py             fetch it, if it is not there or is an older one
    python3 tracker.py --version   the one that is there
    python3 tracker.py --remove    take it away again

What is fetched. The tracker itself, from its release on GitHub, checked against the
size and SHA-256 written here (WHEEL); then what it runs on (NEEDS: Google's LiteRT,
NumPy and Pillow, and what those need), with pip, from PyPI and piwheels at exactly
the versions the tracker was measured with. About 43 MB comes down, and the
environment takes 155 MB of the card. The console's image has what the rest needs:
python3-venv, and rpicam-apps-lite and v4l-utils for the cameras.

install() says how far it is as it goes, as a script that turns a source on does
(hub.Stages.shown()): the step, the thing in hand, how far the step is and how far
the whole. pip is asked to say how far each download is ("--progress-bar raw", which
pip has had since 24.1; an older pip downloads without saying).
"""
from __future__ import annotations

import os
import re
import select
import shutil
import signal
import subprocess
import sys
import time
from collections import deque
from pathlib import Path
from typing import Callable, Optional

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import pinned  # noqa: E402
from store import Refused, _amount  # noqa: E402

# The tracker this store fetches: the file its release holds.
WHEEL = {
    "version": "0.3.0",
    "url": "https://github.com/normand1/open-game-console-motion/releases/download/v0.3.0/"
           "open_game_console_motion-0.3.0-py3-none-any.whl",
    "sha256": "8324716a07055d51766e2371804d133234b45239151a07cdb34361dd648f57d7",
    "size": 5947805,
}
# What it runs on: the library's requirements.txt, and what those three brought with
# them on the console's Python (3.13), so that every console gets the same.
NEEDS = ("ai-edge-litert==2.3.0", "numpy==2.5.5", "pillow==13.0.0", "backports.strenum==1.2.8",
         "flatbuffers==25.12.19", "ml_dtypes==0.7.0", "protobuf==7.36.2", "tqdm==4.70.1",
         "typing_extensions==4.16.0")
DOWNLOADS = ("https://github.com/normand1/open-game-console-motion/releases/download/",)
# The card's room the environment takes, with what is downloaded to make it.
ROOM = 300_000_000
# The steps, and what part of the whole wait each is likely to be.
STEPS = (("Downloading the hand tracker", 8), ("Making a place for it", 7), ("Downloading what it runs on", 50),
         ("Installing it", 30), ("Checking that it runs", 5))
LONGEST = 1800.0  # seconds any one program may take
DIST = "open_game_console_motion-"


def numbers(version: str) -> tuple[int, ...]:
    """A version as numbers to compare, four of them: "0.3" is (0, 3, 0, 0), the same as
    "0.3.0" (feeds.py has the rule)."""
    found = [int(piece) for piece in re.findall(r"\d+", version)[:4]]
    return tuple(found + [0] * (4 - len(found)))


class Said:
    """How far install() is, as the screens draw it (hub.Stages.shown())."""

    def __init__(self, tell: Optional[Callable[[dict], None]]) -> None:
        self.tell = tell
        self.stage, self.detail = 0, ""
        self.part: Optional[float] = None
        self._last: Optional[dict] = None

    def begin(self, stage: int, detail: str = "") -> None:
        self.stage, self.detail, self.part = stage, detail, None
        self._say()

    def at(self, part: Optional[float], detail: Optional[str] = None) -> None:
        self.part = None if part is None else min(max(part, 0.0), 1.0)
        if detail is not None:
            self.detail = detail
        self._say()

    def shown(self) -> dict:
        shares = [share for _words, share in STEPS]
        overall = (sum(shares[:self.stage - 1]) + shares[self.stage - 1] * (self.part or 0.0)) / sum(shares)
        return {"stage": self.stage, "stages": len(STEPS), "words": STEPS[self.stage - 1][0], "detail": self.detail,
                "part": None if self.part is None else round(self.part, 2), "overall": round(overall, 2)}

    def _say(self) -> None:
        now = self.shown()
        if now != self._last and self.tell is not None:
            self.tell(now)
        self._last = now


class Tracker:
    """The tracker on this console: whether it is there, and fetching it."""

    def __init__(self, *, root: Optional[Path] = None, work: Path, log: Callable[[str], None] = print,
                 wheel: Optional[dict] = None, needs: tuple[str, ...] = NEEDS, python: str = "python3",
                 downloads: tuple[str, ...] = DOWNLOADS, mirror: str = "") -> None:
        self.root = root or Path.home() / "console-motion"  # where games look for it
        self.venv = self.root / "venv"
        self.work = work  # where its download is kept while it is installed
        self.log = log
        self.wheel = dict(wheel or WHEEL)
        self.needs = tuple(needs)
        self.python = python
        self.allowed = downloads
        self.mirror = mirror

    # ----------------------------------------------------------------- reading

    def version(self) -> str:
        """The tracker that is there and can be started, as "0.3.0", or ""."""
        if not os.access(self.venv / "bin" / "console-motion", os.X_OK):
            return ""
        found = sorted((self.venv / "lib").glob(f"python*/site-packages/{DIST}*.dist-info"))
        return found[-1].name[len(DIST):-len(".dist-info")] if found else ""

    def covers(self, least: str) -> bool:
        """Whether the tracker that is there is at least the one a game asks for."""
        have = self.version()
        return bool(have) and numbers(have) >= numbers(least)

    def can(self, least: str) -> bool:
        """Whether the tracker this store fetches is at least the one a game asks for."""
        return numbers(self.wheel["version"]) >= numbers(least)

    # --------------------------------------------------------------- fetching

    def install(self, tell: Optional[Callable[[dict], None]] = None,
                stopped: Optional[Callable[[], bool]] = None) -> None:
        """Fetches the tracker and what it runs on. Raises Refused, in words for the
        player's screen; a half-made environment is cleared away the next time."""
        said = Said(tell)
        wheel = self.wheel
        name = wheel["url"].rsplit("/", 1)[-1]
        said.begin(1, f"console-motion {wheel['version']} ({_amount(wheel['size'])})")
        url = pinned.mirrored(wheel["url"], self.mirror)
        file = pinned.fetch(url, self.work / name, size=wheel["size"], sha256=wheel["sha256"],
                            allowed=self.allowed if not self.mirror else (self.mirror,), log=self.log,
                            what="tracker", part=said.at, stopped=stopped)
        try:
            said.begin(2)
            if self.venv.exists() and not self.version():
                self.log("tracker: clearing away an environment that was never finished")
                shutil.rmtree(self.venv, ignore_errors=True)
            if not (self.venv / "bin" / "pip").exists():
                self.root.mkdir(parents=True, exist_ok=True)
                code, tail = self._run([self.python, "-m", "venv", str(self.venv)], None, stopped)
                if code != 0 or not (self.venv / "bin" / "pip").exists():
                    self.log("tracker: python3 -m venv: " + " | ".join(tail))
                    raise Refused("The console could not make a Python environment for the hand tracker "
                                  "(it needs python3-venv). See the store's log.")
            pip = [str(self.venv / "bin" / "pip"), "install", "--disable-pip-version-check", "--no-input",
                   "--no-cache-dir"]
            pip += ["--progress-bar", "raw" if self._pip_says() else "off"]
            said.begin(3)
            self._pip(pip + list(self.needs), said, stopped, count=len(self.needs))
            said.begin(4, f"console-motion {wheel['version']}")
            self._pip(pip + ["--no-deps", "--force-reinstall", str(file)], said, stopped, count=0)
            said.begin(5)
            code, tail = self._run([str(self.venv / "bin" / "console-motion"), "--version"], None, stopped)
            if code != 0 or wheel["version"] not in " ".join(tail) or not self.covers(wheel["version"]):
                self.log("tracker: console-motion --version: " + " | ".join(tail))
                raise Refused("The hand tracker was fetched and would not start. See the store's log.")
            self.log(f"tracker: {' '.join(tail).strip()} is in {self.venv}")
        finally:
            file.unlink(missing_ok=True)

    def remove(self) -> None:
        shutil.rmtree(self.venv, ignore_errors=True)

    def _pip_says(self) -> bool:
        """Whether this environment's pip can say how far a download is (24.1 on)."""
        try:
            done = subprocess.run([str(self.venv / "bin" / "pip"), "--version"], capture_output=True, text=True,
                                  timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            return False
        found = re.match(r"pip (\d+)\.(\d+)", done.stdout)
        return bool(found) and (int(found.group(1)), int(found.group(2))) >= (24, 1)

    def _pip(self, command: list[str], said: Said, stopped: Optional[Callable[[], bool]], count: int) -> None:
        """Runs pip, reading how far it is from what it prints: "Downloading FILE
        (SIZE)" as each file begins, "Progress N of M" within it, and "Installing
        collected packages" once every file is down."""
        state = {"files": 0, "name": "", "counts": False}

        def line(text: str) -> None:
            found = re.match(r"\s*Downloading (\S+) \(([\d.]+ ?\w+)\)", text)
            if found:
                file = found.group(1).rsplit("/", 1)[-1]
                state["counts"] = not file.endswith(".metadata")
                if state["counts"]:
                    state["files"] += 1
                    pieces = file.split("-")
                    state["name"] = f"{pieces[0]} {pieces[1] if len(pieces) > 1 else ''}".strip() + f" ({found.group(2)})"
                    of = max(count, state["files"])
                    said.at((state["files"] - 1) / of, f"{state['name']}, file {state['files']} of {of}")
                return
            found = re.match(r"\s*Progress (\d+) of (\d+)", text)
            if found and state["counts"] and int(found.group(2)) > 0:
                of = max(count, state["files"])
                said.at((state["files"] - 1 + int(found.group(1)) / int(found.group(2))) / of)
                return
            if text.startswith("Installing collected packages") and count:
                said.begin(4, "LiteRT, NumPy and Pillow")

        code, tail = self._run(command, line, stopped)
        if code == 0:
            return
        words = " | ".join(tail)
        self.log("tracker: pip: " + words)
        if re.search(r"name resolution|ConnectionError|Connection refused|Network is unreachable|timed out|"
                     r"Max retries exceeded", words):
            raise Refused("The console could not reach the internet to fetch what the hand tracker runs on.")
        if "No space left" in words:
            raise Refused("The card filled up while the hand tracker was fetched.")
        raise Refused("What the hand tracker runs on could not be fetched. See the store's log.")

    def _run(self, command: list[str], line: Optional[Callable[[str], None]],
             stopped: Optional[Callable[[], bool]]) -> tuple[int, list[str]]:
        """Runs a program, handing each line it prints to `line`, and ends it if
        `stopped` says so. Returns its exit code and the last lines it printed."""
        try:
            process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                       stdin=subprocess.DEVNULL, start_new_session=True,
                                       env=dict(os.environ, PYTHONUNBUFFERED="1", PIP_NO_COLOR="1"))
        except OSError as error:
            self.log(f"tracker: {command[0]}: {error}")
            raise Refused("The console could not start fetching the hand tracker. See the store's log.") from error
        tail: deque[str] = deque(maxlen=20)
        pending, deadline = b"", time.monotonic() + LONGEST

        def end(why: str) -> None:
            for sign in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(process.pid, sign)
                    process.wait(timeout=5)
                    break
                except (OSError, subprocess.TimeoutExpired):
                    continue
            raise Refused(why)

        with process.stdout:
            while True:
                if stopped is not None and stopped():
                    end("Stopped.")
                if time.monotonic() > deadline:
                    end("Fetching the hand tracker took too long, and was given up.")
                if not select.select([process.stdout], [], [], 0.25)[0]:
                    if process.poll() is not None:
                        break
                    continue
                chunk = os.read(process.stdout.fileno(), 65536)
                if not chunk:
                    break
                pending += chunk
                *whole, pending = re.split(rb"[\r\n]", pending)
                for raw in whole:
                    text = raw.decode(errors="replace").rstrip()
                    if text:
                        if not text.startswith("Progress "):
                            tail.append(text)
                        if line is not None:
                            line(text)
        if pending.strip():
            tail.append(pending.decode(errors="replace").strip())
        return process.wait(), list(tail)


def main() -> int:
    home = Path(os.environ.get("STORE_HOME") or Path.home() / "store")
    tracker = Tracker(work=home / "motion" / "downloads", mirror=os.environ.get("STORE_MOTION_MIRROR", ""))
    asked = sys.argv[1:]
    if asked == ["--version"]:
        print(tracker.version() or "The hand tracker is not on this console.")
        return 0
    if asked == ["--remove"]:
        tracker.remove()
        print(f"The hand tracker is gone from {tracker.venv}.")
        return 0
    if asked:
        print(__doc__.strip().split("\n\n")[1], file=sys.stderr)
        return 2
    if tracker.covers(tracker.wheel["version"]):
        print(f"console-motion {tracker.version()} is there already, in {tracker.venv}.")
        return 0
    # Motion Tracking Test can be the first thing that needs the tracker after
    # a USB install. Show the same steps on the menu's fetch screen (fetch.gd).
    menu = os.environ.get("CONSOLE_PROGRESS") == "1"
    if menu:
        print("@shares", *(share for _, share in STEPS), flush=True)
    last = {"stage": 0, "detail": ""}

    def tell(now: dict) -> None:
        if now["stage"] != last["stage"]:
            if menu:
                print("@progress", now["stage"], now["stages"], now["words"], flush=True)
            else:
                print(f"[{now['stage']} of {now['stages']}] {now['words']}")
        if menu and now["part"] is not None:
            print(f"pmstatus:tracker:{round(100 * now['part'])}:{now['detail']}", flush=True)
        elif not menu and now["detail"] and now["detail"] != last["detail"]:
            print("    " + now["detail"])
        last.update(stage=now["stage"], detail=now["detail"])

    try:
        tracker.install(tell)
    except Refused as refusal:
        print(("@failed " if menu else "") + str(refusal), file=sys.stderr)
        return 1
    print(f"console-motion {tracker.version()} is in {tracker.venv}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
