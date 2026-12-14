"""ROMs sent from a computer (portal.py): which console a file is for, what plays it
here, and its entry in the console's menu.

A ROM is played by RetroArch with one libretro core for its system, both Debian's own
(../setup-portal.sh fetches them the first time a ROM arrives: nothing of them is on
the SD card image). A game's entry is ~/games/rom-<system>-<name>/ and holds:

    game.json   its name, its system, "input": ["pad"], "command": "sh run.sh"
    run.sh      RetroArch, the core, the console's settings for it, and the ROM
    the ROM     as it was sent
    cover.*     a picture sent with it under the same name, when there was one

RetroArch's settings are the console's, written whole at each install (CONFIG, below)
and never by RetroArch itself. Saves are kept apart from the entry, in ~/store/roms, so
a game sent again finds them.

Phones play as gamepads: each is an Xbox 360 controller to RetroArch, which knows that
pad by a profile written here (PAD_PROFILE). The profiles for other makes of controller
are libretro's own, fetched by the set-up script. Buttons are by place, as RetroArch
has them: the bottom button of the gamepad is the bottom button of the console's own
pad. So the letters differ: a Super Nintendo game's B is where an Xbox pad has A. A
phone therefore opens on a gamepad with the system's own letters, and its L and R: the
menu's layouts for the family of entries each system has here (rom-snes-*, in
menu/pi/gamepads/rom-*.json), which press those same buttons.

    PORTAL_RETROARCH   a program to run in RetroArch's place (tests)
    PORTAL_CORES       a folder to look for cores in, in place of the system's
"""
from __future__ import annotations

import json
import os
import re
import shlex
import shutil
from pathlib import Path
from typing import Optional

PREFIX = "rom-"
# What each system is called on the TV, the endings its ROMs have, the libretro core
# that plays it, and the Debian package that core is in.
SYSTEMS = {
    "nes": {"name": "NES", "endings": (".nes", ".unf", ".unif"), "core": "nestopia", "package": "libretro-nestopia"},
    "snes": {"name": "Super Nintendo", "endings": (".sfc", ".smc"), "core": "snes9x", "package": "libretro-snes9x"},
    "gb": {"name": "Game Boy", "endings": (".gb",), "core": "gambatte", "package": "libretro-gambatte"},
    "gbc": {"name": "Game Boy Color", "endings": (".gbc",), "core": "gambatte", "package": "libretro-gambatte"},
    "gba": {"name": "Game Boy Advance", "endings": (".gba",), "core": "mgba", "package": "libretro-mgba"},
    "genesis": {"name": "Genesis", "endings": (".gen", ".smd", ".md"), "core": "genesis_plus_gx",
                "package": "libretro-genesisplusgx"},
    "sms": {"name": "Master System", "endings": (".sms",), "core": "genesis_plus_gx", "package": "libretro-genesisplusgx"},
    "gg": {"name": "Game Gear", "endings": (".gg",), "core": "genesis_plus_gx", "package": "libretro-genesisplusgx"},
}
ENDINGS = {ending: system for system, about in SYSTEMS.items() for ending in about["endings"]}
# Endings other files have too (a .md is more often a page of notes, a .bin anything
# at all): a file with one is a Genesis ROM only if it says so itself (SEGA_AT).
UNSURE = (".md", ".bin")
SEGA_AT = 0x100  # where a Genesis ROM names its console: "SEGA GENESIS", "SEGA MEGA DRIVE"
HEAD = 0x200     # as much of a file's start as system_of needs
LARGEST = 256 * 1024 * 1024  # no ROM of these systems is near this size
COVERS = (".png", ".jpg", ".jpeg")
INFO = "Gamepads, or phones as gamepads."
PACKAGES = ["retroarch"] + sorted({about["package"] for about in SYSTEMS.values()})

def context() -> str:
    """What RetroArch draws through: the console's compositor, or its X server, on a
    console whose session has one in the compositor's place (an Orange Pi 4 Pro)."""
    x11 = not os.environ.get("WAYLAND_DISPLAY") and bool(os.environ.get("DISPLAY"))
    return "x-egl" if x11 else "wayland"


# RetroArch's settings on the console. Its own menu is left out of reach of a stray
# press (a phone has no way back out of it), and it never writes this file.
CONFIG = """\
# Written by the console (store/pi/portal/roms.py) each time a ROM is put in. Changes
# here are lost then.
config_save_on_exit = "false"
history_list_enable = "false"
video_driver = "gl"
video_context_driver = "{context}"
video_fullscreen = "true"
video_windowed_fullscreen = "true"
video_vsync = "true"
video_smooth = "false"
video_scale_integer = "false"
video_font_enable = "true"
audio_driver = "alsathread"
audio_device = ""
input_driver = "udev"
input_joypad_driver = "udev"
input_autodetect_enable = "true"
input_max_users = "4"
joypad_autoconfig_dir = "{autoconfig}"
notification_show_autoconfig = "false"
input_menu_toggle_gamepad_combo = "0"
menu_driver = "rgui"
menu_pause_libretro = "true"
pause_nonactive = "false"
quit_press_twice = "false"
savefile_directory = "{saves}"
savestate_directory = "{states}"
system_directory = "{system}"
sort_savefiles_enable = "true"
sort_savestates_enable = "true"
autosave_interval = "10"
"""

