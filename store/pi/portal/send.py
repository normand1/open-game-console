#!/usr/bin/env python3
"""Sends games from this computer to an Open Game Console on the same network, from a
terminal: what the console's page does in a browser, for a script or a file manager.

    python3 send.py GAME...                     files, folders or zips
    python3 send.py --console 192.168.1.20 GAME...
    python3 send.py --list                      the games on the console
    python3 send.py --forget                    this computer is no longer trusted

A game is a ROM (NES, Super Nintendo, Game Boy, Game Boy Color, Game Boy Advance,
Genesis, Master System, Game Gear), one of GOG's installers (the .exe with its .bin
files, or the .sh), or a game made for the console (a folder or a zip with a game.json).
The console says what each file is, and what it could not use.

The first time, the console shows a code on its TV and this asks for it: after that
this computer is trusted, and the console's word for it is kept in
~/.config/open-game-console/send.json, for this computer's user alone.

The console is found at open-game-console.local unless --console, or OGC_CONSOLE in
the environment, names another: a name or an address, with a port if not 4263.

It needs Python 3.8 or later and nothing else. It ends with 0 when everything sent is
in the console's menu, 1 when something was refused or could not be sent, and 2 when
it was used wrongly.
"""
from __future__ import annotations

import argparse
import http.client
import json
import os
import re
import socket
import sys
import time
from pathlib import Path

PORT = 4263
CONSOLE = "open-game-console.local"
PIECE = 8 * 1024 * 1024  # a file goes in pieces of this size
JUNK = re.compile(r"(^|/)(\.DS_Store|\._[^/]*|Thumbs\.db|desktop\.ini)$|(^|/)__MACOSX/", re.I)
TRIES = 10               # times in a row a piece may fail before it is given up


class Wrong(Exception):
    """Something to say to the person, and stop."""


def kept_file() -> Path:
    folder = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "open-game-console"
    return folder / "send.json"


def read_kept() -> dict:
    try:
        kept = json.loads(kept_file().read_text())
    except (OSError, ValueError):
        return {}
    return kept if isinstance(kept, dict) else {}


def write_kept(kept: dict) -> None:
    file = kept_file()
    file.parent.mkdir(parents=True, exist_ok=True)
    part = file.with_name(file.name + ".part")
    part.write_text(json.dumps(kept, indent=1) + "\n")
    part.chmod(0o600)
    os.replace(part, file)


def amount(size: float) -> str:
    for unit, most in (("GB", 1e9), ("MB", 1e6), ("KB", 1e3)):
        if size >= most:
            return f"{size / most:.1f} {unit}"
    return f"{int(size)} bytes"


class Console:
    """The console's receiver, at one address."""

    def __init__(self, where: str, token: str = "") -> None:
        host, _, port = where.rpartition(":") if re.search(r":\d+$", where) else (where, "", "")
        self.host, self.port, self.token = host.strip("[]"), int(port or PORT), token
        self.where = f"{self.host}:{self.port}"

    def ask(self, method: str, path: str, body=None, timeout: float = 30.0) -> tuple:
        """(status, what it said). Raises OSError when the console cannot be reached."""
        headers = {"X-Console-Computer": self.token} if self.token else {}
        data = None
        if method == "PUT":
            data, headers["Content-Type"] = body, "application/octet-stream"
        elif method == "POST":
            data, headers["Content-Type"] = json.dumps(body or {}).encode(), "application/json"
        link = http.client.HTTPConnection(self.host, self.port, timeout=timeout)
        try:
            link.request(method, path, body=data, headers=headers)
            answer = link.getresponse()
            text = answer.read()
        except http.client.HTTPException as error:
            raise OSError(str(error)) from error
        finally:
            link.close()
        try:
            said = json.loads(text)
        except ValueError:
            said = {}
        return answer.status, said if isinstance(said, dict) else {}

    def state(self) -> dict:
        status, said = self.ask("GET", "/api/state")
        if status != 200 or "console" not in said:
            raise Wrong(f"{self.where} answers, but not as an Open Game Console does.")
        return said


