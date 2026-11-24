#!/usr/bin/env python3
"""Installs one itch.io game as Get Games installs an untested game of the account's,
from the Pi's shell, with no TV or phone: for trying a free game that is not on the
account, such as one from PortMaster's list (third-party-games/README.md, "PortMaster's
list").

    python3 ~/store-dev/try_untested.py 5126100      # itch.io's number for the game

The number is in the game's page: `games/NNN` in its HTML. The script starts butler as
backend/main.py does, signs in with the account saved there, asks itch.io for the
game, and installs it with the store's own code (the file and program untested.py
chooses), so the game joins the menu with a game.json in ~/games. Get Games lists it
under Purchased afterwards, where it can be removed. A game with a price is refused,
as on a phone.

Run it while Get Games is closed: the two would share butler's database. It reads
STORE_HOME, GAMES_DIR, STORE_BUTLER and STORE_CODE (the store's folder, else
~/games/get-games) as main.py reads the first three.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

CODE = Path(os.environ.get("STORE_CODE") or Path.home() / "games" / "get-games")
sys.path.insert(0, str(CODE / "backend"))

import json  # noqa: E402

from butlerd import Butlerd, daemon_command  # noqa: E402
from main import USER_AGENT  # noqa: E402
import entries  # noqa: E402
from store import Store, _owned_game  # noqa: E402

WAIT_FOR_ACCOUNT = 60.0  # seconds for the account's own games to load first
WAIT_FOR_INSTALL = 1800.0


def main() -> int:
    if len(sys.argv) != 2 or not sys.argv[1].isdigit():
        print(__doc__)
        return 2
    number = int(sys.argv[1])
    home = Path(os.environ.get("STORE_HOME") or Path.home() / "store")
    games_dir = Path(os.environ.get("GAMES_DIR") or Path.home() / "games")

    def log(message: str) -> None:
        print(f"[try {time.strftime('%H:%M:%S')}] {message}", flush=True)

    if os.environ.get("STORE_BUTLER"):
        command = json.loads(os.environ["STORE_BUTLER"])
    else:
        command = daemon_command(str(home / "butler" / "current" / "butler"), str(home / "butler.db"), USER_AGENT)
    butler = Butlerd(command, log)
    butler.start()
    bundled = CODE / "index" / "games.json"
    store = Store(home=home, games_dir=games_dir, butler=butler, index=str(bundled), bundled=bundled, log=log)
    try:
        store.open()
        if not store.snapshot().get("account"):
            log("not signed in to itch.io: sign in from Get Games first")
            return 1
        # The account's games load in the background; wait for them, so that loading
        # does not replace the list this game is added to.
        began = time.monotonic()
        while store._owned is None and time.monotonic() - began < WAIT_FOR_ACCOUNT:
            time.sleep(0.5)
        record = butler.call("Fetch.Game", {"gameId": number, "fresh": True}, timeout=60).get("game") or {}
        if not record:
            log(f"itch.io has no game {number}")
            return 1
        mine = dict(_owned_game(record), owned=False, collections=[], **{"in": []})
        log(f"{mine['title']} by {mine['author']}: {mine['page']} (for {', '.join(mine['for']) or 'nothing'})")
        with store._lock:
            store._owned = [g for g in store._owned or [] if g["game"] != number] + [mine]
        store.install_untested(number)
        game_id = next(g["id"] for g in store._games if g["itch"]["game"] == number and g.get("untested"))
        last = None
        began = time.monotonic()
        while time.monotonic() - began < WAIT_FOR_INSTALL:
            status = store._status[game_id]
            now = (status["state"], status.get("step"), status.get("error"))
            if now != last:
                log(f"{game_id}: {status['state']} {status.get('step') or ''} {status.get('error') or ''}".rstrip())
                last = now
            if status["state"] in ("installed", "get", "blocked") and status.get("step") in ("", None):
                break
            time.sleep(1.0)
        status = store._status[game_id]
        if status["state"] != "installed":
            return 1
        game = next(g for g in store._games if g["id"] == game_id)
        log(f"installed as {game_id}: {game['itch']['file']} -> {game['run'].get('program')} "
            f"{game['run'].get('with') or 'natively'}")
        print((entries.entry_dir(games_dir, game_id) / "game.json").read_text())
        return 0
    finally:
        store.close()
        butler.close()


if __name__ == "__main__":
    sys.exit(main())
