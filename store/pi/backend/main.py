#!/usr/bin/env python3
"""Get Games: the console's store, with games from several sources (hub.py): itch.io,
PortMaster, Motion Tracking (games made for the console from lists of them, most played
with the camera: motion.py), and GOG and
the Internet Archive where config.json turns them on (gog.py and archive.py say why
they are off). A console's owner turns either on from a phone,
in the choice of sources, or with its script (setup-gog.sh, setup-archive.sh). On a
console set for children (the menu's For children, which keeps its answer in
~/.config/console/children.json) the Internet Archive is closed: listed, saying why,
and not to be turned on, whatever config.json says.

The menu starts this like any game (see ../game.json), and it has the machine to itself
while it runs. Started from the menu's Store page button on an installed game, it opens
on that game (CONSOLE_SHOW, hub.show). It starts three things and ends when the player goes back to the menu,
or presses Play on an installed game: then it names that game in the session's
console-play-next.json as it ends, and session.py starts it with no menu between:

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
    STORE_FEED       Motion Tracking's own list of games, a file or   motion.FEED, on
                     a URL (config.json's "motion_feed" comes first)  opengameconsole.org,
                     A file is read as it is; a URL's list must be    else the one that
                     signed, as the index is                          ships
    STORE_FEED_HTTP  "1" to let lists and their games be at plain    https only
                     http addresses (tests, the page tried on a
                     computer)
    STORE_MOTION_MIRROR  an address to fetch the hand tracker's file   its release on GitHub
                     from, by name: still checked against its SHA-256
                     (tests, and a tracker tried before it is published)
    STORE_TRACKER    the hand tracker's pins and the program that makes   tracker.py's own, and
                     its environment, as JSON: {"wheel", "needs",        python3
                     "python"} (tests, and the page tried on a computer)
    STORE_GOG        "1" for the GOG source (config.json's "gog")   off
    STORE_ARCHIVE    "1" for the Internet Archive's (its "archive")  off
    STORE_SETUP      a program run in place of the script that turns   the script
                     one of those on, with the script's name (tests)
    CONSOLE_STATE_DIR  where the menu keeps its settings, children.json  ~/.config/console
                     among them
    CONSOLE_SHOW     the installed game to open on: its folder's   none: the choice of
                     name in the games folder. The menu sets it     sources
                     for the Store page button (session.py)
    CONSOLE_ADDRESS  the address phones are shown, "none" for none  this machine's
    CONSOLE_TV       the console's tv_remote.py, for the page's TV menu  ~/console/tv_remote.py
    GODOT            the Godot binary                              ~/godot/godot
"""
from __future__ import annotations

import json
import os
import select
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import archive  # noqa: E402
import catalogue  # noqa: E402
import gog  # noqa: E402
import motion  # noqa: E402
import portmaster  # noqa: E402
import tracker  # noqa: E402
import web  # noqa: E402
from butlerd import Butlerd, ButlerGone, daemon_command  # noqa: E402
from hub import Hub, Offer, Stages, load_index  # noqa: E402
from store import KEEP_FREE, Store, lan_address, read_config  # noqa: E402

VERSION = "0.1"
# Where the game to start next is named for session.py, which reads it as this ends.
PLAY_NEXT = Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp") / "console-play-next.json"


def tv_through(script: Path, log):
    """The page's TV menu: each press done by the console's tv_remote.py (as a program,
    which prints {"ok", "say"}), one at a time, as it may wait for a TV to wake."""
    lock = threading.Lock()

    def tv(action: str, arg: str = "") -> dict:
        if not script.is_file():
            return {"ok": False, "say": "This console cannot reach the TV."}
        with lock:
            try:
                done = subprocess.run([sys.executable, str(script), action] + ([arg] if arg else []),
                                      capture_output=True, text=True, timeout=30)
                result = json.loads((done.stdout.strip().splitlines() or ["{}"])[-1])
            except (OSError, subprocess.SubprocessError, ValueError) as error:
                log(f"the TV's {action}: {error}")
                return {"ok": False, "say": "The console could not reach the TV."}
        return result if isinstance(result, dict) else {"ok": False, "say": "The console could not reach the TV."}
    return tv


def hand_on(game: dict, log) -> None:
    """Names the game Play was pressed on for session.py: {"id": its folder in the
    games folder}. Written whole, so the session reads all of it or none."""
    try:
        part = PLAY_NEXT.with_name(PLAY_NEXT.name + ".part")
        part.write_text(json.dumps({"id": game["entry"]}) + "\n")
        os.replace(part, PLAY_NEXT)
    except OSError as error:
        log(f"could not hand {game['title']} on to the console: {error}")
