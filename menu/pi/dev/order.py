#!/usr/bin/env python3
"""Prints the menu's order of games, one id a line. The first is the one the menu
opens on after a restart. The menu writes this as it opens (ORDER_FILE in
launcher.gd), so it is the menu's own order, not a copy of its rule: favourites, then
the game played last, then the games never played in title order, then Get Games. It
is every game, whatever the Apps button or a search has left on the screen.

The streaming services are a row of their own, which the menu writes beside it
(STREAMING_ORDER_FILE), in the same order by the same rule. V on a keyboard shows that
row, on its first entry.

Scripts that start a game from the menu use it instead of counting presses:

    python3 ~/console/dev/order.py                     the order of the games
    python3 ~/console/dev/order.py --streaming         the order of the streaming services
    python3 ~/console/dev/order.py --presses ID        "right right ..." from the first to ID,
                                                       or "v right ..." for a streaming service
    python3 ~/console/dev/order.py --wait --presses ID   the same, once the menu has written it

The presses are from the menu as it opens after the console restarts: on the games, at
the first. --wait waits up to a minute for the file to be there: delete it before
restarting the console, and this waits for the new menu's.
"""
import os
import sys
import time
from pathlib import Path

FOLDER = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
ORDER = FOLDER / "console-menu-order"
STREAMING = FOLDER / "console-menu-order-streaming"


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
    try:  # written just after the games' file. A menu from before the row has none
        services = STREAMING.read_text().split()
    except OSError:
        services = []
    if not wanted:
        listed = services if "--streaming" in args else ids
        if listed:
            print("\n".join(listed))
        return 0
    if wanted in ids:
        print(" ".join(["right"] * ids.index(wanted)))
    elif wanted in services:
        print(" ".join(["v"] + ["right"] * services.index(wanted)))
    else:
        print(f"{wanted} is not in the menu: {' '.join(ids + services)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
