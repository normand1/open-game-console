#!/usr/bin/env python3
"""Prints the menu's order of games, one id a line. The first is the one the menu
opens on after a restart. The menu writes this as it opens (ORDER_FILE in
launcher.gd), so it is the menu's own order, not a copy of its rule: favourites, then
the game played last, then the games never played in title order, then Get Games. It
is every game, whatever the Apps button or a search has left on the screen.

Scripts that start a game from the menu use it instead of counting presses:

    python3 ~/console/dev/order.py                     the order
    python3 ~/console/dev/order.py --presses ID        "right right ..." from the first to ID
    python3 ~/console/dev/order.py --wait --presses ID   the same, once the menu has written it

--wait waits up to a minute for the file to be there: delete it before restarting the
console, and this waits for the new menu's.
"""
import os
import sys
import time
from pathlib import Path

FOLDER = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
ORDER = FOLDER / "console-menu-order"


def main() -> int:
    args = sys.argv[1:]
    wait = "--wait" in args
    wanted = ""
    if "--presses" in args:
        at = args.index("--presses")
        if at + 1 >= len(args):
            sys.exit(__doc__)
        wanted = args[at + 1]
    until = time.monotonic() + (60 if wait else 0)
    while not ORDER.exists() and time.monotonic() < until:
        time.sleep(0.25)
    try:
        ids = ORDER.read_text().split()
    except OSError:
        print(f"the menu has not written its order ({ORDER})", file=sys.stderr)
        return 1
    if not wanted:
        print("\n".join(ids))
        return 0
    if wanted not in ids:
        print(f"{wanted} is not in the menu: {' '.join(ids)}", file=sys.stderr)
        return 1
    print(" ".join(["right"] * ids.index(wanted)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
