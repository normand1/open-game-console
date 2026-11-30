#!/usr/bin/env python3
"""Tests for the phone gamepad: pad_host.py, its page, and the way session.py uses it.

    python3 dev/test_pad_host.py

They run on any computer. A stand-in takes the place of the virtual controllers
(vpad.py needs the Pi's /dev/uinput), and each phone is a few lines of WebSocket
written here. Every server is on a port the system picks, so nothing needs port 8080.
"""
import base64
import hashlib
import json
import os
import socket
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import pad_host  # noqa: E402
import pad_layout  # noqa: E402
import session  # noqa: E402
import tv_remote  # noqa: E402

PAGE = HERE.parent / "pad" / "index.html"


class FakeKeyboard:
    """Stands in for vpad.Keyboard: it notes the keys pressed."""

    def __init__(self) -> None:
        self.events: list[tuple[str, bool]] = []

    def change(self, keys: dict) -> None:
        self.events.extend(keys.items())

    def close(self) -> None:
        pass


class FakePad:
    """Stands in for vpad.Pad: it notes what was pressed."""

    def __init__(self) -> None:
        self.events: list[tuple[str, bool]] = []
        self.held: set[str] = set()
        self.closed = False

    def button(self, name: str, down: bool) -> None:
        self.events.append((name, down))
        (self.held.add if down else self.held.discard)(name)

    def release_all(self) -> None:
        self.held.clear()

    def close(self) -> None:
        self.closed = True


class Phone:
    """A phone's page, as far as the console can tell: a WebSocket that says hello."""

    def __init__(self, port: int, token: str = "", hello: bool = True, path: str = "/gamepad") -> None:
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=5)
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall((f"GET {path} HTTP/1.1\r\nHost: console\r\nUpgrade: websocket\r\n"
                           f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n"
                           "Sec-WebSocket-Version: 13\r\n\r\n").encode())
        self.buffer = b""
        while b"\r\n\r\n" not in self.buffer:
            more = self.sock.recv(4096)
            if not more:
                break
            self.buffer += more
        head, _, self.buffer = self.buffer.partition(b"\r\n\r\n")
        self.status = head.split(b"\r\n")[0].decode()
        self.accepted = base64.b64encode(hashlib.sha1(
            (key + pad_host.WS_GUID).encode()).digest()) in head
        self.welcome: dict = {}
        if hello and self.accepted:
            self.send({"t": "hello", "token": token})
            self.welcome = self.read() or {}

    def send(self, message: dict) -> None:
        body = json.dumps(message).encode()
        mask = os.urandom(4)
        self.sock.sendall(bytes([0x81, 0x80 | len(body)]) + mask
                          + bytes(byte ^ mask[i % 4] for i, byte in enumerate(body)))

    def press(self, name: str, down: bool = True) -> None:
        self.send({"t": "d" if down else "u", "b": name})

    def read(self, wait: float = 3.0):
        """The next message, None if none comes in `wait` seconds, "closed" at the end."""
        self.sock.settimeout(wait)
        while True:
            if len(self.buffer) >= 2:
                length = self.buffer[1] & 0x7F
                at = 2
                if length == 126:
                    length = int.from_bytes(self.buffer[2:4], "big")
                    at = 4
                if len(self.buffer) >= at + length:
                    opcode = self.buffer[0] & 0x0F
                    body, self.buffer = self.buffer[at:at + length], self.buffer[at + length:]
                    if opcode == 0x8:
                        return "closed"
                    return json.loads(body)
            try:
                more = self.sock.recv(4096)
            except (socket.timeout, TimeoutError):
                return None
            except OSError:
                return "closed"
            if not more:
                return "closed"
            self.buffer += more

    def close(self) -> None:
        self.sock.close()


def fetch(port: int, request: bytes) -> bytes:
    """What the server sends back for these bytes, until it closes or goes quiet."""
    with socket.create_connection(("127.0.0.1", port), timeout=5) as sock:
        sock.sendall(request)
        sock.settimeout(2)
        got = b""
        try:
            while True:
                more = sock.recv(65536)
                if not more:
                    break
                got += more
        except (socket.timeout, TimeoutError):
            pass
        return got


