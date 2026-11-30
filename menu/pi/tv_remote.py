#!/usr/bin/env python3
"""The TV's own remote, over HDMI-CEC, switching the TV to the console, and the TV
menu on the phones' pages (command()).

A TV that passes its remote on (Samsung calls it Anynet+, LG SimpLink, Sony Bravia
Sync) sends the console its arrows, OK and Back as CEC messages once the console has
told it what it is. The kernel makes them key presses on an input device beside each
HDMI port ("vc4-hdmi-0"), named from its CEC keymap. Godot gets the arrows that way,
but not OK (KEY_OK) or Back (KEY_EXIT): under cage those two keys have no name, and
the menu never hears them. Seen on wizardbox with a Samsung TV (TASK-30).

So, as the console starts (session.py runs this beside the first menu):
    - it tells the TV it is a player (cec-ctl --playback), named as the console is
    - it gives the remote's OK, Back and menu buttons keys Godot knows (KEYMAP)
    - it asks the TV to show it (image view on, then active source)
    - if the TV answered, it leaves TV_MARK for the menu, which words its hints for
      the remote until something else is pressed

A TV that answers nothing costs nothing: the menu does not wait for this, and what
fails is written to the log. The keys the remote sends while a game runs are the same:
OK is Enter. Play pressed three times within two seconds leaves a game (session.py's
HomeButton): a Samsung sends a press as one short tap however long it is held.

What a Samsung (CEC 1.4, seen on wizardbox) passes on: the arrows, OK, Play, Pause and
fast-forward, every time. Back came as Back (0x0d) in the first trial, twice, and not at
all in two later ones: when it does and why is unknown. Home and the coloured buttons
never come; the TV keeps them.

The phones' pages (the menu's remote, the console's gamepad, Get Games) have a TV menu:
the volume, the console brought to the screen, the TV turned on and off, and two
settings. Each asks command() through this file, as a program:

    python3 tv_remote.py ACTION [ARG]   ACTION is one of ACTIONS; prints {"ok", "say", ...}

The volume is a soundbar's or receiver's (CEC's address 5), over CEC, if one answers.
Otherwise it is the console's own (VOLUME_FILE, apply_volume): a TV takes volume keys
only from an audio system, and wizardbox's Samsung took them and did nothing. Each card's
default output on Raspberry Pi OS goes through a software volume, "PCM", from -51 dB to
0 dB (/usr/share/alsa/cards/vc4-hdmi.conf), which every game and the menu play through.

A TV in standby has let go of the console's HDMI port, so the console has no CEC address:
it wakes the TV from the unregistered one (15), which the kernel allows for Image View On
alone, and waits for the port back before saying it is the one to show.

The settings (SETTINGS_FILE): the TV put in standby as the console shuts down (on unless
turned off), and woken to show the console when a phone opens the menu's remote (off
unless turned on). TV_AWAY is there while the TV is not showing the console, as far as
the console can tell (cec_watch.py, and Show and Off here): the menu rests meanwhile.

    python3 tv_remote.py      does what the console does as it starts, and prints it
"""
import fcntl
import glob
import json
import os
import re
import struct
import subprocess
import sys
import time
from pathlib import Path

