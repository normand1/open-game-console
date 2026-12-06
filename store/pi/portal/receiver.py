#!/usr/bin/env python3
"""The console's receiver for games sent from a computer: a page for the computer's
browser, and the calls that page makes (portal.py does the work). session.py starts it
with the console and it stays up through menus and games alike, on a port of its own,
so a computer can send whenever the console is on.

    GET  /                        the page (page/index.html), its fonts and its icon
    GET  /api/state               what the page shows: the console; and, for a computer
                                  that is trusted, what is arriving, the things being
                                  put in, and the games in the menu
    GET  /covers/<entry>          a game's picture
    POST /api/pair/start          {"name"} -> {"pairing", "seconds"}: the TV shows a code
    POST /api/pair/finish         {"pairing", "code"} -> {"token", "computer"}
    POST /api/pair/stop           {"pairing"}
  For a trusted computer (its token in the header X-Console-Computer):
    POST /api/batches             {"files": [{"name", "size"}]} -> the batch
    GET  /api/batches/<id>        the batch: how much of each file has arrived
    PUT  /api/batches/<id>/<n>?offset=N   the next piece of file n, as its body
    POST /api/batches/<id>/done   every file is in: sort the batch and put it in
    POST /api/batches/<id>/cancel
    POST /api/remove              {"entry"}: a game sent from a computer
    POST /api/jobs/again          {"job"}: try once more what could not be done
    POST /api/jobs/dismiss        {"job"} or {}: finished things leave the page
    POST /api/unpair              this computer is forgotten

A call that cannot be done answers 400 with {"error": words for the screen}; one from
a computer that is not trusted, 403 with "unpaired": true; a piece sent for the wrong
place in its file, 409 with "have": where the file stands.

Every POST must be sent as application/json, and the token is a header of the page's
own: a browser will not send either to another site's address without asking first, and
this server never says yes, so a web page the computer happens to visit cannot send to
the console. A request must also name the console by an address of the home network
(its number, its .local name): a site that points a name of its own at the console is
refused.

What it reads from the environment:

    STORE_HOME         the store's folder                             ~/store
    GAMES_DIR          the menu's games folder                        ~/games
    CONSOLE_STATE_DIR  where the console keeps who it trusts          ~/.config/console
    PORTAL_PORT        the port                                       4263
    PORTAL_SETUP       a program run in place of ../setup-portal.sh, with the kind
                       of game to make ready ("roms", "gog"): for tests
    PORTAL_CODE        the code the TV shows, the same each time: for tests
    PORTAL_WITH        the process to end with (session.py's): gone, this ends too
    CONSOLE_NAME       the console's name on the page                 this machine's
"""
from __future__ import annotations

import json
import os
import re
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable, Optional

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from portal import Conflict, Portal, Refused  # noqa: E402

PORT = 4263  # G-A-M-E on a phone's keys: not one home servers and dev tools take
SERVICE = "_ogconsole._tcp"  # what a computer on the network finds consoles by
MAX_BODY = 1024 * 1024
DRAIN_MOST = 64 * 1024 * 1024  # of a refused piece, read and dropped so its answer is heard
FONTS = ("/jersey10.ttf", "/jersey25.ttf")
KINDS = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}
UNPAIRED = "This computer has not typed the TV's code yet."
# The longest fetching the programs for a kind of game may take: RetroArch is 230 MB.
SETUP_LONGEST = 1800
LOCAL_NAME = re.compile(r"^[A-Za-z0-9-]+(\.local)?\.?$")
NUMBERS = re.compile(r"^(\d{1,3}\.){3}\d{1,3}$|^\[[0-9A-Fa-f:.%]+\]$")


def on_home_network(host: str) -> bool:
    """Whether a request named the console by an address of the home network: its
    number, or a name with no dots but .local's."""
    name = host.rsplit(":", 1)[0] if not host.endswith("]") else host
    return bool(NUMBERS.match(name) or LOCAL_NAME.match(name))


