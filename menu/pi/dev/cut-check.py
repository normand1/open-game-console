#!/usr/bin/env python3
"""After each boot, records what the last power cut left (TASK-18): file system repairs,
damaged or half-written files of the console's, and whether the menu came up. Run as
root (the boot's own file system check logs where only root reads), once a boot.

    sudo python3 cut-check.py baseline   checksums of the console's own files, taken on a
                                         healthy console before the first cut
    sudo python3 cut-check.py record     after a boot: one line of JSON added to the log
    python3 cut-check.py summary         the log, one line a boot

To run `record` at every boot, as root, after the console has started:

    sudo tee /etc/systemd/system/cut-check.service <<UNIT
    [Unit]
    Description=Record what the last power cut left
    After=console.service
    [Service]
    Type=oneshot
    ExecStart=/usr/bin/python3 /home/pi/console/dev/cut-check.py record
    [Install]
    WantedBy=multi-user.target
    UNIT
    sudo systemctl enable cut-check.service

and `sudo systemctl disable cut-check.service` when the cuts are done. CUT_HOME and
CUT_LOG name another home folder and log, for trying it.
"""
import glob
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

HOME = Path(os.environ.get("CUT_HOME") or "/home/pi")
LOG = Path(os.environ.get("CUT_LOG") or HOME / "power-cuts.jsonl")
BASELINE = LOG.with_name("power-cuts-baseline.json")
# The console's own files that should never change between cuts.
STEADY = [HOME / "console", HOME / "games" / "get-games"]
# What the console writes, which a cut could leave half-written.
SETTINGS = HOME / ".config" / "console"
MENU_WAIT = 120  # seconds to wait for the menu's first frame after boot


def run(*command: str) -> str:
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=60).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def checksums() -> dict:
    sums = {}
    for top in STEADY:
        for path in sorted(top.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts and path.name != "console.log":
                sums[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    return sums


def file_system() -> dict:
    """What the kernel and the boot's checks said about the card's file systems."""
    kernel = run("journalctl", "-k", "-b", "0", "--no-pager", "-o", "cat")
    notes = [line for line in kernel.splitlines()
             if "EXT4-fs" in line and any(word in line for word in ("recover", "orphan", "error", "replay"))]
    checks = run("journalctl", "-b", "0", "--no-pager", "-o", "cat", "-u", "systemd-fsck*")
    notes += [line for line in checks.splitlines() if "Dirty" in line or "repair" in line.lower() or "fixed" in line]
    try:
        root = Path("/run/initramfs/fsck.log").read_text(errors="replace")
        notes += [line.strip() for line in root.splitlines() if line.strip()]
    except OSError:
        pass
    return {"notes": notes[:40]}


def damaged() -> list:
    """The console's files that changed since the baseline, or no longer read."""
    found = []
    try:
        before = json.loads(BASELINE.read_text())
    except (OSError, ValueError):
        before = {}
    now = checksums()
    for path, digest in before.items():
        if now.get(path) != digest:
            found.append(f"changed or gone: {path}")
    for path in sorted(SETTINGS.glob("*.json")):
        try:
            json.loads(path.read_text())
        except (OSError, ValueError) as error:
            found.append(f"does not read: {path} ({error})")
    for game in sorted((HOME / "games").glob("*/game.json")):
        try:
            json.loads(game.read_text())
        except (OSError, ValueError):
            found.append(f"does not read: {game}")
    for top in (SETTINGS, HOME / "console", HOME / "games", HOME / "store"):
        for part in glob.glob(str(top / "**" / "*.part"), recursive=True):
            found.append(f"half-written: {part}")
    database = HOME / "store" / "butler.db"
    if database.exists():
        try:
            with sqlite3.connect(f"file:{database}?mode=ro", uri=True) as db:
                answer = db.execute("PRAGMA quick_check").fetchone()[0]
            if answer != "ok":
                found.append(f"damaged: {database} ({answer})")
        except sqlite3.Error as error:
            found.append(f"damaged: {database} ({error})")
    return found


def menu_came_up() -> bool:
    log = HOME / "console" / "console.log"
    until = time.monotonic() + MENU_WAIT
    while time.monotonic() < until:
        try:
            if "[menu] loaded" in log.read_text(errors="replace"):
                return True
        except OSError:
            pass
        time.sleep(2)
    return False


def main() -> int:
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "baseline":
        BASELINE.write_text(json.dumps(checksums()))
        print(f"{len(json.loads(BASELINE.read_text()))} files noted in {BASELINE}")
    elif what == "record":
        entry = {"boot": run("cat", "/proc/sys/kernel/random/boot_id").strip(),
                 "at": time.strftime("%Y-%m-%d %H:%M:%S"),
                 "menu": menu_came_up(), "file_system": file_system(), "damaged": damaged()}
        with LOG.open("a") as out:
            out.write(json.dumps(entry) + "\n")
        print(json.dumps(entry))
    elif what == "summary":
        for line in LOG.read_text().splitlines() if LOG.exists() else []:
            entry = json.loads(line)
            print(f"{entry['at']}  menu {'up' if entry['menu'] else 'NOT UP'}  "
                  f"file system notes {len(entry['file_system']['notes'])}  damaged {len(entry['damaged'])}")
    else:
        sys.exit(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
