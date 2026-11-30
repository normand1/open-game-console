#!/usr/bin/env python3
"""Virtual game controllers, keyboards and a mouse, made through /dev/uinput.

The kernel shows each one as a real device in /dev/input, so the menu and every game
read it as they read a controller on a cable. pad_host.py makes one for each phone on
the console's gamepad page, and dev/press.py makes one to press buttons over SSH.

The console's user may open /dev/uinput through a udev rule that setup-pi.sh installs
(/etc/udev/rules.d/70-console-uinput.rules). Without it, only root can.

    python3 ~/console/vpad.py     make four controllers, list them, press Y on each

Y is pressed because the menu does nothing with it. Look at what has the screen first
(`pgrep -af godot`): a game may.
"""
import fcntl
import os
import struct
import sys
import time

UINPUT = "/dev/uinput"

# linux/uinput.h
UI_SET_EVBIT, UI_SET_KEYBIT, UI_SET_RELBIT, UI_SET_ABSBIT = 0x40045564, 0x40045565, 0x40045566, 0x40045567
UI_DEV_SETUP, UI_ABS_SETUP = 0x405C5503, 0x401C5504
UI_DEV_CREATE, UI_DEV_DESTROY = 0x5501, 0x5502
UI_GET_SYSNAME_64 = 0x8040552C  # the device's name under /sys/devices/virtual/input
# linux/input-event-codes.h
EV_SYN, EV_KEY, EV_REL, EV_ABS = 0, 1, 2, 3
REL_X, REL_Y, REL_WHEEL = 0, 1, 8
ABS_HAT0X, ABS_HAT0Y = 16, 17
BUS_USB = 3
INPUT_EVENT = struct.Struct("llHHi")

# An Xbox 360 controller, as the kernel's xpad driver presents one. Godot and SDL
# have its layout built in, so the buttons mean what their names say.
BUTTONS = {
    "a": 0x130, "b": 0x131, "x": 0x133, "y": 0x134, "lb": 0x136, "rb": 0x137,
    "select": 0x13A, "start": 0x13B, "home": 0x13C, "l3": 0x13D, "r3": 0x13E,
}
# The D-pad is two axes, each -1, 0 or 1: the name, its axis, and its end of it.
DPAD = {"dleft": (ABS_HAT0X, -1), "dright": (ABS_HAT0X, 1), "dup": (ABS_HAT0Y, -1), "ddown": (ABS_HAT0Y, 1)}
# code: (lowest, highest) for the axes an Xbox 360 controller reports
AXES = {0: (-32768, 32767), 1: (-32768, 32767), 2: (0, 255), 3: (-32768, 32767),
        4: (-32768, 32767), 5: (0, 255), ABS_HAT0X: (-1, 1), ABS_HAT0Y: (-1, 1)}

KEYS = {
    "esc": 1, "backspace": 14, "tab": 15, "enter": 28, "ctrl": 29, "shift": 42,
    "alt": 56, "space": 57, "up": 103, "left": 105, "right": 106, "down": 108,
}
KEYS.update(zip("1234567890", range(2, 12)))
KEYS.update(zip("qwertyuiop", range(16, 26)))
KEYS.update(zip("asdfghjkl", range(30, 39)))
KEYS.update(zip("zxcvbnm", range(44, 51)))
KEYS.update({"minus": 12, "equal": 13, "leftbrace": 26, "rightbrace": 27, "semicolon": 39, "apostrophe": 40,
             "grave": 41, "backslash": 43, "comma": 51, "dot": 52, "slash": 53})
# The keys a DOS game asks for that a phone's own keyboard has not: its function keys
# and the block above the arrows.
KEYS.update({f"f{n}": 58 + n for n in range(1, 11)})
KEYS.update({"f11": 87, "f12": 88, "home": 102, "pageup": 104, "end": 107, "pagedown": 109,
             "insert": 110, "delete": 111})
# A mouse's buttons.
MOUSE_BUTTONS = {"left": 0x110, "right": 0x111, "middle": 0x112}

# Text typed on a phone, as keys on a US keyboard (the layout cage and Xwayland start
# with): each character, the key that makes it, and whether Shift is held for it.
PLAIN = {" ": "space", "-": "minus", "=": "equal", "[": "leftbrace", "]": "rightbrace", ";": "semicolon",
         "'": "apostrophe", "`": "grave", "\\": "backslash", ",": "comma", ".": "dot", "/": "slash",
         "\n": "enter", "\t": "tab"}
SHIFTED = {"!": "1", "@": "2", "#": "3", "$": "4", "%": "5", "^": "6", "&": "7", "*": "8", "(": "9", ")": "0",
           "_": "minus", "+": "equal", "{": "leftbrace", "}": "rightbrace", ":": "semicolon", '"': "apostrophe",
           "~": "grave", "|": "backslash", "<": "comma", ">": "dot", "?": "slash"}
# What a phone's keyboard puts in place of the plain characters ("smart" punctuation).
LOOKALIKES = {"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-",
              "\u2026": "...", "\u00a0": " "}


