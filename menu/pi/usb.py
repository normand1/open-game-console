#!/usr/bin/env python3
"""Games from a USB stick, for the menu's USB screen (launcher/usb.gd). A stick holding
console-games/<id>/game.json (a game's folder, as ~/games/<id> would be) is offered for
install; installed, a game is ~/games/usb-<id>.

The menu starts one command at a time and reads its answer from a JSON file when the
command ends, as it does wifi.py's:

    python3 usb.py look --out=FILE             the sticks with games on them, and the
                                               games installed from sticks
    python3 usb.py copy DEVICE ID... --out=FILE   installs those games from that stick
    python3 usb.py remove ID --out=FILE        removes a game installed from a stick

A stick is mounted read-only through udisks (udisksctl), which lets the console's own
session do so with no password, and unmounted again after each command. A copy goes to
a hidden folder beside ~/games first and is renamed into place only when whole, after
checking the room: a stick pulled out halfway leaves nothing behind.

CONSOLE_USB_FAKE=FOLDER stands in for one stick, with no mounting: FOLDER holds
console-games/. dev/test_usb.py uses it. GAMES_DIR names another games folder.
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

GAMES = Path(os.environ.get("GAMES_DIR") or Path.home() / "games")
FAKE = os.environ.get("CONSOLE_USB_FAKE", "")
FOLDER = "console-games"
ID_FORM = re.compile(r"[a-z0-9][a-z0-9-]{0,62}")
SPARE = int(os.environ.get("CONSOLE_USB_SPARE") or 64 * 1024 * 1024)  # left free after a copy
FILESYSTEMS = {"vfat", "exfat", "ntfs", "ntfs3", "ext2", "ext3", "ext4", "btrfs", "f2fs", "iso9660"}


class Failed(Exception):
    def __init__(self, why: str, detail: str = "") -> None:
        super().__init__(detail or why)
        self.why = why
        self.detail = detail


def run(*command: str, timeout: int = 30) -> subprocess.CompletedProcess:
    return subprocess.run(command, capture_output=True, text=True, timeout=timeout)


def sticks() -> list[dict]:
    """USB partitions (or whole sticks) with a filesystem: {device, label, mounted}."""
    if FAKE:
        return [{"device": "fake", "label": "USB stick", "mounted": FAKE}]
    try:
        tree = json.loads(run("lsblk", "-J", "-o", "PATH,TRAN,RM,FSTYPE,MOUNTPOINT,LABEL,TYPE").stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []
    found = []

    def walk(devices: list, usb: bool) -> None:
        for device in devices:
            on_usb = usb or device.get("tran") == "usb"
            if on_usb and device.get("fstype") in FILESYSTEMS:
                found.append({"device": device["path"], "label": device.get("label") or "USB stick",
                              "mounted": device.get("mountpoint") or ""})
            walk(device.get("children") or [], on_usb)

    walk(tree.get("blockdevices", []), False)
    return found


def mount(stick: dict) -> tuple[Path, bool]:
    """Where the stick's files are, and whether this mounted it (to unmount after)."""
    if stick["mounted"]:
        return Path(stick["mounted"]), False
    done = run("udisksctl", "mount", "--no-user-interaction", "-b", stick["device"], "-o", "ro")
    match = re.search(r" at (/\S+)", done.stdout)
    if done.returncode != 0 or not match:
        raise Failed("mount", (done.stderr or done.stdout).strip())
    return Path(match.group(1).rstrip(".")), True


def unmount(stick: dict, mine: bool) -> None:
    if mine and not FAKE:
        run("udisksctl", "unmount", "--no-user-interaction", "-b", stick["device"])


def size_of(folder: Path) -> int:
    total = 0
    for root, _dirs, files in os.walk(folder):
        for name in files:
            try:
                total += (Path(root) / name).lstat().st_size
            except OSError:
                pass
    return total


