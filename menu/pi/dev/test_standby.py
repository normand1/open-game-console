#!/usr/bin/env python3
"""Tests standby.py: the button's presses and holds, finding the button among the input
devices, and what standby and waking do, with no button, TV or systemd. Runs on the Mac
or the Pi:

    python3 dev/test_standby.py
"""
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import standby  # noqa: E402


class Clock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


class ButtonTest(unittest.TestCase):
    def setUp(self) -> None:
        self.clock = Clock()
        self.done = []
        self.button = standby.Button(lambda: self.done.append("press"), lambda: self.done.append("hold"),
                                     clock=self.clock)

    def tap(self, seconds: float = 0.2) -> None:
        self.button.key(1)
        self.clock.now += seconds
        self.button.tick()
        self.button.key(0)

    def test_a_short_press_counts_as_it_is_let_go(self) -> None:
        self.button.key(1)
        self.assertEqual(self.done, [])
        self.clock.now += 0.3
        self.button.key(0)
        self.assertEqual(self.done, ["press"])

    def test_held_counts_once_as_held_and_not_as_a_press(self) -> None:
        self.button.key(1)
        self.clock.now += standby.HOLD - 0.1
        self.button.tick()
        self.assertEqual(self.done, [])
        self.clock.now += 0.2
        self.button.tick()
        self.button.key(2)  # the key repeating
        self.clock.now += 2
        self.button.tick()
        self.button.key(0)
        self.assertEqual(self.done, ["hold"])

    def test_wait_says_when_a_held_button_counts(self) -> None:
        self.assertIsNone(self.button.wait())
        self.button.key(1)
        self.clock.now += 1
        self.assertAlmostEqual(self.button.wait(), standby.HOLD - 1)

    def test_a_press_just_after_a_change_is_not_counted(self) -> None:
        self.tap()
        self.clock.now += standby.QUIET - 0.5
        self.tap()
        self.assertEqual(self.done, ["press"])
        self.clock.now += standby.QUIET
        self.tap()
        self.assertEqual(self.done, ["press", "press"])

    def test_a_let_go_with_no_press_does_nothing(self) -> None:
        self.button.key(0)
        self.assertEqual(self.done, [])


class FindTest(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="standby-input-"))
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))

    def device(self, name: str, driver: str, keys: list[int]) -> None:
        drivers = self.root / "drivers" / driver
        drivers.mkdir(parents=True, exist_ok=True)
        platform = self.root / "platform" / name
        platform.mkdir(parents=True)
        os.symlink(drivers, platform / "driver")
        device = self.root / "input" / name
        (device / "capabilities").mkdir(parents=True)
        os.symlink(platform, device / "device")
        value = sum(1 << key for key in keys)
        words, bits = [], standby.LONG_BITS
        while value or not words:
            words.append(format(value & ((1 << bits) - 1), "x"))
            value >>= bits
        (device / "capabilities/key").write_text(" ".join(reversed(words)) + "\n")
        # /sys/class/input/eventN/device is the input device; its own device, the
        # platform device, links to its driver.
        event = self.root / "class" / name
        event.mkdir(parents=True)
        os.symlink(device, event / "device")

    def test_has_key_reads_sysfs_words(self) -> None:
        bits = standby.LONG_BITS
        self.assertTrue(standby.has_key(f"1 0 0", 2 * bits))
        self.assertFalse(standby.has_key("0", 116))
        self.assertTrue(standby.has_key(format(1 << 20, "x"), 20))

    def test_finds_the_gpio_key_with_the_key(self) -> None:
        self.device("event0", "vc4_hdmi", [standby.KEY, 28])  # a CEC remote: not gpio-keys
        self.device("event1", "gpio-keys", [116])  # gpio-shutdown's KEY_POWER
        self.device("event2", "gpio-keys", [standby.KEY])
        self.assertEqual(standby.find_button(self.root / "class"), "/dev/input/event2")

    def test_none_without_it(self) -> None:
        self.device("event0", "gpio-keys", [116])
        self.assertIsNone(standby.find_button(self.root / "class"))


class ConsoleTest(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="standby-console-"))
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        self.led = self.root / "ACT"
        self.led.mkdir()
        (self.led / "trigger").write_text("none timer heartbeat [mmc0] mmc1\n")
        self.blank = self.root / "blank"
        self.marker = self.root / "console-standby"
        self.commands, self.tv_said, self.state = [], [], "active"
        self.settings = {}

        def run(command, **_):
            self.commands.append(command)
            return SimpleNamespace(stdout=f"{self.state}\ninactive\n", returncode=0)

        def tv(action):
            self.tv_said.append(action)
            return "ok"

        self.console = standby.Console(run=run, tv=tv, settings=lambda: self.settings,
                                       led=self.led, blank=self.blank, marker=self.marker)

    def test_standby_turns_the_tv_off_and_closes_the_menu(self) -> None:
        self.console.toggle()
        self.assertEqual(self.tv_said, ["off"])
        self.assertIn(["systemctl", "stop", "console.service"], self.commands)
        self.assertEqual(self.blank.read_text(), "4")
        self.assertEqual((self.led / "trigger").read_text(), "timer")
        self.assertEqual(json.loads(self.marker.read_text()), {"led": "mmc0"})

    def test_the_tv_stays_on_if_the_phones_said_so(self) -> None:
        self.settings = {"off_with_console": False}
        self.console.standby()
        self.assertEqual(self.tv_said, [])

    def test_waking_puts_everything_back(self) -> None:
        self.console.standby()
        self.state = "inactive"
        self.tv_said.clear()
        self.console.toggle()
        for thread in threading.enumerate():
            if thread.daemon:
                thread.join(timeout=2)
        self.assertEqual(self.tv_said, ["show"])
        self.assertIn(["systemctl", "start", "--no-block", "console.service"], self.commands)
        self.assertEqual(self.blank.read_text(), "0")
        self.assertEqual((self.led / "trigger").read_text(), "mmc0")
        self.assertFalse(self.marker.exists())

    def test_a_restarted_service_puts_the_light_back(self) -> None:
        self.console.standby()
        self.state = "inactive"
        fresh = standby.Console(run=self.console.run, tv=lambda action: "ok", settings=dict,
                                led=self.led, blank=self.blank, marker=self.marker)
        fresh.toggle()
        self.assertEqual((self.led / "trigger").read_text(), "mmc0")

    def test_a_menu_that_is_starting_counts_as_on(self) -> None:
        self.state = "activating"
        self.assertTrue(self.console.is_on())
        self.state = "failed"
        self.assertFalse(self.console.is_on())

    def test_held_shuts_down(self) -> None:
        self.console.shut_down()
        self.assertEqual(self.tv_said, ["off"])
        self.assertEqual(self.commands[-1], ["systemctl", "poweroff"])


if __name__ == "__main__":
    unittest.main()