# CEC's names for the remote's buttons (its "UI command" codes) -> Linux key codes.
KEY_ENTER, KEY_BACK, KEY_PLAYPAUSE = 28, 158, 164
KEYMAP = {
    0x00: KEY_ENTER,  # Select: the remote's OK
    0x0D: KEY_BACK,  # Back (Exit in CEC 1.4): the menu's Back
    # Its menu and play buttons: the menu's Menu, which a remote has nothing else for.
    # A Samsung keeps Home and its menus to itself, and sends Pause for Play/Pause.
    0x09: KEY_PLAYPAUSE, 0x0A: KEY_PLAYPAUSE, 0x0B: KEY_PLAYPAUSE,  # root, setup, contents menu
    0x10: KEY_PLAYPAUSE, 0x11: KEY_PLAYPAUSE,  # media top menu, media context menu
    0x44: KEY_PLAYPAUSE, 0x46: KEY_PLAYPAUSE, 0x61: KEY_PLAYPAUSE,  # play, pause, play/pause
}
# Sets one entry of an input device's keymap by its scancode: struct input_keymap_entry
# (flags, len, index, keycode, scancode[32]), _IOW('E', 0x04, 40).
EVIOCSKEYCODE_V2 = 0x40284504
KEYMAP_ENTRY = struct.Struct("BBHI32s")
RC = Path("/sys/class/rc")
RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp"))
# Left for the menu while a TV that answers CEC is on the console's HDMI port.
TV_MARK = RUNTIME / "console-tv-remote"
# There while the TV is not showing the console: off, or on another input.
TV_AWAY = RUNTIME / "console-tv-away"
# The console's own settings, as session.py keeps them.
STATE_DIR = Path(os.environ.get("CONSOLE_STATE_DIR") or Path.home() / ".config/console")
# {"level": 0 to 100, "muted": bool}: the console's own volume, when there is no soundbar.
VOLUME_FILE = STATE_DIR / "volume.json"
# {"off_with_console": bool, "wake_with_phones": bool}: the TV menu's two settings.
SETTINGS_FILE = STATE_DIR / "tv.json"
SETTINGS = {"off_with_console": True, "wake_with_phones": False}
NAME_MOST = 14  # a CEC name's length at most


def remote_inputs() -> list[str]:
    """The input devices the kernel makes from CEC remotes, one beside each HDMI port."""
    found = []
    for rc in sorted(RC.glob("rc*")):
        try:
            if "cec" not in (rc / "protocols").read_text():
                continue
        except OSError:
            continue
        found += sorted("/dev/input/" + Path(event).name for event in glob.glob(str(rc / "input*/event*")))
    return found


def remap(path: str) -> None:
    """Gives the remote's buttons on one device the keys in KEYMAP."""
    fd = os.open(path, os.O_RDONLY)
    try:
        for scancode, key in KEYMAP.items():
            fcntl.ioctl(fd, EVIOCSKEYCODE_V2,
                        KEYMAP_ENTRY.pack(0, 4, 0, key, scancode.to_bytes(4, "little")))
    finally:
        os.close(fd)


def cec(adapter: str, *args: str, timeout: float = 5.0) -> str:
    """cec-ctl's answer for one adapter (/dev/cec0); its error, if it failed."""
    done = subprocess.run(["cec-ctl", "-d", adapter, *args], capture_output=True, text=True, timeout=timeout)
    return done.stdout + done.stderr


def physical_address(adapter: str, status: str | None = None) -> str:
    """Where the console is on the TV's inputs ("1.0.0.0": HDMI 1), or "" with no TV:
    from cec-ctl's account of the adapter (`status`), asked for if not given."""
    match = re.search(r"Physical Address\s*:\s*([0-9a-f.]+)", cec(adapter) if status is None else status)
    address = match.group(1) if match else ""
    return "" if address in ("", "f.f.f.f") else address


def start(name: str, log=print) -> bool:
    """Sets up the remote and asks the TV to show the console. True if a TV answered."""
    for path in remote_inputs():
        try:
            remap(path)
        except OSError as error:
            log(f"TV remote: cannot give {path} its keys ({error})")
    answered = False
    for adapter in sorted(glob.glob("/dev/cec[0-9]*")):
        try:
            cec(adapter, "--playback", f"--osd-name={name[:NAME_MOST]}")
            address = physical_address(adapter)
            if not address:
                continue
            if "pwr-state" not in cec(adapter, "--to", "0", "--give-device-power-status"):
                log(f"TV remote: no TV answers on {adapter} ({address})")
                continue
            cec(adapter, "--to", "0", "--image-view-on")
            cec(adapter, f"--active-source=phys-addr={address}")
            log(f"TV remote: the TV answers on {adapter}, the console on its input {address}")
            answered = True
        except FileNotFoundError:
            log("TV remote: no cec-ctl (v4l-utils), so the TV is not told of the console")
            break
        except (OSError, subprocess.SubprocessError) as error:
            log(f"TV remote: {adapter}: {error}")
    try:
        if answered:
            TV_MARK.write_text("1\n")
        else:
            TV_MARK.unlink(missing_ok=True)
    except OSError:
        pass
    return answered


