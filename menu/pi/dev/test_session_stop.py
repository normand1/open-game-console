#!/usr/bin/env python3
"""Tests how session.py stops a game: its whole process group, asked and then made to.
Runs on the Mac or the Pi:

    python3 dev/test_session_stop.py
"""
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
os.environ.setdefault("CONSOLE_STATE_DIR", tempfile.mkdtemp())
import session  # noqa: E402

# A game started as the store's run.sh starts one (`sh run.sh`, which execs the game),
# and that ignores TERM, as Ren'Py under Box64 did.
DEAF = """exec python3 -c 'import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(60)'
"""


class StopTest(unittest.TestCase):
    def start(self, script: str) -> subprocess.Popen:
        folder = Path(tempfile.mkdtemp())
        (folder / "run.sh").write_text(script)
        process = subprocess.Popen("sh run.sh", shell=True, cwd=folder, start_new_session=True)
        self.addCleanup(lambda: session.group_alive(process.pid) and os.killpg(process.pid, 9))
        time.sleep(0.5)
        return process

    def test_a_game_that_ignores_term_is_stopped_all_the_same(self) -> None:
        process = self.start(DEAF)
        began = time.monotonic()
        self.assertTrue(session.stop_group(process, grace=1.0))
        self.assertFalse(session.group_alive(process.pid), "nothing of the game is left")
        self.assertLess(time.monotonic() - began, 3.0)

    def test_a_game_that_stops_when_asked_is_not_made_to(self) -> None:
        process = self.start("exec sleep 60\n")
        began = time.monotonic()
        self.assertTrue(session.stop_group(process, grace=5.0))
        self.assertLess(time.monotonic() - began, 1.0, "TERM was enough: no waiting out the grace")
        self.assertEqual(process.returncode, -15)

    def test_what_a_game_left_behind_is_stopped(self) -> None:
        process = self.start("sleep 60 &\nexit 0\n")
        process.wait()
        self.assertTrue(session.group_alive(process.pid), "its helper outlived it")
        self.assertTrue(session.stop_group(process, grace=1.0))
        self.assertFalse(session.group_alive(process.pid))

    def test_a_game_that_left_nothing(self) -> None:
        process = self.start("exit 3\n")
        process.wait()
        self.assertFalse(session.stop_group(process))
        self.assertEqual(process.returncode, 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
