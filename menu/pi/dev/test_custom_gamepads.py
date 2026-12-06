#!/usr/bin/env python3
"""Custom gamepads: the layouts in gamepads/ (custom_gamepads.py), and how the console
offers them to phones (pad_host.py, pad/index.html). From menu/pi:

    python3 -m unittest dev.test_custom_gamepads -v

The first test checks every layout in gamepads/, so a new one is checked with the rest.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import custom_gamepads  # noqa: E402
import pad_host  # noqa: E402
import session  # noqa: E402
from test_pad_host import FakeKeyboard, FakePad, Phone, until  # noqa: E402

GOOD = {
    "name": "Hoverskid",
    "about": "Arrows steer.",
    "games": ["archive-traffic-department-2192-1994"],
    "controls": [
        {"type": "dpad", "x": 0.15, "y": 0.5, "size": 0.8,
         "keys": {"up": "up", "down": "down", "left": "left", "right": "right"}},
        {"type": "button", "label": "Fire", "x": 0.85, "y": 0.6, "size": 0.4, "key": "ctrl", "color": "coral"},
        {"type": "button", "label": "Jump", "x": 0.7, "y": 0.6, "size": 0.3, "button": "a", "toggle": True},
        {"type": "dpad", "x": 0.5, "y": 0.5, "size": 0.3, "pad": True},
    ],
}


def changed(**changes) -> dict:
    layout = json.loads(json.dumps(GOOD))
    layout.update(changes)
    return layout


def with_control(**changes) -> dict:
    layout = json.loads(json.dumps(GOOD))
    layout["controls"][1].update(changes)
    return layout


class LayoutTest(unittest.TestCase):
    def test_every_layout_in_the_index_is_good(self) -> None:
        files = sorted(custom_gamepads.FOLDER.glob("*.json"))
        self.assertTrue(files, "gamepads/ holds layouts")
        for file in files:
            with self.subTest(file.name):
                layout = custom_gamepads.read(file)
                self.assertTrue(layout["games"])

    def test_a_good_layout_comes_back_whole_with_its_defaults(self) -> None:
        layout = custom_gamepads.check(GOOD, "hoverskid")
        self.assertEqual((layout["id"], layout["name"], layout["by"]), ("hoverskid", "Hoverskid", ""))
        fire = layout["controls"][1]
        self.assertEqual((fire["key"], fire["w"], fire["toggle"], fire["color"]), ("ctrl", 1.0, False, "coral"))
        self.assertEqual(layout["controls"][3]["pad"], True)
        # The phone's strip of menu buttons is at the top unless a layout says the foot.
        self.assertEqual(layout["strip"], "top")
        self.assertEqual(custom_gamepads.check(changed(strip="bottom"))["strip"], "bottom")

    def test_mistakes_are_refused_saying_what(self) -> None:
        for layout, words in (
                (changed(colour="red"), "colour"),
                (changed(games=[]), '"games"'),
                (changed(games=["Has Spaces"]), '"games"'),
                (changed(name="x" * 25), '"name"'),
                (changed(controls=[]), '"controls"'),
                (changed(strip="left"), '"strip"'),
                (changed(controls=[GOOD["controls"][1]] * 17), '"controls"'),
                (with_control(key="rm -rf"), "not a key the console has"),
                (with_control(button="a"), "one of the two"),
                (with_control(x=1.5), '"x"'),
                (with_control(size=0.01), '"size"'),
                (with_control(toggle="yes"), '"toggle"'),
                (with_control(color="pink"), '"color"'),
                (with_control(label=""), '"label"'),
                (with_control(type="slider"), '"type"'),
                (with_control(onpress="alert(1)"), "onpress"),
        ):
            with self.subTest(words):
                with self.assertRaises(ValueError) as caught:
                    custom_gamepads.check(layout)
                self.assertIn(words, str(caught.exception))
        bad_pad = json.loads(json.dumps(GOOD))
        bad_pad["controls"][0]["keys"].pop("left")
        with self.assertRaises(ValueError):
            custom_gamepads.check(bad_pad)

    def test_a_game_gets_its_own_layouts_and_a_broken_file_is_left_out(self) -> None:
        folder = Path(tempfile.mkdtemp())
        (folder / "b-layout.json").write_text(json.dumps(changed(name="Second")))
        (folder / "a-layout.json").write_text(json.dumps(changed(name="First")))
        (folder / "other.json").write_text(json.dumps(changed(games=["another-game"])))
        (folder / "broken.json").write_text("{ not json")
        lines: list = []
        found = custom_gamepads.for_game("archive-traffic-department-2192-1994", folder, lines.append)
        self.assertEqual([layout["name"] for layout in found], ["First", "Second"])
        self.assertTrue(any("broken.json left out" in line for line in lines), lines)
        self.assertEqual(custom_gamepads.for_game("no-such-game", folder, lines.append), [])


    def test_a_family_of_games_is_named_by_how_their_folders_start(self) -> None:
        # The ROMs a computer sends are named by the console: rom-<system>-<name>.
        folder = Path(tempfile.mkdtemp())
        (folder / "family.json").write_text(json.dumps(changed(name="Aa family", games=["rom-snes-*"], first=True)))
        (folder / "own.json").write_text(json.dumps(changed(name="Zz its own", games=["rom-snes-one-game"])))
        found = custom_gamepads.for_game("rom-snes-one-game", folder, len)
        # The one made for the game itself is listed before its family's.
        self.assertEqual([layout["name"] for layout in found], ["Zz its own", "Aa family"])
        self.assertEqual([layout["first"] for layout in found], [False, True])
        self.assertEqual([layout["name"] for layout in custom_gamepads.for_game("rom-snes-another", folder, len)],
                         ["Aa family"])
        for other in ("rom-snes", "rom-snesx-game", "rom-nes-one-game", "xrom-snes-one-game"):
            self.assertEqual(custom_gamepads.for_game(other, folder, len), [], other)
        for bad in ("*", "rom*", "-*", "rom-*-x", "Rom-*", "rom-**"):
            with self.assertRaises(ValueError, msg=bad):
                custom_gamepads.check(changed(games=[bad]))
        with self.assertRaises(ValueError):
            custom_gamepads.check(changed(first="yes"))

    def test_each_system_a_computer_sends_roms_for_has_its_own_pad(self) -> None:
        # store/pi/portal/roms.py names a ROM's folder rom-<system>-<name>; each system's
        # layout is what a phone opens on, and presses only the gamepad's own buttons,
        # since RetroArch reads a gamepad.
        systems = ("nes", "snes", "gb", "gbc", "gba", "genesis", "sms", "gg")
        for system in systems:
            found = custom_gamepads.for_game(f"rom-{system}-some-game", log=len)
            self.assertEqual(len(found), 1, system)
            self.assertTrue(found[0]["first"], system)
            for control in found[0]["controls"]:
                self.assertTrue(control.get("pad") or "button" in control, (system, control))
            pressed = [control["button"] for control in found[0]["controls"] if "button" in control]
            self.assertEqual(len(pressed), len(set(pressed)), (system, pressed))
            self.assertIn("start", pressed, system)
        # The Super Nintendo's L and R are at the phone's top edge, with the strip below.
        snes = custom_gamepads.for_game("rom-snes-some-game", log=len)[0]
        self.assertEqual(snes["strip"], "bottom")
        for control in snes["controls"]:
            if control.get("button") in ("lb", "rb"):
                self.assertLessEqual(control["y"] - control["size"] / 2, 0.01, control)


class CoverTest(unittest.TestCase):
    def test_the_printed_cover_was_drawn_for_the_super_nintendos_controls_as_they_are(self) -> None:
        """A printed front for a phone has a button over each of this layout's controls
        (phone-cover/README.md). Move one here and the cover in somebody's hand presses
        nothing: measure and draw it again (phone-cover/measure.py), and say so."""
        drawn = json.loads((HERE.parent.parent.parent / "phone-cover" / "targets.json").read_text())
        layout = json.loads((HERE.parent / drawn["layout"]).read_text())
        self.assertEqual(layout["controls"], drawn["controls"])
        self.assertEqual(layout.get("strip"), "bottom")


class HostTest(unittest.TestCase):
    def setUp(self) -> None:
        self.keyboard = FakeKeyboard()
        self.made: list = []
        layout = custom_gamepads.check(GOOD, "hoverskid")
        self.host = pad_host.PadHost("Traffic Department 2192", make_pad=FakePad, port=0, log=len,
                                     make_typist=lambda: self.made.append(1) or self.keyboard,
                                     game="archive-traffic-department-2192-1994", layouts=[layout])
        self.host.start()
        self.addCleanup(self.host.stop)
        self.assertTrue(self.host.wait_listening(2))

    def test_a_phone_is_sent_the_games_layouts(self) -> None:
        phone = Phone(self.host.port)
        self.addCleanup(phone.close)
        self.assertEqual(phone.welcome["game"], "archive-traffic-department-2192-1994")
        self.assertEqual([layout["name"] for layout in phone.welcome["layouts"]], ["Hoverskid"])
        self.assertEqual(self.made, [1])  # the keyboard was made as the game started

    def test_its_buttons_hold_any_key_the_console_has_and_nothing_else(self) -> None:
        phone = Phone(self.host.port)
        self.addCleanup(phone.close)
        for message in ({"t": "kd", "k": "y"}, {"t": "ku", "k": "y"}, {"t": "kd", "k": "insert"},
                        {"t": "kd", "k": "no-such-key"}, {"t": "ku", "k": "insert"}):
            phone.send(message)
        self.assertTrue(until(lambda: len(self.keyboard.events) == 4))
        self.assertEqual(self.keyboard.events, [("y", True), ("y", False), ("insert", True), ("insert", False)])

    def test_a_game_with_none_sends_none(self) -> None:
        host = pad_host.PadHost("Other", make_pad=FakePad, port=0, log=len)
        host.start()
        self.addCleanup(host.stop)
        self.assertTrue(host.wait_listening(2))
        phone = Phone(host.port)
        self.addCleanup(phone.close)
        self.assertEqual(phone.welcome["layouts"], [])


class SessionTest(unittest.TestCase):
    def test_the_game_starting_gets_its_layouts_from_the_index(self) -> None:
        folder = Path(tempfile.mkdtemp())
        (folder / "stand-in.json").write_text(json.dumps(changed(name="Stand-in pad")))
        lines: list = []
        given: list = []
        for name, value in (("log", lines.append), ("PAD_PORT", 0)):
            self.addCleanup(setattr, session, name, getattr(session, name))
            setattr(session, name, value)
        self.addCleanup(setattr, custom_gamepads, "FOLDER", custom_gamepads.FOLDER)
        custom_gamepads.FOLDER = folder
        original = pad_host.PadHost.__init__

        def noting(host, *args, **kwargs):
            given.append(kwargs.get("layouts"))
            kwargs["make_typist"] = FakeKeyboard
            original(host, *args, **kwargs)
        self.addCleanup(setattr, pad_host.PadHost, "__init__", original)
        pad_host.PadHost.__init__ = noting
        game = {"id": "archive-traffic-department-2192-1994", "title": "Traffic Department 2192",
                "command": "sleep 0.2", "dir": str(folder), "input": ["pad", "keyboard"]}
        session.run_game(game, FakePad)
        self.assertEqual([layout["name"] for layout in given[0]], ["Stand-in pad"])  # from the index it was given
        self.assertTrue(any("custom gamepads for archive-traffic-department-2192-1994: Stand-in pad" in line
                            for line in lines), lines)


class PageTest(unittest.TestCase):
    def test_the_page_offers_the_choice(self) -> None:
        page = (HERE.parent / "pad" / "index.html").read_text()
        for part in ('id="chooser"', 'id="pick"', 'id="area"', "function buildCustom", "console-pad-choice:",
                     "l.first === true", "custom.strip === 'bottom'"):
            self.assertIn(part, page)


if __name__ == "__main__":
    unittest.main()