def trust(console: Console, name: str) -> str:
    """Asks the console for a code on its TV, and the person for what it shows.
    Returns the console's word for this computer."""
    status, asked = console.ask("POST", "/api/pair/start", {"name": name})
    if status != 200:
        raise Wrong(asked.get("error") or "The console would not show a code.")
    print(f"The console's TV shows a code for {name!r}.", file=sys.stderr)
    while True:
        try:
            code = re.sub(r"\D", "", input("Type the code on the TV: "))
        except (EOFError, KeyboardInterrupt):
            console.ask("POST", "/api/pair/stop", {"pairing": asked["pairing"]})
            raise Wrong("\nNo code was typed.")
        status, done = console.ask("POST", "/api/pair/finish", {"pairing": asked["pairing"], "code": code})
        if status == 200:
            return done["token"]
        words = done.get("error") or "The console did not take that code."
        if "tries left" not in words:
            raise Wrong(words)
        print(words, file=sys.stderr)


def gather(paths: list) -> list:
    """[(the name the console is told, the file)]: a folder's files keep their path
    from the folder's own name down, which is how the console knows a game's folder."""
    found = []
    for given in paths:
        path = Path(given).expanduser()
        if path.is_dir():
            top = path.resolve()
            for file in sorted(top.rglob("*")):
                if file.is_file():
                    found.append((f"{top.name}/{file.relative_to(top).as_posix()}", file))
        elif path.is_file():
            found.append((path.name, path))
        else:
            raise Wrong(f"{given}: there is no such file or folder.")
    found = [(name, file) for name, file in found if not JUNK.search(name)]
    names = [name.lower() for name, _file in found]
    twice = next((name for name in names if names.count(name) > 1), "")
    if twice:
        raise Wrong(f"{twice} is named twice. Send them one at a time.")
    return found


def show(words: str, last: list = [""]) -> None:
    """One line that is written over, on a terminal; plain lines, and only new ones, elsewhere."""
    if sys.stderr.isatty():
        sys.stderr.write("\r\033[K" + words[: max(20, os.get_terminal_size(2).columns - 1)])
        sys.stderr.flush()
    elif words != last[0]:
        print(words, file=sys.stderr)
    last[0] = words


def end_line() -> None:
    if sys.stderr.isatty():
        sys.stderr.write("\n")


def send(console: Console, found: list) -> str:
    """Sends the files as one batch, in pieces, going on from where the console says a
    file stands when a piece fails. Returns the batch."""
    files = [{"name": name, "size": file.stat().st_size} for name, file in found]
    mine = sorted((f["name"], f["size"]) for f in files)
    batch = None
    # A batch of these same files that stopped part-way is gone on with.
    for old in console.state().get("batches", []):
        if sorted((f["name"], f["size"]) for f in old["files"]) == mine:
            batch = old
            break
    if batch is None:
        status, batch = console.ask("POST", "/api/batches", {"files": files})
        if status != 200:
            raise Wrong(batch.get("error") or "The console would not take them.")
    by_name = dict(found)
    total = sum(f["size"] for f in batch["files"])
    have = {f["n"]: f["have"] for f in batch["files"]}
    started, sent_at_start, tries = time.monotonic(), sum(have.values()), 0
    for about in batch["files"]:
        n, size = about["n"], about["size"]
        with open(by_name[about["name"]], "rb") as handle:
            while have[n] < size:
                handle.seek(have[n])
                piece = handle.read(min(PIECE, size - have[n]))
                if not piece:
                    raise Wrong(f"{about['name']} is shorter than it was when this began.")
                try:
                    status, said = console.ask("PUT", f"/api/batches/{batch['batch']}/{n}?offset={have[n]}", piece, 120.0)
                except OSError:
                    tries += 1
                    if tries > TRIES:
                        raise Wrong("\nThe console cannot be reached. What arrived is kept: run this again to go on from there.")
                    show(f"Lost touch with the console. Trying again ({tries} of {TRIES}).")
                    time.sleep(min(tries, 8))
                    try:
                        status, where = console.ask("GET", f"/api/batches/{batch['batch']}")
                        if status == 200:
                            have.update({f["n"]: f["have"] for f in where["files"]})
                    except OSError:
                        pass
                    continue
                if status in (200, 409) and "have" in said:
                    have[n] = said["have"]
                    tries = 0 if status == 200 else tries
                elif status == 403:
                    raise Wrong("\nThe console no longer trusts this computer. Run this again for a new code.")
                else:
                    raise Wrong("\n" + (said.get("error") or f"The console refused {about['name']}."))
                sent = sum(have.values())
                speed = (sent - sent_at_start) / max(time.monotonic() - started, 0.001)
                left = f", {int((total - sent) / speed / 60) + 1} min left" if speed > 0 and sent < total else ""
                show(f"Sending {Path(about['name']).name}: {amount(sent)} of {amount(total)} "
                     f"({100 * sent // max(total, 1)}%), {amount(speed)} a second{left}")
    end_line()
    status, said = console.ask("POST", f"/api/batches/{batch['batch']}/done")
    if status != 200:
        raise Wrong(said.get("error") or "The console could not sort what arrived.")
    return batch["batch"]


