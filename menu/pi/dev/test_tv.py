#!/usr/bin/env python3
"""Tests the phones' TV menu (tv_remote.command) against a stand-in for cec-ctl that
answers as wizardbox's did with its Samsung, the console's own volume and the menu's
settings, the session putting a TV that comes back at the console's size
(session.watch_screens) and turning the TV off as it shuts down (session.power), and
what the CEC listener makes of what it hears (cec_watch.Follower). Runs on the Mac or
the Pi:

    python3 dev/test_tv.py
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
os.environ.setdefault("CONSOLE_STATE_DIR", tempfile.mkdtemp())
import cec_watch  # noqa: E402
import session  # noqa: E402
import tv_remote  # noqa: E402


class Isolated(unittest.TestCase):
    """Every file tv_remote keeps, in a folder of the test's own."""

    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="tv-test-"))
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        for name, value in (("STATE_DIR", self.root), ("VOLUME_FILE", self.root / "volume.json"),
                            ("SETTINGS_FILE", self.root / "tv.json"), ("TV_AWAY", self.root / "console-tv-away")):
            was = getattr(tv_remote, name)
            self.addCleanup(lambda name=name, was=was: setattr(tv_remote, name, was))
            setattr(tv_remote, name, value)
        self.applied: list = []

    def apply(self, volume) -> bool:
        self.applied.append(dict(volume))
        return True


def status(address: str, named: bool) -> str:
    """cec-ctl's account of an adapter, as the Pi's vc4-hdmi-0 gave it."""
    return (f"Driver Info:\n\tDriver Name                : vc4_hdmi\n"
            f"\tPhysical Address           : {address}\n"
            f"\tLogical Address Mask       : {'0x0010' if named else '0x0000'}\n")


SENT = "Transmit from Playback Device 1 to TV (4 to 0):\n\tSequence: 12 Tx Timestamp: 1.0s\n"
NACK = SENT + "\tTx, Not Acknowledged (4), Max Retries\n"
POWER = SENT + "    Received from TV (0):\n\tpwr-state: {} (0x00)\n"


class Bus:
    """A TV, and perhaps a soundbar, on the console's first HDMI port (/dev/cec0); the
    second (/dev/cec1) has nothing on it. `awake`: the TV is on, so the console has its
    port and an address. `wakes_after`: looks at the adapter before a woken TV gives the
    port back."""

    def __init__(self, awake=True, soundbar=False, tv=True, wakes_after=2, power="on") -> None:
        self.awake, self.soundbar, self.tv, self.wakes_after, self.power = awake, soundbar, tv, wakes_after, power
        self.woken = False
        self.looks = 0
        self.sent: list = []  # (adapter, args) of every message sent

    def __call__(self, adapter: str, *args: str) -> str:
        if not args:  # the adapter's account of itself
            if self.woken:
                self.looks += 1
                if self.looks >= self.wakes_after:
                    self.awake = True
            on = adapter == "/dev/cec0" and self.tv and self.awake
            return status("1.0.0.0" if on else "f.f.f.f", on)
        self.sent.append((adapter, args))
        here = adapter == "/dev/cec0" and self.tv
        if args[:2] == ("--to", "5"):
            return SENT if here and self.soundbar else NACK
        if "--give-device-power-status" in args:
            return POWER.format(self.power) if here and self.awake else NACK
        if "--image-view-on" in args:
            if not here:
                return NACK
            if not self.awake:
                self.woken = True
            return SENT
        return SENT if here and self.awake else NACK


