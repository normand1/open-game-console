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
            "games/get-games/motion-tracking/game.json": "{}",
            "games/get-games/index/games.json": json.dumps(INDEX),
            "games/wizard-siege/game.json": "{}",
            "games/punch-quarry/game.json": "{}",
            "games/itch-spelunky/game.json": "{}",
            "games/itch-sonic/game.json": "{}",
            "games/usb-tetro/game.json": "{}",
            "games/gog-1207658753/game.json": "{}", "games/archive-msdos_Keen_1990/game.json": "{}",
            "games/portmaster-cavestory/game.json": "{}",
            "games/motion-punch-quarry/game.json": "{}",
            "games/.gog-1207658999.part/game.json": "{}",  # an install the power stopped
            # Sent from a computer: a ROM, a game made for the console, and one arriving.
            "games/rom-snes-racer/Racer.sfc": "x", "games/sent-cave-hop/game.json": "{}",
            "store/sent/sent.json": "{}", "store/sent/inbox/3f9a/files/Half.gba": "x",
            "store/roms/saves/Racer.srm": "x", "store/roms/retroarch.cfg": "x",
            ".config/retroarch/retroarch.cfg": "x",
            "store/runtimes/retroarch-profiles/udev/a-pad.cfg": "x",
            "store/butler.db": "x", "store/butler.db-wal": "x",
            "store/installs/spelunky/file": "x", "store/covers/sonic.png": "x",
            "store/shipped/9f1c.json": "{}",
            "store/logs/butler.log": "x",
            "store/gog/auth.json": '{"refresh_token": "x"}', "store/gog/library.json": "{}",
            "store/gog/games/1207658753/SAVE.DAT": "x",
            "store/archive/games/msdos_Keen_1990/KEEN1.EXE": "x", "store/archive/popular.json": "{}",
            "store/portmaster/ports/cavestory/Profile.dat": "x", "store/portmaster/ports.json": "{}",
            "store/motion/downloads/punch-quarry.zip.part": "x",
            # The hand tracker Motion Tracking's first game fetched: a program, which stays.
            "console-motion/venv/bin/console-motion": "x",
            "store/config.json": '{"gog": true, "archive": true}',
            "store/butler/15.32.0/butler": "x", "store/runtimes/box64-0.4.4/box64": "x",
            "store/runtimes/innoextract-1.13.0/innoextract": "x",
            ".local/share/scummvm/saves/monkey.s01": "x", ".config/scummvm/scummvm.ini": "x",
            ".local/share/godot/app_userdata/Wizard Siege/save.json": "x",
            ".local/share/godot/export_templates/x": "x",
            # A streaming service's sign-in, in the browser's own profile for it.
            ".local/share/console-streaming/youtube/Default/Cookies": "x",
            ".local/share/console-streaming/youtube/Default/Preferences": "{}",
            # Steam Link's pairing with a computer and its settings, which go, and Valve's
            # app, a program, which stays.
            ".local/share/Valve Corporation/SteamLink/paired_steamid.txt": "x",
            ".config/Valve Corporation/SteamLink.conf": "x",
            ".local/share/SteamLink/bin/shell": "x",
            ".config/console/guide-seen": "", ".config/console/played.json": "{}",
            ".config/console/computers.json": "{}", ".config/console/stream.json": "{}",
            ".config/Spelunky/stats.txt": "x", ".config/Sonic/save0.ini": "x",
            ".config/other-program/keep": "x",
            "console/session.py": "x", "godot/godot": "x",
            "elsewhere/keep": "x",
        }
        for name, text in made.items():
            path = self.home / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        (self.home / "games/motion-tracking").symlink_to("get-games/motion-tracking", target_is_directory=True)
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

    GONE = ["store/butler.db", "store/butler.db-wal", "store/installs", "store/shipped", "store/covers",
            "store/logs", "store/gog", "store/archive", "store/portmaster", "store/motion", "store/config.json",
            "store/sent", "store/roms", "games/rom-snes-racer", "games/sent-cave-hop", ".config/retroarch",
            "games/itch-spelunky", "games/itch-sonic", "games/usb-tetro",
            "games/gog-1207658753", "games/archive-msdos_Keen_1990", "games/portmaster-cavestory",
            "games/motion-punch-quarry", "games/motion-tracking", "games/.gog-1207658999.part",
            ".local/share/godot/app_userdata", ".local/share/scummvm", ".config/scummvm",
            ".local/share/console-streaming", ".local/share/Valve Corporation", ".config/Valve Corporation",
            ".config/Spelunky", ".config/Sonic", ".config/console"]
    KEPT = ["games/get-games/game.json", "games/wizard-siege/game.json", "games/punch-quarry/game.json",
            "games/get-games/motion-tracking/game.json",
            "store/butler/15.32.0/butler", "store/runtimes/box64-0.4.4/box64",
            "store/runtimes/innoextract-1.13.0/innoextract", "store/runtimes/retroarch-profiles/udev/a-pad.cfg",
            ".local/share/godot/export_templates/x", ".config/other-program/keep",
            "console-motion/venv/bin/console-motion", ".local/share/SteamLink/bin/shell",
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

    def test_no_sign_in_and_no_source_turned_on_outlasts_a_reset(self) -> None:
        """A console handed on: the next owner is signed in to nothing, and the sources
        its last owner turned on (GOG, the Internet Archive) are off again."""
        self.reset()
        store = self.home / "store"
        self.assertEqual(sorted(child.name for child in store.iterdir()), ["butler", "runtimes"])
        left = [path for path in self.home.rglob("*") if path.is_file() and "token" in path.read_text()]
        self.assertEqual(left, [])
        installed = [child.name for child in (self.home / "games").iterdir()]
        self.assertEqual(sorted(installed), ["get-games", "punch-quarry", "wizard-siege"])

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
