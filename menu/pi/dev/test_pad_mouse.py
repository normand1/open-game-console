#!/usr/bin/env python3
"""The console's touchpad for phones: the gamepad page's mode for a game played with a
mouse (pad_host.py, "mouse" in a game.json's "input"). From menu/pi:

    python3 -m unittest dev.test_pad_mouse -v

A stand-in mouse and keyboard note what the phones did; nothing touches /dev/uinput.
"""
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import pad_host  # noqa: E402
import session  # noqa: E402
import vpad  # noqa: E402
from test_pad_host import FakeKeyboard, FakePad, Phone, until  # noqa: E402


class FakeMouse:
    """Stands in for vpad.Mouse: it notes what it was told."""

    def __init__(self) -> None:
        self.moves: list[tuple[int, int]] = []
        self.wheels: list[int] = []
        self.events: list[tuple[str, bool]] = []
        self.closed = False

    def move(self, dx: int, dy: int) -> None:
        self.moves.append((dx, dy))

    def wheel(self, notches: int) -> None:
        self.wheels.append(notches)

    def button(self, name: str, down: bool) -> None:
        self.events.append((name, down))

    def release_all(self) -> None:
        pass

    def close(self) -> None:
        self.closed = True


class TouchpadTest(unittest.TestCase):
    def setUp(self) -> None:
        self.lines: list[str] = []
        self.mouse = FakeMouse()
        self.keyboard = FakeKeyboard()
        self.pads: list = []
        self.host = pad_host.PadHost("Heroes", make_pad=lambda: self.pads.append(FakePad()) or self.pads[-1],
                                     port=0, log=self.lines.append, mouse=True,
                                     make_mouse=lambda: self.mouse, make_typist=lambda: self.keyboard)
        self.host.start()
        self.addCleanup(self.host.stop)
        self.assertTrue(self.host.wait_listening(2))

    def phone(self, token: str = "") -> Phone:
        phone = Phone(self.host.port, token)
        self.addCleanup(phone.close)
        return phone

    def test_a_phone_is_told_it_has_a_touchpad_and_a_gamepad_and_opens_on_the_touchpad(self) -> None:
        phone = self.phone()
        self.assertEqual(phone.welcome["t"], "welcome")
        self.assertIs(phone.welcome["mouse"], True)
        self.assertIs(phone.welcome["touchpad"], True)  # the mouse was made
        self.assertIs(phone.welcome["pad"], True)       # and its controller, a switch away
        self.assertEqual(phone.welcome["start"], "touchpad")
        self.assertEqual(len(self.pads), 1)
        phone.press("a")
        self.assertTrue(until(lambda: self.pads[0].events == [("a", True)]))

    def test_a_game_that_names_the_pad_first_opens_on_the_gamepad(self) -> None:
        host = pad_host.PadHost("Keen", make_pad=FakePad, port=0, log=self.lines.append, mouse=True,
                                make_mouse=FakeMouse, touchpad_first=False)
        host.start()
        self.addCleanup(host.stop)
        self.assertTrue(host.wait_listening(2))
        phone = Phone(host.port)
        self.addCleanup(phone.close)
        self.assertEqual((phone.welcome["mouse"], phone.welcome["start"]), (True, "gamepad"))

    def test_moves_clicks_and_the_wheel_reach_the_mouse(self) -> None:
        phone = self.phone()
        phone.send({"t": "mm", "x": 12, "y": -3})
        phone.send({"t": "md", "b": "left"})
        phone.send({"t": "mu", "b": "left"})
        phone.send({"t": "md", "b": "right"})
        phone.send({"t": "mu", "b": "right"})
        phone.send({"t": "mw", "n": -2})
        self.assertTrue(until(lambda: self.mouse.wheels == [-2]))
        self.assertEqual(self.mouse.moves, [(12, -3)])
        self.assertEqual(self.mouse.events, [("left", True), ("left", False), ("right", True), ("right", False)])

    def test_what_a_phone_should_not_send_is_passed_over_or_kept_in_bounds(self) -> None:
        phone = self.phone()
        for junk in ({"t": "mm", "x": "far", "y": None}, {"t": "mm", "x": True, "y": 1e9},
                     {"t": "md", "b": "fourth"}, {"t": "mu", "b": "left"}, {"t": "mw", "n": 500},
                     {"t": "kd", "k": "rm -rf"}, {"t": "ku", "k": "f1"}):
            phone.send(junk)
        phone.send({"t": "mm", "x": 1, "y": 1})
        self.assertTrue(until(lambda: (1, 1) in self.mouse.moves))
        self.assertEqual(self.mouse.moves[0], (0, pad_host.MOVE_MOST))
        self.assertEqual(self.mouse.wheels, [10])
        self.assertEqual(self.mouse.events, [])     # a fourth button, and an up never down
        self.assertEqual(self.keyboard.events, [])  # no such key, and a key never down

    def test_keys_are_held_from_the_touchpads_keyboard(self) -> None:
        phone = self.phone()
        for message in ({"t": "kd", "k": "f1"}, {"t": "ku", "k": "f1"}, {"t": "kd", "k": "ctrl"},
                        {"t": "md", "b": "left"}, {"t": "mu", "b": "left"}, {"t": "ku", "k": "ctrl"}):
            phone.send(message)
        self.assertTrue(until(lambda: len(self.keyboard.events) == 4))
        self.assertEqual(self.keyboard.events, [("f1", True), ("f1", False), ("ctrl", True), ("ctrl", False)])
        self.assertTrue(all(key in vpad.KEYS for key in pad_host.HELD_KEYS))

    def test_a_phone_that_drops_lets_go_of_what_it_held_unless_another_holds_it(self) -> None:
        one, two = self.phone("phone-one-token"), self.phone("phone-two-token")
        one.send({"t": "md", "b": "left"})
        one.send({"t": "kd", "k": "shift"})
        two.send({"t": "md", "b": "right"})
        two.send({"t": "md", "b": "left"})
        self.assertTrue(until(lambda: ("right", True) in self.mouse.events and ("shift", True) in self.keyboard.events))
        one.close()
        self.assertTrue(until(lambda: ("shift", False) in self.keyboard.events))
        self.assertNotIn(("left", False), self.mouse.events)  # the other phone still holds it
        two.close()
        self.assertTrue(until(lambda: ("left", False) in self.mouse.events and ("right", False) in self.mouse.events))

    def test_the_mouse_goes_when_the_game_ends(self) -> None:
        self.host.stop()
        self.assertTrue(self.mouse.closed)

    def test_the_page_draws_a_touchpad_for_it(self) -> None:
        page = (HERE.parent / "pad" / "index.html").read_text()
        for part in ('id="touch"', 'data-m="left"', 'data-m="right"', 'id="mkbd"', 'id="mhome"', "t: 'mm'",
                     'id="topad"', 'id="togame"'):
            self.assertIn(part, page)