# What the phones' TV menu asks for, by the names their pages send. "set" takes
# "NAME=on" or "NAME=off", NAME one of SETTINGS.
ACTIONS = ("status", "volume-up", "volume-down", "mute", "show", "on", "off", "set")
# The remote's keys cec-ctl sends a soundbar for the volume ones (its ui-cmd names), and the words.
KEYS = {"volume-up": ("volume-up", "Soundbar volume up."), "volume-down": ("volume-down", "Soundbar volume down."),
        "mute": ("mute", "Soundbar mute, or sound back on.")}
VOLUME_STEP = 5  # the console's own volume, in steps of a hundred
QUIETEST_DB = -51.0  # the software volume's lowest: level 0, or muted
TV, AUDIO = "0", "5"  # CEC's logical addresses
# Seconds a TV woken from standby may take to give the console its HDMI port back, and
# between looks for it.
WAKE_WAIT, LOOK = 12.0, 0.5
NO_TV = ("No TV answers. Its HDMI-CEC setting may be off (Anynet+ on a Samsung, SimpLink "
         "on an LG, Bravia Sync on a Sony).")
OFF_OR_GONE = "The TV is off, or not plugged in. TV on wakes it."


def acked(answer: str) -> bool:
    """Whether a message cec-ctl sent was taken by the device it was sent to."""
    return "Transmit from" in answer and "Not Acknowledged" not in answer and "Error" not in answer


def adapter_state(adapter: str, run=cec) -> tuple[str, bool]:
    """The console's place on the TV's inputs through one adapter ("" with none: no
    TV, or one in standby), and whether it has a CEC address on it yet."""
    status = run(adapter)
    mask = re.search(r"Logical Address Mask\s*:\s*0x([0-9a-f]+)", status)
    return physical_address(adapter, status), bool(mask and int(mask.group(1), 16))


# ------------------------------------------------------------ the console's own volume

def read_volume() -> dict:
    try:
        data = json.loads(VOLUME_FILE.read_text())
    except (OSError, ValueError):
        data = {}
    level = data.get("level") if isinstance(data, dict) else None
    level = level if isinstance(level, int) and not isinstance(level, bool) and 0 <= level <= 100 else 100
    return {"level": level, "muted": isinstance(data, dict) and data.get("muted") is True}


def _write_json(path: Path, data: dict) -> None:
    """Whole, so a power cut leaves the old file or the new."""
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    part.write_text(json.dumps(data) + "\n")
    os.replace(part, path)


def sound_cards() -> list[str]:
    """The sound cards' names ("vc4hdmi0", "Headphones"), from /proc/asound/cards."""
    try:
        text = Path("/proc/asound/cards").read_text()
    except OSError:
        return []
    return re.findall(r"^\s*\d+\s+\[(\S+)\s*\]", text, re.M)


def apply_volume(volume: dict | None = None, run=subprocess.run, cards=None) -> bool:
    """Sets every card's software volume ("PCM") to the console's level. A card that has
    not played anything yet has no such control: its first sound makes it, at full,
    and the next apply sets it (session.py applies before the menu and each game).
    Until a phone has set a volume (VOLUME_FILE), the cards are left as they are. True
    if some card took it."""
    if volume is None and not VOLUME_FILE.exists():
        return False
    volume = volume or read_volume()
    db = QUIETEST_DB if volume["muted"] else QUIETEST_DB * (100 - volume["level"]) / 100
    took = False
    for card in sound_cards() if cards is None else cards:
        try:
            done = run(["amixer", "-q", "-c", card, "sset", "PCM", "--", f"{db:.1f}dB"],
                       capture_output=True, timeout=5)
            took = took or done.returncode == 0
        except (OSError, subprocess.SubprocessError):
            pass
    return took


