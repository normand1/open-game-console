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

That page is the console's own (pad_host.py). It is served while a game runs whose
game.json gives an "input" without "phones" in it: a game with no page of its own for
phones. Each phone on it is a virtual controller.
"""
import fcntl
import glob
import json
import os
import select
import signal
import struct
import subprocess
import sys
import time
from pathlib import Path

import vpad
from pad_host import PadHost

HERE = Path(__file__).resolve().parent
GODOT = os.environ.get("GODOT", str(Path.home() / "godot/godot"))
GAMES_DIR = os.environ.get("GAMES_DIR", str(Path.home() / "games"))
# 4K runs a Pi 4 out of graphics memory in games, and many TVs only take it at 30 Hz.
# The Screen row of the system menu chooses 1080p or 720p (screen.json, below), and
# CONSOLE_MODE is over both.
DEFAULT_MODE = "1920x1080"
MODES = ("1920x1080", "1280x720")
NEXT = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "console-next.json"
# The menu leaves this once it has drawn (launcher.gd). After an update, a menu that has
# not drawn in DREW_WITHIN seconds is taken for broken.
DREW = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "console-menu-drew"
DREW_WITHIN = 30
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
# Where sound goes, and whether the menu blips: {"output": "auto" | "hdmi1" | "hdmi2" |
# "headphones", "blips": true}. Chosen on the menu's Sound screen.
SOUND = STATE_DIR / "sound.json"
CARDS = {"hdmi1": "vc4hdmi0", "hdmi2": "vc4hdmi1", "headphones": "Headphones"}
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


def sound_card(output: str) -> str:
    """The ALSA card for an output. "auto" is the HDMI port with the TV: the first
    connector the kernel says is connected (HDMI-A-1 is vc4hdmi0, HDMI-A-2 vc4hdmi1).
    "" leaves ALSA's own default."""
    if output in CARDS:
        return CARDS[output]
    for status in sorted(glob.glob("/sys/class/drm/card*-HDMI-A-*/status")):
        try:
            if Path(status).read_text().strip() == "connected":
                return CARDS["hdmi2" if status.endswith("HDMI-A-2/status") else "hdmi1"]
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


def set_display_mode(mode: str) -> None:
    """Switch every screen that isn't already at `mode` (CONSOLE_MODE over it)."""
    MODE = os.environ.get("CONSOLE_MODE") or mode
    try:
        listing = subprocess.run(
            ["wlr-randr"], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired) as error:
        log(f"could not read the display mode: {error}")
        return
    output = None
    for line in listing.splitlines():
        if line and not line[0].isspace():
            output = line.split()[0]
        elif output and "current" in line and not line.strip().startswith(MODE + " "):
            log(f"switching {output} from {line.strip().split(' px')[0]} to {MODE}")
            subprocess.run(["wlr-randr", "--output", output, "--mode", MODE], timeout=10)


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
        # Named outright so Godot doesn't try X11 and desktop OpenGL first.
        "--display-driver", "wayland", "--rendering-driver", "opengl3_es",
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
    DREW.unlink(missing_ok=True)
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