def follow(console: Console, batch: str) -> bool:
    """Says what the console does with a batch until it has finished with it. True if
    everything in it is in the menu."""
    said = {}
    while True:
        try:
            state = console.state()
        except OSError:
            show("Lost touch with the console. Trying again.")
            time.sleep(2)
            continue
        if not state.get("paired"):
            raise Wrong("\nThe console no longer trusts this computer.")
        jobs = [job for job in state["jobs"] if job["batch"] == batch]
        for job in jobs:
            title = job["title"] or job["name"]
            if job["state"] == "working":
                parts = [job["step"], job["detail"]]
                if job["progress"] is not None:
                    parts.append(f"{round(job['progress'] * 100)}%")
                if job["overall"] is not None:
                    parts.append(f"{round(job['overall'] * 100)}% of the whole")
                show(f"{title}: " + ", ".join(part for part in parts if part))
            elif job["state"] in ("done", "failed") and said.get(job["id"]) != job["state"]:
                said[job["id"]] = job["state"]
                show("")
                print(f"{title}: in the console's menu." if job["state"] == "done" else f"{title}: {job['error']}")
            elif job["state"] == "waiting" and state.get("holding"):
                show("A game is on the TV. What was sent goes into the menu when it ends.")
        if all(job["state"] in ("done", "failed") for job in jobs):
            show("")
            return bool(jobs) and all(job["state"] == "done" for job in jobs)
        time.sleep(0.5)


def main() -> int:
    parser = argparse.ArgumentParser(description="Send games to an Open Game Console on this network.")
    parser.add_argument("games", nargs="*", metavar="GAME", help="a ROM, a GOG installer, a game's folder or a zip")
    parser.add_argument("--console", default=os.environ.get("OGC_CONSOLE", ""),
                        help=f"the console's name or address (default: the last one used, else {CONSOLE})")
    parser.add_argument("--name", default="", help="what the console calls this computer (default: its own name)")
    parser.add_argument("--list", action="store_true", help="list the games on the console")
    parser.add_argument("--forget", action="store_true", help="the console no longer trusts this computer")
    args = parser.parse_args()
    if not (args.games or args.list or args.forget):
        parser.print_usage(sys.stderr)
        return 2
    kept = read_kept()
    where = args.console or kept.get("last") or CONSOLE
    try:
        found = gather(args.games)
        console = Console(where)
        consoles = kept.setdefault("consoles", {})
        console.token = (consoles.get(console.where) or {}).get("token", "")
        try:
            state = console.state()
        except OSError as error:
            raise Wrong(f"No console answers at {console.where} ({error}). Is it on, and on this network? "
                        "Its menu has the address: Menu, then Send from a computer.")
        if args.forget:
            if state.get("paired"):
                console.ask("POST", "/api/unpair")
            consoles.pop(console.where, None)
            write_kept(kept)
            print(f"{state['console']['name']} no longer trusts this computer.")
            return 0
        if not state.get("paired"):
            name = args.name or socket.gethostname().split(".")[0] or "A computer"
            console.token = trust(console, name)
            consoles[console.where] = {"token": console.token, "name": state["console"]["name"]}
            state = console.state()
        kept["last"] = console.where
        write_kept(kept)
        if args.list:
            for game in state["games"]:
                print("\t".join((game["title"], game["from"], "sent from " + game["by"] if game["sent"] else "")).rstrip())
        if not found:
            return 0
        print(f"To {state['console']['name']}: {len(found)} file{'s' if len(found) != 1 else ''}, "
              f"{amount(sum(file.stat().st_size for _name, file in found))}", file=sys.stderr)
        return 0 if follow(console, send(console, found)) else 1
    except Wrong as wrong:
        print(str(wrong), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nStopped. What arrived is kept: run this again to go on from there.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
