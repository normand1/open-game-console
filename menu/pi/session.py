#!/usr/bin/env python3
"""The console session: show the game menu, run the chosen game, come back to the menu.

start-console.sh runs this inside cage, which gives it the TV. The menu (launcher/) is a
Godot app that quits once the player has chosen, so nothing but the game is in memory
while a game runs.

While a game is running, any of these returns to the menu:
    the Home button on a gamepad
    Start + Select held for a second
    Esc held for two seconds
    Home held for a second on a phone's gamepad page
    Play pressed three times within two seconds on the TV's remote (tv_remote.py),
    or held for two seconds on a TV that repeats a held button (a Samsung does not)

That page is the console's own (pad_host.py). It is served while a game runs whose
game.json gives an "input" without "phones" in it: a game with no page of its own for
phones. Each phone on it is a virtual controller, or, for a game whose "input" has
"mouse", a touchpad that moves a virtual mouse.

A game that ends by itself may name the game to start next (PLAY_NEXT): Get Games does,
for Play on a game it installed. That game then starts with no menu between, read from
its game.json by the menu's own rules (read_entry), and the menu after it opens on it.

The other way: the menu may start Get Games for one game's page there (the choice's
"show": that game's folder in GAMES_DIR). Get Games is told it in CONSOLE_SHOW, and the
menu after it opens on that game again.
"""
import fcntl
import glob
import json
import os
import select
import signal
import socket
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

import cec_watch
import custom_gamepads
import pad_layout
import short_hike
import tv_remote
import vpad
from pad_host import PadHost

HERE = Path(__file__).resolve().parent
GODOT = os.environ.get("GODOT", str(Path.home() / "godot/godot"))
GAMES_DIR = os.environ.get("GAMES_DIR", str(Path.home() / "games"))
# 4K runs a Pi 4 out of graphics memory in games, and many TVs only take it at 30 Hz.
# The Screen row of the system menu chooses 1080p or 720p (screen.json, below), and
# CONSOLE_MODE is over both.
# The display this session was given: a Wayland compositor's (cage), or an X server's on
# a console whose graphics driver draws for X11 programs alone (start-console.sh).
X11 = not os.environ.get("WAYLAND_DISPLAY") and bool(os.environ.get("DISPLAY"))
DEFAULT_MODE = "1920x1080"
MODES = ("1920x1080", "1280x720")
NEXT = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "console-next.json"
# The game to start next, named by the game that just ended: {"id": its folder in
# GAMES_DIR}. Get Games writes it for Play (store/pi/backend/main.py). Taken once, and
# cleared before every game, so it never outlives the game that wrote it.
PLAY_NEXT = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "console-play-next.json"
# A game that ends by itself this soon (seconds) is taken not to have started, and the
# menu says so, whatever its exit code: DOSBox ends with 0 when the game it was to run
# cannot start (Tomb Raider from the Internet Archive, 2026-11-29, went straight back
# to the menu with no word).
QUICK_END = 5.0
# What a game.json's "input" may hold, as the menu checks it (launcher.gd's INPUTS).
INPUTS = ("phones", "pad", "mouse", "keyboard", "hands")
# The menu leaves this once it has drawn (launcher.gd). After an update, a menu that has
# not drawn in DREW_WITHIN seconds is taken for broken.
DREW = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "console-menu-drew"
DREW_WITHIN = 30
# The menu leaves this once it has looked for a newer version of the console's software
# (launcher.gd's _look_for_update), and asked if there is one. Each start of the console
# looks once: the menus are told to until one of them has, and a reset starts it over.
LOOKED = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "console-update-looked"
# Where phones find the gamepad page: the port the menu's remote has while the menu shows.
PAD_PORT = int(os.environ.get("CONSOLE_PAD_PORT", "8080"))
# The console's own settings and notes, as the menu keeps them (guide.gd).
STATE_DIR = Path(os.environ.get("CONSOLE_STATE_DIR") or Path.home() / ".config/console")
# When each game was last started, by id: the menu lists the latest first.
PLAYED = STATE_DIR / "played.json"
# The screen's size and margin, chosen in the menu: {"mode", "margin", "trying", "was"}.
# "trying" marks a size not yet kept: the menu asks, and goes back to "was" without an
# answer, as this does at the next start after a power cut. The menu keeps its screen
# saver here too ("saver"), which this only carries through.
SCREEN = STATE_DIR / "screen.json"
# An update just applied, until its menu has drawn and taken a press: "starts\nversion".
# update-check.sh counts the console's starts in it and takes the update back past two.
UPDATE_PENDING = STATE_DIR / "update-pending"
# Words for the first menu after a start: an update done, or taken back.
UPDATE_NOTICE = STATE_DIR / "update-notice"
UPDATE_ROOT = "/usr/local/sbin/console-update-root"
# Layouts for controllers no layout knew, set up in the menu's guide (padsetup.gd): one
# SDL line each, handed to the menu and every game, which Godot and SDL both read.
PADS = STATE_DIR / "pads.txt"
# Buttons of the phones' gamepad remapped to keys or mouse buttons, by game (pad_host.py).
REMAPS = STATE_DIR / "remaps.json"
# Where sound goes, and whether the menu blips: {"output": "auto" | "hdmi1" | "hdmi2" |
# "headphones", "blips": true}. Chosen on the menu's Sound screen.
SOUND = STATE_DIR / "sound.json"
# Each HDMI port's state, as the kernel says it. CONSOLE_HDMI_STATUS names others, for tests.
HDMI_STATUS = os.environ.get("CONSOLE_HDMI_STATUS", "/sys/class/drm/card*-HDMI-A-*/status")
# The kernel's names for each output's sound card: a Raspberry Pi's first, then an Orange
# Pi 5's. Its one HDMI port is "HDMI0" on Armbian's kernel (the card is named "RK3588
# HDMI0", and ALSA takes the last word), "hdmi0" on a kernel that names it as mainline
# does and "rockchiphdmi0" on Rockchip's own; its headphone socket is an ES8388. An
# Orange Pi 4 Pro's HDMI is "allwinnerhdmi", and its headphone socket an ES8389 the
# kernel names "sndi2s4". An output's card is the first of its names this console has.
CARDS = {"hdmi1": ("vc4hdmi0", "HDMI0", "hdmi0", "rockchiphdmi0", "allwinnerhdmi"),
         "hdmi2": ("vc4hdmi1",),
         "headphones": ("Headphones", "rockchipes8388", "sndi2s4")}