def keys_for(text: str) -> list[tuple[str, bool]]:
    """The keys that type `text`, each with whether Shift is held: letters, digits and
    the punctuation of a US keyboard. An accented letter is typed without its accent;
    anything else is left out."""
    import unicodedata
    out = []
    for char in text:
        for plain in LOOKALIKES.get(char, char):
            if not plain.isascii():
                plain = unicodedata.normalize("NFKD", plain).encode("ascii", "ignore").decode()[:1]
            if not plain:
                continue
            if plain.isascii() and plain.isalpha():
                out.append((plain.lower(), plain.isupper()))
            elif plain.isdigit():
                out.append((plain, False))
            elif plain in PLAIN:
                out.append((PLAIN[plain], False))
            elif plain in SHIFTED:
                out.append((SHIFTED[plain], True))
    return out


class Device:
    """One virtual input device. It is there from when this is made until close()."""

    def __init__(self, name: str, vendor: int, product: int, version: int,
                 keys: list[int], axes: dict[int, tuple[int, int]] | None = None,
                 rels: list[int] | None = None) -> None:
        self.fd = os.open(UINPUT, os.O_WRONLY | os.O_NONBLOCK)
        try:
            fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_KEY)
            for code in keys:
                fcntl.ioctl(self.fd, UI_SET_KEYBIT, code)
            if rels:
                fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_REL)
                for code in rels:
                    fcntl.ioctl(self.fd, UI_SET_RELBIT, code)
            if axes:
                fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_ABS)
                for code, (low, high) in axes.items():
                    fcntl.ioctl(self.fd, UI_SET_ABSBIT, code)
                    fcntl.ioctl(self.fd, UI_ABS_SETUP, struct.pack("HHiiiiii", code, 0, 0, low, high, 0, 0, 0))
            fcntl.ioctl(self.fd, UI_DEV_SETUP,
                        struct.pack("HHHH80sI", BUS_USB, vendor, product, version, name.encode(), 0))
            fcntl.ioctl(self.fd, UI_DEV_CREATE)
        except OSError:
            os.close(self.fd)
            self.fd = -1
            raise

    def emit(self, kind: int, code: int, value: int) -> None:
        os.write(self.fd, INPUT_EVENT.pack(0, 0, kind, code, value))

    def sync(self) -> None:
        """Ends a report: what was emitted since the last one happens together."""
        self.emit(EV_SYN, 0, 0)

    def sysname(self) -> str:
        """The kernel's name for the device, such as "input12"."""
        answer = fcntl.ioctl(self.fd, UI_GET_SYSNAME_64, bytes(64))
        return answer.split(b"\0", 1)[0].decode()

    def close(self) -> None:
        if self.fd < 0:
            return
        try:
            fcntl.ioctl(self.fd, UI_DEV_DESTROY)
        except OSError:
            pass
        os.close(self.fd)
        self.fd = -1


class Pad(Device):
    """A virtual Xbox 360 controller. Buttons are named as BUTTONS and DPAD name them."""

    NAME = "Microsoft X-Box 360 pad"

    def __init__(self) -> None:
        super().__init__(self.NAME, 0x045E, 0x028E, 0x0114, list(BUTTONS.values()), AXES)
        self._held: set[str] = set()

    def knows(self, name: str) -> bool:
        return name in BUTTONS or name in DPAD

    def button(self, name: str, down: bool) -> None:
        """Press or let go of one button, and report it at once."""
        self.change({name: down})

    def change(self, buttons: dict[str, bool]) -> None:
        """Press and let go of several buttons in one report."""
        for name, down in buttons.items():
            if down:
                self._held.add(name)
            else:
                self._held.discard(name)
            if name in BUTTONS:
                self.emit(EV_KEY, BUTTONS[name], 1 if down else 0)
        for axis in (ABS_HAT0X, ABS_HAT0Y):
            if any(DPAD[name][0] == axis for name in buttons if name in DPAD):
                # Both ends held cancel out, as on a real D-pad they cannot be.
                self.emit(EV_ABS, axis, sum(end for name, (a, end) in DPAD.items()
                                            if a == axis and name in self._held))
        self.sync()

    def release_all(self) -> None:
        if self._held:
            self.change({name: False for name in list(self._held)})


class UnknownPad(Pad):
    """A virtual pad no layout knows, for trying the menu's button set-up pass (TASK-25):
    made-up maker and model numbers, and buttons on the joystick codes in a mixed-up
    order, as a cheap USB pad has them. Godot then sees A as its third button."""

    NAME = "Console unknown pad"
    CODES = {
        "b": 0x120, "y": 0x121, "a": 0x122, "x": 0x123, "rb": 0x124, "lb": 0x125,
        "start": 0x126, "select": 0x127, "home": 0x128, "l3": 0x129, "r3": 0x12A,
    }

    def __init__(self) -> None:
        Device.__init__(self, self.NAME, 0x1234, 0xBEEF, 0x0001, list(self.CODES.values()), AXES)
        self._held = set()

    def change(self, buttons: dict[str, bool]) -> None:
        for name, down in buttons.items():
            if down:
                self._held.add(name)
            else:
                self._held.discard(name)
            if name in self.CODES:
                self.emit(EV_KEY, self.CODES[name], 1 if down else 0)
        for axis in (ABS_HAT0X, ABS_HAT0Y):
            if any(DPAD[name][0] == axis for name in buttons if name in DPAD):
                self.emit(EV_ABS, axis, sum(end for name, (a, end) in DPAD.items()
                                            if a == axis and name in self._held))
        self.sync()