class CommandTest(Isolated):
    def run_on(self, action: str, bus: "Bus", arg: str = "") -> dict:
        return tv_remote.command(action, arg, run=bus, adapters=["/dev/cec0", "/dev/cec1"], wait=5.0,
                                 sleep=lambda _s: None, apply=self.apply)

    def test_status_says_whether_the_tv_is_on_and_how_loud_the_console_is(self) -> None:
        answer = self.run_on("status", Bus())
        self.assertEqual(answer["say"], "The TV is on. The console's volume is 100%.")
        self.assertEqual((answer["power"], answer["volume"], answer["settings"]),
                         ("on", {"level": 100, "muted": False}, {"off_with_console": True, "wake_with_phones": False}))
        self.assertTrue(self.run_on("status", Bus(power="standby"))["say"].startswith("The TV is in standby."))

    def test_with_no_soundbar_the_volume_is_the_consoles_own(self) -> None:
        bus = Bus()
        self.assertEqual(self.run_on("volume-down", bus)["say"], "The console's volume is 95%.")
        self.assertEqual(self.run_on("volume-down", bus)["volume"], {"level": 90, "muted": False})
        self.assertFalse(any("--user-control-pressed" in args for _, args in bus.sent), "nothing sent to the TV")
        self.assertEqual(json.loads(tv_remote.VOLUME_FILE.read_text()), {"level": 90, "muted": False}, "kept")
        self.assertEqual(self.run_on("mute", bus)["say"], "The console's sound is off.")
        self.assertEqual(self.applied[-1], {"level": 90, "muted": True})
        self.assertEqual(self.run_on("mute", bus)["volume"], {"level": 90, "muted": False}, "back as it was")
        self.run_on("mute", bus)
        self.assertEqual(self.run_on("volume-up", bus)["volume"], {"level": 95, "muted": False}, "up unmutes")
        for _ in range(5):
            self.run_on("volume-up", bus)
        self.assertEqual(tv_remote.read_volume()["level"], 100, "no louder than full")

    def test_the_consoles_volume_needs_no_tv(self) -> None:
        self.assertEqual(self.run_on("volume-up", Bus(awake=False))["volume"], {"level": 100, "muted": False})
        answer = tv_remote.command("volume-down", adapters=[], apply=self.apply)
        self.assertEqual(answer["volume"]["level"], 95)

    def test_the_volume_goes_to_a_soundbar_when_there_is_one(self) -> None:
        bus = Bus(soundbar=True)
        self.assertEqual(self.run_on("volume-down", bus)["say"], "Soundbar volume down.")
        self.assertIn(("/dev/cec0", ("--to", "5", "--user-control-pressed", "ui-cmd=volume-down",
                                     "--to", "5", "--user-control-released")), bus.sent)
        self.assertTrue(self.run_on("mute", bus)["ok"])
        self.assertEqual(self.applied, [], "the console's own is left alone")

    def test_off_puts_the_tv_in_standby_and_marks_it_away(self) -> None:
        bus = Bus()
        self.assertEqual(self.run_on("off", bus), {"ok": True, "say": "The TV is turning off."})
        self.assertIn(("/dev/cec0", ("--to", "0", "--standby")), bus.sent)
        self.assertTrue(tv_remote.TV_AWAY.exists(), "the menu rests")

    def test_show_asks_the_tv_for_the_consoles_input(self) -> None:
        tv_remote.TV_AWAY.touch()
        bus = Bus()
        self.assertEqual(self.run_on("show", bus), {"ok": True, "say": "The TV is showing the console."})
        self.assertEqual(bus.sent, [("/dev/cec0", ("--to", "0", "--image-view-on")),
                                    ("/dev/cec0", ("--active-source=phys-addr=1.0.0.0",))])
        self.assertFalse(tv_remote.TV_AWAY.exists(), "the menu wakes")

    def test_the_settings_are_kept_and_checked(self) -> None:
        self.assertEqual(tv_remote.read_settings(), {"off_with_console": True, "wake_with_phones": False})
        answer = self.run_on("set", Bus(), "wake_with_phones=on")
        self.assertEqual(answer["settings"], {"off_with_console": True, "wake_with_phones": True})
        self.assertIn("wakes the TV", answer["say"])
        self.run_on("set", Bus(), "off_with_console=off")
        self.assertEqual(json.loads(tv_remote.SETTINGS_FILE.read_text()),
                         {"off_with_console": False, "wake_with_phones": True})
        for wrong in ("", "wake_with_phones", "wake_with_phones=maybe", "reboot=on"):
            self.assertFalse(self.run_on("set", Bus(), wrong)["ok"], wrong)

    def test_on_wakes_a_tv_in_standby_from_every_port(self) -> None:
        bus = Bus(awake=False)
        self.assertEqual(self.run_on("on", bus), {"ok": True, "say": "The TV is turning on."})
        self.assertEqual(bus.sent, [("/dev/cec0", ("--to", "0", "--image-view-on")),
                                    ("/dev/cec1", ("--to", "0", "--image-view-on"))])

    def test_show_wakes_the_tv_and_waits_for_the_port_before_claiming_it(self) -> None:
        bus = Bus(awake=False, wakes_after=3)
        self.assertEqual(self.run_on("show", bus), {"ok": True, "say": "The TV is on, and showing the console."})
        self.assertEqual(bus.sent[-1], ("/dev/cec0", ("--active-source=phys-addr=1.0.0.0",)))
        self.assertEqual(bus.looks, 3)

    def test_show_says_so_when_the_tv_is_slow_to_wake(self) -> None:
        bus = Bus(awake=False, wakes_after=1000)
        answer = self.run_on("show", bus)
        self.assertTrue(answer["ok"])
        self.assertIn("again once it is", answer["say"])
        self.assertFalse(any("--active-source" in a[0] for _, a in bus.sent))

    def test_a_tv_in_standby_is_said_to_be_off(self) -> None:
        self.assertEqual(self.run_on("off", Bus(awake=False)), {"ok": False, "say": tv_remote.OFF_OR_GONE})
        answer = self.run_on("status", Bus(awake=False))
        self.assertFalse(answer["ok"])
        self.assertTrue(answer["say"].startswith(tv_remote.OFF_OR_GONE))

    def test_no_tv_on_the_bus(self) -> None:
        self.assertEqual(self.run_on("on", Bus(tv=False)), {"ok": False, "say": tv_remote.NO_TV})

    def test_a_tv_that_does_not_answer_says_so(self) -> None:
        quiet =lambda adapter, *args: status("1.0.0.0", True) if not args else NACK  # noqa: E731
        self.assertEqual(tv_remote.command("off", run=quiet, adapters=["/dev/cec0"]),
                         {"ok": False, "say": tv_remote.NO_TV})

    def test_without_cec(self) -> None:
        self.assertIn("no HDMI-CEC", tv_remote.command("on", adapters=[])["say"])

        def missing(*_args):
            raise FileNotFoundError("cec-ctl")
        self.assertIn("no cec-ctl", tv_remote.command("on", run=missing, adapters=["/dev/cec0"])["say"])
        self.assertTrue(tv_remote.command("mute", run=missing, adapters=["/dev/cec0"], apply=self.apply)["ok"],
                        "the console's own volume still")

    def test_only_the_menus_actions(self) -> None:
        self.assertEqual(tv_remote.command("reboot", run=Bus(), adapters=["/dev/cec0"]),
                         {"ok": False, "say": "The console does not know that."})

    def test_as_a_program_it_prints_its_answer(self) -> None:
        done = subprocess.run([sys.executable, str(HERE.parent / "tv_remote.py"), "set", "wake_with_phones=on"],
                              capture_output=True, text=True, timeout=20,
                              env=dict(os.environ, CONSOLE_STATE_DIR=str(self.root)))
        self.assertEqual(json.loads(done.stdout)["settings"]["wake_with_phones"], True)
        self.assertTrue(json.loads((self.root / "tv.json").read_text())["wake_with_phones"])


