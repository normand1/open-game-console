#!/usr/bin/env python3
"""A stand-in for butler's daemon, for the store's tests and for a look at its screens.

It takes the real daemon's command line and speaks its protocol (one JSON-RPC message
a line over a local TCP socket, after printing where it listens), for the calls the
store makes. itch.io is played by a "world" file named in FAKE_WORLD:

    {
      "keys":  {"a-key":  {"id": 7, "user": {"id": 7, "username": "tess", "displayName": "Tess"}}},
      "codes": {"a-code": {...the same...}},
      "games": {"155813": {
          "game": {"id": 155813, "title": "...", "url": "https://x.itch.io/the-game"},
          "uploads": [{"id": 1, "filename": "the-game.zip", "size": 1000}],
          "files": {"1": {"TheGame": "#!/bin/sh\n", "assets/data": "..."}}
      }},
      "broken": [2],
      "steps": 5, "pace": 0.02
    }

A game may list several uploads, as itch.io does: two versions of one game are two
uploads, each with its files. An upload in "broken" fails while it is unpacked, after
writing its first file, as a download cut short would. A second install of a game gets
a folder of its own ("the-game 2"), unless "one_folder" is true: then it is unpacked
over the first one's, which the real butler may do (it is not known which).

The world is read afresh at every call, so a test can change it between two. What the
daemon remembers (who signed in, what is installed where) is kept as JSON in the file
given as --dbpath, as the real one keeps its database there. With FAKE_CALLS naming a
file, the name of each call it answers is added to it, a line each.

The shapes come from butler's own definitions (butlerd/types.go) and from what the real
daemon answered on the Pi (see probe.py). Where the two could differ, trust the real one.
"""
import argparse
import base64
import json
import os
import shutil
import socket
import sys
import threading
import time
import uuid
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("verb")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--transport", default="tcp")
    parser.add_argument("--keep-alive", action="store_true")
    parser.add_argument("--dbpath", required=True)
    parser.add_argument("--address", default="")
    parser.add_argument("--user-agent", default="")
    parser.add_argument("--destiny-pid", type=int, default=0)
    parser.add_argument("--low-power", action="store_true")
    options = parser.parse_args()
    if options.verb != "daemon" or not options.json:
        print("this stand-in only does: daemon --json", file=sys.stderr)
        return 1

    daemon = Daemon(Path(options.dbpath))
    listener = socket.socket()
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", 0))
    listener.listen()
    secret = uuid.uuid4().hex
    print(json.dumps({"type": "log", "level": "info", "message": "stand-in daemon starting"}), flush=True)
    print(json.dumps({"type": "butlerd/listen-notification", "secret": secret,
                      "tcp": {"address": "127.0.0.1:%d" % listener.getsockname()[1]}}), flush=True)

    if options.destiny_pid:
        def watch() -> None:
            while True:
                try:
                    os.kill(options.destiny_pid, 0)
                except OSError:
                    os._exit(0)
                time.sleep(0.5)
        threading.Thread(target=watch, daemon=True).start()

    while True:
        connection, _ = listener.accept()
        threading.Thread(target=Line(daemon, connection, secret).run, daemon=True).start()


class Failure(Exception):
    def __init__(self, message: str, code: int = -32603, api_status: int = 0, api_messages=None) -> None:
        super().__init__(message)
        self.error = {"code": code, "message": message}
        if api_status:
            self.error["data"] = {"apiError": {"statusCode": api_status, "messages": api_messages or [message]}}


class Daemon:
    """What the daemon remembers, kept in the --dbpath file."""

    def __init__(self, dbpath: Path) -> None:
        self.dbpath = dbpath
        self.lock = threading.RLock()
        try:
            self.db = json.loads(dbpath.read_text())
        except (OSError, ValueError):
            self.db = {"profiles": {}, "locations": {}, "caves": {}}
        self.queued: dict[str, dict] = {}
        self.cancelled: set[str] = set()

    def save(self) -> None:
        self.dbpath.parent.mkdir(parents=True, exist_ok=True)
        self.dbpath.write_text(json.dumps(self.db))

    @staticmethod
    def world() -> dict:
        try:
            return json.loads(Path(os.environ["FAKE_WORLD"]).read_text())
        except (KeyError, OSError, ValueError):
            return {}

    def need_profile(self) -> None:
        if not self.db["profiles"]:
            raise Failure("No profiles found")  # the real daemon's words