class KeyPad:
    """A phone's gamepad for a game that reads only a keyboard (TASK-8): each button
    presses the key `keys` names for it, as the store's index says ("a": "z",
    "dup": "up"). Buttons with no key do nothing. Over a keyboard: vpad.Keyboard, or a
    stand-in for tests."""

    def __init__(self, keyboard: object, keys: dict) -> None:
        self.keyboard = keyboard
        self.keys = {button: key for button, key in keys.items() if key in KEYS}
        self._held: set[str] = set()

    def button(self, name: str, down: bool) -> None:
        key = self.keys.get(name)
        if key is None:
            return
        (self._held.add if down else self._held.discard)(name)
        self.keyboard.change({key: down})

    def release_all(self) -> None:
        for name in list(self._held):
            self.button(name, False)

    def close(self) -> None:
        self.release_all()
        self.keyboard.close()


class Keyboard(Device):
    """A virtual keyboard. Keys are named as KEYS names them."""

    NAME = "Console virtual keyboard"

    def __init__(self) -> None:
        super().__init__(self.NAME, 0x1234, 0x5678, 1, list(KEYS.values()))
        self._held: set[str] = set()

    def knows(self, name: str) -> bool:
        return name in KEYS

    def button(self, name: str, down: bool) -> None:
        self.change({name: down})

    def change(self, keys: dict[str, bool]) -> None:
        for name, down in keys.items():
            if down:
                self._held.add(name)
            else:
                self._held.discard(name)
            self.emit(EV_KEY, KEYS[name], 1 if down else 0)
        self.sync()

    def release_all(self) -> None:
        if self._held:
            self.change({name: False for name in list(self._held)})

    def type(self, text: str) -> int:
        """Types `text` key by key (keys_for). Returns how many keys it pressed."""
        typed = keys_for(text)
        for name, shifted in typed:
            if shifted:
                self.change({"shift": True})
            self.change({name: True})
            self.change({name: False})
            if shifted:
                self.change({"shift": False})
        return len(typed)

    def tap(self, name: str, times: int = 1) -> None:
        for _ in range(times):
            self.change({name: True})
            self.change({name: False})


class Mouse(Device):
    """A virtual mouse: phones' touchpads move its pointer and press its buttons
    (pad_host.py). The compositor gives it the pointer as it would a mouse on a cable;
    seen in DOSBox on wizardbox, 2026-11-26."""

    NAME = "Console virtual mouse"

    def __init__(self) -> None:
        super().__init__(self.NAME, 0x1234, 0x5679, 1, list(MOUSE_BUTTONS.values()),
                         rels=[REL_X, REL_Y, REL_WHEEL])
        self._held: set[str] = set()

    def move(self, dx: int, dy: int) -> None:
        if dx:
            self.emit(EV_REL, REL_X, dx)
        if dy:
            self.emit(EV_REL, REL_Y, dy)
        if dx or dy:
            self.sync()

    def wheel(self, notches: int) -> None:
        """Notches up (more than 0) or down."""
        if notches:
            self.emit(EV_REL, REL_WHEEL, notches)
            self.sync()

    def button(self, name: str, down: bool) -> None:
        if name not in MOUSE_BUTTONS:
            return
        (self._held.add if down else self._held.discard)(name)
        self.emit(EV_KEY, MOUSE_BUTTONS[name], 1 if down else 0)
        self.sync()

    def release_all(self) -> None:
        for name in list(self._held):
            self.button(name, False)


def _listed(sysname: str) -> bool:
    """Whether the kernel's list of input devices has this one."""
    with open("/proc/bus/input/devices") as devices:
        return f"/{sysname}\n" in devices.read()


def main() -> None:
    """Makes four controllers as the console's user would, and presses Y on each."""
    try:
        pads = [Pad() for _ in range(4)]
    except OSError as error:
        sys.exit(f"Could not make a controller through {UINPUT}: {error}\n"
                 "setup-pi.sh gives the console's user that device.")
    try:
        time.sleep(1.0)  # for whatever has the screen to notice them
        found = 0
        for number, pad in enumerate(pads, 1):
            name = pad.sysname()
            there = _listed(name)
            found += there
            print(f"controller {number}: {name} {'is in' if there else 'is NOT in'} /proc/bus/input/devices")
            pad.button("y", True)
            time.sleep(0.08)
            pad.button("y", False)
            time.sleep(0.1)
    finally:
        time.sleep(0.3)
        for pad in pads:
            pad.close()
    if found != len(pads):
        sys.exit("Some controllers were not listed.")
    print(f"{found} controllers made as {os.environ.get('USER', 'this user')}, pressed and removed.")


if __name__ == "__main__":
    main()