class VolumeTest(Isolated):
    def test_each_cards_software_volume_is_set_in_decibels(self) -> None:
        ran = []

        def amixer(words, **_options):
            ran.append(words)
            return subprocess.CompletedProcess(words, 0 if words[3] == "vc4hdmi0" else 1)
        self.assertFalse(tv_remote.apply_volume(run=amixer, cards=["vc4hdmi0"]), "nothing chosen yet: left alone")
        self.assertEqual(ran, [])
        self.assertTrue(tv_remote.apply_volume({"level": 50, "muted": False}, run=amixer, cards=["vc4hdmi0", "vc4hdmi1"]))
        self.assertEqual(ran, [["amixer", "-q", "-c", "vc4hdmi0", "sset", "PCM", "--", "-25.5dB"],
                               ["amixer", "-q", "-c", "vc4hdmi1", "sset", "PCM", "--", "-25.5dB"]])
        ran.clear()
        tv_remote.apply_volume({"level": 80, "muted": True}, run=amixer, cards=["vc4hdmi0"])
        self.assertEqual(ran[0][-1], "-51.0dB", "muted is the quietest it goes")
        self.assertFalse(tv_remote.apply_volume({"level": 50, "muted": False}, run=amixer, cards=["vc4hdmi1"]),
                         "a card that has played nothing has no control yet")

    def test_a_volume_file_gone_wrong_is_full_volume(self) -> None:
        tv_remote.VOLUME_FILE.write_text('{"level": 400, "muted": "yes"}')
        self.assertEqual(tv_remote.read_volume(), {"level": 100, "muted": False})


