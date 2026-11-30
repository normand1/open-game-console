#!/usr/bin/env python3
"""Tests when session.py tells the menu to look for a newer version of the console's
software (--look-for-update): each menu of a start, until one of them has looked and
left its mark. Runs on the Mac or the Pi:

    python3 dev/test_update_look.py

The menu here is a stand-in that writes down what it was started with. What the real
one does with the word is launcher.gd's _look_for_update, seen with CONSOLE_UPDATE_FAKE.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
os.environ.setdefault("CONSOLE_STATE_DIR", tempfile.mkdtemp())
import session  # noqa: E402

# Stands in for Godot: notes its arguments, and leaves the mark if it is told to.
MENU = """#!/bin/sh
for arg in "$@"; do echo "$arg"; done >"$SAID"
[ -z "${LOOKS:-}" ] || : >"$LOOKED"
echo '{"action": "exit"}' >"$NEXT"
"""


class UpdateLookTest(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="update-look-"))
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        menu = self.root / "menu.sh"
        menu.write_text(MENU)
        menu.chmod(0o755)
        self.said = self.root / "said"
        for name, value in (("GODOT", str(menu)), ("NEXT", self.root / "next.json"),
                            ("DREW", self.root / "drew"), ("LOOKED", self.root / "looked"),
                            ("UPDATE_PENDING", self.root / "update-pending")):
            was = getattr(session, name)
            self.addCleanup(lambda name=name, was=was: setattr(session, name, was))
            setattr(session, name, value)
        for name, value in (("SAID", self.said), ("NEXT", session.NEXT), ("LOOKED", session.LOOKED)):
            was = os.environ.get(name)
            self.addCleanup(lambda name=name, was=was: os.environ.pop(name, None) if was is None
                            else os.environ.__setitem__(name, was))
            os.environ[name] = str(value)
        self.addCleanup(lambda: os.environ.pop("LOOKS", None))

    def told(self) -> bool:
        """Runs one menu, and says whether it was told to look."""
        self.assertEqual(session.run_menu(False, "", ""), {"action": "exit"})
        return "--look-for-update" in self.said.read_text().splitlines()

    def test_every_menu_is_told_to_look_until_one_has(self) -> None:
        self.assertTrue(self.told())
        self.assertTrue(self.told(), "a menu left before it had looked, and the next was not told to")
        os.environ["LOOKS"] = "1"
        self.assertTrue(self.told())  # this one looks
        self.assertFalse(self.told(), "the menu after one that looked was told to look again")
        self.assertFalse(self.told())

    def test_the_word_comes_after_the_dashes_with_the_menus_own(self) -> None:
        self.told()
        said = self.said.read_text().splitlines()
        self.assertGreater(said.index("--look-for-update"), said.index("--"))


if __name__ == "__main__":
    unittest.main()
