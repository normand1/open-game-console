"""Check the Orange Pi 4 Pro launch using a stand-in Box64 and HDMI screen."""
import json
import os
from pathlib import Path
import shlex
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import short_hike as hike  # noqa: E402


def listing(size=hike.MENU):
    return f"""Screen 0: current {size}
HDMI-1 connected primary {size}+0+0 (normal left inverted right x axis y axis)
   3840x2160     60.00 +  50.00
   1920x1080     60.00{'*' if size == hike.MENU else ''}   50.00    59.94
   1280x720      60.00{'*' if size == hike.GAME else ''}   59.94
"""


class LaunchTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="console launch ")
        self.addCleanup(tmp.cleanup)
        self.home = home = Path(tmp.name)
        self.root = home / ".local/share/itch-a-short-hike"
        self.saves = home / ".config/unity3d" / hike.TITLE
        self.game = {"id": "itch-a-short-hike", "dir": str(home), "command": "sh run.sh"}
        self.data = {"command": "sh run.sh", "store": {"itch": 424895, "built": "x86_64",
                                                       "program": "AShortHike.x86_64"}}
        (home / "game.json").write_text(json.dumps(self.data))
        board = home / "compatible"
        board.write_bytes(b"xunlong,orangepi-4-pro\0allwinner,sun60i-a733\0")
        patch = mock.patch.object(hike, "COMPATIBLE", board)
        patch.start()
        self.addCleanup(patch.stop)
        box = home / "box64-0.4.4/box64"
        box.parent.mkdir()
        box.write_text("""#!/bin/sh
set -eu
test "$1" = ./AShortHike.x86_64
test "$BOX64_INSERT_ARGS" = "-force-vulkan -job-worker-count 01 -screen-width 1280 -screen-height 720 -screen-fullscreen 1 -screen-quality custom"
test "$BOX64_DYNAREC_BLEEDING_EDGE/$BOX64_DYNAREC_BIGBLOCK/$BOX64_DYNAREC_STRONGMEM" = 0/2/2
test "$GC_INITIAL_HEAP_SIZE/$GC_FREE_SPACE_DIVISOR" = 402653184/2
echo bad >"$TMPDIR/adamgryu/A Short Hike/vulkan_pso_cache.bin"
test ! -s "$TMPDIR/adamgryu/A Short Hike/vulkan_pso_cache.bin"
test -f "$XDG_CONFIG_HOME/unity3d/unknown/unknown/prefs"
cat state > seen
touch ready
if [ "$kind" = home ]; then exec sleep 15; fi
if [ "$kind" = error ]; then exit 7; fi
exit 0
""")
        box.chmod(0o700)
        (home / "run.sh").write_text(f"#!/bin/sh\nexec {shlex.quote(str(box))} ./AShortHike.x86_64\n")
        for mode in (hike.MENU, hike.GAME):
            (home / mode).write_text(listing(mode))
        monitor = home / "xrandr"
        monitor.write_text("""#!/bin/sh
if [ "$1" = --current ]; then
    cat "$(cat state)"
elif [ "$1 $2 $3 $5 $6" = "--output HDMI-1 --mode --rate 60" ]; then
    echo "$4" >> changes
    if [ "$kind" = failed ]; then exit 1; fi
    echo "$4" > state
else
    exit 2
fi
""")
        monitor.chmod(0o700)

    def test_only_the_matching_board_game_and_store_launcher(self):
        self.assertTrue(hike.command(self.game).startswith("exec "))
        for game in (dict(self.game, id="other"), dict(self.game, command="sh my-game.sh")):
            self.assertEqual(hike.command(game), game["command"])
        for key, value in (("itch", 1), ("program", "other"), ("built", "arm64")):
            with self.subTest(key=key):
                data = dict(self.data, store=dict(self.data["store"], **{key: value}))
                (self.home / "game.json").write_text(json.dumps(data))
                self.assertEqual(hike.command(self.game), "sh run.sh")
        for data in ("", "[]", '{"store":42}'):
            (self.home / "game.json").write_text(data)
            self.assertEqual(hike.command(self.game), "sh run.sh")
        (self.home / "game.json").write_text(json.dumps(self.data))
        run = self.home / "run.sh"
        original = run.read_text()
        run.write_text(original.replace("0.4.4", "0.3.0"))
        self.assertEqual(hike.command(self.game), "sh run.sh")
        run.write_text(original)
        hike.COMPATIBLE.write_bytes(b"xunlong,orangepi-4-pro-other\0")
        self.assertEqual(hike.command(self.game), "sh run.sh")
        hike.COMPATIBLE.unlink()
        self.assertEqual(hike.command(self.game), "sh run.sh")

    def test_only_the_tested_display_modes(self):
        for mode in (hike.MENU, hike.GAME):
            self.assertEqual(hike.mode_pair(listing(mode)), mode)
        for pattern in ("", listing().replace("HDMI-1", "DP-1"), listing().replace("60.00*", "59.94*"),
                        listing().replace("1280x720", "1024x768"), listing().replace("+0+0", "+120+0"),
                        listing().replace(" (normal", " left (normal"), listing() + listing(hike.GAME)):
            self.assertIsNone(hike.mode_pair(pattern))

    def launch(self, kind):
        home = self.home
        before = hike.GAME if kind == "already" else hike.MENU
        (home / "state").write_text(before)
        env = dict(os.environ, HOME=str(home), PATH=str(home) + ":" + os.environ["PATH"],
                   DISPLAY=":virtual", kind=kind)
        with subprocess.Popen(hike.command(self.game), shell=True, cwd=home, env=env,
                              start_new_session=True) as game:
            if kind == "home":
                for _ in range(300):
                    if (home / "ready").exists() or game.poll() is not None:
                        break
                    time.sleep(.01)
                if game.poll() is None:
                    os.killpg(game.pid, signal.SIGTERM)
                self.assertTrue((home / "ready").exists())
            result = game.wait(timeout=3 if kind == "home" else 10)
            self.assertEqual(result, {"home": 143, "error": 7}.get(kind, 0))
        self.assertEqual((home / "state").read_text().strip(), before)
        self.assertEqual((home / "seen").read_text().strip(), hike.MENU if kind in ("keep", "failed") else hike.GAME)

    def test_relaunch_preserves_preferences_and_saves(self):
        (self.home / ".box64rc").write_text("[another]\n")
        self.launch("normal")
        self.assertEqual((self.saves / "prefs").read_text(), hike.PREFS)
        (self.saves / "prefs").write_text("new options")
        (self.saves / "save").write_text("progress")
        self.launch("normal")
        self.assertEqual((self.root / "config/unity3d/unknown/unknown/prefs").read_text(), "new options")
        self.assertEqual((self.root / "config/unity3d" / hike.TITLE / "save").read_text(), "progress")
        self.assertEqual((self.home / ".box64rc").read_text(), "[another]\n")
        self.assertEqual(json.loads((self.home / "game.json").read_text()), self.data)

    def test_existing_file_is_never_replaced(self):
        cache = self.root / "tmp" / hike.TITLE / "vulkan_pso_cache.bin"
        cache.parent.mkdir(parents=True)
        cache.write_text("keep")
        with self.assertRaises(FileExistsError):
            hike.environment(self.home, self.root)
        self.assertEqual(cache.read_text(), "keep")

    def test_home_restores_display(self):
        self.launch("home")
        self.assertEqual((self.home / "changes").read_text().split(), [hike.GAME, hike.MENU])

    def test_failure_restores_display(self):
        self.launch("error")

    def test_already_at_720p(self):
        self.launch("already")
        self.assertFalse((self.home / "changes").exists())

    def test_display_change_failed(self):
        self.launch("failed")
        self.assertEqual((self.home / "changes").read_text().split(), [hike.GAME])

    def test_keep_display(self):
        self.root.mkdir(parents=True)
        (self.root / "keep-display").touch()
        self.launch("keep")
        self.assertFalse((self.home / "changes").exists())


if __name__ == "__main__":
    unittest.main()
