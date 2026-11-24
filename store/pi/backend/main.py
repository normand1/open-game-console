#!/usr/bin/env python3
"""Get Games: the console's store, with games from several sources (hub.py): itch.io,
and PortMaster.

The menu starts this like any game (see ../game.json), and it has the machine to itself
while it runs. It starts three things and ends when the player goes back to the menu:

    the web server   the phones' page, on the port the menu's remote just gave up
    butler's daemon  itch.io's own installer, which does the signing in and downloading
    the TV screen    a Godot project (../screen) that shows what the web server says

What it reads from the environment (the menu sets none of these but GODOT):

    STORE_HOME       where its own files live                      ~/store
    GAMES_DIR        the menu's games folder                       ~/games
    STORE_PORT       the web server's port                         8080
    STORE_INDEX      the list of tested games, a file or a URL     the address in ../index-url,
                     (config.json's "index_url" comes first)       else the one that ships
    STORE_SIGNERS    who may sign a fetched index                  ~/console/release-signers
    STORE_BUTLER     the daemon's whole command, as a JSON list    ~/store/butler/current/butler ...
    STORE_SCREEN     "0" for no TV screen (tests, a look from a laptop)
    STORE_KEEP_FREE  bytes an install must leave free on the card  1000000000
    STORE_PORTMASTER PortMaster's list of ports, an address          its latest release's ports.json
    CONSOLE_ADDRESS  the address phones are shown, "none" for none  this machine's
    GODOT            the Godot binary                              ~/godot/godot
"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import catalogue  # noqa: E402
import portmaster  # noqa: E402
import web  # noqa: E402
from butlerd import Butlerd, ButlerGone, daemon_command  # noqa: E402
from hub import Hub, load_index  # noqa: E402
from store import KEEP_FREE, Store, lan_address, read_config  # noqa: E402

VERSION = "0.1"
USER_AGENT = f"open-game-console-store/{VERSION}"


def published_index() -> str:
    """The address of the published index, from ../index-url: its first line that is not
    a comment. "" if there is none."""
    try:
        lines = (HERE.parent / "index-url").read_text().splitlines()
    except OSError:
        return ""
    return next((line.strip() for line in lines if line.strip() and not line.startswith("#")), "")


def main() -> int:
    home = Path(os.environ.get("STORE_HOME") or Path.home() / "store")
    games_dir = Path(os.environ.get("GAMES_DIR") or Path.home() / "games")
    port = int(os.environ.get("STORE_PORT") or 8080)
    home.mkdir(parents=True, exist_ok=True)
    (home / "logs").mkdir(exist_ok=True)

    log_file = open(home / "logs" / "store.log", "a", encoding="utf-8")
    log_lock = threading.Lock()

    def log(message: str) -> None:
        line = f"[store {time.strftime('%Y-%m-%d %H:%M:%S')}] {message}"
        with log_lock:
            print(line, flush=True)
            log_file.write(line + "\n")
            log_file.flush()

    config = read_config(home, log)
    bundled = next((p for p in (HERE.parent.parent / "index" / "games.json", HERE.parent / "index" / "games.json")
                    if p.is_file()), HERE.parent / "index" / "games.json")
    index = str(config.get("index_url") or os.environ.get("STORE_INDEX") or published_index() or bundled)
    signers = Path(os.environ.get("STORE_SIGNERS") or Path.home() / "console" / "release-signers")

    address = os.environ.get("CONSOLE_ADDRESS") or lan_address()
    if address == "none":
        address = ""
    elif address and ":" not in address and port != 80:
        address = f"{address}:{port}"

    if os.environ.get("STORE_BUTLER"):
        command = json.loads(os.environ["STORE_BUTLER"])
    else:
        command = daemon_command(str(home / "butler" / "current" / "butler"), str(home / "butler.db"), USER_AGENT)
    butler = Butlerd(command, log)
    try:
        butler.start()
    except ButlerGone as error:
        log(str(error))
        butler = None

    # One job at a time writes to the card, whichever source it is for.
    card = threading.Lock()
    console = os.environ.get("CONSOLE_NAME") or "open game console"
    keep_free = int(os.environ.get("STORE_KEEP_FREE") or KEEP_FREE)
    store = Store(home=home, games_dir=games_dir, butler=butler, index=index, bundled=bundled, signers=signers,
                  client_id=str(config.get("oauth_client_id") or ""), console=console,
                  address=address, log=log, keep_free=keep_free, card=card)
    ports = portmaster.PortMaster(home=home, games_dir=games_dir, shim=HERE.parent / "portmaster", log=log,
                                  hardware=store.hardware, keep_free=keep_free, card=card,
                                  list_url=os.environ.get("STORE_PORTMASTER") or portmaster.LIST_URL,
                                  console=console, address=address)
    hub = Hub([store, ports], console=console, address=address, free_space=store._free, log=log,
              hardware=catalogue.hardware_words(store.hardware["board"], store.hardware["memory"])
              if store.hardware else "")

    # The menu has only just let go of the port: give it a moment.
    server = None
    for attempt in range(20):
        try:
            server = web.serve(hub, HERE.parent / "page" / "index.html", port, log)
            break
        except OSError as error:
            if attempt == 19:
                log(f"port {port}: {error}")
            time.sleep(0.25)
    hub.open(load_index(index, home / "index-saved.json", log, bundled=bundled, signers=signers))
    log(f"open: {len(store.snapshot()['games'])} itch.io games listed from {index}; phones at {address or 'no address'}")

    screen = None
    if os.environ.get("STORE_SCREEN") != "0":
        godot = os.environ.get("GODOT") or str(Path.home() / "godot" / "godot")
        arguments = [godot, "--path", str(HERE.parent / "screen")]
        if sys.platform == "linux":
            # Named outright, as the menu does, so Godot does not try X11 first.
            arguments += ["--display-driver", "wayland", "--rendering-driver", "opengl3_es"]
        arguments += ["--audio-driver", "Dummy", "--", f"--port={port}"]
        try:
            screen = subprocess.Popen(arguments)
        except OSError as error:
            log(f"no TV screen: {error}")

    signal.signal(signal.SIGTERM, lambda *_: hub.leave.set())
    try:
        while not hub.leave.wait(0.25):
            if screen is not None and screen.poll() is not None:
                log(f"the TV screen closed (exit {screen.returncode})")
                break
    except KeyboardInterrupt:
        pass

    log("closing")
    time.sleep(0.4)  # long enough for the phone that pressed Back to get its answer
    hub.close()
    if server is not None:
        server.shutdown()
        server.server_close()
    if screen is not None and screen.poll() is None:
        screen.terminate()
        try:
            screen.wait(timeout=3)
        except subprocess.TimeoutExpired:
            screen.kill()
    if butler is not None:
        butler.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