def themed(page: bytes) -> bytes:
    """The page in the console's colours (the menu's Theme screen keeps them in
    theme.json), as the store's own page is themed (../backend/web.py)."""
    folder = Path(os.environ.get("CONSOLE_STATE_DIR") or Path.home() / ".config/console")
    try:
        colours = json.loads((folder / "theme.json").read_text())["colours"]
    except (OSError, ValueError, KeyError, TypeError):
        return page
    if not isinstance(colours, dict):
        return page
    good = {name: value for name, value in colours.items()
            if isinstance(name, str) and re.fullmatch(r"[a-z-]{1,20}", name)
            and isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value)}
    if not good:
        return page
    style = " ".join(f"--{name}: {value};" for name, value in good.items())
    return page.decode("utf-8").replace("</head>", f'<style id="theme">:root {{ {style} }}</style>\n</head>', 1).encode("utf-8")


class QuietServer(ThreadingHTTPServer):
    """A computer that sleeps, or closes its window, drops its connection: nothing went
    wrong, so no traceback in the log for it."""

    def handle_error(self, request, client_address) -> None:
        if isinstance(sys.exc_info()[1], (ConnectionResetError, BrokenPipeError, TimeoutError)):
            return
        super().handle_error(request, client_address)


class BothServer(QuietServer):
    """The same, answering on both kinds of address with one socket. A console's name
    gives a computer its IPv6 address as well as its IPv4 one (open-game-console.local
    did, on a Pi 5 on 5 Dec 2026), and a browser that tried only the first found nobody
    listening there."""
    address_family = socket.AF_INET6

    def server_bind(self) -> None:
        self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
        super().server_bind()


def caller(address: str) -> str:
    """A computer's address as it is written: one that came by IPv4 arrives on that
    socket as "::ffff:192.168.1.8"."""
    return address[len("::ffff:"):] if address.startswith("::ffff:") and "." in address else address


