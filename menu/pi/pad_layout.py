#!/usr/bin/env python3
"""The buttons of a controller whose driver does not name them as a gamepad's.

Most pads' drivers (xpad, hid-playstation, hid-nintendo) give each button the name of
where it sits: BTN_SOUTH for the bottom one, BTN_START, BTN_MODE for Home. A cheap
USB pad may come through as a joystick instead, its buttons BTN_TRIGGER, BTN_THUMB and
on, in an order only its maker knows: the SNES-style "USB Gamepad" (DragonRise,
0079:0011) does. Games read such a pad through SDL's layouts and are fine. The
console's own readers in session.py (Start and Select held to leave a game, and the
buttons that press a keyboard game's keys) read the kernel's codes, and found no
Start, Select or A on it.

This asks SDL2, the one on the console (libsdl2-2.0-0), for each such pad's layout,
and turns it into the gamepad codes those readers know. SDL runs in a process of its
own, for a tenth of a second, so the console's never loads it. Pads set up in the
guide are in SDL_GAMECONTROLLERCONFIG (session.py's with_pads), so SDL knows them too.

    python3 pad_layout.py      prints each pad SDL has a layout for, as JSON
"""
import ctypes
import json
import subprocess
import sys

# The gamepad codes session.py's readers know (vpad.BUTTONS', with BTN_DPAD_*), by the
# names SDL's layouts give buttons. They name buttons by where they sit, as the kernel
# does: "a" is the bottom one, "x" the left one.
GAMEPAD = {
    "a": 0x130, "b": 0x131, "x": 0x133, "y": 0x134, "leftshoulder": 0x136, "rightshoulder": 0x137,
    "back": 0x13A, "start": 0x13B, "guide": 0x13C, "leftstick": 0x13D, "rightstick": 0x13E,
    "dpup": 0x220, "dpdown": 0x221, "dpleft": 0x222, "dpright": 0x223,
}
BTN_JOYSTICK = 0x120  # the first of a joystick's buttons
BTN_SOUTH = 0x130  # the first of a gamepad's
KEY_MAX = 0x2FF


def needs_layout(bits: int) -> bool:
    """Whether a device with these key bits is a joystick with no gamepad buttons."""
    joystick = any(bits >> code & 1 for code in range(BTN_JOYSTICK, BTN_SOUTH))
    return joystick and not bits >> BTN_SOUTH & 1


def sdl_order(bits: int) -> list[int]:
    """A device's key codes in the order SDL2 numbers its buttons on Linux (b0, b1...):
    from BTN_JOYSTICK up, then the codes below it (ConfigJoystick in SDL_sysjoystick.c)."""
    codes = [code for code in range(KEY_MAX + 1) if bits >> code & 1]
    return [code for code in codes if code >= BTN_JOYSTICK] + [code for code in codes if code < BTN_JOYSTICK]


def translate(layout: str, bits: int) -> dict[int, int]:
    """From an SDL layout line, each of a device's codes -> the gamepad code it stands
    for. Only buttons ("start:b9"): D-pads and sticks on axes are read as they are."""
    order = sdl_order(bits)
    codes = {}
    for field in layout.split(","):
        name, _, value = field.partition(":")
        if name in GAMEPAD and value.startswith("b") and value[1:].isdigit():
            index = int(value[1:])
            if index < len(order):
                codes[order[index]] = GAMEPAD[name]
    return codes


def ask_sdl(env: dict | None = None, timeout: float = 5.0) -> dict[str, str]:
    """Each pad's path -> its SDL layout line, from a process of its own; {} if SDL
    cannot be asked."""
    try:
        done = subprocess.run([sys.executable, __file__], capture_output=True, text=True,
                              timeout=timeout, env=env)
        answer = json.loads(done.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return {}
    return answer if isinstance(answer, dict) else {}


def sdl_layouts() -> dict[str, str]:
    """Each pad's path -> its layout line, as SDL2 has it. Loads SDL into this process."""
    sdl = ctypes.CDLL("libSDL2-2.0.so.0")
    sdl.SDL_SetHint(b"SDL_JOYSTICK_HIDAPI", b"0")  # /dev/hidraw* is root's
    # Where a button sits, not what is printed on it: a SNES pad's A is on the right.
    sdl.SDL_SetHint(b"SDL_GAMECONTROLLER_USE_BUTTON_LABELS", b"0")
    if sdl.SDL_Init(0x200 | 0x2000) != 0:  # joysticks and game controllers
        return {}
    sdl.SDL_JoystickPathForIndex.restype = ctypes.c_char_p
    sdl.SDL_GameControllerMappingForDeviceIndex.restype = ctypes.c_void_p
    layouts = {}
    for index in range(sdl.SDL_NumJoysticks()):
        path = sdl.SDL_JoystickPathForIndex(index)
        line = sdl.SDL_GameControllerMappingForDeviceIndex(index)
        if line:
            if path:
                layouts[path.decode()] = ctypes.string_at(line).decode()
            sdl.SDL_free(ctypes.c_void_p(line))
    sdl.SDL_Quit()
    return layouts


if __name__ == "__main__":
    try:
        print(json.dumps(sdl_layouts()))
    except OSError:  # no SDL2
        print("{}")