class ShutDownTest(Isolated):
    def power(self, action: str) -> list:
        asked = []
        with unittest.mock.patch.object(session.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0)), \
                unittest.mock.patch.object(session.time, "sleep", lambda _s: None):
            session.power(action, tv=lambda what: asked.append(what) or {"ok": True, "say": "The TV is turning off."})
        return asked

    def test_the_tv_goes_off_with_the_console(self) -> None:
        self.assertEqual(self.power("shutdown"), ["off"])
        self.assertEqual(self.power("restart"), [], "a restart leaves it on")

    def test_unless_the_setting_is_off(self) -> None:
        tv_remote.change_setting("off_with_console=off")
        self.assertEqual(self.power("shutdown"), [])


class FollowerTest(unittest.TestCase):
    """What the CEC listener makes of what it hears, with the console at 1.0.0.0 as
    Playback Device 1 (logical address 4), as on wizardbox."""

    def setUp(self) -> None:
        self.sent: list = []
        self.lines: list = []
        self.follower = cec_watch.Follower("cec0", self.sent.append, self.lines.append)
        self.follower.state(0x1000, 0x0010, first=True)

    def hear(self, *message: int) -> None:
        self.follower.heard(bytes(message))

    def test_it_starts_showing_the_console_when_the_tv_has_the_port(self) -> None:
        self.assertTrue(self.follower.showing())
        self.assertEqual(self.follower.ours, 4)
        self.assertIn("listening; the console is at 1.0.0.0", self.lines[0])

    def test_the_tv_off_is_away_and_back_on_is_shown(self) -> None:
        self.follower.state(0xFFFF, 0)
        self.assertFalse(self.follower.showing())
        self.follower.state(0x1000, 0x0010)
        self.assertTrue(self.follower.showing())
        self.hear(0x0F, 0x36)  # the TV's Standby, to all
        self.assertFalse(self.follower.showing())

    def test_another_input_is_away_and_the_consoles_is_shown(self) -> None:
        self.hear(0x8F, 0x82, 0x20, 0x00)  # Active Source from 8, at 2.0.0.0
        self.assertFalse(self.follower.showing())
        self.hear(0x0F, 0x80, 0x20, 0x00, 0x10, 0x00)  # Routing Change from 2.0.0.0 to 1.0.0.0
        self.assertTrue(self.follower.showing())
        self.hear(0x0F, 0x81, 0x30, 0x00)  # Routing Information: 3.0.0.0
        self.assertFalse(self.follower.showing())
        self.assertEqual(self.sent, [], "nothing to answer")

    def test_asked_for_its_path_it_says_it_is_the_source(self) -> None:
        self.hear(0x8F, 0x82, 0x20, 0x00)
        self.hear(0x0F, 0x86, 0x10, 0x00)  # Set Stream Path: 1.0.0.0
        self.assertTrue(self.follower.showing())
        self.assertEqual(self.sent, [bytes([0x4F, 0x82, 0x10, 0x00])])
        self.hear(0x0F, 0x86, 0x20, 0x00)  # another's path: away, and nothing said
        self.assertFalse(self.follower.showing())
        self.assertEqual(len(self.sent), 1)

    def test_a_tv_reporting_standby_is_away(self) -> None:
        self.hear(0x04, 0x90, 0x01)
        self.assertFalse(self.follower.showing())

    def test_what_nothing_handles_is_refused_as_the_kernel_did(self) -> None:
        self.hear(0x04, 0x8D, 0x01)  # Menu Request, to the console
        self.hear(0x04, 0xA0, 0x00, 0x00, 0xF0, 0x23)  # a vendor command with an ID
        self.assertEqual(self.sent, [bytes([0x40, 0x00, 0x8D, 0x00]), bytes([0x40, 0x00, 0xA0, 0x00])])

    def test_what_must_never_be_refused_is_not(self) -> None:
        self.hear(0x04, 0x44, 0x01)  # the remote's Up: the kernel's
        self.hear(0x04, 0x45)
        self.hear(0x04, 0x00, 0x8F, 0x00)  # a refusal
        self.hear(0x04, 0x36)  # Standby, to the console
        self.hear(0xF4, 0x8D, 0x01)  # from an unregistered device
        self.hear(0x0F, 0x87, 0x00, 0x00, 0xF0)  # to everyone
        self.hear(0x05, 0x8D, 0x01)  # to another device
        self.assertEqual(self.sent, [])

    def test_everything_heard_is_logged_by_name(self) -> None:
        self.hear(0x0F, 0x87, 0x00, 0x00, 0xF0)
        self.assertIn("0 to f: Device Vendor ID 0000f0", self.lines[-1])
        self.hear(0x04)  # a poll: not a message
        self.assertIn("Device Vendor ID", self.lines[-1])