def serve(portal: Portal, page: Path, port: int, log: Callable[[str], None]) -> ThreadingHTTPServer:
    """Start answering on `port` (0 picks a free one). Returns the server."""

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "console-portal"
        timeout = 120  # a computer that stops mid-piece is let go of

        def log_message(self, *_args) -> None:  # the state is asked for every second
            pass

        def _send(self, status: int, body: bytes, kind: str, keep: bool = False) -> None:
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "max-age=86400" if keep else "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: int, data: dict) -> None:
            self._send(status, json.dumps(data).encode("utf-8"), "application/json")

        def _refuse_stranger(self) -> bool:
            if on_home_network(self.headers.get("Host") or ""):
                return False
            self.close_connection = True
            self._json(403, {"error": "Open the console by its own address on the home network."})
            return True

        def _who(self) -> Optional[dict]:
            return portal.computer(self.headers.get("X-Console-Computer"))

        def _guarded(self) -> Optional[dict]:
            who = self._who()
            if who is None:
                self._json(403, {"error": UNPAIRED, "unpaired": True})
            return who

        def _pass_over(self, left: int) -> None:
            """What is left unread of a piece that was refused: read and dropped, so
            that the computer hears why. Past DRAIN_MOST the connection is closed
            instead."""
            if left > DRAIN_MOST:
                self.close_connection = True
                return
            while left > 0:
                piece = self.rfile.read(min(256 * 1024, left))
                if not piece:
                    self.close_connection = True
                    return
                left -= len(piece)

        def _path(self) -> tuple[str, dict]:
            path, _, query = self.path.partition("?")
            return path, urllib.parse.parse_qs(query, keep_blank_values=True)

        def do_GET(self) -> None:
            if self._refuse_stranger():
                return
            path, _asked = self._path()
            if path in ("/", "/index.html"):
                try:
                    self._send(200, themed(page.read_bytes()), "text/html; charset=utf-8")
                except OSError:
                    self._send(500, b"the page is missing", "text/plain")
            elif path in FONTS or path == "/icon.png":
                try:
                    self._send(200, (page.parent / path[1:]).read_bytes(),
                               "image/png" if path.endswith(".png") else "font/ttf", keep=True)
                except OSError:
                    self._send(404, b"", "text/plain")
            elif path == "/send.py":
                # The sender for a terminal, from the console it will talk to: the two
                # are then of one version.
                try:
                    self._send(200, (page.parent.parent / "send.py").read_bytes(), "text/x-python; charset=utf-8")
                except OSError:
                    self._send(404, b"", "text/plain")
            elif path == "/api/state":
                self._json(200, portal.state(self._who()))
            elif path.startswith("/api/batches/"):
                who = self._guarded()
                if who is None:
                    return
                try:
                    self._json(200, portal.batch_get(who, path[len("/api/batches/"):]))
                except Refused as error:
                    self._json(400, {"error": str(error)})
            elif path.startswith("/covers/"):
                file = portal.cover(urllib.parse.unquote(path[len("/covers/"):]))
                if file is None:
                    self._send(404, b"", "text/plain")
                else:
                    self._send(200, file.read_bytes(), KINDS.get(file.suffix.lower(), "application/octet-stream"))
            else:
                self._send(404, b"", "text/plain")

        def do_PUT(self) -> None:
            path, asked = self._path()
            found = re.fullmatch(r"/api/batches/([0-9a-f]{1,32})/(\d{1,6})", path)
            try:
                length = int(self.headers.get("Content-Length") or -1)
                offset = int((asked.get("offset") or ["0"])[0])
            except ValueError:
                length = offset = -1
            if length < 0:
                self.close_connection = True
                self._json(400, {"error": "Send a piece of a file, with its length."})
                return
            taken = 0

            def read(most: int) -> bytes:
                nonlocal taken
                piece = self.rfile.read(most)
                taken += len(piece)
                return piece

            def refuse(status: int, data: dict) -> None:
                self._pass_over(length - taken)
                self._json(status, data)

            if not on_home_network(self.headers.get("Host") or ""):
                self.close_connection = True
                self._json(403, {"error": "Open the console by its own address on the home network."})
                return
            if found is None or offset < 0:
                refuse(400, {"error": "Send a piece of a file, with its place in it."})
                return
            who = self._who()
            if who is None:
                refuse(403, {"error": UNPAIRED, "unpaired": True})
                return
            try:
                self._json(200, portal.batch_write(who, found[1], int(found[2]), offset, read, length))
            except Conflict as conflict:
                refuse(409, {"error": str(conflict), "have": conflict.have})
            except Refused as error:
                refuse(400, {"error": str(error)})
            except OSError as error:
                log(f"{path}: {error!r}")
                refuse(500, {"error": "The console could not write it to its card."})

        def do_POST(self) -> None:
            if self._refuse_stranger():
                return
            path, _asked = self._path()
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            kind = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if kind != "application/json" or not 0 <= length <= MAX_BODY:
                self.close_connection = True
                self._json(400, {"error": "Send JSON."})
                return
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except ValueError:
                body = None
            if not isinstance(body, dict):
                self._json(400, {"error": "Send a JSON object."})
                return
            address = caller(self.client_address[0])
            try:
                if path == "/api/pair/start":
                    self._json(200, portal.pair_start(body.get("name"), address))
                elif path == "/api/pair/finish":
                    self._json(200, portal.pair_finish(body.get("pairing"), body.get("code"), address))
                elif path == "/api/pair/stop":
                    portal.pair_stop(body.get("pairing"))
                    self._json(200, {"ok": True})
                else:
                    who = self._guarded()
                    if who is not None:
                        self._json(200, self._do(who, path, body))
            except Refused as error:
                self._json(400, {"error": str(error)})
            except KeyError:
                self._send(404, b"", "text/plain")
            except Exception as error:  # say so on the computer, and keep serving
                log(f"{path}: unexpected {error!r}")
                self._json(500, {"error": "The console hit a problem. See its log."})

        def _do(self, who: dict, path: str, body: dict) -> dict:
            batch = re.fullmatch(r"/api/batches/([0-9a-f]{1,32})/(done|cancel)", path)
            if path == "/api/batches":
                return portal.batch_new(who, body.get("files"))
            if batch is not None and batch[2] == "done":
                return dict(portal.batch_done(who, batch[1]), ok=True)
            if batch is not None:
                portal.batch_cancel(who, batch[1])
            elif path == "/api/remove":
                portal.remove(who, body.get("entry"))
            elif path == "/api/jobs/again":
                portal.again(who, body.get("job"))
            elif path == "/api/jobs/dismiss":
                portal.dismiss(who, body.get("job"))
            elif path == "/api/unpair":
                portal.forget(who)
            else:
                raise KeyError(path)
            return {"ok": True}

    try:
        server = BothServer(("::", port), Handler)
    except OSError:  # a console with IPv6 turned off in its kernel
        server = QuietServer(("0.0.0.0", port), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


class Progress:
    """How far a set-up script has got, read from the lines it prints: what Get Games'
    own set-up scripts say for a phone that turns a source on, which
    ../setup-portal.sh says too.

        @shares 4 55 35 6          what part of the whole wait each stage is likely to
                                   be, in hundredths
        @progress 2 4 WORDS        stage 2 of 4 begins, and what it is
        dlstatus:N:PERCENT:WORDS   apt, as it downloads (APT::Status-Fd)
        pmstatus:PACKAGE:PERCENT:WORDS   apt, as it installs
        Get:3 http://... retroarch-assets all 1.20.0 [108 MB]   apt's own, naming a
                                   package as it is fetched, with its size

    read() takes a line, and says whether it was about progress alone. shown() is what
    the screens are told: the stage in words, the thing in hand ("retroarch-assets
    (108 MB), file 3 of 70, 1min 5s left"), how far the stage is and how far the whole
    is, each from 0 to 1. A stage that does not say how far it is has None. In the whole
    each stage counts for its share, or the same as the others when the script gave no
    shares, or not one for each stage."""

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
        first = line.split(" ", 1)[0]
        if first == "@shares":
            try:
                shares = [float(share) for share in line.split()[1:]]
            except ValueError:
                return True
            if shares and all(share > 0 for share in shares):
                self._shares = shares
            return True
        if first == "@progress":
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

    def shown(self) -> Optional[tuple]:
        """(words, detail, how far the stage is, how far the whole is), or None before
        the script has named a stage."""
        if not self.stage:
            return None
        shares = self._shares if len(self._shares) == self.stages else [1.0] * self.stages
        overall = (sum(shares[:self.stage - 1]) + shares[self.stage - 1] * (self.part or 0.0)) / sum(shares)
        return (self.words, self.detail[:120], None if self.part is None else round(self.part, 3),
                round(min(overall, 1.0), 3))


def run_setup(script: Path, kind: str, home: Path, log: Callable[[str], None],
              report: Callable[..., None] = lambda *said: None) -> str:
    """Fetches the programs a kind of game needs ("roms": RetroArch and its cores,
    "gog": DOSBox, ScummVM and innoextract), with ../setup-portal.sh, as a console's
    owner can by hand. `report` is told how far it is (Progress). Returns "" if it
    worked, else words for the computer's screen."""
    stand_in = os.environ.get("PORTAL_SETUP")
    command = [stand_in, kind] if stand_in else ["sh", str(script), kind]
    progress = Progress()
    said: list[str] = []
    try:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                   errors="replace", stdin=subprocess.DEVNULL,
                                   env=dict(os.environ, STORE_HOME=str(home), PORTAL="1"))
    except OSError as error:
        log(f"{script.name} {kind}: {error}")
        return "The console could not start fetching its programs. See its log."
    late = threading.Timer(SETUP_LONGEST, process.kill)
    late.start()
    try:
        for line in process.stdout:
            line = line.rstrip()
            if not progress.read(line):
                if line:
                    said.append(line)
                continue
            shown = progress.shown()
            if shown:
                report(*shown)
        code = process.wait()
    finally:
        took_too_long = not late.is_alive()
        late.cancel()
        process.stdout.close()
    for line in said[-(6 if code == 0 else 30):]:
        log(f"{script.name} {kind}: {line}")
    if code != 0 and took_too_long:
        log(f"{script.name} {kind}: still going after {SETUP_LONGEST} s, and stopped")
        return "Fetching its programs took too long. Check the console's network, and try again."
    if code != 0:
        log(f"{script.name} {kind}: ended with {code}")
        return ("The console could not fetch the programs it needs. Check that it is on the internet, "
                "and try again.")
    return ""