def until(what, seconds: float = 3.0) -> bool:
    """Waits for `what()` to be true."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if what():
            return True
        time.sleep(0.02)
    return bool(what())


class PadHostTest(unittest.TestCase):
    def setUp(self) -> None:
        self.lines: list[str] = []
        self.pads: list[FakePad] = []
        self.host = self.open()

    def make_pad(self) -> FakePad:
        self.pads.append(FakePad())
        return self.pads[-1]

    def open(self, port: int = 0, make_pad=None) -> pad_host.PadHost:
        host = pad_host.PadHost("Cave Game", make_pad=make_pad or self.make_pad, port=port,
                                log=self.lines.append)
        host.start()
        self.addCleanup(host.stop)
        self.assertTrue(host.wait_listening(2), "the port answers within two seconds")
        return host

    def phone(self, token: str = "", **more) -> Phone:
        phone = Phone(self.host.port, token, **more)
        self.addCleanup(phone.close)
        return phone

    # ------------------------------------------------------------------ the page

    def test_the_page_is_at_the_address_within_two_seconds(self) -> None:
        started = time.monotonic()
        host = self.open()
        answer = fetch(host.port, b"GET / HTTP/1.1\r\nHost: console\r\n\r\n")
        self.assertLess(time.monotonic() - started, 2.0)
        head, _, body = answer.partition(b"\r\n\r\n")
        self.assertTrue(head.startswith(b"HTTP/1.1 200 OK"))
        self.assertIn(b"Cache-Control: no-store", head, "a phone must not keep the page for the next game")
        self.assertEqual(body, PAGE.read_bytes())

    def test_the_page_is_in_the_consoles_theme(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            colours = {"field": "#1c2463", "shell": "#0d1130", "bone": "#efdfb4",
                       "evil": "red;} body{display:none", "mist": "#zzzzzz"}
            (Path(folder) / "theme.json").write_text(json.dumps({"theme": "x", "colours": colours}))
            with mock.patch.dict(os.environ, {"CONSOLE_STATE_DIR": folder}):
                host = self.open()
            with mock.patch.dict(os.environ, {"CONSOLE_STATE_DIR": str(Path(folder) / "none")}):
                self.assertEqual(pad_host.themed(b"<head></head>"), b"<head></head>", "no theme.json: as it is")
        body = fetch(host.port, b"GET / HTTP/1.1\r\nHost: console\r\n\r\n").partition(b"\r\n\r\n")[2].decode()
        self.assertIn("--field: #1c2463; --shell: #0d1130; --bone: #efdfb4;", body)
        self.assertIn('<meta name="theme-color" content="#1c2463">', body, "the browser's bar is the background")
        self.assertNotIn("evil", body, "only names and #rrggbb colours are let in")
        self.assertNotIn("#zzzzzz", body)
        self.assertLess(body.index('<style id="theme">'), body.index("</head>"))
        self.assertGreater(body.index('<style id="theme">'), body.index("</style>"), "after the page's own, so over it")

    def test_the_page_is_not_taken_for_the_menus_remote(self) -> None:
        # The remote opens whatever answers at "/" that lacks these words (CLAUDE.md).
        text = PAGE.read_text(encoding="utf-8")
        self.assertNotIn('name="console-remote"', text)
        # And the page tells itself from the remote, and from a game's page, by its own.
        self.assertIn('<meta name="console-pad"', text)

    def test_the_pages_fonts_and_icon_are_served_and_may_be_kept(self) -> None:
        for path in ("/jersey10.ttf", "/jersey25.ttf", "/icon.png"):
            head = fetch(self.host.port, f"GET {path} HTTP/1.1\r\nHost: c\r\n\r\n".encode()).split(b"\r\n\r\n")[0]
            self.assertTrue(head.startswith(b"HTTP/1.1 200 OK"), path)
            self.assertIn(b"max-age", head, path)

    def test_stray_and_half_made_requests_are_answered_or_dropped_quietly(self) -> None:
        port = self.host.port
        said = len(self.lines)
        self.assertTrue(fetch(port, b"GET /nothing HTTP/1.1\r\nHost: c\r\n\r\n").startswith(b"HTTP/1.1 404"))
        self.assertTrue(fetch(port, b"POST / HTTP/1.1\r\nHost: c\r\nContent-Length: 0\r\n\r\n").startswith(b"HTTP/1.1 405"))
        # The tool on this Mac that asks every new port for its front page.
        self.assertTrue(fetch(port, b"GET / HTTP/1.1\r\nHost: c\r\nUser-Agent: Go-http-client/1.1\r\n\r\n").startswith(b"HTTP/1.1 200"))
        self.assertEqual(fetch(port, b"\x00\x01\x02 not a request\r\n\r\n"), b"")
        self.assertEqual(fetch(port, b"x" * (pad_host.LONGEST_REQUEST + 100)), b"")
        with socket.create_connection(("127.0.0.1", port), timeout=5) as sock:
            sock.sendall(b"GET / HTT")  # and it hangs up halfway
        # A socket asked for where the menu's remote has its own, and Wizard Siege's.
        for path in ("/remote", "/pad"):
            self.assertEqual(Phone(port, path=path).status, "HTTP/1.1 404 Not Found")
        # A phone that sends what no browser would.
        rude = self.phone()
        rude.sock.sendall(b"\x81\x05hello")  # not masked
        self.assertEqual(rude.read(), "closed")
        self.assertTrue(fetch(port, b"GET / HTTP/1.1\r\nHost: c\r\n\r\n").startswith(b"HTTP/1.1 200"), "still serving")
        self.assertEqual(self.lines[said:], [], "nothing of it reached the log")

    def test_a_request_that_never_finishes_is_dropped(self) -> None:
        old, pad_host.HALF_MADE = pad_host.HALF_MADE, 0.3
        self.addCleanup(setattr, pad_host, "HALF_MADE", old)
        started = time.monotonic()
        self.assertEqual(fetch(self.host.port, b"GET / HTTP/1.1\r\nHost: c\r\n"), b"")
        self.assertLess(time.monotonic() - started, 1.9)

    # --------------------------------------------------------------- controllers

    def test_a_press_becomes_a_button_on_that_phones_controller(self) -> None:
        first, second = self.phone(), self.phone()
        self.assertEqual(first.welcome["seat"], 1)
        self.assertEqual(second.welcome["seat"], 2)
        self.assertEqual(first.welcome["title"], "Cave Game")
        self.assertTrue(first.welcome["pad"])
        first.press("a")
        second.press("dleft")
        first.press("a", False)
        self.assertTrue(until(lambda: len(self.pads[0].events) == 2 and len(self.pads[1].events) == 1))
        self.assertEqual(self.pads[0].events, [("a", True), ("a", False)])
        self.assertEqual(self.pads[1].events, [("dleft", True)])

    def test_a_keyboard_game_gets_keys_from_the_buttons(self) -> None:
        # A game that reads only a keyboard: the phone's buttons press the keys its
        # game.json names (vpad.KeyPad over a keyboard), and a button with none does nothing.
        keyboards: list[FakeKeyboard] = []

        def make_keyboard() -> FakeKeyboard:
            keyboards.append(FakeKeyboard())
            return keyboards[-1]

        self.host.stop()
        host = pad_host.PadHost("Cave Game", make_pad=make_keyboard, port=0, log=self.lines.append,
                                keys={"a": "z", "b": "x", "dup": "up", "start": "esc", "y": "no-such-key"})
        host.start()
        self.addCleanup(host.stop)
        self.assertTrue(host.wait_listening(2))
        self.host = host
        phone = self.phone()
        for name, down in (("a", True), ("dup", True), ("y", True), ("lb", True), ("a", False)):
            phone.press(name, down)
        self.assertTrue(until(lambda: len(keyboards) == 1 and len(keyboards[0].events) == 3))
        self.assertEqual(keyboards[0].events, [("z", True), ("up", True), ("z", False)])
        phone.close()
        self.assertTrue(until(lambda: ("up", False) in keyboards[0].events), "let go when the phone goes")

    def test_text_typed_on_a_phone_is_typed_into_the_game(self) -> None:
        # A game asks for a name: the phone's Keyboard sends what is typed, as it is
        # typed, and the console types it on a keyboard of its own.
        import vpad
        typed: list = []

        class Typist(FakeKeyboard):
            def type(self, text: str) -> int:
                keys = vpad.keys_for(text)
                typed.extend(keys)
                return len(keys)

            def tap(self, name: str, times: int = 1) -> None:
                typed.extend([(name, False)] * times)

        made: list = []
        self.host.stop()
        host = pad_host.PadHost("Cave Game", make_pad=self.make_pad, port=0, log=self.lines.append,
                                make_typist=lambda: made.append(Typist()) or made[-1])
        host.start()
        self.addCleanup(host.stop)
        self.assertTrue(host.wait_listening(2))
        self.host = host
        stranger = self.phone(hello=False)  # no seat: cannot type
        stranger.send({"t": "type", "text": "x"})
        phone = self.phone()
        phone.send({"t": "typing"})
        self.assertTrue(until(lambda: len(made) == 1), "a keyboard is made when the phone's opens")
        phone.send({"t": "type", "text": "Zo\u00eb"})
        phone.send({"t": "key", "k": "backspace", "n": 2})
        phone.send({"t": "type", "text": "e!"})
        phone.send({"t": "key", "k": "reboot"})  # not a key a phone may press
        phone.send({"t": "key", "k": "enter"})
        self.assertTrue(until(lambda: typed and typed[-1] == ("enter", False)))
        self.assertEqual(typed, [("z", True), ("o", False), ("e", False), ("backspace", False), ("backspace", False),
                                 ("e", False), ("1", True), ("enter", False)])
        self.assertEqual(len(made), 1, "one keyboard for all the typing")
        self.assertIn("phone gamepad: a phone opened its keyboard", self.lines)

    def test_two_buttons_held_at_once_are_both_down(self) -> None:
        phone = self.phone()
        phone.press("dright")
        phone.press("a")
        self.assertTrue(until(lambda: self.pads[0].held == {"dright", "a"}))

    def test_a_button_it_does_not_know_and_a_press_sent_twice_do_nothing(self) -> None:
        phone = self.phone()
        for message in ({"t": "d", "b": "turbo"}, {"t": "d", "b": 7}, {"t": "d"}, {"t": "what"}, {"no": "t"}):
            phone.send(message)
        phone.press("b")
        phone.press("b")
        phone.send({"t": "ping"})
        self.assertEqual(phone.read(), {"t": "pong"})
        self.assertEqual(self.pads[0].events, [("b", True)])

    def test_four_phones_are_four_controllers_and_a_fifth_waits(self) -> None:
        phones = [self.phone() for _ in range(4)]
        self.assertEqual([phone.welcome["seat"] for phone in phones], [1, 2, 3, 4])
        self.assertEqual(len(self.pads), 4)
        fifth = self.phone()
        self.assertEqual(fifth.welcome, {"t": "full"})
        self.assertEqual(len(self.pads), 4)
        fifth.press("a")
        fifth.send({"t": "ping"})
        self.assertEqual(fifth.read(), {"t": "pong"})
        self.assertEqual([pad.events for pad in self.pads], [[], [], [], []], "and presses nothing")

    def test_a_seat_left_long_ago_goes_to_a_new_phone(self) -> None:
        old, pad_host.FREED = pad_host.FREED, 0.2
        self.addCleanup(setattr, pad_host, "FREED", old)
        phones = [self.phone() for _ in range(4)]
        phones[1].close()
        time.sleep(0.5)
        fifth = self.phone()
        self.assertEqual(fifth.welcome["seat"], 2)
        fifth.press("x")
        self.assertTrue(until(lambda: self.pads[1].events == [("x", True)]))
        self.assertEqual(len(self.pads), 4, "it has the controller that was there")

    def test_a_phone_that_reloads_gets_its_own_controller_back(self) -> None:
        first, second = self.phone(), self.phone()
        token = second.welcome["token"]
        second.press("a")
        self.assertTrue(until(lambda: self.pads[1].held == {"a"}))
        second.close()
        self.assertTrue(until(lambda: self.pads[1].held == set()), "what it held is let go")

        again = self.phone(token)
        self.assertEqual(again.welcome["seat"], 2)
        self.assertEqual(again.welcome["token"], token)
        again.press("b")
        self.assertTrue(until(lambda: ("b", True) in self.pads[1].events))
        self.assertEqual(len(self.pads), 2, "no third controller was made")
        self.assertFalse(self.pads[1].closed, "the game never saw it unplugged")

    def test_a_page_opened_twice_keeps_one_controller(self) -> None:
        first = self.phone()
        twin = self.phone(first.welcome["token"])  # a reload before the old page's line closed
        self.assertEqual(twin.welcome["seat"], 1)
        self.assertEqual(first.read(), "closed")
        self.assertEqual(len(self.pads), 1)

    def test_a_phone_gone_quiet_lets_go_of_its_buttons(self) -> None:
        old, pad_host.QUIET = pad_host.QUIET, 0.4
        self.addCleanup(setattr, pad_host, "QUIET", old)
        phone = self.phone()
        phone.press("dup")
        self.assertTrue(until(lambda: self.pads[0].held == {"dup"}))
        self.assertTrue(until(lambda: self.pads[0].held == set(), 3), "it is taken for gone")
        self.assertEqual(phone.read(), "closed")

    def test_a_console_that_cannot_make_a_controller_still_lets_a_phone_leave(self) -> None:
        def broken() -> FakePad:
            raise PermissionError(13, "Permission denied: '/dev/uinput'")
        self.host = self.open(make_pad=broken)
        self.host.home_hold = 0.2
        first, second = self.phone(), self.phone()
        self.assertFalse(first.welcome["pad"])
        self.assertEqual(sum("could not make a controller" in line for line in self.lines), 1, "said once")
        first.press("a")
        first.press("home")
        self.assertTrue(until(self.host.home_asked))
        self.assertEqual(second.read(), {"t": "ending"})

    # ----------------------------------------------------------------------- Home

    def test_home_held_for_a_second_asks_for_the_menu(self) -> None:
        phone, other = self.phone(), self.phone()
        started = time.monotonic()
        phone.press("home")
        self.assertTrue(until(self.host.home_asked, 3))
        self.assertGreaterEqual(time.monotonic() - started, pad_host.HOME_HOLD - 0.05)
        self.assertLess(time.monotonic() - started, pad_host.HOME_HOLD + 0.5)
        self.assertEqual(phone.read(), {"t": "ending"})
        self.assertEqual(other.read(), {"t": "ending"}, "every phone is told")
        self.assertEqual(self.pads[0].events, [], "Home is not a button the game sees")
        self.assertTrue(any("held Home" in line for line in self.lines))

    def test_the_tv_menu_is_done_beside_the_game_and_answered_to_the_phone_that_asked(self) -> None:
        asked, waking = [], threading.Event()

        def tv(action: str) -> dict:
            asked.append(action)
            if action == "show":
                waking.wait(3)  # a TV woken from standby takes seconds
            return {"ok": action != "off", "say": f"did {action}"}
        host = pad_host.PadHost("Cave Game", make_pad=self.make_pad, port=0, log=self.lines.append, tv=tv)
        host.start()
        self.addCleanup(host.stop)
        self.assertTrue(host.wait_listening(2))
        phone, other = Phone(host.port), Phone(host.port)
        self.addCleanup(phone.close)
        self.addCleanup(other.close)
        phone.send({"t": "tv", "do": "show"})
        other.press("a")
        self.assertTrue(until(lambda: len(self.pads) == 2 and self.pads[1].events == [("a", True)]),
                        "the game is played on while the TV wakes")
        waking.set()
        self.assertEqual(phone.read(), {"t": "tv", "do": "show", "ok": True, "say": "did show"})
        phone.send({"t": "tv", "do": "reboot"})  # not one of the menu's: nothing
        phone.send({"t": "tv", "do": "off"})
        self.assertEqual(phone.read(), {"t": "tv", "do": "off", "ok": False, "say": "did off"})
        self.assertEqual(asked, ["show", "off"])
        self.assertIsNone(other.read(0.3), "only the phone that asked is answered")

    def remapping_host(self, remaps_file: Path, keys: dict = None) -> tuple:
        typist, mouse = FakeKeyboard(), FakePad()  # a pad notes a mouse's buttons as well
        host = pad_host.PadHost("Cave Game", make_pad=self.make_pad, port=0, log=self.lines.append,
                                make_typist=lambda: typist, make_mouse=lambda: mouse, game="cave-game",
                                remaps_file=remaps_file, keys=keys)
        host.start()
        self.addCleanup(host.stop)
        self.assertTrue(host.wait_listening(2))
        phone = Phone(host.port)
        self.addCleanup(phone.close)
        return host, phone, typist, mouse

    def test_a_remapped_button_presses_its_key_or_mouse_button_and_the_game_keeps_them(self) -> None:
        kept = Path(tempfile.mkdtemp(prefix="remaps-")) / "remaps.json"
        host, phone, typist, mouse = self.remapping_host(kept)
        self.assertEqual((phone.welcome["remaps"], phone.welcome["keys"]), ({}, {}))
        other = Phone(host.port)
        self.addCleanup(other.close)
        phone.send({"t": "remap", "b": "a", "to": "key:space"})
        self.assertEqual(phone.read(), {"t": "remaps", "map": {"a": "key:space"}})
        self.assertEqual(other.read(), {"t": "remaps", "map": {"a": "key:space"}}, "every phone is told")
        phone.send({"t": "remap", "b": "x", "to": "mouse:left"})
        self.assertEqual(phone.read()["map"], {"a": "key:space", "x": "mouse:left"})
        for name, down in (("a", True), ("x", True), ("b", True), ("a", False), ("x", False)):
            phone.press(name, down)
        self.assertTrue(until(lambda: len(typist.events) == 2 and len(mouse.events) == 2))
        self.assertEqual(typist.events, [("space", True), ("space", False)])
        self.assertEqual(mouse.events, [("left", True), ("left", False)])
        self.assertTrue(until(lambda: self.pads and self.pads[0].events == [("b", True)]),
                        "B is still the gamepad's, and A and X never reach it")
        self.assertEqual(json.loads(kept.read_text()), {"cave-game": {"a": "key:space", "x": "mouse:left"}})
        # The game's next start has them, for a phone that never chose them.
        host.stop()
        _, again, _, _ = self.remapping_host(kept)
        self.assertEqual(again.welcome["remaps"], {"a": "key:space", "x": "mouse:left"})

    def test_remaps_are_checked_and_can_be_taken_back(self) -> None:
        kept = Path(tempfile.mkdtemp(prefix="remaps-")) / "remaps.json"
        kept.write_text(json.dumps({"other-game": {"a": "key:z"}}))
        _, phone, typist, _ = self.remapping_host(kept, keys={"a": "z", "b": "x"})
        self.assertEqual(phone.welcome["keys"], {"a": "z", "b": "x"}, "what as it was means, for the page")
        for wrong in ({"b": "home", "to": "key:space"}, {"b": "a", "to": "key:nope"}, {"b": "a", "to": "mouse:back"},
                      {"b": "a", "to": "pad:b"}, {"b": "a", "to": 5}):
            phone.send(dict(wrong, t="remap"))
        self.assertIsNone(phone.read(0.4), "none of those is taken")
        phone.send({"t": "remap", "b": "a", "to": "key:f1"})
        phone.send({"t": "remap", "b": "start", "to": "key:esc"})
        phone.read(), phone.read()
        phone.press("a")  # held as its key is taken back: let go, not left down
        self.assertTrue(until(lambda: typist.events == [("f1", True)]))
        phone.send({"t": "remap", "b": "a", "to": ""})
        self.assertEqual(phone.read(), {"t": "remaps", "map": {"start": "key:esc"}})
        self.assertEqual(typist.events, [("f1", True), ("f1", False)])
        phone.send({"t": "remap-reset"})
        self.assertEqual(phone.read(), {"t": "remaps", "map": {}})
        self.assertEqual(json.loads(kept.read_text()), {"other-game": {"a": "key:z"}}, "other games' are left")

    def test_a_tap_on_home_does_nothing(self) -> None:
        phone = self.phone()
        phone.press("home")
        time.sleep(0.3)
        phone.press("home", False)
        time.sleep(pad_host.HOME_HOLD + 0.3)
        self.assertFalse(self.host.home_asked())

    def test_home_held_by_a_phone_that_drops_does_not_count(self) -> None:
        phone = self.phone()
        phone.press("home")
        time.sleep(0.3)
        phone.close()
        time.sleep(pad_host.HOME_HOLD + 0.3)
        self.assertFalse(self.host.home_asked())

    # ------------------------------------------------------------------ the port

    def test_stopping_tells_the_phones_and_gives_the_port_back(self) -> None:
        phone = self.phone()
        port = self.host.port
        started = time.monotonic()
        self.host.stop()
        self.assertLess(time.monotonic() - started, 1.0)
        self.assertEqual(phone.read(), {"t": "bye"})
        self.assertEqual(phone.read(), "closed")
        self.assertTrue(self.pads[0].closed, "its controller is unplugged")
        with self.assertRaises(OSError):
            socket.create_connection(("127.0.0.1", port), timeout=1).close()
        # The menu's remote opens the same port next, as this does.
        self.open(port)

    def test_a_port_in_use_is_waited_for(self) -> None:
        # On Linux a second listener is refused: taken here by listening without
        # SO_REUSEADDR, as some other program would.
        other = socket.socket()
        other.bind(("", 0))
        other.listen(1)
        port = other.getsockname()[1]
        host = pad_host.PadHost("Cave Game", make_pad=self.make_pad, port=port, log=self.lines.append)
        host.start()
        self.addCleanup(host.stop)
        if host.wait_listening(0.6):
            other.close()
            self.skipTest("this system lets two programs listen on one port")
        other.close()
        self.assertTrue(host.wait_listening(2), "it takes the port once it is free")


class SessionTest(unittest.TestCase):
    """session.py's run_game(), with a shell command for the game."""

    def setUp(self) -> None:
        self.lines: list[str] = []
        self.folder = Path(tempfile.mkdtemp(prefix="pad-test-"))
        with socket.socket() as probe:  # a port nothing has
            probe.bind(("", 0))
            self.port = probe.getsockname()[1]
        for name, value in (("log", self.lines.append), ("PAD_PORT", self.port)):
            self.addCleanup(setattr, session, name, getattr(session, name))
            setattr(session, name, value)

    def game(self, command: str, ways) -> dict:
        return {"title": "Stand-in", "command": command, "dir": str(self.folder), "input": ways}

    # Exits 0 if it can have the port to itself, 7 if something is on it.
    TAKE_PORT = ("python3 -c \"import socket, sys\ns = socket.socket()\n"
                 "sys.exit(7 if s.connect_ex(('127.0.0.1', {port})) == 0 else 0)\"")

    def test_a_game_with_its_own_page_for_phones_finds_the_port_free(self) -> None:
        code, stopped = session.run_game(self.game(self.TAKE_PORT.format(port=self.port), ["phones", "pad"]), FakePad)
        self.assertEqual((code, stopped), (0, False))
        self.assertFalse(any("phone gamepad" in line for line in self.lines))

    def test_a_game_that_does_not_say_how_it_is_played_is_left_the_port(self) -> None:
        code, _ = session.run_game(self.game(self.TAKE_PORT.format(port=self.port), None), FakePad)
        self.assertEqual(code, 0)
        self.assertTrue(any("does not say how it is played" in line for line in self.lines))

    def test_a_game_without_a_page_gets_the_gamepad_while_it_runs_and_no_longer(self) -> None:
        code, _ = session.run_game(self.game("sleep 0.5; " + self.TAKE_PORT.format(port=self.port), ["keyboard"]), FakePad)
        self.assertEqual(code, 7, "the gamepad page was on the port while the game ran")
        with self.assertRaises(OSError):
            socket.create_connection(("127.0.0.1", self.port), timeout=1).close()
        self.assertTrue(any("played with keyboard" in line for line in self.lines))

    def test_home_on_a_phone_ends_a_game_that_will_not_be_asked_and_its_helpers(self) -> None:
        # The game and a program it started both ignore being asked to stop.
        command = "trap '' TERM; sleep 300 & echo $! > helper.pid; while :; do sleep 0.2; done"
        result: list = []
        runner = threading.Thread(
            target=lambda: result.append(session.run_game(self.game(command, ["pad"]), FakePad)))
        runner.start()
        self.assertTrue(until(lambda: (self.folder / "helper.pid").is_file() and
                              (self.folder / "helper.pid").read_text().strip(), 5))
        helper = int((self.folder / "helper.pid").read_text())

        def answers() -> bool:
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=1).close()
                return True
            except OSError:
                return False
        self.assertTrue(until(answers, 3))
        phone = Phone(self.port)
        self.addCleanup(phone.close)
        phone.press("home")
        runner.join(timeout=10)
        self.assertFalse(runner.is_alive(), "the game was stopped")
        code, stopped = result[0]
        self.assertTrue(stopped)
        self.assertEqual(code, -9, "it took a kill, since it ignored the request")
        self.assertTrue(any("return to menu requested from a phone" in line for line in self.lines), self.lines)

        def gone() -> bool:
            try:
                os.kill(helper, 0)
                return False
            except ProcessLookupError:
                return True
        self.assertTrue(until(gone, 3), "the helper went with it")
        self.assertEqual(phone.read(), {"t": "ending"})
        self.assertEqual(phone.read(), {"t": "bye"})


