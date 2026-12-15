"""A Short Hike on the Orange Pi 4 Pro, for new and existing itch.io installs.

Keep the store's launcher, the player's Box64 settings and the game's saves in
place. Only the child running this game gets the PowerVR and Box64 settings.
"""
import json
import os
from pathlib import Path
import re
import shlex
import signal
import subprocess
import sys

HERE = Path(__file__).resolve().parent
COMPATIBLE = Path("/proc/device-tree/compatible")
TITLE = Path("adamgryu", "A Short Hike")
MENU = "1920x1080"
GAME = "1280x720"
PREFS = """<unity_prefs version_major="1" version_minor="1">
    <pref name="JITTER_" type="int">0</pref>
    <pref name="PIXWIDTH_" type="int">426</pref>
    <pref name="TARGET_FPS_" type="int">-1</pref>
    <pref name="UnityGraphicsQuality" type="int">5</pref>
    <pref name="base_level" type="int">0</pref>
    <pref name="saved_effects" type="int">0</pref>
    <pref name="shadows_settings" type="int">0</pref>
    <pref name="vsync" type="int">1</pref>
</unity_prefs>
"""


def command(game: dict) -> str:
    """Both Play in Get Games and the main menu hand session.py this same entry."""
    original = game["command"]
    if game.get("id") != "itch-a-short-hike" or original != "sh run.sh":
        return original
    try:
        if b"xunlong,orangepi-4-pro" not in COMPATIBLE.read_bytes().split(b"\0"):
            return original
        entry = Path(game["dir"])
        data = json.loads((entry / "game.json").read_text(encoding="utf-8"))
        store = data.get("store") if isinstance(data, dict) else None
        if (not isinstance(store, dict) or store.get("itch") != 424895
                or store.get("built") != "x86_64" or store.get("program") != "AShortHike.x86_64"
                or data.get("command") != original):
            return original
        script = (entry / "run.sh").read_text(encoding="utf-8")
        run = shlex.split(next((line for line in script.splitlines() if line.startswith("exec ")), ""))
        if (len(run) < 3 or not run[1].endswith("/box64-0.4.4/box64")
                or run[2] != "./AShortHike.x86_64"):
            return original
    except (OSError, ValueError):
        return original
    return "exec " + shlex.join([sys.executable, "-B", str(HERE / "short_hike.py")])


def link(path: Path, target: Path) -> None:
    if path.is_symlink() and path.readlink() == target:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.symlink_to(target)  # fails safely if a different file is there


def environment(home: Path, root: Path) -> dict:
    if root.is_symlink():
        raise OSError(f"Unexpected link at {root}")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    saves = home / ".config/unity3d" / TITLE
    saves.mkdir(parents=True, exist_ok=True)
    # Unity can read prefs under unknown/unknown before it has read app.info.
    # Keep this alias private to the game. Both names lead to its usual saves.
    link(root / "config/unity3d" / TITLE, saves)
    link(root / "config/unity3d/unknown/unknown", saves)
    # This driver crashes when Unity reuses the previous run's pipeline cache.
    link(root / "tmp" / TITLE / "vulkan_pso_cache.bin", Path("/dev/null"))
    try:
        with (saves / "prefs").open("x", encoding="utf-8") as prefs:
            prefs.write(PREFS)
    except FileExistsError:
        pass  # never reset the player's choices
    # Box64 0.4.4 drops repeated words from INSERT_ARGS, including a second
    # "1". Spell the integer worker count as 01 so fullscreen keeps its value.
    return dict(os.environ, TMPDIR=str(root / "tmp"), XDG_CONFIG_HOME=str(root / "config"),
                GC_INITIAL_HEAP_SIZE="402653184", GC_FREE_SPACE_DIVISOR="2",
                BOX64_INSERT_ARGS="-force-vulkan -job-worker-count 01 -screen-width 1280 "
                                  "-screen-height 720 -screen-fullscreen 1 -screen-quality custom",
                BOX64_DYNAREC_BLEEDING_EDGE="0", BOX64_DYNAREC_BIGBLOCK="2",
                BOX64_DYNAREC_STRONGMEM="2")


def mode_pair(listing):
    """Recognize the tested HDMI path, preserving existing custom display settings."""
    outputs = [line.split() for line in listing.splitlines() if " connected " in line]
    if len(outputs) != 1 or outputs[0][:2] != ["HDMI-1", "connected"]:
        return None
    entry = outputs[0][2:]
    if entry[:1] == ["primary"]:
        entry = entry[1:]
    if len(entry) < 2 or entry[1] != "(normal":
        return None
    active = None
    available = set()
    selected = False
    for line in listing.splitlines():
        if line and not line[0].isspace():
            selected = line.startswith("HDMI-1 connected ")
        elif selected:
            parts = line.split()
            if not parts or not re.fullmatch(r"\d+x\d+", parts[0]):
                continue
            for rate in parts[1:]:
                if rate.rstrip("*+") == "60.00":
                    available.add(parts[0])
                    if "*" in rate:
                        active = parts[0]
    if available >= {MENU, GAME} and active in (MENU, GAME) and entry[0] == active + "+0+0":
        return active
    return None


def randr(*args):
    try:
        return subprocess.run(["xrandr", *args], check=True, text=True, timeout=2,
                              capture_output=True).stdout
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return ""


def current():
    return mode_pair(randr("--current"))


def set_mode(size):
    randr("--output", "HDMI-1", "--mode", size, "--rate", "60")


def main():
    if not (Path.cwd() / "run.sh").is_file():
        return 1
    home = Path.home()
    root = home / ".local/share/itch-a-short-hike"
    try:
        env = environment(home, root)
    except OSError as error:
        print(f"A Short Hike: using the original launcher settings ({error})", file=sys.stderr)
        os.execlp("sh", "sh", "run.sh")
    stopped = 0

    def stopping(sig, _):
        nonlocal stopped
        stopped = sig

    for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(sig, stopping)
    restore = False
    cue = None
    try:
        if os.environ.get("DISPLAY") and not (root / "keep-display").exists() and current() == MENU:
            restore = True
            set_mode(GAME)
        if stopped:
            return 128 + stopped
        game = subprocess.Popen(["sh", "run.sh"], env=env)
        try:
            cue = subprocess.Popen([sys.executable, "-B", str(HERE / "short_hike_loading.py")],
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL)
        except OSError:
            pass
        while game.poll() is None:
            if stopped:
                game.terminate()
                return 128 + stopped
            if cue is not None and cue.poll() is not None:
                cue = None
            try:
                game.wait(timeout=.25 if cue else .5)
            except subprocess.TimeoutExpired:
                pass
        return game.returncode if game.returncode >= 0 else 128 - game.returncode
    finally:
        if cue is not None and cue.poll() is None:
            cue.terminate()
        if restore and current() == GAME:
            set_mode(MENU)
            if current() == GAME:
                set_mode(MENU)


if __name__ == "__main__":
    sys.exit(main())
