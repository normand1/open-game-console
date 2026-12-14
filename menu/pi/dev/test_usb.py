#!/usr/bin/env python3
"""Tests for usb.py, with a folder standing in for the stick (CONSOLE_USB_FAKE), so
they run on any computer:

    python3 dev/test_usb.py
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
USB = HERE.parent / "usb.py"


class UsbTest(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp())
        self.stick = self.dir / "stick"
        self.games = self.dir / "games"
        (self.games / "wizard-siege").mkdir(parents=True)
        for game_id, title in (("tetro", "Tetro"), ("cave-run", "Cave Run")):
            folder = self.stick / "console-games" / game_id
            (folder / "data").mkdir(parents=True)
            (folder / "game.json").write_text(json.dumps({"title": title, "command": "true", "input": ["pad"]}))
            (folder / "data" / "level.bin").write_bytes(b"x" * 5000)
        (self.stick / "console-games" / "Not An Id").mkdir()
        (self.stick / "console-games" / "Not An Id" / "game.json").write_text("{}")
        (self.stick / "console-games" / "no-json").mkdir()
        (self.stick / "photos").mkdir()

    def usb(self, *args: str, **env: str) -> dict:
        out = self.dir / "answer.json"
        environ = dict(os.environ, CONSOLE_USB_FAKE=str(self.stick), GAMES_DIR=str(self.games), **env)
        subprocess.run([sys.executable, str(USB), *args, f"--out={out}"], env=environ, check=True, timeout=60)
        return json.loads(out.read_text())

    def leftovers(self) -> list:
        return sorted(p.name for p in self.games.iterdir() if p.name.startswith("."))

    def test_look_lists_the_games_on_the_stick(self) -> None:
        answer = self.usb("look")
        self.assertTrue(answer["ok"])
        self.assertEqual(len(answer["sticks"]), 1)
        games = answer["sticks"][0]["games"]
        self.assertEqual([(g["id"], g["title"], g["installed"]) for g in games],
                         [("cave-run", "Cave Run", False), ("tetro", "Tetro", False)])
        self.assertGreater(games[0]["size"], 5000)
        self.assertEqual(answer["installed"], [])

    def test_a_stick_with_nothing_for_the_console(self) -> None:
        import shutil
        shutil.rmtree(self.stick / "console-games")
        answer = self.usb("look")
        self.assertEqual(answer, {"ok": True, "sticks": [], "installed": []})

    def test_copy_installs_whole_games_beside_the_others(self) -> None:
        answer = self.usb("copy", "fake", "tetro", "cave-run")
        self.assertTrue(answer["ok"], answer)
        self.assertEqual(answer["copied"], ["tetro", "cave-run"])
        self.assertTrue((self.games / "usb-tetro" / "data" / "level.bin").is_file())
        self.assertTrue((self.games / "wizard-siege").is_dir())
        self.assertEqual(self.leftovers(), [])
        self.assertEqual([g["installed"] for g in self.usb("look")["sticks"][0]["games"]], [True, True])

    def test_a_camera_game_adds_motion_tracking_test_once_under_apps(self) -> None:
        (self.games / "get-games").symlink_to(HERE.parents[2] / "store" / "pi", target_is_directory=True)
        self.usb("copy", "fake", "tetro")
        app = self.games / "motion-tracking"
        self.assertFalse(app.exists())
        listing = {"title": "Wave", "command": "true", "input": ["pad", "hands"]}
        (self.stick / "console-games" / "cave-run" / "game.json").write_text(json.dumps(listing))
        answer = self.usb("copy", "fake", "cave-run")
        self.assertTrue(answer["ok"], answer)
        self.assertEqual(json.loads((app / "game.json").read_text())["title"], "Motion Tracking Test")
        self.assertEqual([game["id"] for game in answer["installed"]], ["cave-run", "tetro"])
        self.usb("remove", "cave-run")
        self.assertTrue((app / "app" / "project.godot").is_file())

    def test_not_enough_room_copies_nothing(self) -> None:
        answer = self.usb("copy", "fake", "tetro", CONSOLE_USB_SPARE=str(10 ** 15))
        self.assertEqual(answer["why"], "room")
        self.assertFalse((self.games / "usb-tetro").exists())
        self.assertEqual(self.leftovers(), [])

    def test_a_copy_cut_off_halfway_leaves_nothing(self) -> None:
        # A file that cannot be read stands in for a stick pulled out during the copy.
        broken = self.stick / "console-games" / "tetro" / "data" / "gone.bin"
        broken.write_bytes(b"y" * 100)
        broken.chmod(0)
        try:
            answer = self.usb("copy", "fake", "tetro")
        finally:
            broken.chmod(0o644)
        self.assertEqual(answer["why"], "copy")
        self.assertFalse((self.games / "usb-tetro").exists())
        self.assertEqual(self.leftovers(), [])

    def test_a_game_no_longer_on_the_stick(self) -> None:
        self.assertEqual(self.usb("copy", "fake", "nothing-here")["why"], "gone")

    def test_remove_takes_away_only_a_game_from_a_stick(self) -> None:
        self.usb("copy", "fake", "tetro")
        answer = self.usb("remove", "tetro")
        self.assertTrue(answer["ok"])
        self.assertFalse((self.games / "usb-tetro").exists())
        self.assertEqual(self.usb("remove", "../wizard-siege")["why"], "bad id")
        self.assertTrue((self.games / "wizard-siege").is_dir())
        self.assertEqual(self.usb("remove", "tetro")["why"], "gone")


if __name__ == "__main__":
    unittest.main()