def is_gamepad(path: str) -> bool:
    """Whether a /dev/input/event* device is a gamepad: one with an A button. The
    console's virtual keyboards are not; a phone's virtual pad is, and so is press.py's."""
    try:
        words = (input_device(path) / "capabilities/key").read_text().split()
    except OSError:
        return False
    bits = 0
    for word in words:  # the highest first, a C long each
        bits = (bits << (struct.calcsize("l") * 8)) | int(word, 16)
    return bool(bits >> BTN_SOUTH & 1)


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

    def add(self, path: str, fd: int) -> None:
        """Takes a device just opened, if it is a gamepad."""
        if not is_gamepad(path):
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
    """

    def __init__(self, pad_keys: PadKeys | None = None) -> None:
        self.devices: dict[str, int] = {}  # path -> file descriptor
        self.held: dict[tuple[str, int], float] = {}  # (path, key code) -> when pressed
        self.scanned = 0.0
        self.pad_keys = pad_keys
        self.skipped: set[str] = set()  # pad_keys' own keyboard

    def close(self) -> None:
        for path in list(self.devices):
            self._forget(path)
        if self.pad_keys is not None:
            self.pad_keys.close()

    def _forget(self, path: str) -> None:
        os.close(self.devices.pop(path))
        self.held = {key: when for key, when in self.held.items() if key[0] != path}
        if self.pad_keys is not None:
            self.pad_keys.gone(path)

    def _scan(self) -> None:
        """Pick up devices plugged in since last time, drop ones that went away."""
        present = set(glob.glob("/dev/input/event*"))
        self.skipped &= present
        for path in present - self.devices.keys() - self.skipped:
            # The keys pad_keys presses are the game's: Esc among them is not the way out.
            if self.pad_keys is not None and self.pad_keys.owns(path):
                self.skipped.add(path)
                continue
            try:
                self.devices[path] = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
            except OSError:
                continue
            if self.pad_keys is not None:
                self.pad_keys.add(path, self.devices[path])
        for path in self.devices.keys() - present:
            self._forget(path)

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
            for at in range(0, len(data) - INPUT_EVENT.size + 1, INPUT_EVENT.size):
                _, _, kind, code, value = INPUT_EVENT.unpack_from(data, at)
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

        now = time.monotonic()

        def held_for(code: int, seconds: float) -> bool:
            return any(c == code and now - when >= seconds for (_, c), when in self.held.items())

        return held_for(KEY_ESC, 2.0) or (held_for(BTN_START, 1.0) and held_for(BTN_SELECT, 1.0))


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
        host = PadHost(game["title"], make_pad=make_pad, port=PAD_PORT, log=log, keys=keys)
        if keys:
            log(f"phone gamepad: its buttons press keys: {keys}")
        host.start()
    # The margin a TV cuts off, as a percentage of each side, chosen in the menu: a game
    # should keep its words and controls that far in (CLAUDE.md).
    # The camera chosen in the menu, for a game that tracks hands (motion-tracking's
    # tracker reads it).
    env = with_sound(with_pads(dict(os.environ, GODOT=GODOT, CONSOLE_SAFE_AREA=str(read_screen()["margin"]),
                                    CONSOLE_CAMERA=read_camera())))
    # While this is here, the day's OS upgrade waits (setup-pi.sh, apt-daily-upgrade).
    running = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "console-game-running"
    running.touch()
    # Its own process group, so a game that starts helpers is stopped as a whole.
    process = subprocess.Popen(
        game["command"], shell=True, cwd=game["dir"], env=env, start_new_session=True)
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


def power(action: str) -> None:
    verb = "reboot" if action == "restart" else "poweroff"
    log(f"{verb} requested")
    # Someone logged in at the TV may do this without sudo; fall back to sudo if not.
    if subprocess.run(["systemctl", verb]).returncode != 0:
        subprocess.run(["sudo", "-n", "systemctl", verb])
    time.sleep(60)  # keep the screen black until the system goes down


def main() -> None:
    screen = read_screen()
    if screen.get("trying"):  # the power went while a size was being tried
        log(f"going back to {screen.get('was', DEFAULT_MODE)}: {screen['mode']} was never kept")
        screen.update(mode=screen.get("was", DEFAULT_MODE), trying=False)
        write_screen(screen)
    set_display_mode(screen["mode"])
    intro = True  # only the first menu after power-on gets the logo animation
    selected = ""
    notice = ""
    try:
        notice = UPDATE_NOTICE.read_text().strip()
        UPDATE_NOTICE.unlink()
    except OSError:
        pass
    keep_screen = False
    sound_screen = False
    while True:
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
            selected = choice["id"]
            note_played(selected)
            started = time.monotonic()
            code, stopped = run_game(choice)
            if code != 0 and not stopped and time.monotonic() - started < 5:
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
            done = subprocess.run([sys.executable, str(HERE / "reset.py")],
                                  capture_output=True, text=True, timeout=600)
            for line in done.stdout.splitlines():
                log(f"factory reset: {line}")
            if done.returncode != 0:
                notice = "The reset could not erase everything. See ~/console/console.log."
            set_display_mode(read_screen()["mode"])
            intro = True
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
