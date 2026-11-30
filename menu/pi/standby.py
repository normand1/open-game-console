#!/usr/bin/env python3
"""A button on header pins 5 and 6 as the console's standby switch.

A Pi 4 that has shut down starts again when pin 5 (GPIO3) is pulled to ground, so a
button there can be its power button (dtoverlay=gpio-shutdown). A Pi 5 does not: on
wizardbox's Pi 5 that button shut it down, and the next press did nothing (2026-11-29).
This makes the button a standby switch instead, which works on either. The Pi stays on:

    a short press, console on     the TV goes into standby (unless a phone's TV menu turned
                                  off "TV off at shut-down"), the menu and any game close,
                                  the picture goes off, and the Pi's green light blinks
    a short press, in standby     the picture comes back, the TV is woken and switched to
                                  the console, and the menu opens with its opening run
    held for HOLD seconds         the console shuts down, the TV with it as for Shut down
                                  in the menu. A Pi 5 is then started with its own button

The button is a key, made by the gpio-key overlay in /boot/firmware/config.txt:

    dtoverlay=gpio-key,gpio=3,keycode=148,label=console-standby

148 is KEY_PROG1, which nothing else on the console uses. (gpio-shutdown makes the same
button KEY_POWER, which systemd-logind takes as "shut down now".) This program takes the
key for itself (EVIOCGRAB), so the menu and games never see it. With no such key it
looks again every few seconds and does nothing else.

console-standby.service runs this as root (setup-pi.sh), from root's own copy
(/usr/local/sbin/console-standby). It runs tv_remote.py as the console's user, for the TV.
STANDBY is there while the console is in standby, holding what the green light did before.

    sudo python3 standby.py       runs it in the foreground, printing what it does
"""
from __future__ import annotations

import fcntl
import json
import os
import pwd
import select
import signal
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Callable, Optional

KEY = 148  # KEY_PROG1
EV_KEY = 1
EVIOCGRAB = 0x40044590  # _IOW('E', 0x90, int)
EVENT = struct.Struct("llHHi")  # struct input_event: time (two longs), type, code, value
LONG_BITS = struct.calcsize("l") * 8
HOLD = 3.0  # seconds held for a real shut-down
QUIET = 2.0  # seconds after a change in which a press is ignored
LOOK_AGAIN = 5.0  # seconds between looks for the button while there is none

INPUT = Path("/sys/class/input")
LED = Path("/sys/class/leds/ACT")  # the green light
FRAMEBUFFER_BLANK = Path("/sys/class/graphics/fb0/blank")
STANDBY = Path("/run/console-standby")
UNITS_ON = ("active", "activating", "reloading")


def log(text: str) -> None:
    print(f"standby: {text}", flush=True)


# ------------------------------------------------------------------ the button
def has_key(capabilities: str, key: int = KEY) -> bool:
    """Whether an input device's key capabilities (sysfs: hex words, the highest first,
    each a C long) include `key`."""
    value = 0
    for word in capabilities.split():
        value = (value << LONG_BITS) | int(word, 16)
    return bool(value >> key & 1)


def find_button(root: Path = INPUT) -> Optional[str]:
    """/dev/input/eventN of a gpio-keys device that has KEY, or None."""
    for event in sorted(root.glob("event*")):
        try:
            driver = os.path.basename(os.path.realpath(event / "device/device/driver"))
            capabilities = (event / "device/capabilities/key").read_text()
        except OSError:
            continue
        if driver == "gpio-keys" and has_key(capabilities):
            return f"/dev/input/{event.name}"
    return None