def announce(name: str, port: int, version: str, log: Callable[[str], None]) -> object:
    """Tells the home network a console is here (DNS-SD, through the system's Avahi),
    so a computer finds it without its address. Returns what must be kept for as long
    as that should last, or None where there is no Avahi to ask."""
    try:
        import dbus  # Raspberry Pi OS has it; a computer trying this out may not

        bus = dbus.SystemBus()
        avahi = dbus.Interface(bus.get_object("org.freedesktop.Avahi", "/"), "org.freedesktop.Avahi.Server")
        group = dbus.Interface(bus.get_object("org.freedesktop.Avahi", avahi.EntryGroupNew()),
                               "org.freedesktop.Avahi.EntryGroup")
        words = dbus.Array([dbus.ByteArray(f"version={version}".encode())], signature="ay")
        # Every interface and protocol (-1, -1), no flags, this machine's own name and domain.
        group.AddService(dbus.Int32(-1), dbus.Int32(-1), dbus.UInt32(0), name, SERVICE, "", "",
                         dbus.UInt16(port), words)
        group.Commit()
        log(f"announced on the network as {name!r} ({SERVICE})")
        return bus, group
    except Exception as error:  # no Avahi, no D-Bus: a computer is given the address instead
        log(f"not announced on the network: {error!r}")
        return None