# The camera hand-tracking games use: {"camera": "auto" | "ribbon" | a /dev/v4l/by-id
# name, "name": its name}. Chosen on the menu's Camera screen (launcher/camera.gd).
CAMERA = STATE_DIR / "camera.json"


def read_sound() -> dict:
    try:
        sound = json.loads(SOUND.read_text())
    except (OSError, ValueError):
        sound = {}
    if not isinstance(sound, dict):
        sound = {}
    if sound.get("output") not in ("auto", *CARDS):
        sound["output"] = "auto"
    sound["blips"] = sound.get("blips", True) is not False
    return sound


def card_of(output: str, have=None) -> str:
    """The name of an output's sound card on this console, "" if it has none of them.
    `have` is the cards there are, for tests."""
    have = tv_remote.sound_cards() if have is None else have
    return next((name for name in CARDS[output] if name in have), "")


def sound_card(output: str, have=None) -> str:
    """The ALSA card for an output. "auto" is the HDMI port with the TV: the first
    connector the kernel says is connected (HDMI-A-1 is vc4hdmi0 on a Raspberry Pi,
    HDMI-A-2 vc4hdmi1). "" leaves ALSA's own default: no such card, or no TV found."""
    if output in CARDS:
        return card_of(output, have)
    for status in sorted(glob.glob(HDMI_STATUS)):
        try:
            if Path(status).read_text().strip() == "connected":
                return card_of("hdmi2" if status.endswith("HDMI-A-2/status") else "hdmi1", have)
        except OSError:
            pass
    return ""


def with_sound(env: dict) -> dict:
    """Sends the menu's and a game's sound where it was chosen: ALSA's default device
    follows ALSA_CARD, for Godot, SDL and the rest alike."""
    card = sound_card(read_sound()["output"])
    if card:
        env["ALSA_CARD"] = card
    return env


def write_whole(path: Path, text: str) -> None:
    """Writes a file so that a power cut leaves either the old one or the new, never half:
    to a file beside it, flushed to the card, then renamed over it."""
    part = path.with_name(path.name + ".part")
    with open(part, "w") as file:
        file.write(text)
        file.flush()
        os.fsync(file.fileno())
    os.replace(part, path)


def read_camera() -> str:
    """The camera chosen in the menu, as CONSOLE_CAMERA gives it to a game: "auto",
    "ribbon", or a device's name under /dev (by-id, so it survives unplugging)."""
    try:
        chosen = json.loads(CAMERA.read_text()).get("camera", "auto")
    except (OSError, ValueError, AttributeError):
        return "auto"
    if chosen == "ribbon" or (isinstance(chosen, str) and chosen.startswith("/dev/") and ".." not in chosen):
        return chosen
    return "auto"


def with_pads(env: dict) -> dict:
    """The environment, with the pads set up in the menu added to any layouts it has."""
    try:
        lines = PADS.read_text().strip()
    except OSError:
        return env
    if lines:
        env["SDL_GAMECONTROLLERCONFIG"] = "\n".join(filter(None, [env.get("SDL_GAMECONTROLLERCONFIG", ""), lines]))
    return env

# Linux input event codes (linux/input-event-codes.h).
EV_KEY = 1
EV_ABS = 3
KEY_ESC = 1
KEY_PLAYPAUSE = 164  # the TV remote's Play, Pause and menu buttons (tv_remote.py)
# Pressed this many times this close together, it leaves a game. A Samsung sends each
# press of its remote as one short tap, however long the button is held, so a hold
# never shows.
TAPS_TO_LEAVE = {KEY_PLAYPAUSE: (3, 2.0)}
KEY_HOMEPAGE = 172
BTN_SOUTH = 0x130  # A on an Xbox pad: what every gamepad the kernel knows has
BTN_SELECT = 0x13A
BTN_START = 0x13B
BTN_MODE = 0x13C  # the Home / Guide / PS button
ABS_X, ABS_Y, ABS_HAT0X, ABS_HAT0Y = 0, 1, 16, 17
INPUT_EVENT = struct.Struct("llHHi")
EVIOCGABS = 0x80184540  # + the axis: its struct input_absinfo
ABSINFO = struct.Struct("6i")  # value, minimum, maximum, fuzz, flat, resolution

# A real controller's buttons, by the names a game.json's "keys" gives them: the
# gamepad page's, which are vpad.py's. The kernel's drivers name a pad's buttons by
# where they sit, so "a" is the bottom one whoever made the pad. Home is the console's.
PAD_BUTTONS = {code: name for name, code in vpad.BUTTONS.items() if name != "home"}
PAD_BUTTONS.update({0x220: "dup", 0x221: "ddown", 0x222: "dleft", 0x223: "dright"})  # BTN_DPAD_*
# Axes that steer as the D-pad does, with the names at their low and high ends: the
# D-pad where a pad reports it as a hat (as xpad does), and the left stick.
PAD_AXES = {ABS_HAT0X: ("dleft", "dright"), ABS_HAT0Y: ("dup", "ddown"),
            ABS_X: ("dleft", "dright"), ABS_Y: ("dup", "ddown")}
# How far over a stick is pushed, of the way from the middle to its end, to count as
# pressed, and how far back it must come to let go.
STICK_PRESS, STICK_LET_GO = 0.5, 0.4


def log(message: str) -> None:
    # Stamped with seconds since power-on, to see where boot time goes.
    print(f"[console {time.monotonic():7.1f}] {message}", flush=True)


