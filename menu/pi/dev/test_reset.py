#!/usr/bin/env python3
"""Tests for reset.py against a made-up home folder and a stand-in for nmcli, so they
run on any computer:

    python3 dev/test_reset.py
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESET = HERE.parent / "reset.py"

# Answers as NetworkManager 1.52 did on wizardbox, and notes each delete.
FAKE_NMCLI = """#!/usr/bin/env python3
import sys
from pathlib import Path
log = Path(__file__).with_name("nmcli.log")
args = sys.argv[1:]
with log.open("a") as out:
    out.write(" ".join(args) + "\\n")
if args[:5] == ["-t", "-f", "UUID,TYPE,NAME", "connection", "show"]:
    print("9a2bd5a7:802-3-ethernet:Wired connection 1")
    print("5e3e824e:802-11-wireless:Elmwood")
    print("17226a17:loopback:lo")
    print("7a8075ca:802-11-wireless:Cafe\\\\: free")
"""

INDEX = {"games": [
    {"id": "spelunky", "saves": ["~/.config/Spelunky"], "run": {"program": "x"}},
    {"id": "sonic", "run": {"program": "y", "seed": [{"file": "~/.config/Sonic/settings.ini", "text": ""}]}},
    {"id": "bad", "saves": ["~/", "/etc", "~/../elsewhere"], "run": {"program": "z"}},
]}


class ResetTest(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp())
        self.home = self.dir / "home"
        nmcli = self.dir / "nmcli"
        nmcli.write_text(FAKE_NMCLI)
        nmcli.chmod(0o755)
        made = {
            "games/get-games/game.json": "{}",
            "games/get-games/index/games.json": json.dumps(INDEX),
            "games/wizard-siege/game.json": "{}",
            "games/punch-quarry/game.json": "{}",
            "games/itch-spelunky/game.json": "{}",
            "games/itch-sonic/game.json": "{}",
            "games/usb-tetro/game.json": "{}",
            "store/butler.db": "x", "store/butler.db-wal": "x",
            "store/installs/spelunky/file": "x", "store/covers/sonic.png": "x",
            "store/logs/butler.log": "x",
            "store/butler/15.32.0/butler": "x", "store/runtimes/box64-0.4.4/box64": "x",
            ".local/share/godot/app_userdata/Wizard Siege/save.json": "x",
            ".local/share/godot/export_templates/x": "x",
            ".config/console/guide-seen": "", ".config/console/played.json": "{}",
            ".config/Spelunky/stats.txt": "x", ".config/Sonic/save0.ini": "x",
            ".config/other-program/keep": "x",
            "console/session.py": "x", "godot/godot": "x",
            "elsewhere/keep": "x",
        }
        for name, text in made.items():
            path = self.home / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        # Beside the home folder, where "~/../elsewhere" in the index points.
        (self.dir / "elsewhere").mkdir()
        (self.dir / "elsewhere" / "keep").write_text("x")

    def reset(self, *args: str) -> tuple[int, list[str]]:
        env = dict(os.environ, CONSOLE_HOME=str(self.home), NMCLI=str(self.dir / "nmcli"))
        done = subprocess.run([sys.executable, str(RESET), *args], env=env, capture_output=True,
                              text=True, timeout=60)
        return done.returncode, done.stdout.splitlines()

    def deletes(self) -> list[str]:
        log = self.dir / "nmcli.log"
        lines = log.read_text().splitlines() if log.exists() else []
        return [line for line in lines if " delete " in f" {line} "]

    GONE = ["store/butler.db", "store/butler.db-wal", "store/installs", "store/covers", "store/logs",
            "games/itch-spelunky", "games/itch-sonic", "games/usb-tetro",
            ".local/share/godot/app_userdata", ".config/Spelunky", ".config/Sonic", ".config/console"]
    KEPT = ["games/get-games/game.json", "games/wizard-siege/game.json", "games/punch-quarry/game.json",
            "store/butler/15.32.0/butler", "store/runtimes/box64-0.4.4/box64",
            ".local/share/godot/export_templates/x", ".config/other-program/keep",
            "console/session.py", "godot/godot", "elsewhere/keep"]

    def test_the_dry_run_lists_everything_and_deletes_nothing(self) -> None:
        code, lines = self.reset("--dry-run")
        self.assertEqual(code, 0)
        self.assertEqual([line for line in lines if line.startswith("wifi ")], ["wifi Elmwood", "wifi Cafe: free"])
        listed = {line[len("path "):] for line in lines if line.startswith("path ")}
        self.assertEqual(listed, {str(self.home / name) for name in self.GONE})
        for name in self.GONE + self.KEPT:
            self.assertTrue((self.home / name).exists(), name)
        self.assertEqual(self.deletes(), [])

    def test_a_reset_deletes_what_it_listed_and_keeps_the_rest(self) -> None:
        code, lines = self.reset()
        self.assertEqual(code, 0, lines)
        for name in self.GONE:
            self.assertFalse((self.home / name).exists(), name)
        for name in self.KEPT:
            self.assertTrue((self.home / name).exists(), name)
        self.assertEqual(self.deletes(), ["connection delete uuid 5e3e824e", "connection delete uuid 7a8075ca"])

    def test_a_second_reset_finds_nothing_left_but_the_networks(self) -> None:
        self.reset()
        code, lines = self.reset("--dry-run")
        self.assertEqual(code, 0)
        self.assertEqual([line for line in lines if line.startswith("path ")], [])

    def test_saves_outside_the_home_folder_are_never_named(self) -> None:
        self.reset()
        self.assertTrue((self.dir / "elsewhere" / "keep").exists())
        _, lines = self.reset("--dry-run")
        for line in lines:
            if line.startswith("path "):
                path = Path(line[len("path "):])
                self.assertIn(self.home, path.parents)
                self.assertNotEqual(path, self.home)


if __name__ == "__main__":
    unittest.main()