# The pad every phone is to RetroArch (menu/pi/vpad.py's Pad: an Xbox 360 controller),
# and a real one of that make. As libretro's own profile for it, less the Guide button
# as the way into RetroArch's menu: on the console that button ends the game.
PROFILES = "retroarch-profiles"  # in ~/store/runtimes: setup-portal.sh fills it
PAD_PROFILE_NAME = "console-xbox-360-pad.cfg"
PAD_PROFILE = """\
input_driver = "udev"
input_device = "Microsoft X-Box 360 pad"
input_device_display_name = "Gamepad"
input_vendor_id = "1118"
input_product_id = "654"
input_b_btn = "0"
input_a_btn = "1"
input_y_btn = "2"
input_x_btn = "3"
input_l_btn = "4"
input_r_btn = "5"
input_select_btn = "6"
input_start_btn = "7"
input_l3_btn = "9"
input_r3_btn = "10"
input_up_btn = "h0up"
input_down_btn = "h0down"
input_left_btn = "h0left"
input_right_btn = "h0right"
input_l2_axis = "+2"
input_r2_axis = "+5"
input_l_x_plus_axis = "+0"
input_l_x_minus_axis = "-0"
input_l_y_plus_axis = "+1"
input_l_y_minus_axis = "-1"
input_r_x_plus_axis = "+3"
input_r_x_minus_axis = "-3"
input_r_y_plus_axis = "+4"
input_r_y_minus_axis = "-4"
"""


class NotARom(Exception):
    """A file that cannot be put in as a ROM, in words for the computer's screen."""


def system_of(name: str, head: bytes = b"") -> Optional[str]:
    """The system a file is a ROM for, by its ending, or None. `head` is the file's
    first HEAD bytes: an ending other files have too counts only with a Genesis ROM's
    own words in it."""
    ending = Path(name).suffix.lower()
    if ending in UNSURE:
        return "genesis" if head[SEGA_AT:SEGA_AT + 4] == b"SEGA" else None
    return ENDINGS.get(ending)


def title_of(name: str) -> tuple[str, str]:
    """A ROM's name for the menu, and what its file name says besides (its region, its
    version): "Legend of Zelda, The - A Link to the Past (USA) (Rev 1).sfc" is
    ("The Legend of Zelda - A Link to the Past", "USA, Rev 1")."""
    stem = Path(name).stem.replace("_", " ")
    # A mark with no letter or digit says nothing on a TV ("[!]", a dump known to be good).
    notes = [note.strip() for note in re.findall(r"[(\[]([^()\[\]]*)[)\]]", stem) if re.search(r"\w", note)]
    title = re.sub(r"\s*[(\[][^()\[\]]*[)\]]", "", stem)
    title = re.sub(r"\s+", " ", title).strip(" -.")
    # The article a list sorts by is put back in front.
    moved = re.match(r"^(.*?), (The|A|An)( - .*)?$", title)
    if moved:
        title = f"{moved[2]} {moved[1]}{moved[3] or ''}"
    return (title or Path(name).stem or "A game")[:80], ", ".join(notes)[:60]


def entry_id(system: str, name: str) -> str:
    """The folder a ROM's entry has in the games folder: the same file sent again takes
    the same one, and another version of the game (its region in its name) another."""
    slug = re.sub(r"[^a-z0-9]+", "-", Path(name).stem.lower()).strip("-")
    return (PREFIX + system + "-" + (slug or "game"))[:64].rstrip("-")


def find_retroarch() -> str:
    stand_in = os.environ.get("PORTAL_RETROARCH")
    if stand_in:
        return stand_in if Path(stand_in).is_file() else ""
    path = os.pathsep.join([os.environ.get("PATH") or "/usr/bin:/bin", "/usr/games", "/usr/local/games"])
    return shutil.which("retroarch", path=path) or ""


def find_core(core: str) -> str:
    """The core's file, where Debian puts it (/usr/lib/<machine>/libretro), or ""."""
    name = f"{core}_libretro.so"
    stand_in = os.environ.get("PORTAL_CORES")
    if stand_in:
        return str(Path(stand_in) / name) if (Path(stand_in) / name).is_file() else ""
    for folder in sorted(Path("/usr/lib").glob("*/libretro")) + [Path("/usr/lib/libretro"),
                                                                 Path("/usr/local/lib/libretro")]:
        if (folder / name).is_file():
            return str(folder / name)
    return ""