class SoundCardTest(unittest.TestCase):
    """Which sound card an output is (session.sound_card), on each board's names."""

    def ports(self, **states: str) -> str:
        """HDMI ports as the kernel lists them, each "connected" or not: a glob for them."""
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder)
        for port, state in states.items():
            (folder / port).mkdir()
            (folder / port / "status").write_text(state + "\n")
        return str(folder / "card*-HDMI-A-*" / "status")

    def test_a_raspberry_pis_cards(self) -> None:
        have = ["vc4hdmi0", "vc4hdmi1", "Headphones"]
        self.assertEqual(session.sound_card("hdmi1", have), "vc4hdmi0")
        self.assertEqual(session.sound_card("hdmi2", have), "vc4hdmi1")
        self.assertEqual(session.sound_card("headphones", have), "Headphones")

    def test_an_orange_pi_5s_cards(self) -> None:
        have = ["rockchipes8388", "HDMI0"]  # as Armbian's kernel names them
        self.assertEqual(session.sound_card("hdmi1", have), "HDMI0")
        self.assertEqual(session.sound_card("headphones", have), "rockchipes8388")
        self.assertEqual(session.sound_card("hdmi2", have), "", "it has one HDMI port: ALSA's own default")

    def test_auto_is_the_port_with_the_tv(self) -> None:
        with unittest.mock.patch.object(session, "HDMI_STATUS", self.ports(**{
                "card1-HDMI-A-1": "disconnected", "card1-HDMI-A-2": "connected"})):
            self.assertEqual(session.sound_card("auto", ["vc4hdmi0", "vc4hdmi1"]), "vc4hdmi1")
        with unittest.mock.patch.object(session, "HDMI_STATUS", self.ports(**{"card0-HDMI-A-1": "connected"})):
            self.assertEqual(session.sound_card("auto", ["rockchipes8388", "HDMI0"]), "HDMI0")
            self.assertEqual(session.sound_card("auto", ["Loopback"]), "", "no card of that port: the default")
        with unittest.mock.patch.object(session, "HDMI_STATUS", self.ports(**{"card1-HDMI-A-1": "disconnected"})):
            self.assertEqual(session.sound_card("auto", ["vc4hdmi0"]), "", "no TV found: the default")