USER_AGENT = f"open-game-console-store/{VERSION}"
# The longest turning a source on may take: apt's lists, two or three packages and one
# download, on a slow network.
SETUP_LONGEST = 900
SETUP_SAID, SETUP_SAID_FAILED = 6, 30  # the lines of its output the log keeps
# What the phone says of the Internet Archive on a console set for children.
CLOSED_FOR_CHILDREN = ("Closed while this console is set for children: its games are kept for research, "
                       "and some are made for adults. On the TV, Menu, then For children, changes that.")


def for_children() -> bool:
    """Whether the console is set for children, as the menu's For children screen keeps
    it (menu/pi/launcher/children.gd): yes, unless children.json says false. A console
    never asked, and a file that cannot be read, are set for children."""
    folder = Path(os.environ.get("CONSOLE_STATE_DIR") or Path.home() / ".config/console")
    try:
        said = json.loads((folder / "children.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return True
    return not (isinstance(said, dict) and said.get("children") is False)


def closed_for(source_id: str, children: bool) -> str:
    """Why a source that can be off is closed on this console, or "" when it is not: the
    Internet Archive is, on a console set for children. GOG is the owner's own account
    of games they bought, and stays as it is."""
    return CLOSED_FOR_CHILDREN if children and source_id == archive.Archive.id else ""


def published_index() -> str:
    """The address of the published index, from ../index-url: its first line that is not
    a comment. "" if there is none."""
    try:
        lines = (HERE.parent / "index-url").read_text().splitlines()
    except OSError:
        return ""
    return next((line.strip() for line in lines if line.strip() and not line.startswith("#")), "")


def run_setup(script: Path, home: Path, log, tell=None) -> str:
    """Runs the script that turns a source on (setup-gog.sh, setup-archive.sh), as a
    console's owner would by hand: it fetches the programs the source runs games with,
    and writes the choice in config.json. Returns "" if it worked, else words for the
    phone that asked. Its lines are read as they come, and `tell` is called with how
    far it has got (hub.Stages.shown()) each time that changes: fetching took a new
    console nearly six minutes, with nothing on the phone to say it was still going.
    STORE_SETUP names a program to run in the script's place, with the script's name:
    for tests, and for trying the page on a computer."""
    stand_in = os.environ.get("STORE_SETUP")
    command = [stand_in, script.name] if stand_in else ["sh", str(script)]
    try:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   stdin=subprocess.DEVNULL, start_new_session=True,
                                   env=dict(os.environ, STORE_HOME=str(home), GET_GAMES="1"))
    except OSError as error:
        log(f"{script.name}: {error}")
        return "The console could not start fetching its programs. See its log."
    stages, last, said = Stages(), None, []

    def take(raw: bytes) -> None:
        nonlocal last
        line = raw.decode(errors="replace").strip()
        if not line:
            return
        if not stages.read(line):
            said.append(line)
        now = stages.shown()
        if now != last and tell is not None:
            tell(now)
        last = now

    deadline = time.monotonic() + SETUP_LONGEST
    late, pending = False, b""
    while True:
        left = deadline - time.monotonic()
        if left <= 0:
            late = True
            break
        if not select.select([process.stdout], [], [], min(left, 1.0))[0]:
            if process.poll() is not None:  # it has ended, and something it started holds its output open
                break
            continue
        chunk = os.read(process.stdout.fileno(), 65536)
        if not chunk:
            break
        *lines, pending = (pending + chunk).split(b"\n")
        for raw in lines:
            take(raw)
    take(pending)
    if late:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except OSError:
            pass
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
    process.stdout.close()
    # apt says a line for every package: the log keeps the end, where the script's own
    # lines are, and more of it when the script failed.
    for line in said[-(SETUP_SAID if process.returncode == 0 and not late else SETUP_SAID_FAILED):]:
        log(f"{script.name}: {line}")
    if late:
        log(f"{script.name}: still going after {SETUP_LONGEST} s, and stopped")
        return "Fetching its programs took too long. Check the console's network, and try again."
    if process.returncode != 0:
        log(f"{script.name}: ended with {process.returncode}")
        return "The console could not fetch the programs it needs. Check that it is on the internet, and try again."
    return ""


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
    # Games made for the console, from its own list and any its owner adds, and the hand
    # tracker the first of them fetches.
    mirror = os.environ.get("STORE_MOTION_MIRROR") or ""
    pins = json.loads(os.environ.get("STORE_TRACKER") or "{}")
    shipped_feed = bundled.with_name("motion-tracking.xml")
    hands = motion.Motion(home=home, games_dir=games_dir, log=log, hardware=store.hardware, keep_free=keep_free,
                          card=card, console=console, address=address, signers=signers,
                          feed=str(config.get("motion_feed") or os.environ.get("STORE_FEED") or motion.FEED),
                          bundled=shipped_feed if shipped_feed.is_file() else None,
                          http=os.environ.get("STORE_FEED_HTTP") == "1",
                          tracker=tracker.Tracker(work=home / "motion" / "downloads", log=log, mirror=mirror,
                                                  wheel=pins.get("wheel"), needs=tuple(pins.get("needs") or tracker.NEEDS),
                                                  python=pins.get("python") or "python3"))
    sources = [store, ports, hands]

    def make_gog() -> gog.Gog:
        return gog.Gog(home=home, games_dir=games_dir, log=log, hardware=store.hardware, keep_free=keep_free,
                       card=card, console=console, address=address,
                       client_id=str(config.get("gog_client_id") or gog.CLIENT_ID),
                       client_secret=str(config.get("gog_client_secret") or gog.CLIENT_SECRET))

    def make_archive() -> archive.Archive:
        return archive.Archive(home=home, games_dir=games_dir, log=log, hardware=store.hardware,
                               keep_free=keep_free, card=card, console=console, address=address)

    # GOG and the Internet Archive are off until the console's owner turns them on:
    # from a phone (hub.Offer), or with the script each has, which does the same. On a
    # console set for children the Internet Archive is closed, turned on or not.
    children = for_children()
    offers = []
    for kind, key, env, script, make in ((gog.Gog, "gog", "STORE_GOG", "setup-gog.sh", make_gog),
                                         (archive.Archive, "archive", "STORE_ARCHIVE", "setup-archive.sh", make_archive)):
        closed = closed_for(kind.id, children)
        if not closed and (config.get(key) is True or os.environ.get(env) == "1"):
            sources.append(make())
        else:
            if closed:
                log(f"{kind.id}: closed, as this console is set for children")
            offers.append(Offer(kind.id, kind.title, kind.about, kind.terms, make=make, closed=closed,
                                setup=lambda tell, script=script: run_setup(HERE.parent / script, home, log, tell)))
    hub = Hub(sources, console=console, address=address, free_space=store._free, log=log, offers=offers,
              hardware=catalogue.hardware_words(store.hardware["board"], store.hardware["memory"])
              if store.hardware else "")

    # The menu has only just let go of the port: give it a moment.
    server = None
    for attempt in range(20):
        try:
            server = web.serve(hub, HERE.parent / "page" / "index.html", port, log,
                               tv=tv_through(Path(os.environ.get("CONSOLE_TV")
                                                  or Path.home() / "console" / "tv_remote.py"), log))
            break
        except OSError as error:
            if attempt == 19:
                log(f"port {port}: {error}")
            time.sleep(0.25)
    hub.open(load_index(index, home / "index-saved.json", log, bundled=bundled, signers=signers))
    log(f"open: {len(store.snapshot()['games'])} itch.io games listed from {index}; phones at {address or 'no address'}")
    # Started for one installed game's page (the menu's Store page button): open on it.
    shown = os.environ.get("CONSOLE_SHOW") or ""
    if shown and "/" not in shown and not shown.startswith("."):
        hub.show(games_dir / shown)

    screen = None
    if os.environ.get("STORE_SCREEN") != "0":
        godot = os.environ.get("GODOT") or str(Path.home() / "godot" / "godot")
        arguments = [godot, "--path", str(HERE.parent / "screen")]
        if sys.platform == "linux":
            # Named outright, as the menu does, so Godot does not try X11 first: but X11
            # it is, on a console whose session has an X server and no compositor.
            x11 = not os.environ.get("WAYLAND_DISPLAY") and bool(os.environ.get("DISPLAY"))
            arguments += ["--display-driver", "x11" if x11 else "wayland",
                          "--rendering-driver", "opengl3_es"]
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

    starting = hub.starting
    if starting:
        hand_on(starting, log)
        log(f"closing, for {starting['title']}")
    else:
        log("closing")
    # Long enough for the phone that pressed Back to get its answer; for Play, for every
    # phone and the TV to see what is starting (they look every 0.7 and 0.5 s).
    time.sleep(1.0 if starting else 0.4)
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