class Line:
    """One connection: requests come in, each answered on its own thread."""

    def __init__(self, daemon: Daemon, connection: socket.socket, secret: str) -> None:
        self.daemon = daemon
        self.connection = connection
        self.secret = secret
        self.authenticated = False
        self.write_lock = threading.Lock()
        self.asked: dict[str, dict] = {}   # our own requests to the client, awaiting answers

    def send(self, message: dict) -> None:
        data = (json.dumps(message) + "\n").encode()
        with self.write_lock:
            try:
                self.connection.sendall(data)
            except OSError:
                pass

    def notify(self, method: str, params: dict) -> None:
        self.send({"jsonrpc": "2.0", "method": method, "params": params})

    def ask(self, method: str, params: dict, timeout: float = 5.0) -> dict:
        """Ask the client something in the middle of a call, as the real daemon does."""
        number = "ask-" + uuid.uuid4().hex[:8]
        waiting = {"event": threading.Event(), "message": None}
        self.asked[number] = waiting
        self.send({"jsonrpc": "2.0", "id": number, "method": method, "params": params})
        if not waiting["event"].wait(timeout):
            raise Failure(f"the client never answered {method}")
        message = waiting["message"]
        if "error" in message:
            raise Failure(f"the client refused {method}: {message['error'].get('message')}")
        return message.get("result") or {}

    def run(self) -> None:
        with self.connection.makefile("r", encoding="utf-8", newline="\n") as lines:
            for line in lines:
                try:
                    message = json.loads(line)
                except ValueError:
                    continue
                if "method" not in message:
                    waiting = self.asked.pop(message.get("id"), None)
                    if waiting:
                        waiting["message"] = message
                        waiting["event"].set()
                    continue
                threading.Thread(target=self.answer, args=(message,), daemon=True).start()

    def answer(self, message: dict) -> None:
        method, params = message["method"], message.get("params") or {}
        reply = {"jsonrpc": "2.0", "id": message.get("id")}
        if os.environ.get("FAKE_CALLS"):
            with self.daemon.lock, open(os.environ["FAKE_CALLS"], "a") as calls:
                calls.write(method + "\n")
        try:
            if not self.authenticated and method != "Meta.Authenticate":
                raise Failure("must authenticate first")
            handler = getattr(self, "do_" + method.replace(".", "_"), None)
            if handler is None:
                raise Failure(f"Method '{method}' not found", code=-32601)
            reply["result"] = handler(params)
        except Failure as failure:
            reply["error"] = failure.error
        self.send(reply)

    # ------------------------------------------------------------------ calls

    def do_Meta_Authenticate(self, params: dict) -> dict:
        if params.get("secret") != self.secret:
            raise Failure("invalid secret")
        self.authenticated = True
        return {"ok": True}

    def do_Version_Get(self, _params: dict) -> dict:
        return {"version": "v0.0.0-standin", "versionString": "v0.0.0-standin, not butler"}

    def do_Profile_List(self, _params: dict) -> dict:
        return {"profiles": list(self.daemon.db["profiles"].values())}

    def _remember(self, profile: dict) -> dict:
        profile = dict(profile, lastConnected=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        with self.daemon.lock:
            self.daemon.db["profiles"][str(profile["id"])] = profile
            self.daemon.save()
        return {"profile": profile}

    def do_Profile_LoginWithAPIKey(self, params: dict) -> dict:
        profile = (self.daemon.world().get("keys") or {}).get(params.get("apiKey"))
        if profile is None:
            raise Failure("itch.io API error (401): invalid key", code=12000, api_status=401,
                          api_messages=["invalid key"])
        return self._remember(profile)

    def do_Profile_LoginWithOAuthCode(self, params: dict) -> dict:
        for needed in ("code", "codeVerifier", "redirectUri", "clientId"):
            if not params.get(needed):
                raise Failure(f"{needed}: cannot be blank.")
        profile = (self.daemon.world().get("codes") or {}).get(params["code"])
        if profile is None:
            raise Failure("itch.io API error (400): invalid authorization code", code=12000,
                          api_status=400, api_messages=["invalid authorization code"])
        return self._remember(profile)

    def do_Profile_UseSavedLogin(self, params: dict) -> dict:
        profile = self.daemon.db["profiles"].get(str(params.get("profileId")))
        if profile is None:
            raise Failure("profile not found")
        if self.daemon.world().get("offline"):
            time.sleep(60)
        return {"profile": profile}

    def do_Profile_Forget(self, params: dict) -> dict:
        with self.daemon.lock:
            self.daemon.db["profiles"].pop(str(params.get("profileId")), None)
            self.daemon.save()
        return {"success": True}

    def do_Install_Locations_List(self, _params: dict) -> dict:
        return {"installLocations": [{"id": key, "path": path, "sizeInfo": None}
                                     for key, path in self.daemon.db["locations"].items()]}

    def do_Install_Locations_Add(self, params: dict) -> dict:
        path = params.get("path") or ""
        if not os.path.isdir(path):
            raise Failure(f"stat {path}: no such file or directory")  # as the real one says
        key = params.get("id") or uuid.uuid4().hex
        with self.daemon.lock:
            self.daemon.db["locations"][key] = path
            self.daemon.save()
        return {"installLocation": {"id": key, "path": path, "sizeInfo": None}}

    def _listing(self, game_id: object) -> dict:
        self.daemon.need_profile()
        listing = (self.daemon.world().get("games") or {}).get(str(game_id))
        if listing is None:
            raise Failure("itch.io API error (404): invalid game", code=12000, api_status=404,
                          api_messages=["invalid game"])
        return listing

    def do_Fetch_Game(self, params: dict) -> dict:
        return {"game": self._listing(params.get("gameId"))["game"]}

    def do_Fetch_GameUploads(self, params: dict) -> dict:
        return {"uploads": self._listing(params.get("gameId")).get("uploads") or []}

    def do_Fetch_Caves(self, params: dict) -> dict:
        caves = list(self.daemon.db["caves"].values())
        # Two to a page, to make the client follow the cursor.
        start = int(params.get("cursor") or 0)
        page = {"items": caves[start:start + 2]}
        if start + 2 < len(caves):
            page["nextCursor"] = str(start + 2)
        return page

    def do_Fetch_ProfileOwnedKeys(self, params: dict) -> dict:
        """The world's "owned": the games the account bought or claimed, as download
        keys with the game inside (butlerd/types.go's DownloadKey). Two to a page, as
        Fetch.Caves; "owned_fails" answers as itch.io does when it cannot be reached."""
        if str(params.get("profileId")) not in self.daemon.db["profiles"]:
            raise Failure("profile not found")
        world = self.daemon.world()
        if world.get("owned_fails"):
            raise Failure("itch.io API error: dial tcp: lookup api.itch.io: no such host")
        # The real one sends each game without its maker (no "user"): seen on wizardbox.
        games = [{k: v for k, v in game.items() if k != "user"} for game in world.get("owned") or []]
        start = int(params.get("cursor") or 0)
        page = {"items": [{"id": 9000 + n, "gameId": game["id"], "game": game, "ownerId": params["profileId"]}
                          for n, game in enumerate(games[start:start + 2], start)]}
        if start + 2 < len(games):
            page["nextCursor"] = str(start + 2)
        return page

    def _collections(self, params: dict) -> list:
        if str(params.get("profileId")) not in self.daemon.db["profiles"]:
            raise Failure("profile not found")
        world = self.daemon.world()
        if world.get("collections_fail"):
            raise Failure("itch.io API error: dial tcp: lookup api.itch.io: no such host")
        return world.get("collections") or []

    @staticmethod
    def _page(items: list, params: dict) -> dict:
        start = int(params.get("cursor") or 0)
        page = {"items": items[start:start + 2]}
        if start + 2 < len(items):
            page["nextCursor"] = str(start + 2)
        return page

    def do_Fetch_ProfileCollections(self, params: dict) -> dict:
        """The world's "collections": [{"id", "title", "games": [game, ...]}], as
        butlerd/types.go's Collection, two to a page."""
        return self._page([{"id": c["id"], "title": c.get("title", ""), "gamesCount": len(c.get("games") or []),
                            "userId": params["profileId"]} for c in self._collections(params)], params)

    def do_Fetch_Collection_Games(self, params: dict) -> dict:
        for collection in self._collections(params):
            if collection["id"] == params.get("collectionId"):
                games = [{k: v for k, v in game.items() if k != "user"} for game in collection.get("games") or []]
                return self._page([{"collectionId": collection["id"], "gameId": game["id"], "game": game,
                                    "position": n} for n, game in enumerate(games)], params)
        raise Failure("itch.io API error (404): collection not found", code=12000, api_status=404)

    def do_Fetch_Cave(self, params: dict) -> dict:
        cave = self.daemon.db["caves"].get(params.get("caveId"))
        if cave is None:
            raise Failure("cave not found")
        return {"cave": cave}

    def do_Install_Queue(self, params: dict) -> dict:
        self.daemon.need_profile()
        # "queue_fails": that many queues fail as the real one does when a download
        # server cannot be reached (seen over IPv6 on a network with none).
        with self.daemon.lock:
            failed = self.daemon.db.setdefault("queue_failed", 0)
            if failed < int(self.daemon.world().get("queue_fails") or 0):
                self.daemon.db["queue_failed"] = failed + 1
                self.daemon.save()
                raise Failure("There is no Internet connection", code=9000)
        game = params.get("game")
        if not isinstance(game, dict):
            raise Failure("game: cannot be blank.")
        listing = self._listing(game.get("id"))
        upload = params.get("upload")
        if upload is None:
            picked = self.ask("PickUpload", {"uploads": listing.get("uploads") or []})
            index = picked.get("index", -1)
            if index < 0:
                raise Failure("operation aborted", code=410)
            upload = listing["uploads"][index]
        location = self.daemon.db["locations"].get(params.get("installLocationId"))
        if location is None:
            raise Failure("install location not found")
        slug = str(game.get("url") or "").rstrip("/").rsplit("/", 1)[-1] or "game-%s" % game.get("id")
        folder, extra = os.path.join(location, slug), 1
        while os.path.exists(folder) and not self.daemon.world().get("one_folder"):
            extra += 1
            folder = os.path.join(location, "%s %d" % (slug, extra))
        task = uuid.uuid4().hex
        staging = os.path.join(location, "downloads", "quick-fox-" + task[:6])
        os.makedirs(staging, exist_ok=True)
        cave_id = str(uuid.uuid4())
        self.daemon.queued[task] = {"game": game, "upload": upload, "folder": folder, "staging": staging,
                                    "cave": cave_id, "location": params.get("installLocationId")}
        return {"id": task, "reason": "install", "caveId": cave_id, "game": game, "upload": upload,
                "installFolder": folder, "stagingFolder": staging,
                "installLocationId": params.get("installLocationId")}

    def do_Install_Perform(self, params: dict) -> dict:
        task = params.get("id")
        queued = self.daemon.queued.get(task)
        if queued is None or queued["staging"] != params.get("stagingFolder"):
            raise Failure("no such queued install")
        world = self.daemon.world()
        steps, pace = int(world.get("steps", 5)), float(world.get("pace", 0.02))
        game, upload = queued["game"], queued["upload"]

        def stop_if_cancelled() -> None:
            if task in self.daemon.cancelled:
                shutil.rmtree(queued["staging"], ignore_errors=True)
                raise Failure("operation cancelled", code=499)

        self.notify("Log", {"level": "info", "message": "starting"})
        self.notify("TaskStarted", {"reason": "install", "type": "download", "game": game,
                                    "upload": upload, "totalSize": upload.get("size", 0)})
        for step in range(1, steps + 1):
            time.sleep(pace)
            stop_if_cancelled()
            self.notify("Progress", {"progress": step / steps, "eta": (steps - step) * pace, "bps": 1e6})
        self.notify("TaskSucceeded", {"type": "download"})
        self.notify("TaskStarted", {"reason": "install", "type": "install", "game": game, "upload": upload})
        stop_if_cancelled()
        files = (self._listing(game.get("id")).get("files") or {}).get(str(upload.get("id"))) or {}
        broken = upload.get("id") in (world.get("broken") or [])
        for name, text in files.items():
            target = Path(queued["folder"]) / name
            target.parent.mkdir(parents=True, exist_ok=True)
            if text.startswith("base64:"):  # a program's bytes, such as an ELF header
                target.write_bytes(base64.b64decode(text[len("base64:"):]))
            else:
                target.write_text(text)
            if broken:  # half a folder, and no record of it
                shutil.rmtree(queued["staging"], ignore_errors=True)
                del self.daemon.queued[task]
                raise Failure("unexpected EOF")
        (Path(queued["folder"]) / ".itch").mkdir(parents=True, exist_ok=True)
        shutil.rmtree(queued["staging"], ignore_errors=True)
        cave = {"id": queued["cave"], "game": game, "upload": upload, "stats": {},
                "installInfo": {"installedSize": sum(len(t) for t in files.values()),
                                "installLocation": queued["location"], "installFolder": queued["folder"]}}
        with self.daemon.lock:
            self.daemon.db["caves"][queued["cave"]] = cave
            self.daemon.save()
        self.notify("TaskSucceeded", {"type": "install", "installResult": {"game": game, "upload": upload}})
        del self.daemon.queued[task]
        return {"caveId": queued["cave"], "events": []}

    def do_Install_Cancel(self, params: dict) -> dict:
        known = params.get("id") in self.daemon.queued
        if known:
            self.daemon.cancelled.add(params["id"])
        return {"didCancel": known}

    def do_Uninstall_Perform(self, params: dict) -> dict:
        with self.daemon.lock:
            cave = self.daemon.db["caves"].pop(params.get("caveId"), None)
            if cave is None:
                raise Failure("cave not found")
            self.daemon.save()
        shutil.rmtree(cave["installInfo"]["installFolder"], ignore_errors=True)
        return {}


if __name__ == "__main__":
    sys.exit(main())
