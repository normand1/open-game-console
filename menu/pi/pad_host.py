#!/usr/bin/env python3
"""A gamepad for phones, served by the console while a game with no page of its own runs.

session.py starts this for a game whose game.json gives an "input" without "phones" in
it. It has port 8080 for as long as the game runs:

    /           the gamepad page (pad/index.html)
    /gamepad    a WebSocket that carries each press

Each phone gets a seat, and each seat a virtual controller (vpad.py) that the game
reads like one on a cable. There are four seats.

A game played with a mouse ("mouse" in its game.json's "input") gets a touchpad as
well as the gamepad: the same page, told so as the phone joins ("mouse": true), which
a phone switches between. Its touchpads move one virtual mouse (vpad.Mouse) between
them, press its buttons, and press keys a phone's own keyboard has not (F1, Esc, the
arrows) on the keyboard typing uses. Which it opens on is the game's: the touchpad
when its "input" names "mouse" before "pad" ("start" in the welcome).

A game may have custom gamepads too: layouts made for it, one JSON file each in
gamepads/ (custom_gamepads.py has their form). session.py hands this the game's, and each
phone is sent them as it joins ("layouts"); the page offers them beside the standard
gamepad, and remembers the one chosen. Their buttons send what the gamepad's do ("d"
and "u") or hold keys ("kd" and "ku", any key in vpad.KEYS). A phone that reloads or drops gets
its own seat back: its page keeps a token. The page's Home button, held for a second,
asks session.py to end the game (home_asked).

Its TV key opens a menu for the TV itself, as the menu's remote has: the volume, the
console brought to the screen, the TV on and off, two settings. tv_remote.command does
each, one at a time on a thread of its own (it may wait for a TV to wake), and the
phone that pressed is sent what came of it.

Its Remap key lets players make any of the gamepad's buttons press a key of a keyboard
or a button of a mouse instead, for a game that wants one the gamepad has not. The
remaps are the game's, for every phone, and kept for its next start (remaps_file:
{"game id": {"a": "key:space", "x": "mouse:left"}}). A remapped button presses its key
on the keyboard typing uses, or its button on the mouse a touchpad moves, made when
first needed; the game's own keys (its game.json "keys") are what "as it was" means.

HTTP and the WebSocket handshake are done here with Python's standard library, as
launcher/pad_server.gd does them for the menu. A stray "GET /" or a half-made request
is answered or dropped, and never an error in the log.

The page carries no rules. It sends what is pressed and let go, and shows what it is
told:

    phone -> console   {"t": "hello", "token": "..."}      once, as it connects
                       {"t": "d", "b": "a"}                a button down
                       {"t": "u", "b": "a"}                and up
                       {"t": "ping"}
                       {"t": "typing"}                     its keyboard opened: get one ready
                       {"t": "type", "text": "Ann"}        text typed on the phone's keyboard
                       {"t": "key", "k": "backspace", "n": 2}   backspace, enter, esc or tab
                       {"t": "kd", "k": "f1"}  {"t": "ku", "k": "f1"}   a key down and up (vpad.KEYS)
                       {"t": "mm", "x": 12, "y": -3}       the mouse moved, in its own steps
                       {"t": "md", "b": "left"}  {"t": "mu", "b": "left"}   a mouse button, or "right"
                       {"t": "mw", "n": 1}                 the mouse's wheel, notches up (or down)
                       {"t": "tv", "do": "volume-up"}      the TV menu (tv_remote.ACTIONS);
                       {"t": "tv", "do": "set", "arg": "wake_with_phones=on"}   and its settings
                       {"t": "remap", "b": "a", "to": "key:space"}   a button remapped ("": as it was)
                       {"t": "remap-reset"}                every button as it was
    console -> phone   {"t": "welcome", "seat": 1, "title": "...", "token": "...", "pad": true,
                        "mouse": false, "touchpad": false, "start": "gamepad", "game": "ID",
                        "layouts": [...], "keys": {...}, "remaps": {...}}
                       ("pad": a controller was made for it; "touchpad": the mouse was;
                        "start": "touchpad" or "gamepad", the one to show first; "game":
                        the game's id; "layouts": its custom gamepads, as custom_gamepads.py
                        checked them; "keys": its game.json keys; "remaps": its remaps)
                       {"t": "remaps", "map": {...}}       to every phone, when they change
                       {"t": "full"}                       all four seats are taken
                       {"t": "ending"}                     Home was held: the game is closing
                       {"t": "bye"}                        the game has ended
                       {"t": "tv", "do": "...", "ok": true, "say": "..."}   what a TV press did
                        (status adds "volume", "settings" and "power")
                       {"t": "pong"}

    python3 pad_host.py [--port=8080] [--fake] [--mouse] [--layout=gamepads/NAME.json ...]
                                          try the page without a game, with layouts to try
                                          (--fake: and a stand-in TV; --remaps=FILE keeps
                                          the remaps there, for the game "trying-a-layout")
"""
import base64
import collections
import hashlib
import json
import os
import re
import secrets
import selectors
import socket
import sys
import threading
import time
from pathlib import Path
from typing import Callable, Optional