def read_screen() -> dict:
    try:
        screen = json.loads(SCREEN.read_text())
    except (OSError, ValueError):
        screen = {}
    if not isinstance(screen, dict):
        screen = {}
    if screen.get("mode") not in MODES:
        screen["mode"] = DEFAULT_MODE
    try:
        screen["margin"] = max(0, min(10, int(screen.get("margin", 0))))
    except (TypeError, ValueError):
        screen["margin"] = 0
    return screen


def write_screen(screen: dict) -> None:
    try:
        SCREEN.parent.mkdir(parents=True, exist_ok=True)
        part = SCREEN.with_name(SCREEN.name + ".part")
        part.write_text(json.dumps(screen, indent=1, sort_keys=True) + "\n")
        os.replace(part, SCREEN)
    except OSError as error:
        log(f"could not write {SCREEN}: {error}")


def x11_outputs(listing: str) -> dict:
    """The size each connected screen shows, from xrandr's listing: {"HDMI-1":
    "3840x2160"}, with "" for one that shows nothing."""
    outputs, output = {}, None
    for line in listing.splitlines():
        words = line.split()
        if line and not line[0].isspace():
            output = words[0] if len(words) > 1 and words[1] == "connected" else None
            if output:
                outputs[output] = ""
        elif output and "*" in line:
            outputs[output] = words[0]
    return outputs


def set_display_mode(mode: str) -> None:
    """Switch every screen that isn't already at `mode` (CONSOLE_MODE over it)."""
    MODE = os.environ.get("CONSOLE_MODE") or mode
    try:
        listing = subprocess.run(
            ["xrandr", "--current"] if X11 else ["wlr-randr"],
            capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired) as error:
        log(f"could not read the display mode: {error}")
        return
    if X11:
        size = MODE.split("@")[0]
        for output, shown in x11_outputs(listing).items():
            if shown != size:
                log(f"switching {output} from {shown or 'nothing'} to {size}")
                subprocess.run(["xrandr", "--output", output, "--mode", size], timeout=10)
        return
    output = None
    for line in listing.splitlines():
        if line and not line[0].isspace():
            output = line.split()[0]
        elif output and "current" in line and not line.strip().startswith(MODE + " "):
            log(f"switching {output} from {line.strip().split(' px')[0]} to {MODE}")
            subprocess.run(["wlr-randr", "--output", output, "--mode", MODE], timeout=10)


# The HDMI ports, as the kernel sees them: "connected" while a TV is on one and awake.
CONNECTORS = "/sys/class/drm/card*-HDMI-A-*/status"
# A TV that comes back is put at the console's size this long after, and again after,
# in case the compositor had not made its output yet (seconds).
BACK_AFTER = (1.0, 3.0, 6.0)
# The kernel's own events, the ones udev reads: one with SUBSYSTEM=drm and HOTPLUG=1
# each time a TV lets go of a port or takes it again.
NETLINK_KOBJECT_UEVENT = 15


def hotplugs():
    """A socket the kernel tells of each TV that lets go of a port or takes it again,
    or None where there is none (macOS). Opened before the console's first look at
    the screen, so that nothing in between is missed."""
    try:
        sock = socket.socket(socket.AF_NETLINK, socket.SOCK_DGRAM, NETLINK_KOBJECT_UEVENT)
        sock.bind((0, 1))  # group 1, the kernel's: any user may listen
        return sock
    except (AttributeError, OSError) as error:  # AttributeError: no AF_NETLINK here
        log(f"screen: the kernel will not say when a TV comes back ({error}); looking every 2 s")
        return None


def hotplug_wait(sock, sleep=time.sleep):
    """wait(seconds): back at the first word from `sock` that a TV let go of a port or
    took it again (True), or when the time is up (False). With no socket, a sleep."""
    if sock is None:
        return lambda seconds: bool(sleep(seconds))

    def wait(seconds: float) -> bool:
        end = time.monotonic() + seconds
        while True:
            left = end - time.monotonic()
            if left <= 0 or not select.select([sock], [], [], left)[0]:
                return False
            try:
                fields = sock.recv(65536).split(b"\0")
            except OSError:  # ENOBUFS: words lost, which may have been ours
                return True
            if b"SUBSYSTEM=drm" in fields and b"HOTPLUG=1" in fields:
                return True
    return wait


def connectors() -> dict:
    """Each HDMI port's state: {"card1-HDMI-A-1": "connected", ...}."""
    found = {}
    for path in glob.glob(CONNECTORS):
        try:
            found[Path(path).parent.name] = Path(path).read_text().strip()
        except OSError:
            pass
    return found


def watch_screens(every: float = 2.0, read=connectors, sleep=time.sleep, put_back=None,
                  wait=None) -> None:
    """Puts a TV that comes back at the console's size: one turned on again (from a
    phone's TV menu or its own remote) or plugged in again. The TV lets go of the port
    while it is off, and the compositor gives it its own size when it returns: 4K on
    most, which runs games out of graphics memory.

    A TV can let go for less than a second, too quick to be seen by looking: the
    Samsung behind wizardbox does each time it wakes from standby, 0.16 s after it is
    told to, for 0.53 to 0.58 s (2026-11-30), and the console's 2 s looks saw it on
    some wakes only. So the kernel's word wakes this at once (`wait`, from
    hotplug_wait), and a port the kernel spoke of is back however it looks.

    Runs for as long as the session, on a thread of its own. `read`, `sleep`,
    `put_back` and `wait` are for tests: wait(seconds) is True when the kernel spoke."""
    def put_back_both() -> None:
        set_display_mode(read_screen()["mode"])
        tv_remote.apply_volume()  # a port come back may have its card's volume reset
    put_back = put_back or put_back_both
    wait = wait or (lambda seconds: bool(sleep(seconds)))
    was = read()
    while True:
        heard = wait(every)
        now = read()
        back = sorted(name for name, state in now.items()
                      if state == "connected" and (heard or was.get(name) != "connected"))
        gone = sorted(name for name, state in was.items() if state == "connected" and now.get(name) != "connected")
        was = now
        if gone:
            log(f"screen: {', '.join(gone)} let go (a TV off or unplugged)")
        if back:
            log(f"screen: {', '.join(back)} back; putting it at {read_screen()['mode']}")
            waited = 0.0
            for at in BACK_AFTER:
                sleep(at - waited)
                waited = at
                put_back()