class TypedKeysTest(unittest.TestCase):
    """What vpad types for each character, on a US layout."""

    def test_letters_digits_and_punctuation(self) -> None:
        import vpad
        self.assertEqual(vpad.keys_for("aZ 9"), [("a", False), ("z", True), ("space", False), ("9", False)])
        self.assertEqual(vpad.keys_for("-_=+!?.,'\""), [
            ("minus", False), ("minus", True), ("equal", False), ("equal", True), ("1", True), ("slash", True),
            ("dot", False), ("comma", False), ("apostrophe", False), ("apostrophe", True)])

    def test_what_a_phone_puts_in_place_of_plain_characters(self) -> None:
        import vpad
        # Curly quotes and dashes from a phone's "smart punctuation", and accents.
        self.assertEqual(vpad.keys_for("\u2019\u201c\u2014\u00e9\u00c5"), [
            ("apostrophe", False), ("apostrophe", True), ("minus", False), ("e", False), ("a", True)])
        self.assertEqual(vpad.keys_for("\u2026"), [("dot", False)] * 3)
        self.assertEqual(vpad.keys_for("\U0001F600\u4e2d"), [], "what no US key makes is left out")


class PadKeysTest(unittest.TestCase):
    """session.PadKeys: a real controller pressing a keyboard game's keys."""

    # Voidbeat's, from PortMaster: A and B are both X.
    KEYS = {"start": "enter", "a": "x", "b": "x", "dup": "up", "ddown": "down", "dleft": "left", "dright": "right"}
    XPAD = {session.ABS_X: (-32768, 32767), session.ABS_Y: (-32768, 32767),
            session.ABS_HAT0X: (-1, 1), session.ABS_HAT0Y: (-1, 1)}
    A, B, X, START, HOME = 0x130, 0x131, 0x133, 0x13B, 0x13C

    def setUp(self) -> None:
        self.board = FakeKeyboard()
        self.lines: list[str] = []
        self.keys = session.PadKeys(self.KEYS, make_keyboard=lambda: self.board, log=self.lines.append)

    def key(self, pad: str, code: int, value: int) -> None:
        self.keys.event(pad, session.EV_KEY, code, value)

    def axis(self, pad: str, code: int, value: int) -> None:
        self.keys.event(pad, session.EV_ABS, code, value)

    def test_a_button_presses_its_key_and_lets_it_go(self) -> None:
        self.keys.take("pad1", self.XPAD, "Xbox")
        self.key("pad1", self.A, 1)
        self.key("pad1", self.A, 2)  # key repeat
        self.key("pad1", self.A, 0)
        self.assertEqual(self.board.events, [("x", True), ("x", False)])
        self.assertTrue(any("Xbox: its buttons press keys" in line for line in self.lines))

    def test_two_buttons_on_one_key_keep_it_down_until_both_let_go(self) -> None:
        self.keys.take("pad1", self.XPAD)
        self.key("pad1", self.A, 1)
        self.key("pad1", self.B, 1)
        self.key("pad1", self.A, 0)
        self.assertEqual(self.board.events, [("x", True)])
        self.key("pad1", self.B, 0)
        self.assertEqual(self.board.events, [("x", True), ("x", False)])

    def test_buttons_with_no_key_home_and_devices_not_taken_do_nothing(self) -> None:
        self.keys.take("pad1", self.XPAD)
        self.key("pad1", self.X, 1)
        self.key("pad1", self.HOME, 1)
        self.key("keyboard", self.A, 1)
        self.axis("pad1", 2, 255)  # a trigger
        self.assertEqual(self.board.events, [])

    def test_the_d_pad_as_a_hat_presses_the_arrows(self) -> None:
        self.keys.take("pad1", self.XPAD)
        self.axis("pad1", session.ABS_HAT0X, -1)
        self.axis("pad1", session.ABS_HAT0X, 1)
        self.axis("pad1", session.ABS_HAT0X, 0)
        self.axis("pad1", session.ABS_HAT0Y, -1)
        self.assertEqual(self.board.events, [("left", True), ("right", True), ("left", False),
                                             ("right", False), ("up", True)])

    def test_the_d_pad_as_buttons_presses_the_arrows(self) -> None:
        self.keys.take("pad1", {})
        self.key("pad1", 0x223, 1)  # BTN_DPAD_RIGHT
        self.key("pad1", 0x223, 0)
        self.assertEqual(self.board.events, [("right", True), ("right", False)])

    def test_the_left_stick_presses_past_half_way_and_lets_go_near_the_middle(self) -> None:
        self.keys.take("pad1", self.XPAD)
        self.axis("pad1", session.ABS_X, 15000)  # under half
        self.assertEqual(self.board.events, [])
        self.axis("pad1", session.ABS_X, 20000)
        self.axis("pad1", session.ABS_X, 14000)  # back a little: still held
        self.assertEqual(self.board.events, [("right", True)])
        self.axis("pad1", session.ABS_X, 9000)
        self.assertEqual(self.board.events, [("right", True), ("right", False)])
        self.axis("pad1", session.ABS_Y, 32767)  # down is the high end
        self.assertEqual(self.board.events[-1], ("down", True))

    def test_a_stick_from_0_to_255_has_its_middle_at_128(self) -> None:
        self.keys.take("cheap", {session.ABS_X: (0, 255)})
        self.axis("cheap", session.ABS_X, 128)
        self.axis("cheap", session.ABS_X, 10)
        self.assertEqual(self.board.events, [("left", True)])

    def test_the_stick_and_the_d_pad_on_one_arrow_hold_it_together(self) -> None:
        self.keys.take("pad1", self.XPAD)
        self.axis("pad1", session.ABS_HAT0X, 1)
        self.axis("pad1", session.ABS_X, 30000)
        self.axis("pad1", session.ABS_HAT0X, 0)
        self.assertEqual(self.board.events, [("right", True)])

    def test_an_unplugged_controller_lets_go_of_what_only_it_held(self) -> None:
        self.keys.take("pad1", self.XPAD)
        self.keys.take("pad2", self.XPAD)
        self.key("pad1", self.A, 1)
        self.key("pad1", self.START, 1)
        self.key("pad2", self.B, 1)
        self.keys.gone("pad1")
        self.assertEqual(self.board.events, [("x", True), ("enter", True), ("enter", False)])
        self.key("pad1", self.A, 0)  # from a pad gone: nothing
        self.keys.close()
        self.assertEqual(self.board.events[-1], ("x", False))

    def test_one_keyboard_for_every_controller_and_none_if_it_cannot_be_made(self) -> None:
        made: list = []
        keys = session.PadKeys(self.KEYS, make_keyboard=lambda: made.append(1) or FakeKeyboard(), log=len)
        keys.take("pad1", {})
        keys.take("pad2", {})
        self.assertEqual(len(made), 1)

        def fail():
            raise OSError("no /dev/uinput")
        lines: list[str] = []
        keys = session.PadKeys(self.KEYS, make_keyboard=fail, log=lines.append)
        keys.take("pad1", {})
        keys.event("pad1", session.EV_KEY, self.A, 1)  # nothing to press it on, and no error
        self.assertTrue(any("cannot press keys" in line for line in lines))

    def test_a_gamepad_is_a_device_with_an_a_button(self) -> None:
        # Read from wizardbox: /sys/class/input/eventN/device/capabilities/key
        seen = {
            "Microsoft Xbox Series S|X Controller": ("7cdb000000000000 0 8000000000 0 0", True),
            "Microsoft X-Box 360 pad (vpad.py)": ("7cdb000000000000 0 0 0 0", True),
            "BY Tech Gaming Keyboard": ("1000000000007 ff9f207ac14057ff febeffdfffefffff fffffffffffffffe", False),
            "BY Tech Gaming Keyboard Mouse": ("1f0000 0 0 0 0", False),
            "vc4-hdmi-0 (the TV's remote)": ("ffffc000000000 3ff 0 400000320fc200 40830c900000000 0 210300 "
                                             "49d2c040ec00 1e378000000000 8010000010000000", False),
            "vc4-hdmi-0 HDMI Jack": ("0", False),
        }
        folder = Path(tempfile.mkdtemp(prefix="caps-"))
        for name, (words, pad) in seen.items():
            (folder / "capabilities").mkdir(parents=True, exist_ok=True)
            (folder / "capabilities/key").write_text(words + "\n")
            with mock.patch.object(session, "input_device", lambda path: folder):
                self.assertEqual(session.is_gamepad("/dev/input/event9"), pad, name)
        self.assertFalse(session.is_gamepad("/dev/input/no-such-device"))