def ready(system: str) -> bool:
    """Whether this console has what plays that system's ROMs."""
    return bool(find_retroarch() and find_core(SYSTEMS[system]["core"]))


def write_settings(home: Path) -> Path:
    """RetroArch's settings for the console, and the profile it knows a phone by.
    Returns the settings file. `home` is the store's folder (~/store): what players
    make is in its roms folder (saves, states), which a factory reset erases, and the
    gamepad profiles are with the other fetched programs, in runtimes, which it keeps."""
    root = home / "roms"
    places = {"saves": root / "saves", "states": root / "states", "system": root / "system",
              "autoconfig": home / "runtimes" / PROFILES}
    # RetroArch reads the profiles in the folder named for its gamepad driver.
    for folder in list(places.values()) + [places["autoconfig"] / "udev"]:
        folder.mkdir(parents=True, exist_ok=True)
    for file, text in ((places["autoconfig"] / "udev" / PAD_PROFILE_NAME, PAD_PROFILE),
                       (root / "retroarch.cfg", CONFIG.format(
                           context=context(), **{k: str(v) for k, v in places.items()}))):
        part = file.with_name(file.name + ".part")
        part.write_text(text, encoding="utf-8")
        os.replace(part, file)  # whole, or not at all
    return root / "retroarch.cfg"


def script(title: str, settings: Path, retroarch: str, core: str, rom: str, log: Path) -> str:
    """The run.sh that starts a ROM. The menu runs it in the entry's own folder."""
    command = " ".join(shlex.quote(word) for word in (retroarch, "--config", str(settings), "-L", core,
                                                       "--fullscreen", rom))
    return "\n".join([
        "#!/bin/sh",
        f"# Written by the console for {title!r}, a ROM sent from a computer. Changes here are",
        "# lost when it is sent again; remove it from the page it was sent from.",
        f"mkdir -p {shlex.quote(str(log.parent))}",
        f"exec {command} >{shlex.quote(str(log))} 2>&1",
    ]) + "\n"


def install(rom: Path, name: str, system: str, *, games_dir: Path, home: Path, sender: str = "",
            cover: Optional[Path] = None) -> dict:
    """Puts a ROM in the menu. `rom` is the file as it arrived, taken from where it is;
    `name` the name it was sent under. Returns what the portal keeps of it: {"entry",
    "title", "system", "size"}.

    Raises NotARom when the file cannot be a ROM, or this console has nothing to play
    it with. An entry already there is left as it was until the new one is whole."""
    about = SYSTEMS[system]
    size = rom.stat().st_size
    if size == 0:
        raise NotARom(f"{name} is empty.")
    if size > LARGEST:
        raise NotARom(f"{name} is too big to be a {about['name']} game.")
    retroarch, core = find_retroarch(), find_core(about["core"])
    if not retroarch or not core:
        raise NotARom(f"This console has nothing to play {about['name']} games with yet.")
    title, notes = title_of(name)
    entry = games_dir / entry_id(system, name)
    kept = re.sub(r"[^A-Za-z0-9 ._()\[\],&'+!-]", "_", Path(name).name)[:120] or ("game" + Path(name).suffix)
    settings = write_settings(home)

    games_dir.mkdir(parents=True, exist_ok=True)
    # Written beside the entry and swapped in whole. The name starts with a dot, which
    # the menu passes over.
    part = games_dir / ("." + entry.name + ".part")
    shutil.rmtree(part, ignore_errors=True)
    part.mkdir(parents=True)
    try:
        shutil.move(str(rom), part / kept)
        listing = {
            "title": title,
            "description": about["name"] + (f" ({notes})" if notes else "") + (f". Sent from {sender}." if sender else "."),
            "info": INFO,
            "input": ["pad"],
            "command": "sh run.sh",
            # Not read by the menu: whose entry this is, and what it holds.
            "store": {"source": "sent", "kind": "rom", "id": entry.name, "system": system, "file": kept,
                      "size": size, "from": sender},
        }
        if cover is not None and cover.is_file() and cover.suffix.lower() in COVERS:
            shutil.move(str(cover), part / ("cover" + cover.suffix.lower()))
            listing["cover"] = "cover" + cover.suffix.lower()
        (part / "run.sh").write_text(script(title, settings, retroarch, core, kept,
                                            home / "logs" / (entry.name + ".log")), encoding="utf-8")
        (part / "game.json").write_text(json.dumps(listing, indent=2) + "\n", encoding="utf-8")
        if entry.exists():
            shutil.rmtree(entry)
        part.rename(entry)
    except OSError:
        shutil.rmtree(part, ignore_errors=True)
        raise
    return {"entry": entry.name, "title": title, "system": system, "size": size}