def note_played(game_id: str) -> None:
    """Notes that a game is starting now, for the menu's order (launcher.gd). The file
    is written whole, so a power cut leaves the old one or the new."""
    try:
        played = json.loads(PLAYED.read_text())
        if not isinstance(played, dict):
            played = {}
    except (OSError, ValueError):
        played = {}
    played[game_id] = round(time.time())
    try:
        PLAYED.parent.mkdir(parents=True, exist_ok=True)
        part = PLAYED.with_name(PLAYED.name + ".part")
        part.write_text(json.dumps(played, indent=1, sort_keys=True) + "\n")
        os.replace(part, PLAYED)
    except OSError as error:
        log(f"could not note {game_id} as played: {error}")


def run_menu(intro: bool, selected: str, notice: str, keep_screen: bool = False,
             sound_screen: bool = False) -> dict | None:
    """Show the menu until the player chooses. None if it closed without a choice."""
    NEXT.unlink(missing_ok=True)
    log("opening the menu")
    command = [
        GODOT, "--path", str(HERE / "launcher"),
        # Named outright so Godot doesn't try X11 and desktop OpenGL first, nor, on an
        # X server, a Wayland compositor that is not there.
        "--display-driver", "x11" if X11 else "wayland", "--rendering-driver", "opengl3_es",
    ]
    # The intro makes sound, and the menu's blips if they are on. Without either, no
    # sound driver at all: its thread costs a menu about 6% of a core.
    if not intro and not sound_screen and not read_sound()["blips"]:
        command += ["--audio-driver", "Dummy"]
    command += ["--", f"--next={NEXT}", f"--select={selected}"]
    if intro:
        command.append("--intro")
    if notice:
        command.append(f"--notice={notice}")
    if keep_screen:
        command.append("--keep-screen")
    if sound_screen:
        command.append("--sound")
    if not LOOKED.exists():
        command.append("--look-for-update")
    DREW.unlink(missing_ok=True)
    tv_remote.apply_volume()  # the console's own volume, chosen on a phone's TV menu
    menu = subprocess.Popen(command, env=with_sound(with_pads(dict(os.environ, GAMES_DIR=GAMES_DIR))))
    if UPDATE_PENDING.exists():
        # A menu broken by an update may never quit: it may only draw nothing.
        try:
            menu.wait(timeout=DREW_WITHIN)
        except subprocess.TimeoutExpired:
            if not DREW.exists():
                log(f"the menu drew nothing in {DREW_WITHIN} s after an update; stopping it")
                menu.kill()
    menu.wait()
    try:
        return json.loads(NEXT.read_text())
    except (OSError, ValueError):
        return None


def input_device(path: str) -> Path:
    """The kernel's folder for the device a /dev/input/event* file is."""
    return Path("/sys/class/input") / os.path.basename(path) / "device"


def key_bits(path: str) -> int:
    """The keys and buttons a /dev/input/event* device has, one bit each by code."""
    try:
        words = (input_device(path) / "capabilities/key").read_text().split()
    except OSError:
        return 0
    bits = 0
    for word in words:  # the highest first, a C long each
        bits = (bits << (struct.calcsize("l") * 8)) | int(word, 16)
    return bits


def is_gamepad(path: str) -> bool:
    """Whether a /dev/input/event* device is a gamepad: one with an A button. The
    console's virtual keyboards are not; a phone's virtual pad is, and so is press.py's.
    A joystick-like pad is one only through its layout (pad_layout.py)."""
    return bool(key_bits(path) >> BTN_SOUTH & 1)


class PadKeys:
    """Real controllers for a game that reads only a keyboard: their buttons press the
    keys its game.json's "keys" names, as a phone's do on the console's gamepad page
    (vpad.KeyPad), and as PortMaster's gptokeyb does for the same games. The left
    stick steers as the D-pad does.

    Every controller presses keys on one virtual keyboard, made when the first one is
    found. A key is let go once nothing holds it: Voidbeat's A and B are both X.
    """

    def __init__(self, keys: dict, make_keyboard=None, log=log) -> None:
        self.keys = {button: key for button, key in keys.items() if key in vpad.KEYS}
        self._make_keyboard = make_keyboard or vpad.Keyboard
        self._log = log
        self.keyboard = None
        self._failed = False
        self.ranges: dict[str, dict[int, tuple[int, int]]] = {}  # path -> axis -> (low, high)
        self.held: dict[str, dict[tuple[int, int], str]] = {}  # path -> (kind, code) -> button

    def add(self, path: str, fd: int, laid_out: bool = False) -> None:
        """Takes a device just opened, if it is a gamepad, or one read through its layout
        (`laid_out`: HomeButton hands this its buttons as a gamepad's)."""
        if not laid_out and not is_gamepad(path):
            return
        ranges = {}
        for axis in PAD_AXES:
            try:
                _, low, high, *_ = ABSINFO.unpack(fcntl.ioctl(fd, EVIOCGABS + axis, bytes(ABSINFO.size)))
            except OSError:
                continue
            ranges[axis] = (low, high)
        try:
            name = (input_device(path) / "name").read_text().strip()
        except OSError:
            name = path
        self.take(path, ranges, name)

    def take(self, path: str, ranges: dict[int, tuple[int, int]], name: str = "") -> None:
        """Takes a gamepad whose axes run over `ranges`."""
        if self.keyboard is None and not self._failed:
            try:
                self.keyboard = self._make_keyboard()
            except OSError as error:
                self._failed = True
                self._log(f"controllers cannot press keys: no virtual keyboard ({error})")
        self.ranges[path] = ranges
        self.held[path] = {}
        if self.keyboard is not None:
            self._log(f"controller {name or path}: its buttons press keys")

    def owns(self, path: str) -> bool:
        """Whether a /dev/input/event* device is this one's own keyboard."""
        if self.keyboard is None or not hasattr(self.keyboard, "sysname"):
            return False
        try:
            return input_device(path).resolve().name == self.keyboard.sysname()
        except OSError:
            return False

    def event(self, path: str, kind: int, code: int, value: int) -> None:
        """One event from a device: a press, a let-go or a move on a gamepad taken."""
        held = self.held.get(path)
        if held is None:
            return
        source = (kind, code)
        if kind == EV_KEY and code in PAD_BUTTONS and value in (0, 1):  # 2 is key repeat
            self._set(held, source, PAD_BUTTONS[code] if value else None)
        elif kind == EV_ABS and code in PAD_AXES:
            low, high = self.ranges[path].get(code, (0, 0))
            if high <= low:
                return
            # -1 at the low end, 1 at the high end. A hat's -1, 0 and 1 are its ends.
            over = (2 * value - low - high) / (high - low)
            reach = STICK_LET_GO if source in held else STICK_PRESS
            low_end, high_end = PAD_AXES[code]
            self._set(held, source, low_end if over <= -reach else high_end if over >= reach else None)

    def gone(self, path: str) -> None:
        """A device unplugged: what it held is let go."""
        if path in self.held:
            self._set(self.held.pop(path), None, None, dropped=True)
            self.ranges.pop(path, None)

    def close(self) -> None:
        for path in list(self.held):
            self.gone(path)
        if self.keyboard is not None:
            self.keyboard.close()
            self.keyboard = None

    def _down(self) -> set[str]:
        """The keys some controller holds now."""
        return {self.keys[button] for held in self.held.values() for button in held.values()
                if button in self.keys}

    def _set(self, held: dict, source, button, dropped: bool = False) -> None:
        before = self._down() | ({self.keys[b] for b in held.values() if b in self.keys} if dropped else set())
        if source is not None:
            if button is None:
                held.pop(source, None)
            else:
                held[source] = button
        after = self._down()
        changes = {key: True for key in after - before}
        changes.update({key: False for key in before - after})
        if changes and self.keyboard is not None:
            self.keyboard.change(changes)