import tv_remote

HERE = Path(__file__).resolve().parent
PORT = 8080
SOCKET_PATH = "/gamepad"  # not "/remote" (the menu's) nor "/pad" (Wizard Siege's)
SEATS = 4
HOME_HOLD = 1.0  # seconds Home must be held to end the game
QUIET = 6.0  # a phone not heard from for this long has dropped: its buttons are let go
FREED = 30.0  # a seat whose phone has been gone this long may go to a new phone
HALF_MADE = 10.0  # how long a request may take to arrive whole
LONGEST_REQUEST = 8 * 1024
LONGEST_MESSAGE = 4 * 1024
WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
# CONSOLE_PAD_TRACE=1 logs each press with the clock's time, for measuring how long a
# press takes to reach a game (dev/padprobe logs its end the same way).
TRACE = bool(os.environ.get("CONSOLE_PAD_TRACE"))
# Buttons a phone may press on its controller. "home" is not one: it is the way out.
BUTTONS = ("a", "b", "x", "y", "lb", "rb", "start", "select", "dup", "ddown", "dleft", "dright")
# Typing from a phone: the keys it may press on their own, the most characters (or
# presses) a message carries, and how long a new keyboard is given to be found.
TYPED_KEYS = ("backspace", "enter", "esc", "tab")
TYPED_MOST = 200
TYPIST_SETTLE = 0.6
# Keys the touchpad's keyboard holds down and lets go (a custom gamepad may hold any key
# the virtual keyboard has: vpad.KEYS).
HELD_KEYS = TYPED_KEYS + ("space", "up", "down", "left", "right", "ctrl", "alt", "shift", "home", "end",
                          "pageup", "pagedown", "insert", "delete") + tuple(f"f{n}" for n in range(1, 13))
MOUSE_BUTTONS = ("left", "right", "middle")
TV_WAITING_MOST = 3  # TV presses that may wait while one is done
TV_MORE = ("volume", "settings", "power")  # what a TV press's answer may carry besides its words


def remap_target(value: object) -> bool:
    """Whether a remap may press this: "key:NAME" (a key of vpad.KEYS) or "mouse:left",
    "mouse:right" or "mouse:middle"."""
    if not isinstance(value, str):
        return False
    kind, _, name = value.partition(":")
    return (kind == "key" and _known_key(name)) or (kind == "mouse" and name in MOUSE_BUTTONS)


def load_remaps(path: Optional[Path], game: str) -> dict:
    """A game's remaps, as kept: only buttons and targets that are still good."""
    if path is None or not game:
        return {}
    try:
        kept = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    mine = kept.get(game) if isinstance(kept, dict) else None
    return {b: to for b, to in mine.items() if b in BUTTONS and remap_target(to)} if isinstance(mine, dict) else {}


def save_remaps(path: Path, game: str, remaps: dict) -> None:
    """Keeps a game's remaps beside every other game's, written whole."""
    try:
        kept = json.loads(path.read_text())
    except (OSError, ValueError):
        kept = {}
    if not isinstance(kept, dict):
        kept = {}
    if remaps:
        kept[game] = remaps
    else:
        kept.pop(game, None)
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    part.write_text(json.dumps(kept, indent=1, sort_keys=True) + "\n")
    os.replace(part, path)
MOVE_MOST = 2000  # the most the mouse moves in one message, each way


def _files() -> dict[str, tuple[str, bytes, bool]]:
    """What the page is made of: path -> (type, bytes, whether a phone may keep it)."""
    fonts = HERE / "launcher" / "fonts"
    found = {}
    for path, file, kind, keep in (
            ("/", HERE / "pad" / "index.html", "text/html; charset=utf-8", False),
            ("/jersey10.ttf", fonts / "Jersey10-Regular.ttf", "font/ttf", True),
            ("/jersey25.ttf", fonts / "Jersey25-Regular.ttf", "font/ttf", True),
            ("/icon.png", HERE / "launcher" / "art" / "icon.png", "image/png", True)):
        try:
            found[path] = (kind, themed(file.read_bytes()) if path == "/" else file.read_bytes(), keep)
        except OSError:
            pass
    return found


def themed(page: bytes, bar: str = "field") -> bytes:
    """The page in the console's colours, over its own: the ones the menu's Theme screen
    keeps in theme.json (launcher/theme.gd), as CSS variables in a style before </head>,
    and its theme-color (the browser's bar) the one named `bar`. remote.gd themes the
    menu's own page the same way. The page as it is when there is no theme."""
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
    text = page.decode("utf-8")
    style = " ".join(f"--{name}: {value};" for name, value in good.items())
    text = text.replace("</head>", f'<style id="theme">:root {{ {style} }}</style>\n</head>', 1)
    if bar in good:
        text = re.sub(r'(<meta name="theme-color" content=")#[0-9a-fA-F]{6}', rf"\g<1>{good[bar]}", text, count=1)
    return text.encode("utf-8")