def games_on(top: Path) -> list[dict]:
    games = []
    folder = top / FOLDER
    if not folder.is_dir():
        return games
    for entry in sorted(folder.iterdir()):
        if not entry.is_dir() or not ID_FORM.fullmatch(entry.name) or not (entry / "game.json").is_file():
            continue
        try:
            data = json.loads((entry / "game.json").read_text())
        except (OSError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        ways = data.get("input")
        hands = isinstance(ways, list) and "hands" in ways and not data.get("app") and bool(data.get("command"))
        games.append({"id": entry.name, "title": str(data.get("title") or entry.name), "size": size_of(entry),
                      "hands": hands,
                      "installed": (GAMES / f"usb-{entry.name}").is_dir()})
    return games


def installed() -> list[dict]:
    found = []
    for entry in sorted(GAMES.glob("usb-*")):
        if entry.is_dir():
            try:
                title = str(json.loads((entry / "game.json").read_text()).get("title") or entry.name)
            except (OSError, ValueError, AttributeError):
                title = entry.name
            found.append({"id": entry.name[len("usb-"):], "title": title})
    return found


def look() -> dict:
    found = []
    for stick in sticks():
        try:
            top, mine = mount(stick)
        except Failed:
            continue
        try:
            games = games_on(top)
        finally:
            unmount(stick, mine)
        if games:
            found.append({"device": stick["device"], "label": stick["label"], "games": games})
    return {"ok": True, "sticks": found, "installed": installed()}


def copy(device: str, ids: list[str]) -> dict:
    stick = next((s for s in sticks() if s["device"] == device), None)
    if stick is None:
        raise Failed("gone", "the stick is not there now")
    top, mine = mount(stick)
    copied = []
    try:
        offered = {game["id"]: game for game in games_on(top)}
        wanted = [offered[i] for i in ids if i in offered]
        if len(wanted) != len(ids):
            raise Failed("gone", "a game is no longer on the stick")
        need = sum(game["size"] for game in wanted) + SPARE
        free = shutil.disk_usage(GAMES).free
        if free < need:
            raise Failed("room", f"needs {need} bytes, {free} free")
        for game in wanted:
            source = top / FOLDER / game["id"]
            part = GAMES / f".usb-{game['id']}.part"
            target = GAMES / f"usb-{game['id']}"
            shutil.rmtree(part, ignore_errors=True)
            try:
                shutil.copytree(source, part, symlinks=True)
                store = GAMES / "get-games"
                if game["hands"] and (store / "motion-tracking" / "game.json").is_file():
                    # Use the same app as a download or a game sent from a computer.
                    sys.path.insert(0, str(store / "backend"))
                    import entries
                    entries.publish(part, target, camera=True)
                else:
                    if target.exists():
                        shutil.rmtree(target)
                    os.replace(part, target)
            except (OSError, shutil.Error, ValueError) as error:
                shutil.rmtree(part, ignore_errors=True)
                raise Failed("copy", str(error))
            copied.append(game["id"])
    finally:
        unmount(stick, mine)
    return {"ok": True, "copied": copied, "installed": installed()}


def remove(game_id: str) -> dict:
    if not ID_FORM.fullmatch(game_id):
        raise Failed("bad id")
    target = GAMES / f"usb-{game_id}"
    if not target.is_dir():
        raise Failed("gone", "it is not installed")
    shutil.rmtree(target)
    return {"ok": True, "removed": game_id, "installed": installed()}


def main() -> None:
    out = ""
    args = []
    for arg in sys.argv[1:]:
        if arg.startswith("--out="):
            out = arg[len("--out="):]
        else:
            args.append(arg)
    try:
        if args[:1] == ["look"]:
            answer = look()
        elif args[:1] == ["copy"] and len(args) >= 3:
            answer = copy(args[1], args[2:])
        elif args[:1] == ["remove"] and len(args) == 2:
            answer = remove(args[1])
        else:
            answer = {"ok": False, "why": "usage", "detail": __doc__.strip().splitlines()[0]}
    except Failed as failed:
        answer = {"ok": False, "why": failed.why, "detail": failed.detail}
    except (OSError, subprocess.TimeoutExpired) as error:
        answer = {"ok": False, "why": "error", "detail": str(error)}
    # Leftovers of a copy cut off (a stick pulled out, a power cut) go at the next command.
    for part in GAMES.glob(".usb-*.part"):
        shutil.rmtree(part, ignore_errors=True)
    text = json.dumps(answer)
    if not out:
        print(text)
        return
    part = out + ".part"
    with open(part, "w") as file:
        file.write(text)
    os.replace(part, out)


if __name__ == "__main__":
    main()