class HomeButton:
    """Watches every keyboard and gamepad for the return-to-menu presses.

    Reads the kernel's input devices directly, so it works whatever the game does
    with its own input. The pi user can read them through the `input` group. Given
    `pad_keys`, it hands that every gamepad and what each sends.

    A pad that comes through as a joystick, with no gamepad buttons (a cheap SNES-style
    USB pad), is read through SDL's layout for it: its Start is Start here.
    `ask_layouts` stands in for asking SDL (pad_layout.ask_sdl), in tests.
    """

    def __init__(self, pad_keys: PadKeys | None = None, ask_layouts=None) -> None:
        self.devices: dict[str, int] = {}  # path -> file descriptor
        self.held: dict[tuple[str, int], float] = {}  # (path, key code) -> when pressed
        self.taps: dict[int, list[float]] = {}  # key code -> when it was last pressed
        self.scanned = 0.0
        self.pad_keys = pad_keys
        self.skipped: set[str] = set()  # pad_keys' own keyboard
        self.layouts: dict[str, dict[int, int]] = {}  # path -> its code -> a gamepad's
        self._ask_layouts = ask_layouts or (lambda: pad_layout.ask_sdl(with_pads(dict(os.environ))))

    def close(self) -> None:
        for path in list(self.devices):
            self._forget(path)
        if self.pad_keys is not None:
            self.pad_keys.close()

    def _forget(self, path: str) -> None:
        os.close(self.devices.pop(path))
        self.layouts.pop(path, None)
        self.held = {key: when for key, when in self.held.items() if key[0] != path}
        if self.pad_keys is not None:
            self.pad_keys.gone(path)

    def _scan(self) -> None:
        """Pick up devices plugged in since last time, drop ones that went away."""
        present = set(glob.glob("/dev/input/event*"))
        self.skipped &= present
        found = []
        for path in present - self.devices.keys() - self.skipped:
            # The keys pad_keys presses are the game's: Esc among them is not the way out.
            if self.pad_keys is not None and self.pad_keys.owns(path):
                self.skipped.add(path)
                continue
            try:
                self.devices[path] = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
            except OSError:
                continue
            found.append(path)
        self._lay_out(found)
        for path in found:
            if self.pad_keys is not None:
                self.pad_keys.add(path, self.devices[path], laid_out=path in self.layouts)
        for path in self.devices.keys() - present:
            self._forget(path)

    def _lay_out(self, paths: list[str]) -> None:
        """Asks SDL for the layouts of the joystick-like pads among `paths`, once."""
        bits = {path: key_bits(path) for path in paths}
        wanted = [path for path in paths if pad_layout.needs_layout(bits[path])]
        if not wanted:
            return
        layouts = self._ask_layouts()
        for path in wanted:
            codes = pad_layout.translate(layouts.get(path, ""), bits[path])
            if codes:
                self.layouts[path] = codes
                name = layouts[path].split(",")[1] if layouts[path].count(",") else path
                log(f"controller {path}: read through SDL's layout for {name}")
            else:
                log(f"controller {path}: no layout known, so no Start or Select to leave by")

    def pressed(self, wait: float) -> bool:
        """Wait up to `wait` seconds; True once the player has asked for the menu."""
        now = time.monotonic()
        if now - self.scanned > 2:
            self._scan()
            self.scanned = now
        paths = {fd: path for path, fd in self.devices.items()}
        ready = select.select(list(paths), [], [], wait)[0] if paths else time.sleep(wait) or []
        for fd in ready:
            try:
                data = os.read(fd, INPUT_EVENT.size * 64)
            except BlockingIOError:
                continue
            except OSError:  # unplugged
                self._forget(paths[fd])
                continue
            layout = self.layouts.get(paths[fd], {})
            for at in range(0, len(data) - INPUT_EVENT.size + 1, INPUT_EVENT.size):
                _, _, kind, code, value = INPUT_EVENT.unpack_from(data, at)
                if kind == EV_KEY:
                    code = layout.get(code, code)
                if self.pad_keys is not None:
                    self.pad_keys.event(paths[fd], kind, code, value)
                if kind != EV_KEY:
                    continue
                if value == 0:
                    self.held.pop((paths[fd], code), None)
                elif value == 1:  # 2 is key repeat
                    if code in (BTN_MODE, KEY_HOMEPAGE):
                        return True
                    self.held[(paths[fd], code)] = time.monotonic()
                    if code in TAPS_TO_LEAVE and self._tapped(code):
                        return True

        now = time.monotonic()

        def held_for(code: int, seconds: float) -> bool:
            return any(c == code and now - when >= seconds for (_, c), when in self.held.items())

        return held_for(KEY_ESC, 2.0) or held_for(KEY_PLAYPAUSE, 2.0) or \
            (held_for(BTN_START, 1.0) and held_for(BTN_SELECT, 1.0))

    def _tapped(self, code: int) -> bool:
        """Counts a press of `code`; True once it has been pressed enough times close
        enough together (TAPS_TO_LEAVE)."""
        count, seconds = TAPS_TO_LEAVE[code]
        now = time.monotonic()
        taps = [when for when in self.taps.get(code, []) if now - when < seconds] + [now]
        self.taps[code] = taps
        return len(taps) >= count