class Button:
    """A short press (let go within HOLD) calls `press` as it is let go; one held HOLD
    seconds calls `hold` once, then and not when let go. A press that ends within QUIET
    seconds of the last thing done is not counted."""

    def __init__(self, press: Callable[[], None], hold: Callable[[], None],
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.press, self.hold, self.clock = press, hold, clock
        self.down_at: Optional[float] = None
        self.held = False
        self.quiet_until = 0.0

    def key(self, value: int) -> None:
        """A key event's value: 1 down, 0 up, 2 repeated."""
        now = self.clock()
        if value == 1:
            self.down_at, self.held = now, False
        elif value == 0 and self.down_at is not None:
            if not self.held and now >= self.quiet_until:
                self.press()
                self.quiet_until = self.clock() + QUIET
            self.down_at = None

    def wait(self) -> Optional[float]:
        """Seconds until a held button counts as held, or None while there is nothing to time."""
        if self.down_at is None or self.held:
            return None
        return max(0.0, self.down_at + HOLD - self.clock())

    def tick(self) -> None:
        if self.down_at is not None and not self.held and self.clock() - self.down_at >= HOLD:
            self.held = True
            self.hold()
            self.quiet_until = self.clock() + QUIET


# ------------------------------------------------------------------ the console
class Console:
    """What a press does. `run` is subprocess.run and `tv` runs tv_remote.py (returns its
    words), but for tests; `led`, `blank` and `marker` are the files it writes."""

    def __init__(self, run=subprocess.run, tv: Optional[Callable[[str], str]] = None,
                 settings: Optional[Callable[[], dict]] = None,
                 led: Path = LED, blank: Path = FRAMEBUFFER_BLANK, marker: Path = STANDBY) -> None:
        self.run = run
        self.tv = tv or tv_command
        self.settings = settings or tv_settings
        self.led, self.blank, self.marker = led, blank, marker

    def is_on(self) -> bool:
        """Whether the menu (or kiosk.service, which takes the screen for tests) is up."""
        done = self.run(["systemctl", "is-active", "console.service", "kiosk.service"],
                        capture_output=True, text=True)
        return any(state.strip() in UNITS_ON for state in done.stdout.splitlines())

    def toggle(self) -> None:
        if self.is_on():
            self.standby()
        else:
            self.wake()

    def standby(self) -> None:
        log("going into standby")
        if self.settings().get("off_with_console", True):
            log(f"TV: {self.tv('off')}")
        self.run(["systemctl", "stop", "console.service"], capture_output=True, timeout=60)
        self.run(["systemctl", "stop", "kiosk.service"], capture_output=True, timeout=60)
        self._write(self.blank, "4")  # FB_BLANK_POWERDOWN: no picture, so the TV sees no signal
        # What the light did is kept in the marker, so a restarted service can put it back.
        self._write(self.marker, json.dumps({"led": self._blink()}))
        log("in standby")

    def wake(self) -> None:
        log("waking")
        try:
            led = json.loads(self.marker.read_text()).get("led")
            self.marker.unlink()
        except (OSError, ValueError, AttributeError):
            led = None
        if led:
            self._write(self.led / "trigger", led)
        self._write(self.blank, "0")
        # Waking a TV from standby can take it ten seconds; the menu does not wait.
        threading.Thread(target=lambda: log(f"TV: {self.tv('show')}"), daemon=True).start()
        self.run(["systemctl", "start", "--no-block", "console.service"], capture_output=True, timeout=60)

    def shut_down(self) -> None:
        log("held: shutting down")
        if self.settings().get("off_with_console", True):
            log(f"TV: {self.tv('off')}")
        self.run(["systemctl", "poweroff"], capture_output=True, timeout=60)

    def _blink(self) -> Optional[str]:
        """Blinks the green light slowly; returns what it did before, if known."""
        trigger = self.led / "trigger"
        try:
            words = trigger.read_text().split()
            was = next((word[1:-1] for word in words if word.startswith("[")), None)
            if was == "timer":  # blinking already (standby twice): what it did is not known
                was = None
            trigger.write_text("timer")
            (self.led / "delay_on").write_text("150")
            (self.led / "delay_off").write_text("1850")
            return was
        except OSError as error:
            log(f"green light: {error}")
            return None

    def _write(self, path: Path, text: str) -> None:
        try:
            path.write_text(text)
        except OSError as error:
            log(f"{path}: {error}")


# ------------------------------------------------------------------ the TV, as the console's user
def console_user() -> pwd.struct_passwd:
    name = os.environ.get("CONSOLE_USER")
    if name:
        return pwd.getpwnam(name)
    return pwd.getpwuid(os.stat(Path(__file__).resolve().parent).st_uid)


def tv_settings() -> dict:
    """The TV menu's settings (tv_remote.SETTINGS_FILE), read here rather than by importing
    tv_remote: this runs as root, and ~/console is the user's to change."""
    path = Path(console_user().pw_dir) / ".config/console/tv.json"
    try:
        data = json.loads(path.read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def tv_command(action: str) -> str:
    """tv_remote.py ACTION, run as the console's user; its words for a phone."""
    user = console_user()
    live = Path(os.environ.get("CONSOLE_LIVE") or Path(user.pw_dir) / "console")
    command = [sys.executable, str(live / "tv_remote.py"), action]
    if os.geteuid() == 0 and user.pw_uid != 0:
        runtime = Path(f"/run/user/{user.pw_uid}")
        env = [f"HOME={user.pw_dir}"] + ([f"XDG_RUNTIME_DIR={runtime}"] if runtime.is_dir() else [])
        command = ["runuser", "-u", user.pw_name, "--", "env", *env, *command]
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=30)
        lines = done.stdout.strip().splitlines()
        return json.loads(lines[-1]).get("say", "") if lines else (done.stderr.strip() or "no answer")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        return f"tv_remote.py {action}: {error}"


# ------------------------------------------------------------------ the loop
def listen(path: str, button: Button) -> None:
    """Reads the button's key until the device goes away."""
    fd = os.open(path, os.O_RDONLY)
    try:
        fcntl.ioctl(fd, EVIOCGRAB, 1)
        log(f"listening to {path}")
        while True:
            ready, _, _ = select.select([fd], [], [], button.wait())
            if ready:
                data = os.read(fd, EVENT.size * 64)
                if not data:
                    return
                for offset in range(0, len(data) - EVENT.size + 1, EVENT.size):
                    _, _, kind, code, value = EVENT.unpack_from(data, offset)
                    if kind == EV_KEY and code == KEY:
                        button.key(value)
            button.tick()
    finally:
        os.close(fd)


def main() -> None:
    console = Console()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    button = Button(console.toggle, console.shut_down)
    missing_said = False
    while True:
        path = find_button()
        if path is None:
            if not missing_said:
                log("no button (dtoverlay=gpio-key,gpio=3,keycode=148 in config.txt): looking every few seconds")
                missing_said = True
            time.sleep(LOOK_AGAIN)
            continue
        missing_said = False
        try:
            listen(path, button)
        except OSError as error:
            log(f"{path}: {error}")
            time.sleep(LOOK_AGAIN)


if __name__ == "__main__":
    main()