def volume_words(volume: dict) -> str:
    return "The console's sound is off." if volume["muted"] else f"The console's volume is {volume['level']}%."


def change_volume(action: str, apply=apply_volume) -> dict:
    """The console's own volume up, down, or muted and back, kept in VOLUME_FILE."""
    lock_path = VOLUME_FILE.with_name(VOLUME_FILE.name + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with open(lock_path, "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)  # the menu, a game's gamepad and Get Games may all ask
        volume = read_volume()
        if action == "mute":
            volume["muted"] = not volume["muted"]
        else:
            step = VOLUME_STEP if action == "volume-up" else -VOLUME_STEP
            volume = {"level": max(0, min(100, volume["level"] + step)), "muted": False}
        _write_json(VOLUME_FILE, volume)
        took = apply(volume)
    return {"ok": True, "say": volume_words(volume) + ("" if took else " (It is set as the next sound plays.)"),
            "volume": volume}


# ------------------------------------------------------------------- the settings

def read_settings() -> dict:
    try:
        data = json.loads(SETTINGS_FILE.read_text())
    except (OSError, ValueError):
        data = {}
    return {name: data.get(name) if isinstance(data, dict) and isinstance(data.get(name), bool) else default
            for name, default in SETTINGS.items()}


SETTING_WORDS = {
    ("off_with_console", True): "The TV turns off when the console shuts down.",
    ("off_with_console", False): "The TV stays on when the console shuts down.",
    ("wake_with_phones", True): "A phone opening the remote wakes the TV and shows the console.",
    ("wake_with_phones", False): "A phone opening the remote leaves the TV as it is.",
}


def change_setting(arg: str) -> dict:
    name, _, value = arg.partition("=")
    if name not in SETTINGS or value not in ("on", "off"):
        return {"ok": False, "say": "The console does not know that."}
    settings = read_settings()
    settings[name] = value == "on"
    _write_json(SETTINGS_FILE, settings)
    return {"ok": True, "say": SETTING_WORDS[(name, settings[name])], "settings": settings}


def mark_away(away: bool) -> None:
    """Whether the TV is showing the console, for the menu (TV_AWAY)."""
    try:
        if away:
            TV_AWAY.touch()
        else:
            TV_AWAY.unlink(missing_ok=True)
    except OSError:
        pass


# ------------------------------------------------------------------ the TV menu

def command(action: str, arg: str = "", run=cec, adapters=None, wait=WAKE_WAIT, sleep=time.sleep,
            apply=apply_volume) -> dict:
    """Does one thing from the phones' TV menu (ACTIONS). Returns {"ok": whether it was
    done, "say": words for the phone}, and for status the TV's "power", the console's
    "volume" and the "settings". `run`, `adapters`, `wait`, `sleep` and `apply` are
    cec(), the CEC devices, WAKE_WAIT, time.sleep and apply_volume, but for tests."""
    if action not in ACTIONS:
        return {"ok": False, "say": "The console does not know that."}
    if action == "set":
        return change_setting(arg)
    result = _tv(action, run, adapters, wait, sleep, apply)
    if action == "status":
        volume = read_volume()
        result.update(volume=volume, settings=read_settings())
        result["say"] = (result["say"] + " " + volume_words(volume)).strip()
    elif result.get("ok") and action in ("show", "off"):
        mark_away(action == "off")
    return result


def _tv(action: str, run, adapters, wait: float, sleep, apply) -> dict:
    try:
        found = sorted(glob.glob("/dev/cec[0-9]*")) if adapters is None else list(adapters)
        if not found:
            if action in KEYS:
                return change_volume(action, apply)
            return {"ok": False, "say": "This console has no HDMI-CEC, so it cannot reach the TV."}
        # The adapter with a TV on it now, and the console's place on it. None: the TV is
        # in standby, or there is none.
        on = [(adapter, address) for adapter in found for address, named in [adapter_state(adapter, run)]
              if address and named]
        if action in ("on", "show"):
            return _wake(action, on[0] if on else None, found, run, wait, sleep)
        live = on[0][0] if on else None
        if action in KEYS and (live is None or not acked(run(live, "--to", AUDIO, "--give-device-power-status"))):
            return change_volume(action, apply)  # no soundbar: the console's own
        if live is None:
            return {"ok": False, "say": OFF_OR_GONE}
        if action == "status":
            answer = run(live, "--to", TV, "--give-device-power-status")
            state = re.search(r"pwr-state:\s*([a-z -]+?)\s*\(", answer)
            if not state:
                return {"ok": False, "say": NO_TV}
            words = {"on": "The TV is on.", "standby": "The TV is in standby.",
                     "to-on": "The TV is turning on.", "to-standby": "The TV is turning off."}
            return {"ok": True, "say": words.get(state.group(1), f"The TV says it is {state.group(1)}."),
                    "power": state.group(1)}
        if action == "off":
            if not acked(run(live, "--to", TV, "--standby")):
                return {"ok": False, "say": NO_TV}
            return {"ok": True, "say": "The TV is turning off."}
        # The volume, of the soundbar that answered.
        key, words = KEYS[action]
        answer = run(live, "--to", AUDIO, "--user-control-pressed", f"ui-cmd={key}",
                     "--to", AUDIO, "--user-control-released")
        if not acked(answer):
            return {"ok": False, "say": "The soundbar did not answer."}
        return {"ok": True, "say": words}
    except FileNotFoundError:
        if action in KEYS:
            return change_volume(action, apply)
        return {"ok": False, "say": "This console has no cec-ctl (v4l-utils), so it cannot reach the TV."}
    except (OSError, subprocess.SubprocessError) as error:
        return {"ok": False, "say": f"The TV could not be reached: {error}"}


def _wake(action: str, live, found: list, run, wait: float, sleep) -> dict:
    """TV on, and Show the console: Image View On, and for the second the console made
    the active source once it has its port back. `live`: (adapter, address) with the TV
    on it now, or None."""
    if live is not None:
        adapter, address = live
        if not acked(run(adapter, "--to", TV, "--image-view-on")):
            return {"ok": False, "say": NO_TV}
        if action == "show":
            run(adapter, f"--active-source=phys-addr={address}")
            return {"ok": True, "say": "The TV is showing the console."}
        return {"ok": True, "say": "The TV is on."}
    # In standby: from the unregistered address, on every port, as the TV's port is not known.
    woke = [adapter for adapter in found if acked(run(adapter, "--to", TV, "--image-view-on"))]
    if not woke:
        return {"ok": False, "say": NO_TV}
    if action == "on":
        return {"ok": True, "say": "The TV is turning on."}
    for _ in range(max(1, round(wait / LOOK))):
        sleep(LOOK)
        for adapter in woke:
            address, named = adapter_state(adapter, run)
            if address and named:
                run(adapter, f"--active-source=phys-addr={address}")
                return {"ok": True, "say": "The TV is on, and showing the console."}
    return {"ok": True, "say": "The TV is turning on. Press Show the console again once it is."}


def tv_name() -> str:
    """What the TV lists the console as: its name, if short enough to be whole there."""
    name = os.environ.get("CONSOLE_NAME", "")
    return name if 0 < len(name) <= NAME_MOST else "Game Console"


if __name__ == "__main__":
    if len(sys.argv) > 1:
        print(json.dumps(command(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "")), flush=True)
    else:
        start(tv_name())