def bits_of(words: str) -> int:
    """A device's key bits from its capabilities/key, as session.key_bits reads them."""
    bits = 0
    for word in words.split():
        bits = (bits << 64) | int(word, 16)
    return bits


class LaidOutPadTest(unittest.TestCase):
    """pad_layout.py and HomeButton: a pad that comes through as a joystick, read
    through SDL's layout for it."""

    # Read from wizardbox: the SNES-style "USB Gamepad" (DragonRise, 0079:0011), its
    # capabilities/key (BTN_TRIGGER to BTN_BASE4), and SDL 2.32's line for it with
    # button labels off.
    SNES = bits_of("3ff00000000 0 0 0 0")
    LAYOUT = ("0300e9f5790000001100000010010000,Retrolink SNES Controller,a:b2,b:b1,back:b8,"
              "dpdown:+a1,dpleft:-a0,dpright:+a0,dpup:-a1,leftshoulder:b4,rightshoulder:b5,"
              "start:b9,x:b3,y:b0,hint:!SDL_GAMECONTROLLER_USE_BUTTON_LABELS:=1,")
    PATH = "/dev/input/event5"

    def test_its_buttons_are_a_gamepads_through_the_layout(self) -> None:
        codes = pad_layout.translate(self.LAYOUT, self.SNES)
        self.assertEqual(codes[0x129], session.BTN_START)  # BTN_BASE4
        self.assertEqual(codes[0x128], session.BTN_SELECT)  # BTN_BASE3
        self.assertEqual(codes[0x122], session.BTN_SOUTH)  # BTN_THUMB2, the bottom one
        self.assertEqual(len(codes), 8)  # its D-pad is on axes, read as they are
        self.assertEqual(pad_layout.translate("", self.SNES), {})

    def test_only_a_joystick_with_no_gamepad_buttons_needs_one(self) -> None:
        self.assertTrue(pad_layout.needs_layout(self.SNES))
        self.assertFalse(pad_layout.needs_layout(bits_of("7cdb000000000000 0 8000000000 0 0")))  # Xbox
        self.assertFalse(pad_layout.needs_layout(bits_of("1f0000 0 0 0 0")))  # a mouse

    def test_buttons_are_numbered_from_the_joysticks_first_then_those_below(self) -> None:
        bits = 1 << 0x121 | 1 << 0x120 | 1 << 0x110
        self.assertEqual(pad_layout.sdl_order(bits), [0x120, 0x121, 0x110])

    def home_with_the_pad(self, layouts: dict) -> tuple:
        home = session.HomeButton(ask_layouts=lambda: layouts)
        read, write = os.pipe()
        self.addCleanup(os.close, write)
        home.devices[self.PATH] = read
        with mock.patch.object(session, "key_bits", lambda path: self.SNES):
            home._lay_out([self.PATH])
        home.scanned = time.monotonic() + 1000  # leaves the real /dev/input alone
        return home, write

    def press(self, write: int, *codes: int) -> None:
        for code in codes:
            os.write(write, session.INPUT_EVENT.pack(0, 0, session.EV_KEY, code, 1))

    def test_its_start_and_select_held_for_a_second_leave_a_game(self) -> None:
        home, write = self.home_with_the_pad({self.PATH: self.LAYOUT})
        self.press(write, 0x129, 0x128)
        self.assertFalse(home.pressed(0.05))
        later = time.monotonic
        with mock.patch.object(session.time, "monotonic", lambda: later() + 1.5):
            self.assertTrue(home.pressed(0.05))
        home.close()

    def test_without_a_layout_its_buttons_are_left_as_they_are(self) -> None:
        home, write = self.home_with_the_pad({})
        self.assertEqual(home.layouts, {})
        self.press(write, 0x129, 0x128)
        home.pressed(0.05)
        later = time.monotonic
        with mock.patch.object(session.time, "monotonic", lambda: later() + 1.5):
            self.assertFalse(home.pressed(0.05))
        home.close()

    def test_it_presses_a_keyboard_games_keys_by_its_layout(self) -> None:
        board = FakeKeyboard()
        keys = session.PadKeys(PadKeysTest.KEYS, make_keyboard=lambda: board, log=len)
        home = session.HomeButton(keys, ask_layouts=lambda: {self.PATH: self.LAYOUT})
        read, write = os.pipe()
        self.addCleanup(os.close, write)
        with mock.patch.object(session, "key_bits", lambda path: self.SNES), \
                mock.patch.object(session.glob, "glob", lambda pattern: [self.PATH]), \
                mock.patch.object(session.os, "open", lambda path, flags: read):
            home._scan()
        home.scanned = time.monotonic() + 1000
        self.press(write, 0x122, 0x129)  # its bottom button, and Start
        home.pressed(0.05)
        self.assertEqual(board.events, [("x", True), ("enter", True)])
        home.close()

    def test_sdl_cannot_be_asked_gives_no_layouts(self) -> None:
        with mock.patch.object(pad_layout.subprocess, "run", side_effect=OSError("no python")):
            self.assertEqual(pad_layout.ask_sdl(), {})