class _Phone:
    """One connection: a request being read, then perhaps a WebSocket."""

    def __init__(self, sock: socket.socket) -> None:
        self.sock = sock
        self.inbox = b""
        self.outbox = b""
        self.is_socket = False  # True once the WebSocket handshake is done
        self.closing = False  # close once the outbox is sent
        self.parts = b""  # a message arriving in pieces
        self.seat: Optional["_Seat"] = None
        self.heard = time.monotonic()


class _Seat:
    def __init__(self, number: int, token: str, pad: object) -> None:
        self.number = number
        self.token = token
        self.pad = pad  # None when a controller could not be made
        self.phone: Optional[_Phone] = None
        self.held: set[str] = set()
        self.clicks: set[str] = set()  # mouse buttons it holds
        self.keys: set[str] = set()  # keys it holds (HELD_KEYS)
        self.home_since = 0.0  # when Home went down, 0 while it is up
        self.gone_at = 0.0  # when its phone dropped, 0 while it is there


class PadHost:
    """The page and its socket, run on a thread of their own from start() to stop()."""

    def __init__(self, title: str, make_pad: Optional[Callable[[], object]] = None,
                 port: int = PORT, log: Callable[[str], None] = print, keys: Optional[dict] = None,
                 make_typist: Optional[Callable[[], object]] = None, mouse: bool = False,
                 make_mouse: Optional[Callable[[], object]] = None, touchpad_first: bool = True,
                 game: str = "", layouts: Optional[list] = None,
                 tv: Callable[..., dict] = tv_remote.command, remaps_file: Optional[Path] = None) -> None:
        self.title = title
        # The game's id (its folder in ~/games) and its custom gamepads (custom_gamepads.py).
        self.game = game
        self.layouts = list(layouts or [])
        # A game played with a mouse: phones get a touchpad, and move one mouse between
        # them (vpad.Mouse unless a test says), made as the host starts so the system
        # has found it before the first touch.
        self.mouse = mouse
        self.touchpad_first = touchpad_first
        self._make_mouse = make_mouse
        self._mouse: object = None
        self._mouse_failed = False
        # The game's remapped buttons ({"a": "key:space"}), kept in remaps_file.
        self.remaps_file = remaps_file
        self.remaps = load_remaps(remaps_file, game)
        # A keyboard of its own for text typed on a phone (a name a game asks for), made
        # when a phone first opens its keyboard: vpad.Keyboard unless a test says.
        self._make_typist = make_typist
        self._typist: object = None
        self._typist_at = 0.0
        self._typist_failed = False
        # A game that reads only a keyboard: each phone's buttons press these keys
        # (vpad.KeyPad), from its game.json's "keys". make_pad then makes the keyboard.
        self.keys = keys or {}
        self.port = port
        self.home_hold = HOME_HOLD
        self._make_pad = make_pad
        self._log = log
        self._files = _files()
        self._seats: list[_Seat] = []
        self._phones: dict[socket.socket, _Phone] = {}
        self._selector = selectors.DefaultSelector()
        self._server: Optional[socket.socket] = None
        self._wake_read, self._wake_write = socket.socketpair()
        self._stopping = threading.Event()
        self._listening = threading.Event()
        self._home = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._pad_failed = False
        # The TV menu's presses: done by `tv` on a thread of their own, one at a time,
        # and handed back to the loop, which sends each answer (_tv_answers).
        self._tv = tv
        self._tv_lock = threading.Lock()
        self._tv_waiting: collections.deque = collections.deque()  # (phone, action)
        self._tv_done: collections.deque = collections.deque()  # (phone, action, result)
        self._tv_busy = False

    # ------------------------------------------------------------ for session.py

    def start(self) -> None:
        if self.layouts:
            # Made now, so a layout's first press is not lost while the system finds it.
            self._get_typist("a keyboard for the game's custom gamepads")
        if self.remaps:
            self._log(f"phone gamepad: buttons remapped for {self.game}: "
                      + ", ".join(f"{b} to {to}" for b, to in sorted(self.remaps.items())))
            self._ready_for(self.remaps)
        if self.mouse and self._get_mouse() is None:
            self._log("phone gamepad: no mouse, so no touchpad. Phones can still end the game with Home.")
        self._thread = threading.Thread(target=self._run, name="pad-host", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Tells the phones the game has ended, and gives the port back."""
        self._stopping.set()
        try:
            self._wake_write.send(b"x")
        except OSError:
            pass
        if self._thread is not None:
            self._thread.join(timeout=3)
            self._thread = None

    def home_asked(self) -> bool:
        """True once a phone has held Home long enough to end the game."""
        return self._home.is_set()

    def wait_listening(self, seconds: float) -> bool:
        """Waits until the port is open. False if it still is not after `seconds`."""
        return self._listening.wait(seconds)

    def phones(self) -> int:
        return sum(1 for seat in self._seats if seat.phone is not None)

    # ------------------------------------------------------------------ the loop

    def _run(self) -> None:
        try:
            self._serve()
        except Exception as error:  # a fault here must not take the game's session down
            self._log(f"phone gamepad: stopped by {type(error).__name__}: {error}")
        finally:
            self._shut()

    def _open(self) -> bool:
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        # The menu had this port a moment ago: without this its old connections can
        # keep the port from being taken again for a minute.
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            server.bind(("", self.port))
            server.listen(16)
        except OSError:
            server.close()
            return False
        server.setblocking(False)
        self.port = server.getsockname()[1]
        self._server = server
        self._selector.register(server, selectors.EVENT_READ)
        return True

    def _serve(self) -> None:
        self._selector.register(self._wake_read, selectors.EVENT_READ)
        tried = 0
        while not self._open():
            tried += 1
            if tried == 20:
                self._log(f"phone gamepad: port {self.port} is in use. Still trying.")
            if self._stopping.wait(0.25):
                return
        self._listening.set()
        self._log(f"phone gamepad: serving on port {self.port}")

        while not self._stopping.is_set():
            homing = any(seat.home_since for seat in self._seats)
            for key, events in self._selector.select(0.05 if homing else 0.5):
                if key.fileobj is self._server:
                    self._accept()
                elif key.fileobj is self._wake_read:
                    try:
                        self._wake_read.recv(64)  # a TV press done, or stop()
                    except OSError:
                        pass
                    continue
                else:
                    phone = self._phones.get(key.fileobj)
                    if phone is None:
                        continue
                    if events & selectors.EVENT_READ:
                        self._read(phone)
                    if events & selectors.EVENT_WRITE and phone.sock in self._phones:
                        self._flush(phone)
            self._tick()

    def _tick(self) -> None:
        self._tv_answers()
        now = time.monotonic()
        for phone in list(self._phones.values()):
            limit = QUIET if phone.is_socket else HALF_MADE
            if now - phone.heard > limit:
                self._drop(phone)
        for seat in self._seats:
            if seat.home_since and now - seat.home_since >= self.home_hold and not self._home.is_set():
                self._log(f"phone gamepad: phone {seat.number} held Home")
                self._home.set()
                for other in self._seats:
                    if other.phone is not None:
                        self._send(other.phone, {"t": "ending"})

    def _shut(self) -> None:
        """Says goodbye, waits a moment for it to be sent, and closes everything."""
        for phone in list(self._phones.values()):
            if phone.is_socket:
                self._send(phone, {"t": "bye"})
                phone.outbox += b"\x88\x00"  # a WebSocket close
        until = time.monotonic() + 0.3
        while time.monotonic() < until and any(phone.outbox for phone in self._phones.values()):
            for phone in list(self._phones.values()):
                self._flush(phone)
            time.sleep(0.01)
        for phone in list(self._phones.values()):
            self._drop(phone)
        if self._server is not None:
            try:
                self._selector.unregister(self._server)
            except (KeyError, ValueError):
                pass
            self._server.close()
            self._server = None
        for seat in self._seats:
            if seat.pad is not None:
                try:
                    seat.pad.close()
                except OSError:
                    pass
        self._seats = []
        if self._mouse is not None:
            try:
                self._mouse.close()
            except OSError:
                pass
            self._mouse = None
        if self._typist is not None:
            try:
                self._typist.close()
            except OSError:
                pass
            self._typist = None
        try:
            self._selector.close()
        except OSError:
            pass
        self._wake_read.close()
        self._wake_write.close()
        self._listening.clear()

    # ------------------------------------------------------------- connections

    def _accept(self) -> None:
        try:
            sock, _ = self._server.accept()
        except OSError:
            return
        sock.setblocking(False)
        try:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)  # a press goes at once
        except OSError:
            pass
        self._phones[sock] = _Phone(sock)
        self._selector.register(sock, selectors.EVENT_READ)

    def _drop(self, phone: _Phone) -> None:
        if self._phones.pop(phone.sock, None) is None:
            return
        try:
            self._selector.unregister(phone.sock)
        except (KeyError, ValueError):
            pass
        try:
            phone.sock.close()
        except OSError:
            pass
        seat = phone.seat
        if seat is not None and seat.phone is phone:
            seat.phone = None
            seat.gone_at = time.monotonic()
            seat.home_since = 0.0
            self._release(seat)

    def _release(self, seat: _Seat) -> None:
        """Lets go of everything a seat holds, so a dropped phone leaves no button down."""
        seat.held.clear()
        for name in list(seat.clicks):
            self._click(seat, name, False)
        for name in list(seat.keys):
            self._hold_key(seat, name, False)
        if seat.pad is not None:
            try:
                seat.pad.release_all()
            except OSError:
                pass

    def _read(self, phone: _Phone) -> None:
        try:
            data = phone.sock.recv(4096)
        except (BlockingIOError, InterruptedError):
            return
        except OSError:
            self._drop(phone)
            return
        if not data:
            self._drop(phone)
            return
        phone.inbox += data
        if phone.is_socket:
            self._frames(phone)
        else:
            self._request(phone)

    def _queue(self, phone: _Phone, data: bytes) -> None:
        phone.outbox += data
        self._flush(phone)

    def _flush(self, phone: _Phone) -> None:
        if phone.sock not in self._phones:
            return
        try:
            while phone.outbox:
                sent = phone.sock.send(phone.outbox)
                phone.outbox = phone.outbox[sent:]
                if not phone.is_socket:  # a slow phone still fetching a font is not gone
                    phone.heard = time.monotonic()
        except (BlockingIOError, InterruptedError):
            pass
        except OSError:
            self._drop(phone)
            return
        if phone.closing and not phone.outbox:
            self._drop(phone)
            return
        wanted = selectors.EVENT_READ | (selectors.EVENT_WRITE if phone.outbox else 0)
        try:
            self._selector.modify(phone.sock, wanted)
        except (KeyError, ValueError):
            pass

    # ---------------------------------------------------------------- requests

    def _request(self, phone: _Phone) -> None:
        end = phone.inbox.find(b"\r\n\r\n")
        if end < 0:
            if len(phone.inbox) > LONGEST_REQUEST:
                self._drop(phone)
            return
        try:
            lines = phone.inbox[:end].decode("latin-1").split("\r\n")
            method, target, version = lines[0].split(" ", 2)
            if not version.startswith("HTTP/"):
                raise ValueError("not a request line")
            headers = {}
            for line in lines[1:]:
                name, _, value = line.partition(":")
                headers[name.strip().lower()] = value.strip()
        except ValueError:
            self._drop(phone)  # not a request at all
            return
        phone.inbox = phone.inbox[end + 4:]
        path = target.split("?", 1)[0]

        if "websocket" in headers.get("upgrade", "").lower():
            key = headers.get("sec-websocket-key", "")
            if path != SOCKET_PATH or not key or method != "GET":
                self._answer(phone, "404 Not Found", "text/plain", b"No socket here.\n")
                return
            accept = base64.b64encode(hashlib.sha1((key + WS_GUID).encode()).digest()).decode()
            phone.is_socket = True
            phone.heard = time.monotonic()
            self._queue(phone, (
                "HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n"
                f"Connection: Upgrade\r\nSec-WebSocket-Accept: {accept}\r\n\r\n").encode())
            if phone.inbox and phone.sock in self._phones:
                self._frames(phone)
            return
        if method not in ("GET", "HEAD"):
            self._answer(phone, "405 Method Not Allowed", "text/plain", b"Only GET.\n")
            return
        file = self._files.get(path)
        if file is None:
            self._answer(phone, "404 Not Found", "text/plain", b"Nothing here.\n")
            return
        kind, body, keep = file
        self._answer(phone, "200 OK", kind, body, keep, head_only=method == "HEAD")

    def _answer(self, phone: _Phone, status: str, kind: str, body: bytes, keep: bool = False,
                head_only: bool = False) -> None:
        head = (f"HTTP/1.1 {status}\r\nContent-Type: {kind}\r\nContent-Length: {len(body)}\r\n"
                f"Cache-Control: {'max-age=86400' if keep else 'no-store'}\r\nConnection: close\r\n\r\n")
        phone.closing = True
        self._queue(phone, head.encode() + (b"" if head_only else body))

    # ------------------------------------------------------------ the WebSocket

    def _frames(self, phone: _Phone) -> None:
        while phone.sock in self._phones:
            data = phone.inbox
            if len(data) < 2:
                return
            final, opcode = data[0] & 0x80, data[0] & 0x0F
            masked, length = data[1] & 0x80, data[1] & 0x7F
            at = 2
            if length == 126:
                if len(data) < 4:
                    return
                length = int.from_bytes(data[2:4], "big")
                at = 4
            elif length == 127:
                length = LONGEST_MESSAGE + 1
            # A browser always masks what it sends. Anything else is not a phone's page.
            if not masked or length > LONGEST_MESSAGE:
                self._drop(phone)
                return
            if len(data) < at + 4 + length:
                return
            mask = data[at:at + 4]
            payload = bytes(byte ^ mask[i % 4] for i, byte in enumerate(data[at + 4:at + 4 + length]))
            phone.inbox = data[at + 4 + length:]
            phone.heard = time.monotonic()

            if opcode == 0x8:  # close
                phone.closing = True
                self._queue(phone, b"\x88\x00")
                return
            if opcode == 0x9:  # ping
                self._queue(phone, bytes([0x8A, len(payload)]) + payload if len(payload) < 126 else b"")
                continue
            if opcode in (0x0, 0x1):
                phone.parts += payload
                if len(phone.parts) > LONGEST_MESSAGE:
                    self._drop(phone)
                    return
                if final:
                    text, phone.parts = phone.parts, b""
                    try:
                        message = json.loads(text.decode("utf-8"))
                    except ValueError:
                        continue
                    if isinstance(message, dict):
                        self._take(phone, message)

    def _send(self, phone: _Phone, message: dict) -> None:
        if not phone.is_socket or phone.sock not in self._phones:
            return
        body = json.dumps(message, separators=(",", ":")).encode()
        head = bytes([0x81, len(body)]) if len(body) < 126 else b"\x81\x7e" + len(body).to_bytes(2, "big")
        self._queue(phone, head + body)

    # ---------------------------------------------------------------- messages

    def _take(self, phone: _Phone, message: dict) -> None:
        kind = message.get("t")
        if kind == "hello":
            self._seat(phone, message.get("token"))
        elif kind == "ping":
            self._send(phone, {"t": "pong"})
        elif kind in ("d", "u") and phone.seat is not None:
            self._press(phone.seat, message.get("b"), kind == "d")
        elif kind in ("typing", "type", "key") and phone.seat is not None:
            self._typing(phone.seat, kind, message)
        elif kind in ("kd", "ku") and phone.seat is not None:
            self._hold_key(phone.seat, message.get("k"), kind == "kd")
        elif kind in ("mm", "md", "mu", "mw") and phone.seat is not None and self._mouse is not None:
            self._pointer(phone.seat, kind, message)
        elif kind == "tv" and phone.is_socket:
            self._ask_tv(phone, message.get("do"), message.get("arg", ""))
        elif kind == "remap" and phone.seat is not None:
            self._remap(message.get("b"), message.get("to"))
        elif kind == "remap-reset" and phone.seat is not None:
            self._set_remaps({})

    # ------------------------------------------------------------------- remapping

    def _remap(self, button: object, to: object) -> None:
        if button not in BUTTONS or not (to == "" or remap_target(to)):
            return
        remaps = dict(self.remaps)
        if to:
            remaps[button] = to
        else:
            remaps.pop(button, None)
        self._set_remaps(remaps)

    def _set_remaps(self, remaps: dict) -> None:
        """New remaps for the game: everything held is let go first, so no key is left
        down by a button that now presses another; then they are kept, and every phone told."""
        for seat in self._seats:
            self._release(seat)
        self.remaps = remaps
        self._ready_for(remaps)
        if self.remaps_file is not None and self.game:
            try:
                save_remaps(self.remaps_file, self.game, remaps)
            except OSError as error:
                self._log(f"phone gamepad: could not keep the remaps: {error}")
        self._log(f"phone gamepad: remaps for {self.game or self.title}: "
                  + (", ".join(f"{b} to {to}" for b, to in sorted(remaps.items())) or "none"))
        for seat in self._seats:
            if seat.phone is not None:
                self._send(seat.phone, {"t": "remaps", "map": remaps})

    def _ready_for(self, remaps: dict) -> None:
        """The keyboard and the mouse the remaps press, made now, so the system has found
        them before the first press."""
        targets = {to.partition(":")[0] for to in remaps.values()}
        if "key" in targets:
            self._get_typist("a keyboard for the buttons remapped to keys")
        if "mouse" in targets:
            self._get_mouse()

    def _get_mouse(self) -> object:
        if self._mouse is None and not self._mouse_failed:
            try:
                if self._make_mouse is None:
                    import vpad
                    self._make_mouse = vpad.Mouse
                self._mouse = self._make_mouse()
            except (OSError, ImportError) as error:
                self._mouse_failed = True
                self._log(f"phone gamepad: could not make a mouse ({error})")
        return self._mouse

    # ---------------------------------------------------------------------- the TV

    def _ask_tv(self, phone: _Phone, action: object, arg: object = "") -> None:
        if not isinstance(action, str) or action not in tv_remote.ACTIONS or not isinstance(arg, str) or len(arg) > 40:
            return
        with self._tv_lock:
            if len(self._tv_waiting) > TV_WAITING_MOST:
                return
            self._tv_waiting.append((phone, action, arg))
            if self._tv_busy:
                return
            self._tv_busy = True
        threading.Thread(target=self._run_tv, name="pad-host-tv", daemon=True).start()

    def _run_tv(self) -> None:
        """Does the TV presses waiting, one after another, on a thread of its own."""
        while True:
            with self._tv_lock:
                if not self._tv_waiting:
                    self._tv_busy = False
                    return
                phone, action, arg = self._tv_waiting.popleft()
            try:
                result = self._tv(action, arg) if arg else self._tv(action)
            except Exception as error:  # the TV must not take the gamepad down
                self._log(f"phone gamepad: the TV's {action}: {type(error).__name__}: {error}")
                result = {"ok": False, "say": "The console could not reach the TV."}
            with self._tv_lock:
                self._tv_done.append((phone, action, result))
            try:
                self._wake_write.send(b"t")
            except OSError:
                pass

    def _tv_answers(self) -> None:
        """Sends each TV press done its answer, on the loop's thread."""
        while True:
            with self._tv_lock:
                if not self._tv_done:
                    return
                phone, action, result = self._tv_done.popleft()
            answer = {"t": "tv", "do": action, "ok": result.get("ok") is True, "say": str(result.get("say") or "")}
            answer.update({more: result[more] for more in TV_MORE if isinstance(result.get(more), (dict, str))})
            self._send(phone, answer)

    def _hold_key(self, seat: _Seat, name: object, down: bool) -> None:
        """A key held down from a phone, and let go: on the typing keyboard, for as long
        as some phone holds it."""
        if not isinstance(name, str) or not _known_key(name) or (name in seat.keys) == down:
            return
        (seat.keys.add if down else seat.keys.discard)(name)
        if not down and any(name in other.keys for other in self._seats):
            return
        typist = self._get_typist()
        if typist is None:
            return
        try:
            typist.change({name: down})
        except OSError as error:
            self._log(f"phone gamepad: the typing keyboard failed: {error}")
            self._typist = None

    def _click(self, seat: _Seat, name: object, down: bool) -> None:
        """A mouse button, down for as long as some phone holds it."""
        if name not in MOUSE_BUTTONS or (name in seat.clicks) == down or self._mouse is None:
            return
        (seat.clicks.add if down else seat.clicks.discard)(name)
        held_elsewhere = any(name in other.clicks for other in self._seats if other is not seat)
        if held_elsewhere:
            return
        try:
            self._mouse.button(name, down)
        except OSError as error:
            self._log(f"phone gamepad: the mouse failed: {error}")
            self._mouse = None

    def _pointer(self, seat: _Seat, kind: str, message: dict) -> None:
        """The touchpad's moves, clicks and wheel, on the one mouse."""
        if kind in ("md", "mu"):
            self._click(seat, message.get("b"), kind == "md")
            return

        def whole(value: object, most: int) -> int:
            if not isinstance(value, (int, float)) or isinstance(value, bool) or value != value:
                return 0
            return int(max(-most, min(most, value)))

        try:
            if kind == "mm":
                dx, dy = whole(message.get("x"), MOVE_MOST), whole(message.get("y"), MOVE_MOST)
                if dx or dy:
                    self._mouse.move(dx, dy)
            else:
                self._mouse.wheel(whole(message.get("n"), 10))
        except OSError as error:
            self._log(f"phone gamepad: the mouse failed: {error}")
            self._mouse = None

    def _typing(self, seat: _Seat, kind: str, message: dict) -> None:
        """Text typed on a phone, typed into the game on a keyboard of its own."""
        typist = self._get_typist()
        if typist is None or kind == "typing":
            return
        # A keyboard just made: give the system a moment to find it, or the first
        # letters go nowhere.
        settle = TYPIST_SETTLE - (time.monotonic() - self._typist_at)
        if settle > 0:
            time.sleep(settle)
        try:
            if kind == "type":
                text = message.get("text")
                if isinstance(text, str) and text:
                    typed = typist.type(text[:TYPED_MOST])
                    if TRACE:
                        self._log(f"phone gamepad: phone {seat.number} typed {typed} keys")
            else:
                key, times = message.get("k"), message.get("n", 1)
                if key in TYPED_KEYS and isinstance(times, int) and not isinstance(times, bool):
                    typist.tap(key, max(1, min(times, TYPED_MOST)))
        except OSError as error:
            self._log(f"phone gamepad: the typing keyboard failed: {error}")
            self._typist = None

    def _get_typist(self, why: str = "a phone opened its keyboard") -> object:
        if self._typist is None and not self._typist_failed:
            try:
                if self._make_typist is None:
                    import vpad
                    self._make_typist = vpad.Keyboard
                self._typist = self._make_typist()
                self._typist_at = time.monotonic()
                self._log(f"phone gamepad: {why}")
            except (OSError, ImportError) as error:
                self._typist_failed = True
                self._log(f"phone gamepad: could not make a keyboard to type with ({error})")
        return self._typist

    def _seat(self, phone: _Phone, token: object) -> None:
        if phone.seat is not None:
            return
        if not isinstance(token, str) or not 8 <= len(token) <= 64:
            token = secrets.token_hex(8)
        seat = next((s for s in self._seats if s.token == token), None)
        if seat is None and len(self._seats) < SEATS:
            seat = _Seat(len(self._seats) + 1, token, self._new_pad())
            self._seats.append(seat)
        if seat is None:
            # All taken. A seat whose phone left long ago goes to the new one.
            now = time.monotonic()
            gone = [s for s in self._seats if s.phone is None and now - s.gone_at > FREED]
            if not gone:
                self._send(phone, {"t": "full"})
                return
            seat = min(gone, key=lambda s: s.gone_at)
            seat.token = token
        if seat.phone is not None:  # the same phone, come again: its old line goes
            old, seat.phone = seat.phone, None
            old.seat = None
            self._drop(old)
            self._release(seat)
        seat.phone = phone
        seat.gone_at = 0.0
        phone.seat = seat
        self._send(phone, {"t": "welcome", "seat": seat.number, "title": self.title, "token": seat.token,
                           "pad": seat.pad is not None, "mouse": self.mouse, "touchpad": self._mouse is not None,
                           "start": "touchpad" if self.mouse and (self.touchpad_first or seat.pad is None)
                           else "gamepad", "game": self.game, "layouts": self.layouts,
                           "keys": self.keys, "remaps": self.remaps})
        if self._home.is_set():
            self._send(phone, {"t": "ending"})

    def _new_pad(self) -> object:
        try:
            import vpad
            if self._make_pad is None:
                self._make_pad = vpad.Keyboard if self.keys else vpad.Pad
            device = self._make_pad()
            return vpad.KeyPad(device, self.keys) if self.keys else device
        except (OSError, ImportError) as error:
            if not self._pad_failed:
                self._pad_failed = True
                self._log(f"phone gamepad: could not make a controller ({error}). "
                          "Phones can still end the game with Home.")
            return None

    def _press(self, seat: _Seat, name: object, down: bool) -> None:
        if name == "home":
            seat.home_since = time.monotonic() if down else 0.0
            return
        if name not in BUTTONS or (name in seat.held) == down:
            return
        at = time.time()
        if down:
            seat.held.add(name)
        else:
            seat.held.discard(name)
        target = self.remaps.get(name)
        if target:  # remapped: its key, or its mouse button, in place of the button
            kind, _, what = target.partition(":")
            if kind == "key":
                self._hold_key(seat, what, down)
            elif self._get_mouse() is not None:
                self._click(seat, what, down)
        elif seat.pad is not None:
            try:
                seat.pad.button(name, down)
            except OSError as error:
                self._log(f"phone gamepad: phone {seat.number}'s controller failed: {error}")
                seat.pad = None
        if TRACE:
            self._log(f"phone gamepad: trace {at:.6f} phone {seat.number} {name} {'down' if down else 'up'}")


class _FakePad:
    """Stands in for a controller where there is no /dev/uinput: it prints the presses."""

    def button(self, name: str, down: bool) -> None:
        print(f"  {name} {'down' if down else 'up'}", flush=True)

    def release_all(self) -> None:
        pass

    def close(self) -> None:
        pass


def _known_key(name: str) -> bool:
    """Whether the console's virtual keyboard has this key (vpad.KEYS)."""
    if name in HELD_KEYS:
        return True
    try:
        import vpad
    except ImportError:
        return False
    return name in vpad.KEYS


class _FakeMouse:
    """For --fake: says what a touchpad does."""

    def move(self, dx: int, dy: int) -> None:
        print(f"mouse moves {dx:+d} {dy:+d}")

    def wheel(self, notches: int) -> None:
        print(f"mouse wheel {notches:+d}")

    def button(self, name: str, down: bool) -> None:
        print(f"mouse {name} {'down' if down else 'up'}")

    def release_all(self) -> None:
        pass

    def close(self) -> None:
        pass


class _FakeTypist:
    """Stands in for the typing keyboard where there is no /dev/uinput: it prints."""

    def type(self, text: str) -> int:
        print(f"  typed {text!r}", flush=True)
        return len(text)

    def tap(self, name: str, times: int = 1) -> None:
        print(f"  {name} x{times}", flush=True)

    def change(self, keys: dict) -> None:
        for name, down in keys.items():
            print(f"  {name} {'down' if down else 'up'}", flush=True)

    def close(self) -> None:
        pass


_FAKE = {"volume": {"level": 80, "muted": False}, "settings": dict(tv_remote.SETTINGS)}


def _fake_tv(action: str, arg: str = "") -> dict:
    """A TV that takes everything, for --fake: prints each press, and keeps the volume
    and the settings in memory."""
    print(f"TV: {action}{' ' + arg if arg else ''}", flush=True)
    time.sleep(0.2)
    volume, settings = _FAKE["volume"], _FAKE["settings"]
    if action == "set":
        name, _, value = arg.partition("=")
        if name not in settings or value not in ("on", "off"):
            return {"ok": False, "say": "The console does not know that."}
        settings[name] = value == "on"
        return {"ok": True, "say": tv_remote.SETTING_WORDS[(name, settings[name])], "settings": dict(settings)}
    if action in tv_remote.KEYS:
        if action == "mute":
            volume["muted"] = not volume["muted"]
        else:
            volume.update(level=max(0, min(100, volume["level"] + (5 if action == "volume-up" else -5))), muted=False)
        return {"ok": True, "say": tv_remote.volume_words(volume), "volume": dict(volume)}
    if action == "status":
        return {"ok": True, "say": "The TV is on. (A stand-in.) " + tv_remote.volume_words(volume), "power": "on",
                "volume": dict(volume), "settings": dict(settings)}
    return {"ok": True, "say": {"off": "The TV is turning off.", "on": "The TV is on.",
                                "show": "The TV is showing the console."}[action]}


def main() -> None:
    """Serves the page with no game, to try it from a browser. Ctrl+C ends it."""
    port = PORT
    fake = mouse = False
    tried: list = []
    remaps = None
    for arg in sys.argv[1:]:
        if arg.startswith("--port="):
            port = int(arg[len("--port="):])
        elif arg == "--fake":
            fake = True
        elif arg == "--mouse":
            mouse = True
        elif arg.startswith("--remaps="):
            remaps = Path(arg[len("--remaps="):])
        elif arg.startswith("--layout="):
            import custom_gamepads
            try:
                tried.append(custom_gamepads.read(Path(arg[len("--layout="):])))
            except ValueError as error:
                sys.exit(f"{arg[len('--layout='):]}: {error}")
        else:
            sys.exit(__doc__)
    host = PadHost("Gamepad test", make_pad=_FakePad if fake else None, port=port,
                   make_typist=_FakeTypist if fake else None, mouse=mouse,
                   make_mouse=_FakeMouse if fake else None, game="trying-a-layout", layouts=tried,
                   tv=_fake_tv if fake else tv_remote.command, remaps_file=remaps)
    host.start()
    try:
        while not host.home_asked():
            time.sleep(0.2)
        print("Home was held.")
        time.sleep(1.0)
    except KeyboardInterrupt:
        pass
    finally:
        host.stop()


if __name__ == "__main__":
    main()
