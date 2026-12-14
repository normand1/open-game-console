#!/usr/bin/env python3
"""Tests how session.py sets the screen's size on a console whose session has an X
server in the compositor's place (an Orange Pi 4 Pro), and that the sound cards of
that board have their names. Runs on the Mac or the Pi:

    python3 dev/test_display.py
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
os.environ.setdefault("CONSOLE_STATE_DIR", tempfile.mkdtemp())
import session  # noqa: E402

# xrandr's listing on an Orange Pi 4 Pro, its one HDMI socket on a 4K screen.
AT_4K = """\
Screen 0: minimum 320 x 200, current 3840 x 2160, maximum 16384 x 16384
HDMI-1 connected primary 3840x2160+0+0 (normal left inverted right x axis y axis) 697mm x 392mm
   3840x2160     60.00*+  50.00    59.94    30.00    25.00    24.00    29.97    23.98
   2560x1440     59.95
   1920x1080     60.00    50.00    59.94    59.93    30.00    24.00    29.97    23.98
   1280x720      60.00    59.94
DP-1 disconnected (normal left inverted right x axis y axis)
"""
AT_1080 = AT_4K.replace("60.00*+", "60.00 +").replace("1920x1080     60.00 ", "1920x1080     60.00*")


class Said:
    def __init__(self, stdout=""):
        self.stdout = stdout


class X11ModeTest(unittest.TestCase):
    def run_mode(self, listing: str, mode: str, x11: bool = True) -> list:
        calls = []

        def run(command, **_):
            calls.append(command)
            return Said(listing)
        with mock.patch.object(session, "X11", x11), mock.patch.object(session.subprocess, "run", run), \
                mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("CONSOLE_MODE", None)
            session.set_display_mode(mode)
        return calls

    def test_reads_each_connected_screen(self):
        self.assertEqual(session.x11_outputs(AT_4K), {"HDMI-1": "3840x2160"})
        self.assertEqual(session.x11_outputs(AT_1080), {"HDMI-1": "1920x1080"})

    def test_a_screen_that_shows_nothing(self):
        dark = "\n".join(line.replace("*", " ") for line in AT_4K.splitlines())
        self.assertEqual(session.x11_outputs(dark), {"HDMI-1": ""})

    def test_a_4k_screen_is_put_at_the_consoles_size(self):
        calls = self.run_mode(AT_4K, "1920x1080")
        self.assertEqual(calls, [["xrandr", "--current"],
                                 ["xrandr", "--output", "HDMI-1", "--mode", "1920x1080"]])

    def test_a_screen_at_that_size_is_left(self):
        self.assertEqual(self.run_mode(AT_1080, "1920x1080"), [["xrandr", "--current"]])

    def test_the_other_size(self):
        calls = self.run_mode(AT_1080, "1280x720")
        self.assertEqual(calls[-1], ["xrandr", "--output", "HDMI-1", "--mode", "1280x720"])

    def test_under_the_compositor_its_own_tool_is_asked(self):
        calls = self.run_mode("", "1920x1080", x11=False)
        self.assertEqual(calls, [["wlr-randr"]])


class CardsTest(unittest.TestCase):
    def test_an_orange_pi_4_pro(self):
        have = ["sndi2s4", "allwinnerhdmi"]
        self.assertEqual(session.card_of("hdmi1", have), "allwinnerhdmi")
        self.assertEqual(session.card_of("headphones", have), "sndi2s4")
        self.assertEqual(session.card_of("hdmi2", have), "")

    def test_a_raspberry_pi_still_has_its_own(self):
        self.assertEqual(session.card_of("hdmi1", ["vc4hdmi0", "vc4hdmi1", "Headphones"]), "vc4hdmi0")


if __name__ == "__main__":
    unittest.main()