class ScreenTest(unittest.TestCase):
    def watch(self, states: list, heard=None) -> tuple[list, list]:
        """watch_screens through `states` (each a look at the ports), until they run out.
        `heard`, if given, says for each wait whether the kernel spoke in it."""
        states = list(states)
        put, slept = [], []

        class Done(Exception):
            pass

        def read():
            if not states:
                raise Done
            return states.pop(0)
        wait = None
        if heard is not None:
            heard = list(heard)

            def wait(seconds: float) -> bool:
                slept.append(seconds)
                return heard.pop(0) if heard else False
        with self.assertRaises(Done):
            session.watch_screens(read=read, sleep=slept.append, put_back=lambda: put.append(len(states)),
                                  wait=wait)
        return put, slept

    def test_a_tv_that_lets_go_between_two_looks_is_put_back_when_the_kernel_says_so(self) -> None:
        # The Samsung behind wizardbox, woken from standby: off for 0.53 s, on at both looks.
        on = {"card1-HDMI-A-1": "connected"}
        put, _ = self.watch([on, on, on], heard=[False, True])
        self.assertEqual(len(put), len(session.BACK_AFTER))

    def test_the_kernels_word_that_a_tv_let_go_puts_nothing_back_until_it_returns(self) -> None:
        on, off = {"card1-HDMI-A-1": "connected"}, {"card1-HDMI-A-1": "disconnected"}
        put, _ = self.watch([on, off, on], heard=[True, True])
        self.assertEqual(put, [0, 0, 0], "put back once it was there again, not as it went")

    def test_the_kernels_word_is_a_drm_hotplug_and_nothing_else(self) -> None:
        ours, kernel = socket.socketpair(socket.AF_UNIX, socket.SOCK_DGRAM)
        self.addCleanup(ours.close)
        self.addCleanup(kernel.close)
        wait = session.hotplug_wait(ours)
        kernel.send(b"add@/devices/virtual/input/input11\0ACTION=add\0SUBSYSTEM=input\0")
        kernel.send(b"change@/devices/platform/axi/axi:gpu/drm/card1\0ACTION=change\0SUBSYSTEM=drm\0")
        self.assertFalse(wait(0.05), "a keyboard, and a card that changed with no TV coming or going")
        kernel.send(b"change@/devices/platform/axi/axi:gpu/drm/card1\0ACTION=change\0"
                    b"DEVPATH=/devices/platform/axi/axi:gpu/drm/card1\0SUBSYSTEM=drm\0HOTPLUG=1\0CONNECTOR=35\0")
        self.assertTrue(wait(5.0))
        self.assertFalse(wait(0.05), "each word heard once")

    def test_with_no_word_from_the_kernel_it_looks_every_two_seconds(self) -> None:
        slept = []
        self.assertFalse(session.hotplug_wait(None, sleep=slept.append)(2.0))
        self.assertEqual(slept, [2.0])

    def test_a_tv_that_comes_back_is_put_at_the_consoles_size(self) -> None:
        on, off = {"card1-HDMI-A-1": "connected"}, {"card1-HDMI-A-1": "disconnected"}
        put, slept = self.watch([on, on, off, off, on, on])
        self.assertEqual(len(put), len(session.BACK_AFTER), "put back once, and again in case it was early")
        self.assertEqual(sum(slept), 6 * 2.0 + session.BACK_AFTER[-1], "a look every 2 s, and the waits after")

    def test_a_tv_that_stays_on_is_left_alone(self) -> None:
        on = {"card1-HDMI-A-1": "connected", "card1-HDMI-A-2": "disconnected"}
        put, _ = self.watch([on, on, on])
        self.assertEqual(put, [])


if __name__ == "__main__":
    unittest.main()
