#!/usr/bin/env python3
"""Installs a GOG installer that is already on the Pi as Get Games' GOG source installs
one of the account's games, from the Pi's shell, with no TV, phone or GOG account: for
a test, or a game downloaded from gog.com on a computer and copied over.

    python3 ~/store-dev/try_gog.py ~/setup_beneath_a_steel_sky.exe --route scummvm --title "Beneath a Steel Sky"
    python3 ~/store-dev/try_gog.py ~/tyrian_2000.sh --route dosbox --title "Tyrian 2000"

The route says what runs it: scummvm, dosbox, or linux (Box64). A .sh is a Linux
installer, anything else a Windows one (its .bin parts beside it), which innoextract
unpacks. The game joins the menu with a game.json in ~/games/gog-<id>, as from a
phone, and Get Games lists it under Installed, where it can be removed. The installer
is left where it was.

Run it while Get Games is closed: the two would write the same folders. It reads
STORE_HOME, GAMES_DIR and STORE_CODE (the store's folder, else ~/games/get-games).
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

CODE = Path(os.environ.get("STORE_CODE") or Path.home() / "games" / "get-games")
sys.path.insert(0, str(CODE / "backend"))

import gog  # noqa: E402
import hardware  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("installer", type=Path)
    parser.add_argument("--route", required=True, choices=sorted(gog.CONTROLS))
    parser.add_argument("--title", default="", help="its name (an account's game has GOG's)")
    parser.add_argument("--product", type=int, default=0,
                        help="GOG's number for the game, when it is on the account: it is then listed as that game")
    options = parser.parse_args()
    home = Path(os.environ.get("STORE_HOME") or Path.home() / "store")
    games_dir = Path(os.environ.get("GAMES_DIR") or Path.home() / "games")
    source = gog.Gog(home=home, games_dir=games_dir, hardware=hardware.detect())
    source.open(ask=False)  # no GOG: the account is the store's
    try:
        if not options.title and not options.product:
            parser.error("give --title, or --product for one of the account's games")
        game_id = source.install_file(options.installer.resolve(), options.route, options.title, options.product)
    except gog.Refused as refusal:
        print(f"refused: {refusal}", file=sys.stderr)
        return 1
    finally:
        source.close()
    entry = games_dir / (gog.PREFIX + game_id)
    print(f"installed: {entry}")
    print((entry / "run.sh").read_text())
    return 0


if __name__ == "__main__":
    sys.exit(main())