def main() -> int:
    home = Path(os.environ.get("STORE_HOME") or Path.home() / "store")
    games_dir = Path(os.environ.get("GAMES_DIR") or Path.home() / "games")
    state_dir = Path(os.environ.get("CONSOLE_STATE_DIR") or Path.home() / ".config/console")
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp")
    port = int(os.environ.get("PORTAL_PORT") or PORT)
    (home / "logs").mkdir(parents=True, exist_ok=True)
    log_file = open(home / "logs" / "portal.log", "a", encoding="utf-8")
    log_lock = threading.Lock()

    def log(message: str) -> None:
        line = f"[portal {time.strftime('%Y-%m-%d %H:%M:%S')}] {message}"
        with log_lock:
            print(line, flush=True)
            log_file.write(line + "\n")
            log_file.flush()

    try:
        version = (Path.home() / "console" / "VERSION").read_text().strip()
    except OSError:
        version = ""
    name = os.environ.get("CONSOLE_NAME") or socket.gethostname().split(".")[0] or "open game console"

    def make_gog() -> object:
        sys.path.insert(0, str(HERE.parent / "backend"))
        import gog
        import hardware
        return gog.Gog(home=home, games_dir=games_dir, log=log, hardware=hardware.detect())

    portal = Portal(home=home, games_dir=games_dir, state_dir=state_dir, runtime=runtime, log=log,
                    console=name, version=version, port=port, make_gog=make_gog,
                    setup=lambda kind, report: run_setup(HERE.parent / "setup-portal.sh", kind, home, log, report),
                    code=os.environ.get("PORTAL_CODE", ""))
    try:
        server = serve(portal, HERE / "page" / "index.html", port, log)
    except OSError as error:
        log(f"port {port}: {error}")
        return 1
    portal.port = server.server_address[1]
    portal.open()
    log(f"listening on port {portal.port}")
    kept = announce(name, portal.port, version, log)

    leave = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: leave.set())
    signal.signal(signal.SIGINT, lambda *_: leave.set())
    with_process = int(os.environ.get("PORTAL_WITH") or 0)
    while not leave.wait(1.0):
        if with_process:
            try:
                os.kill(with_process, 0)
            except ProcessLookupError:
                log("the console's session has gone: closing")
                break
            except PermissionError:
                pass
    portal.close()
    server.shutdown()
    server.server_close()
    del kept
    log("closed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