class TvRemoteTest(unittest.TestCase):
    """tv_remote.py: the TV remote's keys, and a console with no TV or no cec-ctl."""

    def test_ok_back_and_play_get_keys_godot_knows(self) -> None:
        self.assertEqual(tv_remote.KEYMAP[0x00], 28)  # KEY_ENTER
        self.assertEqual(tv_remote.KEYMAP[0x0D], 158)  # KEY_BACK
        self.assertEqual(tv_remote.KEYMAP[0x46], session.KEY_PLAYPAUSE)  # a Samsung's Play/Pause
        self.assertEqual(tv_remote.KEYMAP_ENTRY.size, 40)  # struct input_keymap_entry

    def run_start(self, answers: dict, inputs=()) -> tuple[bool, list[str], bool]:
        lines: list[str] = []
        mark = Path(tempfile.mkdtemp(prefix="tv-")) / "console-tv-remote"

        def cec(adapter, *args, timeout=5.0):
            return answers.get(args, "")
        with mock.patch.object(tv_remote, "cec", cec), \
                mock.patch.object(tv_remote, "TV_MARK", mark), \
                mock.patch.object(tv_remote, "remote_inputs", lambda: list(inputs)), \
                mock.patch.object(tv_remote.glob, "glob", lambda pattern: ["/dev/cec0"]):
            answered = tv_remote.start("Game Console", lines.append)
        return answered, lines, mark.exists()

    def test_a_tv_that_answers_is_asked_to_show_the_console(self) -> None:
        answered, lines, marked = self.run_start({
            (): "\tPhysical Address           : 1.0.0.0\n",
            ("--to", "0", "--give-device-power-status"): "REPORT_POWER_STATUS (0x90):\n\tpwr-state: on (0x00)\n",
        })
        self.assertTrue(answered and marked)
        self.assertTrue(any("on its input 1.0.0.0" in line for line in lines))

    def test_no_tv_and_no_cec_ctl_change_nothing(self) -> None:
        self.assertEqual(self.run_start({(): "\tPhysical Address           : f.f.f.f\n"}), (False, [], False))
        with mock.patch.object(tv_remote.subprocess, "run", side_effect=FileNotFoundError("cec-ctl")), \
                mock.patch.object(tv_remote.glob, "glob", lambda pattern: ["/dev/cec0"]):
            lines: list[str] = []
            self.assertFalse(tv_remote.start("Game Console", lines.append))
        self.assertTrue(any("no cec-ctl" in line for line in lines))

    def test_play_pressed_three_times_quickly_leaves_a_game(self) -> None:
        # A Samsung sends each press as an 80 ms tap however long it is held.
        home = session.HomeButton(ask_layouts=dict)
        read, write = os.pipe()
        self.addCleanup(os.close, write)
        home.devices["/dev/input/event1"] = read
        home.scanned = time.monotonic() + 1000  # leaves the real /dev/input alone

        def tap() -> bool:
            os.write(write, session.INPUT_EVENT.pack(0, 0, session.EV_KEY, session.KEY_PLAYPAUSE, 1)
                     + session.INPUT_EVENT.pack(0, 0, session.EV_KEY, session.KEY_PLAYPAUSE, 0))
            return home.pressed(0.05)
        self.assertFalse(tap() or tap())
        later = time.monotonic
        with mock.patch.object(session.time, "monotonic", lambda: later() + 2.5):
            self.assertFalse(tap())  # the first two were too long ago
            self.assertFalse(tap())
            self.assertTrue(tap())
        home.close()

    def test_a_long_name_is_not_cut_short_on_the_tv(self) -> None:
        with mock.patch.dict(os.environ, {"CONSOLE_NAME": "open game console"}):
            self.assertEqual(tv_remote.tv_name(), "Game Console")
        with mock.patch.dict(os.environ, {"CONSOLE_NAME": "wizardbox"}):
            self.assertEqual(tv_remote.tv_name(), "wizardbox")


if __name__ == "__main__":
    unittest.main(verbosity=2)