class MouseGameTest(unittest.TestCase):
    """session.run_game() for a game whose game.json says it is played with a mouse."""

    def test_its_phones_get_the_touchpad(self) -> None:
        lines: list[str] = []
        folder = Path(tempfile.mkdtemp(prefix="pad-mouse-test-"))
        made: list = []
        for name, value in (("log", lines.append), ("PAD_PORT", 0)):
            self.addCleanup(setattr, session, name, getattr(session, name))
            setattr(session, name, value)
        original = pad_host.PadHost.__init__

        def noting(host, *args, **kwargs):  # the host session.py makes, with a stand-in mouse
            kwargs["make_mouse"] = lambda: made.append(FakeMouse()) or made[-1]
            original(host, *args, **kwargs)
        self.addCleanup(setattr, pad_host.PadHost, "__init__", original)
        pad_host.PadHost.__init__ = noting
        game = {"title": "Heroes", "command": "sleep 0.3", "dir": str(folder), "input": ["mouse", "keyboard"]}
        code, _ = session.run_game(game, FakePad)
        self.assertEqual(code, 0)
        self.assertTrue(any("a touchpad, for a game played with a mouse, and the gamepad (the touchpad first)" in line
                            for line in lines), lines)
        self.assertEqual(len(made), 1)
        self.assertTrue(made[0].closed)
        game["input"] = ["pad", "mouse", "keyboard"]
        session.run_game(game, FakePad)
        self.assertTrue(any("(the gamepad first)" in line for line in lines), lines)


if __name__ == "__main__":
    unittest.main()