def read_entry(game_id: str) -> tuple[dict | None, str]:
    """A game in GAMES_DIR as the menu would hand it over when chosen (launcher.gd's
    _load_games and its "accept"), read by the same rules; or None and the words for
    what is wrong with it."""
    if not game_id or "/" in game_id or game_id.startswith("."):
        return None, "That game is not in the games folder."
    folder = Path(GAMES_DIR) / game_id
    try:
        data = json.loads((folder / "game.json").read_text(encoding="utf-8"))
    except OSError:
        return None, f"{game_id} is not in the games folder any more."
    except ValueError:
        return None, f"{folder / 'game.json'} is not valid JSON."
    if not isinstance(data, dict):
        return None, f"{folder / 'game.json'} is not valid JSON."
    command = str(data.get("command", ""))
    if not command:
        return None, f"{folder / 'game.json'} has no \"command\", so there is nothing to start."
    ways = data.get("input")
    if "input" in data and not (isinstance(ways, list) and all(isinstance(w, str) and w in INPUTS for w in ways)):
        return None, f"{folder / 'game.json'}: \"input\" must be a list of {', '.join(INPUTS)}."
    return {"action": "game", "id": game_id, "title": str(data.get("title", game_id)), "dir": str(folder),
            "command": command, "input": ways if "input" in data else None,
            "keys": data["keys"] if isinstance(data.get("keys"), dict) else None}, ""


def shown_game(choice: dict) -> str:
    """The game the menu started this one to show (the choice's "show": Get Games, for
    that game's page there), as its folder's name in GAMES_DIR; or "". A name is all it
    may be: it goes into the game's environment, and is the game the next menu opens on."""
    show = choice.get("show")
    if not isinstance(show, str) or not show or "/" in show or show.startswith(".") or len(show) > 128:
        return ""
    return show


# What a board's image says every game needs in its environment: NAME=VALUE, a line
# each. An Orange Pi 4 Pro's has what makes a game draw with its graphics driver, which
# has OpenGL ES through EGL and Vulkan on X11 (os-image/orangepi4pro writes the file).
BOARD_ENV = Path(os.environ.get("CONSOLE_GAME_ENV_FILE", "/etc/console/game-env"))


def board_env() -> dict:
    """BOARD_ENV's names and values: {} where there is no such file, as on a Raspberry
    Pi. A line that is not NAME=VALUE is passed over, and so is one that starts with #."""
    found: dict[str, str] = {}
    try:
        text = BOARD_ENV.read_text(encoding="utf-8")
    except (OSError, ValueError):
        return found
    for line in text.splitlines():
        name, equals, value = line.strip().partition("=")
        if equals and name.replace("_", "a").isalnum() and name.isascii() and not name[0].isdigit():
            found[name] = value
    return found


def game_env(game: dict) -> dict:
    """The environment a game is started in: the session's own, what the board's image
    says a game needs, and what the console tells a game."""
    # The margin a TV cuts off, as a percentage of each side, chosen in the menu: a game
    # should keep its words and controls that far in (CLAUDE.md).
    # The camera chosen in the menu, for a game that tracks hands (the motion library's
    # tracker reads it).
    env = with_sound(with_pads({**os.environ, **board_env(), "GODOT": GODOT,
                                "CONSOLE_SAFE_AREA": str(read_screen()["margin"]),
                                "CONSOLE_CAMERA": read_camera()}))
    # The game whose page Get Games is to open on, when the menu started it for that:
    # never one left over in the session's own environment.
    env.pop("CONSOLE_SHOW", None)
    if shown_game(game):
        env["CONSOLE_SHOW"] = shown_game(game)
    return env


def take_play_next() -> tuple[dict | None, str]:
    """The game the game that just ended named to start next (PLAY_NEXT), as the menu's
    choice; or None, with words for the menu when it named one that cannot start."""
    try:
        text = PLAY_NEXT.read_text()
    except OSError:
        return None, ""
    PLAY_NEXT.unlink(missing_ok=True)
    try:
        asked = json.loads(text)
    except ValueError:
        asked = None
    if not isinstance(asked, dict) or not isinstance(asked.get("id"), str):
        log(f"{PLAY_NEXT.name} names no game: {text.strip()[:200]!r}")
        return None, ""
    game, wrong = read_entry(asked["id"])
    if game is None:
        log(f"the game named to start next cannot start: {wrong}")
    return game, wrong


