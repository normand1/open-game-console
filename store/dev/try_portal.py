#!/usr/bin/env python3
"""Runs the console's receiver for games sent from a computer on this machine, with no
console: to look at its page in a browser, and to send it things.

    python3 dev/try_portal.py [--port 14263] [--home FOLDER] [--playing] [--slow]

It serves http://localhost:14263 against a scratch folder (--home, else a new one that
is deleted at the end). The TV's code is always 482913, since there is no TV to show
it. RetroArch and its cores are stand-ins that only say what they were started with,
and the script that fetches them is a stand-in too: it says the stages the real one
says, over about twenty seconds with --slow, so the page's bars can be watched. GOG's
installers need the real innoextract, DOSBox and ScummVM on this machine's path:
without them such a file is refused with words.

--playing makes it as if a game were on the TV: what arrives waits. Delete the file it
names, to let it go on.

What the menu would be told is printed as it changes (console-portal.json).
"""
import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
RECEIVER = HERE.parent / "pi" / "portal" / "receiver.py"
CODE = "482913"
CORES = ("nestopia", "snes9x", "gambatte", "mgba", "genesis_plus_gx")
SETUP = """#!/bin/sh
# In place of setup-portal.sh: makes the stand-in cores, saying what the real one says.
[ "$1" = roms ] || { echo "this stand-in fetches nothing for $1"; exit 1; }
PAUSE=%(pause)s
echo "@shares 4 55 35 6"
echo "@progress 1 4 Fetching the list of programs"; sleep $PAUSE
echo "@progress 2 4 Downloading RetroArch and its cores"
N=0
for P in "retroarch-assets all 1.20.0 [108 MB]" "fonts-noto-extra all 20240905 [69.2 MB]" "retroarch arm64 1.20.0 [5,120 kB]" "libretro-snes9x arm64 1.63 [1,033 kB]"; do
  N=$((N + 1))
  echo "Get:$N http://deb.debian.org/debian trixie/main arm64 $P"
  for PART in 1 2 3 4; do
    echo "dlstatus:$N:$(( (N - 1) * 25 + PART * 6 )).0000:Retrieving file $N of 4 (${PAUSE}s remaining)"; sleep $PAUSE
  done
done
echo "@progress 3 4 Installing RetroArch and its cores"
for P in retroarch-assets fonts-noto-extra retroarch libretro-snes9x; do
  N=$((N + 12))
  echo "pmstatus:$P:$N.0000:Unpacking $P (arm64)"; sleep $PAUSE
done
echo "@progress 4 4 Fetching the profiles for gamepads"; sleep $PAUSE
for CORE in %(cores)s; do : > "%(folder)s/${CORE}_libretro.so"; done
echo "roms: ready"
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--port", type=int, default=14263)
    parser.add_argument("--home", type=Path, help="keep everything in this folder, and leave it there")
    parser.add_argument("--playing", action="store_true", help="as if a game were on the TV")
    parser.add_argument("--slow", action="store_true", help="fetching RetroArch takes twenty seconds, not two")
    args = parser.parse_args()

    root = args.home.resolve() if args.home else Path(tempfile.mkdtemp(prefix="portal-try-"))
    folders = {name: root / name for name in ("store", "games", "config", "run", "bin", "cores")}
    for folder in folders.values():
        folder.mkdir(parents=True, exist_ok=True)
    retroarch = folders["bin"] / "retroarch"
    retroarch.write_text('#!/bin/sh\necho "retroarch $*"\n')
    setup = folders["bin"] / "setup"
    setup.write_text(SETUP % {"pause": "0.6" if args.slow else "0.05", "cores": " ".join(CORES),
                              "folder": folders["cores"]})
    for program in (retroarch, setup):
        program.chmod(0o755)
    playing = folders["run"] / "console-game-running"
    playing.unlink(missing_ok=True)
    if args.playing:
        playing.touch()
        print(f"A game is on the TV. To end it: rm {playing}")

    env = dict(os.environ, STORE_HOME=str(folders["store"]), GAMES_DIR=str(folders["games"]),
               CONSOLE_STATE_DIR=str(folders["config"]), XDG_RUNTIME_DIR=str(folders["run"]),
               PORTAL_PORT=str(args.port), PORTAL_CODE=CODE, PORTAL_SETUP=str(setup),
               PORTAL_RETROARCH=str(retroarch), PORTAL_CORES=str(folders["cores"]),
               CONSOLE_NAME="open-game-console", PORTAL_WITH=str(os.getpid()))
    receiver = subprocess.Popen([sys.executable, str(RECEIVER)], env=env)
    print(f"http://localhost:{args.port}   the TV's code: {CODE}   folder: {root}")
    told = folders["run"] / "console-portal.json"
    last = ""
    try:
        while receiver.poll() is None:
            time.sleep(0.3)
            try:
                now = told.read_text()
            except OSError:
                continue
            if now != last:
                last = now
                try:
                    said = json.loads(now)
                except ValueError:
                    continue
                print("the menu is told:", json.dumps({key: value for key, value in said.items() if value}, sort_keys=True))
    except KeyboardInterrupt:
        pass
    finally:
        receiver.send_signal(signal.SIGTERM)
        try:
            receiver.wait(5)
        except subprocess.TimeoutExpired:
            receiver.kill()
        if not args.home:
            shutil.rmtree(root, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