def run_game(game: dict, make_pad=None, make_keyboard=None) -> tuple[int, bool]:
    """Run the game until it exits or the player asks for the menu.

    Returns its exit code and whether the player stopped it. `make_pad` makes a phone's
    controller and `make_keyboard` the keyboard real controllers press keys on, for
    tests: left out, they are virtual ones (vpad.py).
    """
    ways = game.get("input")
    played = "its game.json does not say how it is played" if ways is None else \
        "played with " + (", ".join(ways) or "nothing it names")
    log(f"starting {game['title']} ({played}): {game['command']}")
    # A game that serves phones a page of its own needs the port. So may one that
    # does not say: only a game known to have no such page gets the console's gamepad.
    host = None
    # A game that reads only a keyboard: phones' and controllers' buttons press these.
    keys = game.get("keys") if isinstance(game.get("keys"), dict) else None
    if isinstance(ways, list) and "phones" not in ways:
        # A game played with a mouse: phones get a touchpad that moves one, as well as
        # the gamepad (pad_host.py), and open on whichever its "input" names first.
        mouse = "mouse" in ways
        first = mouse and ("pad" not in ways or ways.index("mouse") < ways.index("pad"))
        # Custom gamepads made for this game (gamepads/, one JSON file each: custom_gamepads.py).
        custom = custom_gamepads.for_game(str(game.get("id") or ""), log=log)
        host = PadHost(game["title"], make_pad=make_pad, port=PAD_PORT, log=log, keys=keys, mouse=mouse,
                       touchpad_first=first, game=str(game.get("id") or ""), layouts=custom,
                       remaps_file=REMAPS)
        if custom:
            log(f"phone gamepad: custom gamepads for {game.get('id')}: " + ", ".join(c["name"] for c in custom))
        if mouse:
            log(f"phone gamepad: a touchpad, for a game played with a mouse, and the gamepad"
                f" ({'the touchpad' if first else 'the gamepad'} first)")
        elif keys:
            log(f"phone gamepad: its buttons press keys: {keys}")
        host.start()
    env = game_env(game)
    if "CONSOLE_SHOW" in env:
        log(f"{game['title']} is to open on {env['CONSOLE_SHOW']}")
    # While this is here, the day's OS upgrade waits (setup-pi.sh, apt-daily-upgrade),
    # and so does a game sent from a computer (the receiver puts none in meanwhile).
    running = running_mark()
    running.touch()
    tv_remote.apply_volume()
    # Its own process group, so a game that starts helpers is stopped as a whole.
    process = subprocess.Popen(
        short_hike.command(game), shell=True, cwd=game["dir"], env=env, start_new_session=True)
    home = HomeButton(PadKeys(keys, make_keyboard=make_keyboard) if keys else None)
    stopped = False
    try:
        while process.poll() is None:
            asked = "a phone" if host is not None and host.home_asked() else ""
            if not asked and home.pressed(0.25):
                asked = "a controller or keyboard"
            if asked:
                log(f"return to menu requested from {asked}")
                stopped = True
                stop_group(process)
    finally:
        # Whatever the game left behind, it ended by itself or not: a helper it started,
        # or the game itself when only the shell before it went.
        if stop_group(process):
            log(f"stopped what {game['title']} left running")
        running.unlink(missing_ok=True)
        home.close()
        if host is not None:
            host.stop()  # the phones are told, and the menu's remote gets the port back
    log(f"{game['title']} ended with exit code {process.returncode}")
    return process.returncode, stopped


def group_alive(group: int) -> bool:
    try:
        os.killpg(group, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def stop_group(process: subprocess.Popen, grace: float = 3.0) -> bool:
    """Stops a game's whole process group: asked first (TERM), then made to (KILL) for
    anything still in it after `grace` seconds. Waiting for the shell that started it
    is not enough: Ren'Py under Box64 was seen to ignore TERM while the shell before it
    went at once, and it kept the screen and the sound with the menu back. Returns
    whether anything was there to stop."""
    if not group_alive(process.pid):
        process.wait()
        return False
    os.killpg(process.pid, signal.SIGTERM)
    end = time.monotonic() + grace
    while time.monotonic() < end:
        process.poll()
        if not group_alive(process.pid):
            break
        time.sleep(0.1)
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        # Killed, its processes are in the group until they are reaped: a moment.
        end = time.monotonic() + 2.0
        while group_alive(process.pid) and time.monotonic() < end:
            process.poll()
            time.sleep(0.05)
    process.wait()
    return True


def power(action: str, tv=tv_remote.command) -> None:
    verb = "reboot" if action == "restart" else "poweroff"
    log(f"{verb} requested")
    if action == "shutdown" and tv_remote.read_settings()["off_with_console"]:
        # The TV goes with the console, unless a phone's TV menu said otherwise.
        log(f"TV: {tv('off').get('say')}")
    # Someone logged in at the TV may do this without sudo; fall back to sudo if not.
    if subprocess.run(["systemctl", verb]).returncode != 0:
        subprocess.run(["sudo", "-n", "systemctl", verb])
    time.sleep(60)  # keep the screen black until the system goes down


# The receiver for games sent from a computer (store/README.md, "From a computer").
# Get Games' folder carries it. It stays up through menus and games alike, on a port
# of its own, and ends with this session (PORTAL_WITH).
RECEIVER = Path(GAMES_DIR) / "get-games" / "portal" / "receiver.py"
receiver_rest = threading.Event()  # set while it must stay down
receiver_now: list = []            # its process, while it runs


def keep_receiver() -> None:
    """Runs the receiver for as long as the console is on, starting it again if it
    stops. A console whose Get Games has none (an older one) simply has no receiver."""
    wait = 2.0
    while True:
        if receiver_rest.is_set() or not RECEIVER.is_file():
            time.sleep(1.0)
            continue
        started = time.monotonic()
        try:
            process = subprocess.Popen([sys.executable, str(RECEIVER)], stdin=subprocess.DEVNULL,
                                       env=dict(os.environ, GAMES_DIR=GAMES_DIR, PORTAL_WITH=str(os.getpid())))
        except OSError as error:
            log(f"receiver: could not start: {error}")
            time.sleep(30.0)
            continue
        receiver_now[:] = [process]
        code = process.wait()
        receiver_now.clear()
        if receiver_rest.is_set():
            continue
        # One that keeps stopping is tried less and less often.
        wait = 2.0 if time.monotonic() - started > 60 else min(wait * 2, 300.0)
        log(f"receiver: stopped ({code}); starting it again in {wait:.0f} s")
        time.sleep(wait)


def rest_receiver(rest: bool) -> None:
    """Stops the receiver and keeps it down, or lets it start again."""
    if not rest:
        receiver_rest.clear()
        return
    receiver_rest.set()
    for process in list(receiver_now):
        process.terminate()
        try:
            process.wait(5)
        except subprocess.TimeoutExpired:
            process.kill()


def running_mark() -> Path:
    """The file that is there while a game runs."""
    return Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "console-game-running"


def main() -> None:
    # A session stopped while a game ran (a restart of the service, a crash) left its
    # mark behind, and nothing can be running as this one starts. Left there, the day's
    # upgrade waited for a game that had ended, and no computer was given a code: seen
    # on a Pi 5 on 5 Dec 2026, restarted with Get Games open.
    running_mark().unlink(missing_ok=True)
    screen = read_screen()
    if screen.get("trying"):  # the power went while a size was being tried
        log(f"going back to {screen.get('was', DEFAULT_MODE)}: {screen['mode']} was never kept")
        screen.update(mode=screen.get("was", DEFAULT_MODE), trying=False)
        write_screen(screen)
    # A TV woken from standby comes back at its own size, unless put back. Heard
    # before the first switch, as a TV woken with the console lets go while it starts.
    heard = hotplug_wait(hotplugs())
    set_display_mode(screen["mode"])
    # The TV's remote, and the TV switched to the console: beside the menu, which does
    # not wait for a TV that may never answer.
    threading.Thread(target=tv_remote.start, args=(tv_remote.tv_name(), log), daemon=True).start()
    threading.Thread(target=watch_screens, kwargs={"wait": heard}, name="screens", daemon=True).start()
    # Whether the TV is showing the console, for the menu to rest while it is not.
    threading.Thread(target=cec_watch.run, args=(log,), name="cec", daemon=True).start()
    threading.Thread(target=keep_receiver, name="receiver", daemon=True).start()
    intro = True  # only the first menu after power-on gets the logo animation
    LOOKED.unlink(missing_ok=True)  # and this start has not looked for an update yet
    selected = ""
    notice = ""
    try:
        notice = UPDATE_NOTICE.read_text().strip()
        UPDATE_NOTICE.unlink()
    except OSError:
        pass
    keep_screen = False
    sound_screen = False
    then = None  # a game the last one named to start next, in place of the menu
    while True:
        if then is not None:
            choice, then = then, None
        else:
            log(f"sound to {sound_card(read_sound()['output']) or 'the default card'}")
            choice = run_menu(intro, selected, notice, keep_screen, sound_screen)
            intro = False
            notice = ""
            keep_screen = False
            sound_screen = False
        if choice is None:
            # Failing, so the service starts the console again (Restart=on-failure),
            # and update-check.sh counts it against an update that will not start.
            log("the menu closed without a choice; leaving, to be started again")
            Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "console-failed").touch()
            sys.exit(1)
        action = choice.get("action")
        if action == "game":
            # Started for another game's page (Get Games): the menu comes back on that game.
            selected = shown_game(choice) or choice["id"]
            note_played(choice["id"])
            PLAY_NEXT.unlink(missing_ok=True)
            started = time.monotonic()
            code, stopped = run_game(choice)
            quick = not stopped and time.monotonic() - started < QUICK_END
            if stopped:
                # Stopped from Home, a game's wish for what comes next goes with it.
                PLAY_NEXT.unlink(missing_ok=True)
            else:
                then, wrong = take_play_next()
                if then is not None:
                    log(f"{choice['title']} named {then['title']} to start next")
                elif wrong:
                    notice = wrong
                elif quick:
                    notice = f"{choice['title']} stopped as soon as it started. See ~/console/console.log."
        elif action == "update":
            # The menu has fetched a release and swapped ~/console for it (update.py).
            # What belongs to root comes next, then the console restarts into it.
            version = str(choice.get("version", ""))
            try:
                UPDATE_PENDING.parent.mkdir(parents=True, exist_ok=True)
                write_whole(UPDATE_PENDING, f"0\n{version}\n")
                write_whole(UPDATE_NOTICE, f"Updated to {version}.\n")
            except OSError as error:
                log(f"update: could not note it: {error}")
            log(f"update: root steps for {version}")
            done = subprocess.run(["sudo", "-n", UPDATE_ROOT, str(Path.home() / "console.release"),
                                   os.environ.get("USER", "pi")], capture_output=True, text=True, timeout=600)
            for line in (done.stdout + done.stderr).splitlines():
                log(f"update: {line}")
            if done.returncode != 0:
                notice = "The update's last step failed. See ~/console/console.log."
            # The helper restarts the console; until then, the menu again.
        elif action == "reset":
            # Asked twice in the menu. Then the menu starts as on a new console: the
            # opening, then the guide, its mark gone with the rest of ~/.config/console.
            log("factory reset: erasing")
            rest_receiver(True)  # it holds which computers the console trusts
            done = subprocess.run([sys.executable, str(HERE / "reset.py")],
                                  capture_output=True, text=True, timeout=600)
            rest_receiver(False)
            for line in done.stdout.splitlines():
                log(f"factory reset: {line}")
            if done.returncode != 0:
                notice = "The reset could not erase everything. See ~/console/console.log."
            set_display_mode(read_screen()["mode"])
            intro = True
            LOOKED.unlink(missing_ok=True)  # a new console looks for an update, once on a network
            selected = ""
        elif action == "sound":
            # The Sound screen changed where sound goes: the menu again, on its new
            # card, with that screen open to play a test sound.
            sound_screen = True
        elif action == "screen":
            # The menu has written a new size into screen.json, or the old one back.
            screen = read_screen()
            log(f"screen: {screen['mode']}{' (trying it)' if screen.get('trying') else ''}")
            set_display_mode(screen["mode"])
            keep_screen = bool(screen.get("trying"))
        elif action in ("restart", "shutdown"):
            power(action)
            return
        else:  # "exit"
            return


if __name__ == "__main__":
    main()
