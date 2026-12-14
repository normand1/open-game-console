#!/usr/bin/env python3
"""The store's tests. From the store folder:

    python3 -m unittest discover -s dev -v

They run the real store (its web server included) against fake_butlerd.py, the stand-in
for butler's daemon, with every folder in a temporary place. Nothing reaches itch.io.
"""
import base64
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import unittest.mock
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parent / "pi" / "backend"
sys.path.insert(0, str(BACKEND))

import catalogue  # noqa: E402
import entries  # noqa: E402
import hardware  # noqa: E402
import untested  # noqa: E402
import web  # noqa: E402
from butlerd import Butlerd, ButlerError, ButlerGone, daemon_command  # noqa: E402
from hub import Hub  # noqa: E402
import store as store_module  # noqa: E402
from store import Store  # noqa: E402

TESS = {"id": 7, "user": {"id": 7, "username": "tess", "displayName": "Tess Ter"}}
# The room a test's card has unless it says otherwise: the tests do not depend on the
# disk they run on.
PLENTY = 50_000_000_000


def entry(game_id: str, number: int, file: str, **run) -> dict:
    return {
        "id": game_id, "title": game_id.replace("-", " ").title(), "author": "someone",
        "description": "A game.", "controls": "Keyboard", "input": ["keyboard"], "tested": "It ran.",
        "page": "https://someone.itch.io/" + game_id,
        "itch": {"game": number, "file": file},
        "run": dict({"program": "TheGame"}, **run),
    }


class World:
    """A temporary console: its folders, its index, and the stand-in's itch.io."""

    def __init__(self, case: unittest.TestCase) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="store-test-"))
        case.addCleanup(self._clean)
        self.home = self.root / "store"
        self.games_dir = self.root / "games"
        self.user_home = self.root / "home"
        for folder in (self.home, self.games_dir, self.user_home):
            folder.mkdir()
        self.index = self.root / "games.json"
        self.world_file = self.root / "world.json"
        self.itch = {
            "keys": {"good-key": TESS}, "codes": {"good-code": TESS}, "steps": 4, "pace": 0.01,
            "games": {
                "101": {"game": {"id": 101, "title": "Cave Game", "url": "https://someone.itch.io/cave-game"},
                        "uploads": [{"id": 11, "filename": "cave-windows.zip", "size": 900},
                                    {"id": 12, "filename": "cave-linux-arm64.zip", "size": 1200}],
                        "files": {"12": {"TheGame": "#!/bin/sh\necho cave\n", "assets/data": "x" * 50}}},
                "202": {"game": {"id": 202, "title": "Old Game", "url": "https://someone.itch.io/old-game"},
                        "uploads": [{"id": 21, "filename": "old-linux.tar.xz", "size": 5000}],
                        "files": {"21": {"OldGame/TheGame": "x86", "OldGame/lib/libold.so": "lib"}}},
            },
        }
        self.games = [
            entry("cave-game", 101, "cave-linux-arm64.zip"),
            entry("old-game", 202, "old-linux.tar.xz", **{
                "with": "emu-1", "env": {"EMU_LIBS": "{game}/lib:{runtime:emu-1}/x86lib"},
                "seed": [{"file": "~/.config/OldGame/settings.ini", "text": "[video]\nmode=4\n"}]}),
        ]
        self.write()
        self.stores: list = []
        self.logged: list = []   # what the stores wrote to their log
        self.calls_file = self.root / "calls.txt"
        self._env = {k: os.environ.get(k) for k in ("FAKE_WORLD", "FAKE_CALLS", "HOME")}
        os.environ["FAKE_WORLD"] = str(self.world_file)
        os.environ["FAKE_CALLS"] = str(self.calls_file)
        os.environ["HOME"] = str(self.user_home)  # where a game's first settings are written

    def _clean(self) -> None:
        for store, server, butler in self.stores:
            store.close()
            server.shutdown()
            server.server_close()
            butler.close()
        for key, value in self._env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        shutil.rmtree(self.root, ignore_errors=True)

    def write(self) -> None:
        self.index.write_text(json.dumps({"format": 1, "games": self.games}))
        self.world_file.write_text(json.dumps(self.itch))

    def calls(self) -> list:
        """What the stand-in butler was asked, in order."""
        return self.calls_file.read_text().split() if self.calls_file.exists() else []

    def caves(self, number: int) -> list:
        """butler's record of each install of a game."""
        for _ in range(50):
            try:
                db = json.loads((self.home / "butler.db").read_text())
                return [cave for cave in db["caves"].values() if cave["game"]["id"] == number]
            except ValueError:  # caught while the stand-in writes it
                time.sleep(0.02)
        raise AssertionError("butler.db could not be read")

    def move_to_version_two(self, **changes) -> None:
        """A second upload of Cave Game on itch.io, with files of its own, and the index
        moved to it. `changes` are made to the index entry too."""
        cave = self.itch["games"]["101"]
        cave["uploads"].append({"id": 13, "filename": "cave-linux-arm64-v2.zip", "size": 1300})
        cave["files"]["13"] = {"TheGame": "#!/bin/sh\necho cave two\n", "assets/data": "y" * 60}
        self.games[0]["itch"]["file"] = "cave-linux-arm64-v2.zip"
        self.games[0].update(changes)
        self.write()

    def add_runtime(self, name: str, wrapper: dict = None) -> None:
        folder = self.home / "runtimes" / name
        folder.mkdir(parents=True, exist_ok=True)
        if wrapper is not None:
            (folder / "runtime.json").write_text(json.dumps(wrapper))

    def open(self, client_id: str = "", phones: list = None, free: int = PLENTY, keep_free: int = None,
             keymaps: Path = None) -> "Client":
        """`phones`: the trusted phones' tokens, and calls from this machine are then
        treated as a phone's, not the TV screen's. `free`: the bytes free on the card,
        None for what the disk has. `keep_free`: what an install must leave free."""
        command = daemon_command(str(HERE / "fake_butlerd.py"), str(self.home / "butler.db"), "test/0")
        butler = Butlerd([sys.executable] + command, log=lambda _m: None)
        butler.start()
        room = {} if keep_free is None else {"keep_free": keep_free}
        store = Store(home=self.home, games_dir=self.games_dir, butler=butler, index=str(self.index),
                      client_id=client_id, address="10.0.0.5:8080", log=self.logged.append,
                      free_space=None if free is None else (lambda: free), keymaps=keymaps, **room)
        hub = Hub([store], log=self.logged.append)
        if phones is None:
            server = web.serve(hub, HERE.parent / "pi" / "page" / "index.html", 0, lambda _m: None)
        else:
            server = web.serve(hub, HERE.parent / "pi" / "page" / "index.html", 0, lambda _m: None,
                               trusted=lambda token: token in phones, trust_this_machine=False)
        store.open()
        self.stores.append((store, server, butler))
        return Client(store, server.server_address[1], hub)

    def shut(self) -> None:
        store, server, butler = self.stores.pop()
        store.close()
        server.shutdown()
        server.server_close()
        butler.close()


class Client:
    """Presses the store's buttons the way a phone does: over its web server."""

    def __init__(self, store: Store, port: int, hub: Hub = None) -> None:
        self.store = store
        self.hub = hub
        self.base = f"http://127.0.0.1:{port}"

    def state(self) -> dict:
        with urllib.request.urlopen(self.base + "/api/state", timeout=5) as answer:
            return json.loads(answer.read())

    def game(self, game_id: str) -> dict:
        return next(g for g in self.state()["games"] if g["id"] == game_id)

    def owned(self) -> dict:
        with urllib.request.urlopen(self.base + "/api/owned", timeout=5) as answer:
            return json.loads(answer.read())

    def wait_owned(self, seconds: float = 10.0) -> dict:
        """The state once itch.io has answered for the account's own games."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            state = self.state()
            if state["owned"] is not None or state["ownedNote"]:
                return state
            time.sleep(0.02)
        raise AssertionError(f"the account's games never came: {self.state()}")

    def post(self, path: str, body: dict = None, kind: str = "application/json", token: str = "") -> tuple:
        headers = {"Content-Type": kind}
        if token:
            headers["X-Console-Phone"] = token
        request = urllib.request.Request(self.base + path, data=json.dumps(body or {}).encode(),
                                         headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=60) as answer:
                return answer.status, json.loads(answer.read())
        except urllib.error.HTTPError as error:
            text = error.read()
            return error.code, json.loads(text) if text else {}

    def wait(self, game_id: str, state: str, seconds: float = 10.0) -> dict:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            game = self.game(game_id)
            if game["state"] == state:
                return game
            time.sleep(0.02)
        raise AssertionError(f"{game_id} never became {state}: {self.game(game_id)}")


class StoreTest(unittest.TestCase):
    def setUp(self) -> None:
        self.world = World(self)

    def signed_in(self, **options) -> Client:
        client = self.world.open(**options)
        self.assertEqual(client.post("/api/signin", {"key": "good-key"}), (200, {"name": "Tess Ter"}))
        return client

    def entry(self, game_id: str = "cave-game") -> dict:
        return json.loads((self.world.games_dir / ("itch-" + game_id) / "game.json").read_text())

    def started_in(self, game_id: str = "cave-game") -> Path:
        """The folder the menu entry's run.sh starts the game in."""
        script = (self.world.games_dir / ("itch-" + game_id) / "run.sh").read_text()
        line = next(line for line in script.splitlines() if line.startswith("cd "))
        return Path(shlex.split(line)[1])

    def play(self, game_id: str = "cave-game") -> str:
        """Start the game as the menu does, and return what it printed."""
        folder = self.world.games_dir / ("itch-" + game_id)
        done = subprocess.run(json.loads((folder / "game.json").read_text())["command"],
                              shell=True, cwd=folder, timeout=10)
        self.assertEqual(done.returncode, 0)
        return (self.world.home / "logs" / (game_id + ".log")).read_text()

    def test_lists_the_index_before_anyone_signs_in(self) -> None:
        client = self.world.open()
        state = client.state()
        self.assertEqual([g["id"] for g in state["games"]], ["cave-game", "old-game"])
        self.assertIsNone(state["account"])
        self.assertEqual(state["signin"], "key")
        self.assertTrue(state["ready"])
        self.assertEqual(state["address"], "10.0.0.5:8080")
        self.assertEqual(client.game("cave-game")["state"], "get")

    def test_no_game_is_offered_until_somebody_has_signed_in(self) -> None:
        client = self.world.open()

        def offered() -> list:
            with urllib.request.urlopen(f"{client.base}/api/shelf?section=certified&filter=all", timeout=5) as answer:
                return [(row["key"], row["state"]) for row in json.loads(answer.read())["rows"]]

        # No game installs without an account, so none is shown to ask for.
        self.assertEqual(offered(), [])
        self.assertEqual(client.post("/api/signin", {"key": "good-key"})[0], 200)
        self.assertEqual(offered(), [("cave-game", "get"), ("old-game", "blocked")])
        # Signed out again, what is on the console stays listed: it can still be removed.
        self.assertEqual(client.post("/api/install", {"id": "cave-game"})[0], 200)
        client.wait("cave-game", "installed")
        self.assertEqual(client.post("/api/signout")[0], 200)
        self.assertEqual(offered(), [("cave-game", "installed")])
        self.assertEqual(client.post("/api/remove", {"id": "cave-game"})[0], 200)
        client.wait("cave-game", "get")
        self.assertEqual(offered(), [])

    def test_a_game_whose_runtime_is_missing_says_so_and_will_not_install(self) -> None:
        client = self.signed_in()
        old = client.game("old-game")
        self.assertEqual(old["state"], "blocked")
        self.assertIn("emu-1", old["error"])
        status, answer = client.post("/api/install", {"id": "old-game"})
        self.assertEqual(status, 400)
        self.assertIn("emu-1", answer["error"])

    def test_only_a_trusted_phone_installs_removes_or_signs_out(self) -> None:
        trusted, stranger = "a1" * 12, "b2" * 12
        client = self.world.open(phones=[trusted])
        self.assertEqual(client.post("/api/signin", {"key": "good-key"})[0], 200)  # open to all
        for path, body in (("/api/install", {"id": "cave-game"}), ("/api/update", {"id": "cave-game"}),
                           ("/api/remove", {"id": "cave-game"}), ("/api/signout", {})):
            for token in (stranger, ""):
                status, answer = client.post(path, body, token=token)
                self.assertEqual(status, 403, (path, token))
                self.assertTrue(answer["untrusted"])
                self.assertIn("Trust this phone", answer["error"])
        self.assertEqual(client.game("cave-game")["state"], "get")
        self.assertEqual(client.post("/api/install", {"id": "cave-game"}, token=trusted)[0], 200)
        client.wait("cave-game", "installed")
        self.assertEqual(client.post("/api/remove", {"id": "cave-game"}, token=trusted)[0], 200)
        client.wait("cave-game", "get")
        self.assertEqual(client.post("/api/signout", {}, token=trusted)[0], 200)
        self.assertIsNone(client.state()["account"])

    def test_the_trusted_phones_are_the_menus(self) -> None:
        folder = self.world.home / "state"
        folder.mkdir()
        (folder / "phones.json").write_text(json.dumps({"trusted": ["c3" * 12]}))
        before = os.environ.get("CONSOLE_STATE_DIR")
        os.environ["CONSOLE_STATE_DIR"] = str(folder)
        try:
            self.assertTrue(web.trusted_phone("c3" * 12))
            self.assertFalse(web.trusted_phone("d4" * 12))
            self.assertFalse(web.trusted_phone(""))
            (folder / "phones.json").write_text("not json")
            self.assertFalse(web.trusted_phone("c3" * 12))
        finally:
            if before is None:
                os.environ.pop("CONSOLE_STATE_DIR")
            else:
                os.environ["CONSOLE_STATE_DIR"] = before

    def test_installing_needs_a_sign_in(self) -> None:
        client = self.world.open()
        status, answer = client.post("/api/install", {"id": "cave-game"})
        self.assertEqual((status, answer), (400, {"error": "Sign in to itch.io first."}))

    def test_a_wrong_key_is_refused_in_itchs_own_words(self) -> None:
        client = self.world.open()
        self.assertEqual(client.post("/api/signin", {"key": "nope"}), (400, {"error": "invalid key"}))
        self.assertIsNone(client.state()["account"])

    def test_install_puts_the_tested_file_in_the_menu(self) -> None:
        client = self.signed_in()
        self.assertEqual(client.post("/api/install", {"id": "cave-game"})[0], 200)
        client.wait("cave-game", "installed")

        installed = self.world.home / "installs" / "cave-game"
        self.assertTrue((installed / "TheGame").is_file())
        self.assertTrue(os.access(installed / "TheGame", os.X_OK), "the program was made runnable")

        folder = self.world.games_dir / "itch-cave-game"
        listing = json.loads((folder / "game.json").read_text())
        self.assertEqual(listing["title"], "Cave Game")
        self.assertEqual(listing["info"], "Keyboard")
        self.assertEqual(listing["input"], ["keyboard"], "the menu is told how the game is played")
        self.assertEqual(listing["command"], "sh run.sh")
        self.assertEqual(listing["store"]["file"], "cave-linux-arm64.zip")
        script = (folder / "run.sh").read_text()
        self.assertIn(f"cd {installed} || exit 1", script)
        self.assertIn("exec ./TheGame >", script)

    def test_a_tested_itch_game_that_uses_hands_adds_the_camera_test(self) -> None:
        self.world.games[0]["input"] = ["hands", "pad"]
        self.world.write()
        client = self.signed_in()
        client.post("/api/install", {"id": "cave-game"})
        client.wait("cave-game", "installed")
        self.assertTrue((self.world.games_dir / "motion-tracking" / "game.json").is_file())

    def test_a_game_with_keys_gets_them_and_a_pad_in_its_menu_entry(self) -> None:
        self.world.games[0]["run"]["keys"] = {"a": "z", "dup": "up", "start": "esc"}
        self.world.write()
        client = self.signed_in()
        client.post("/api/install", {"id": "cave-game"})
        client.wait("cave-game", "installed")
        listing = self.entry()
        self.assertEqual(listing["keys"], {"a": "z", "dup": "up", "start": "esc"})
        self.assertEqual(listing["input"], ["pad", "keyboard"], "a phone's gamepad is enough to play it")

    def test_a_game_without_keys_gets_neither(self) -> None:
        client = self.signed_in()
        client.post("/api/install", {"id": "cave-game"})
        client.wait("cave-game", "installed")
        listing = self.entry()
        self.assertNotIn("keys", listing)
        self.assertEqual(listing["input"], ["keyboard"])

    def test_the_menu_entry_really_starts_the_program(self) -> None:
        client = self.signed_in()
        client.post("/api/install", {"id": "cave-game"})
        client.wait("cave-game", "installed")
        folder = self.world.games_dir / "itch-cave-game"
        done = subprocess.run(json.loads((folder / "game.json").read_text())["command"],
                              shell=True, cwd=folder, timeout=10)
        self.assertEqual(done.returncode, 0)
        self.assertEqual((self.world.home / "logs" / "cave-game.log").read_text(), "cave\n")

    def test_a_wrapped_game_gets_its_emulator_its_settings_and_its_folder(self) -> None:
        self.world.add_runtime("emu-1", {"exec": "{runtime}/emu", "env": {"EMU_RC": "{runtime}/emu.rc"}})
        client = self.signed_in()
        client.post("/api/install", {"id": "old-game"})
        client.wait("old-game", "installed")

        runtime = self.world.home / "runtimes" / "emu-1"
        inner = self.world.home / "installs" / "old-game" / "OldGame"  # the archive's own top folder
        script = (self.world.games_dir / "itch-old-game" / "run.sh").read_text()
        self.assertIn(f"cd {inner} || exit 1", script)
        self.assertIn(f"export EMU_RC={runtime}/emu.rc", script)
        self.assertIn(f"export EMU_LIBS={inner}/lib:{runtime}/x86lib", script)
        self.assertIn(f"exec {runtime}/emu ./TheGame >", script)
        seeded = self.world.user_home / ".config" / "OldGame" / "settings.ini"
        self.assertEqual(seeded.read_text(), "[video]\nmode=4\n")

    def test_settings_the_player_already_has_are_left_alone(self) -> None:
        self.world.add_runtime("emu-1", {"exec": "{runtime}/emu"})
        seeded = self.world.user_home / ".config" / "OldGame" / "settings.ini"
        seeded.parent.mkdir(parents=True)
        seeded.write_text("mine\n")
        client = self.signed_in()
        client.post("/api/install", {"id": "old-game"})
        client.wait("old-game", "installed")
        self.assertEqual(seeded.read_text(), "mine\n")

    def test_progress_is_reported_while_it_downloads(self) -> None:
        self.world.itch.update(steps=20, pace=0.03)
        self.world.write()
        client = self.signed_in()
        client.post("/api/install", {"id": "cave-game"})
        seen = set()
        end = time.monotonic() + 10
        while time.monotonic() < end:
            game = client.game("cave-game")
            if game["state"] == "installed":
                break
            if game["step"] == "Downloading" and game["progress"]:
                seen.add(game["progress"])
            time.sleep(0.01)
        self.assertGreater(len(seen), 2, "several different amounts of progress were shown")
        self.assertTrue(all(0 < p <= 1 for p in seen))

    def test_remove_takes_the_files_and_the_menu_entry(self) -> None:
        client = self.signed_in()
        client.post("/api/install", {"id": "cave-game"})
        client.wait("cave-game", "installed")
        self.assertEqual(client.post("/api/remove", {"id": "cave-game"})[0], 200)
        client.wait("cave-game", "get")
        self.assertFalse((self.world.home / "installs" / "cave-game").exists())
        self.assertFalse((self.world.games_dir / "itch-cave-game").exists())

    def test_a_file_changed_since_it_was_tested_is_refused(self) -> None:
        self.world.itch["games"]["101"]["uploads"][1]["filename"] = "cave-linux-arm64-v2.zip"
        self.world.write()
        client = self.signed_in()
        client.post("/api/install", {"id": "cave-game"})
        game = client.wait("cave-game", "get")
        self.assertEqual(game["error"], "Its files on itch.io have changed since it was tested on this console.")
        self.assertFalse((self.world.games_dir / "itch-cave-game").exists())

    def test_a_pinned_size_must_match(self) -> None:
        self.world.games[0]["itch"]["size"] = 9999
        self.world.write()
        client = self.signed_in()
        client.post("/api/install", {"id": "cave-game"})
        self.assertIn("changed since it was tested", client.wait("cave-game", "get")["error"])

    def test_a_download_without_the_tested_program_is_taken_off_again(self) -> None:
        self.world.itch["games"]["101"]["files"]["12"] = {"SomethingElse": "x"}
        self.world.write()
        client = self.signed_in()
        client.post("/api/install", {"id": "cave-game"})
        game = client.wait("cave-game", "get")
        self.assertEqual(game["error"], "The download does not hold the program that was tested.")
        self.assertFalse((self.world.home / "installs" / "cave-game").exists())
        self.assertFalse((self.world.games_dir / "itch-cave-game").exists())

    def test_stopping_a_download_leaves_nothing_behind(self) -> None:
        self.world.itch.update(steps=200, pace=0.02)
        self.world.write()
        client = self.signed_in()
        client.post("/api/install", {"id": "cave-game"})
        end = time.monotonic() + 5
        while client.game("cave-game")["step"] != "Downloading" and time.monotonic() < end:
            time.sleep(0.01)
        self.assertEqual(client.post("/api/cancel", {"id": "cave-game"})[0], 200)
        game = client.wait("cave-game", "get")
        self.assertEqual(game["error"], "", "stopping is not shown as a failure")
        self.assertFalse((self.world.home / "installs" / "cave-game").exists())
        self.assertFalse((self.world.games_dir / "itch-cave-game").exists())
        # And it can be installed afterwards.
        self.world.itch.update(steps=2, pace=0.01)
        self.world.write()
        client.post("/api/install", {"id": "cave-game"})
        client.wait("cave-game", "installed")

    def test_a_second_game_waits_its_turn_and_can_be_dropped_from_the_queue(self) -> None:
        self.world.add_runtime("emu-1", {"exec": "{runtime}/emu"})
        self.world.itch.update(steps=60, pace=0.02)
        self.world.write()
        client = self.signed_in()
        client.post("/api/install", {"id": "cave-game"})
        client.post("/api/install", {"id": "old-game"})
        self.assertEqual(client.game("old-game")["state"], "queued")
        self.assertEqual(client.post("/api/cancel", {"id": "old-game"})[0], 200)
        self.assertEqual(client.game("old-game")["state"], "get")
        client.wait("cave-game", "installed")
        self.assertEqual(client.game("old-game")["state"], "get")

    def test_the_sign_in_and_the_installed_games_outlast_a_restart(self) -> None:
        client = self.signed_in()
        client.post("/api/install", {"id": "cave-game"})
        client.wait("cave-game", "installed")
        self.world.shut()

        client = self.world.open()
        state = client.state()
        self.assertEqual(state["account"], {"name": "Tess Ter"})
        self.assertFalse(state["offline"])
        self.assertEqual(client.game("cave-game")["state"], "installed")
        self.assertEqual(client.post("/api/remove", {"id": "cave-game"})[0], 200)
        client.wait("cave-game", "get")

    def test_a_menu_entry_lost_while_installed_is_written_again(self) -> None:
        client = self.signed_in()
        client.post("/api/install", {"id": "cave-game"})
        client.wait("cave-game", "installed")
        self.world.shut()
        shutil.rmtree(self.world.games_dir / "itch-cave-game")

        client = self.world.open()
        self.assertEqual(client.game("cave-game")["state"], "installed")
        self.assertTrue((self.world.games_dir / "itch-cave-game" / "run.sh").is_file())

    def test_a_menu_entry_whose_files_are_gone_is_cleared_away(self) -> None:
        client = self.signed_in()
        client.post("/api/install", {"id": "cave-game"})
        client.wait("cave-game", "installed")
        self.world.shut()
        (self.world.home / "butler.db").unlink()  # butler has forgotten everything

        client = self.world.open()
        self.assertEqual(client.game("cave-game")["state"], "get")
        self.assertFalse((self.world.games_dir / "itch-cave-game").exists())

    def test_a_game_dropped_from_the_index_can_still_be_removed(self) -> None:
        client = self.signed_in()
        client.post("/api/install", {"id": "cave-game"})
        client.wait("cave-game", "installed")
        self.world.shut()
        self.world.games = self.world.games[1:]
        self.world.write()

        client = self.world.open()
        retired = client.game("cave-game")
        self.assertEqual((retired["state"], retired["title"]), ("installed", "Cave Game"))
        self.assertEqual(client.post("/api/install", {"id": "cave-game"})[0], 400)
        client.post("/api/remove", {"id": "cave-game"})
        end = time.monotonic() + 5
        while any(g["id"] == "cave-game" for g in client.state()["games"]) and time.monotonic() < end:
            time.sleep(0.02)
        self.assertEqual([g["id"] for g in client.state()["games"]], ["old-game"])
        self.assertFalse((self.world.games_dir / "itch-cave-game").exists())

    def test_the_accounts_own_games_are_listed_once_signed_in(self) -> None:
        tess = {"id": 7, "username": "tess", "displayName": "Tess Ter"}
        someone = {"id": 8, "username": "someone"}
        # As the real butler sends them, with no maker ("user"): the store reads them from
        # each page's address.
        self.world.itch["owned"] = [
            {"id": 555, "title": "zebra run", "user": someone, "classification": "game",
             "platforms": {"windows": "all"}, "coverUrl": "https://img.itch.zone/zebra.png",
             "url": "http://zebra.itch.io/zebra-run"},
            {"id": 101, "title": "Cave Game", "user": someone, "classification": "game",
             "platforms": {"linux": "all", "windows": "all"}, "url": "https://someone.itch.io/cave-game"},
            {"id": 556, "title": "Apple Quest", "user": tess, "classification": "game", "type": "html",
             "platforms": {}, "url": "https://tess.itch.io/apple-quest", "coverUrl": "javascript:alert(1)"},
            {"id": 557, "title": "Tunes", "user": someone, "classification": "soundtrack",
             "url": "https://someone.itch.io/tunes"},
            {"id": 555, "title": "zebra run", "user": someone},  # a second key for one game
        ]
        self.world.write()
        client = self.world.open()
        self.assertIsNone(client.state()["owned"])
        self.assertEqual(client.owned(), {"rev": 0, "asking": False, "note": "", "games": [], "others": 0})

        self.assertEqual(client.post("/api/signin", {"key": "good-key"})[0], 200)
        state = client.wait_owned()
        self.assertEqual((state["owned"], state["ownedNote"]), (3, ""))
        owned = client.owned()
        self.assertFalse(owned["asking"])
        self.assertEqual(owned["rev"], state["ownedRev"])
        # The tested one first, marked with its entry; then the rest by title, any case.
        # Tunes, a soundtrack, is not a game: left out, and counted.
        self.assertEqual([(g["title"], g["listed"]) for g in owned["games"]],
                         [("Cave Game", "cave-game"), ("Apple Quest", ""), ("zebra run", "")])
        self.assertEqual(owned["others"], 1)
        cave, apple, zebra = owned["games"]
        self.assertEqual((cave["for"], cave["page"], cave["author"]),
                         (["Windows", "Linux"], "https://someone.itch.io/cave-game", "someone"))
        self.assertEqual((apple["for"], apple["browser"], apple["author"]), ([], True, "tess"))
        # Only https reaches the page; the maker is read from the address either way.
        self.assertEqual((apple["cover"], zebra["page"], zebra["author"]), ("", "", "zebra"))
        self.assertFalse(cave["browser"])
        self.assertEqual((zebra["for"], zebra["cover"]), (["Windows"], "https://img.itch.zone/zebra.png"))
        self.assertIn("your games: 3 owned, 0 more from 0 collections, 1 other things left out", self.world.logged)
        self.assertTrue(all(g["owned"] and g["collections"] == [] for g in owned["games"]))

        # Asked again when the store opens signed in from before.
        self.world.shut()
        client = self.world.open()
        self.assertEqual(client.wait_owned()["owned"], 3)
        # Signing out forgets them.
        self.assertEqual(client.post("/api/signout")[0], 200)
        self.assertIsNone(client.state()["owned"])
        self.assertEqual((client.owned()["games"], client.owned()["asking"], client.owned()["others"]), ([], False, 0))

    def test_the_games_in_the_accounts_collections_are_listed_too(self) -> None:
        # A free game kept in a collection, never claimed, is not owned: the collection
        # is where it is found. Each game once, with every collection it is in.
        owned = {"id": 1, "title": "Bought", "classification": "game", "url": "https://a.itch.io/bought"}
        free = {"id": 2, "title": "Free one", "classification": "game", "url": "https://b.itch.io/free-one",
                "platforms": {"linux": "all"}}
        self.world.itch["owned"] = [owned]
        self.world.itch["collections"] = [
            {"id": 31, "title": "Free finds", "games": [
                free, owned, {"id": 3, "title": "Tiles", "classification": "assets"},
                {"id": 4, "title": "More", "classification": "game"},
                {"id": 101, "title": "Cave Game", "classification": "game"}]},
            {"id": 32, "title": "", "games": [free]},
        ]
        self.world.write()
        client = self.signed_in()
        self.assertEqual(client.wait_owned()["owned"], 4)
        got = {g["title"]: (g["owned"], g["collections"], g["listed"]) for g in client.owned()["games"]}
        self.assertEqual(got, {
            "Bought": (True, ["Free finds"], ""),
            "Free one": (False, ["Free finds", "Collection"], ""),  # a collection with no title
            "More": (False, ["Free finds"], ""),
            "Cave Game": (False, ["Free finds"], "cave-game"),  # tested, so first
        })
        self.assertEqual(client.owned()["games"][0]["title"], "Cave Game")
        self.assertEqual(client.owned()["others"], 1)
        self.assertIn("your games: 1 owned, 3 more from 2 collections, 1 other things left out", self.world.logged)

    def test_sections_and_what_each_shelf_holds(self) -> None:
        self.with_hardware("Raspberry Pi 4 Model B:1")
        self.world.games[0]["tested_on"] = [{"board": "Raspberry Pi 4 Model B", "memory": 1, "os": "Pi OS",
                                             "date": "2026-11-20", "result": "It ran."}]
        self.an_untested_game()  # Mushroom Oasis, bought
        self.world.itch["owned"].append({"id": 101, "title": "Cave Game", "classification": "game",
                                         "url": "https://someone.itch.io/cave-game"})  # tested, and bought
        self.world.itch["collections"] = [
            {"id": 31, "title": "Free finds", "games": [
                {"id": 2, "title": "Free one", "classification": "game", "platforms": {"linux": "all"},
                 "url": "https://b.itch.io/free-one"},
                {"id": 3, "title": "Paid one", "classification": "game", "platforms": {"linux": "all"},
                 "minPrice": 300, "url": "https://b.itch.io/paid-one"}]},
            {"id": 32, "title": "Only tiles", "games": [{"id": 4, "title": "Tiles", "classification": "assets"}]},
        ]
        self.world.write()
        client = self.world.open()
        self.assertEqual(client.state()["sections"], [{"id": "certified", "title": "Certified"}])
        self.assertEqual(client.post("/api/signin", {"key": "good-key"})[0], 200)
        client.wait_owned()
        state = client.state()
        # A collection of nothing but asset packs is no section.
        self.assertEqual([s["title"] for s in state["sections"]], ["Certified", "Purchased", "Free finds"])
        self.assertEqual(state["section"], "certified")

        def shelf(section: str) -> list:
            with urllib.request.urlopen(f"{client.base}/api/shelf?section={section}", timeout=5) as answer:
                return json.loads(answer.read())["rows"]

        certified = {r["key"]: (r["state"], r["badge"]["label"]) for r in shelf("certified")}
        self.assertEqual(certified, {"cave-game": ("get", "Certified"), "old-game": ("blocked", "Unknown")})
        bought = {r["title"]: (r["key"], r["state"], r["badge"]["label"]) for r in shelf("purchased")}
        self.assertEqual(bought, {"Cave Game": ("cave-game", "get", "Certified"),  # its index entry, tested
                                  "Mushroom Oasis": ("itch-701", "get", "Not tested")})
        found = {r["title"]: (r["state"], r["why"][:20]) for r in shelf("c31")}
        self.assertEqual(found, {"Free one": ("get", ""), "Paid one": ("buy", "It is in your collec")})
        self.assertEqual(shelf("nonsense")[0]["key"], "cave-game", "an unknown section is the first")
        # A phone moves the TV to a section; one that is not there is refused.
        self.assertEqual(client.post("/api/section", {"section": "c31"})[0], 200)
        self.assertEqual(client.state()["section"], "c31")
        self.assertEqual(client.post("/api/section", {"section": "c99"})[0], 400)
        # Installing from a shelf: the row becomes the store's game, with its progress.
        self.assertEqual(client.post("/api/install", {"itch": 701})[0], 200)
        client.wait("mushroom-oasis", "installed")
        row = next(r for r in shelf("purchased") if r["itch"] == 701)
        self.assertEqual((row["key"], row["id"], row["state"], row["badge"]["level"]),
                         ("mushroom-oasis", "mushroom-oasis", "installed", "untested"))
        self.assertNotIn("mushroom-oasis", [r["key"] for r in shelf("certified")])
        # Signed out: back to the one section.
        self.assertEqual(client.post("/api/signout")[0], 200)
        self.assertEqual((client.state()["section"], len(client.state()["sections"])), ("certified", 1))

    def test_the_certified_games_narrowed_to_free_or_paid(self) -> None:
        self.world.games[0]["free"] = True
        self.world.games[1]["free"] = False
        self.world.write()
        client = self.signed_in()

        def shelf(choice: str) -> list:
            with urllib.request.urlopen(f"{client.base}/api/shelf?section=certified&filter={choice}", timeout=5) as answer:
                found = json.loads(answer.read())
            self.assertEqual(found["filter"], choice if choice in ("all", "free", "paid") else "all")
            return [(r["key"], r["free"]) for r in found["rows"]]

        self.assertEqual(shelf("all"), [("cave-game", True), ("old-game", False)])
        self.assertEqual(shelf("free"), [("cave-game", True)])
        self.assertEqual(shelf("paid"), [("old-game", False)])
        self.assertEqual(shelf("cheap"), [("cave-game", True), ("old-game", False)], "anything else is all")
        # A phone narrows it: the TV is told, and keeps the section.
        self.assertEqual(client.state()["filter"], "all")
        self.assertEqual(client.post("/api/section", {"section": "certified", "filter": "paid"})[0], 200)
        self.assertEqual((client.state()["section"], client.state()["filter"]), ("certified", "paid"))
        self.assertEqual(client.post("/api/section", {"section": "certified", "filter": "cheap"})[0], 400)
        # An entry that does not say is shown only among all of them.
        del self.world.games[1]["free"]
        self.world.write()
        self.world.shut()
        client = self.world.open()
        self.assertEqual((shelf("all")[1], shelf("paid")), (("old-game", None), []))

    def test_a_phone_that_scans_the_tvs_code_is_trusted(self) -> None:
        state_dir = self.world.root / "console-state"
        was = os.environ.get("CONSOLE_STATE_DIR")
        os.environ["CONSOLE_STATE_DIR"] = str(state_dir)
        self.addCleanup(lambda: os.environ.pop("CONSOLE_STATE_DIR") if was is None
                        else os.environ.__setitem__("CONSOLE_STATE_DIR", was))
        client = self.world.open()  # the TV's screen is on this machine
        with urllib.request.urlopen(client.base + "/api/pairing", timeout=5) as answer:
            secret = json.loads(answer.read())["pair"]
        self.assertEqual(secret, client.hub.pairing)
        phone = "ab" * 12
        self.assertFalse(web.trusted_phone(phone))
        self.assertEqual(client.post("/api/pair", {"pair": "0" * 16}, token=phone)[0], 400, "a wrong secret")
        self.assertEqual(client.post("/api/pair", {"pair": secret}, token=phone), (200, {"ok": True}))
        self.assertTrue(web.trusted_phone(phone), "in phones.json, which the menu reads too")
        # The code changes once used: a picture of the TV pairs no one else.
        self.assertNotEqual(client.hub.pairing, secret)
        status, answer = client.post("/api/pair", {"pair": secret}, token="cd" * 12)
        self.assertEqual((status, answer["error"]), (400, "That code has been used. Scan the one on the TV now."))
        self.assertFalse(web.trusted_phone("cd" * 12))
        # Phones already trusted stay so.
        other = "ef" * 12
        self.assertEqual(client.post("/api/pair", {"pair": client.hub.pairing}, token=other)[0], 200)
        self.assertEqual(json.loads((state_dir / "phones.json").read_text())["trusted"], [phone, other])
        self.world.shut()
        # A phone asking for the secret is told nothing.
        client = self.world.open(phones=[])
        with self.assertRaises(urllib.error.HTTPError) as refused:
            urllib.request.urlopen(client.base + "/api/pairing", timeout=5)
        self.assertEqual(refused.exception.code, 404)

    def test_the_accounts_own_games_show_when_its_collections_cannot_be_read(self) -> None:
        self.world.itch["owned"] = [{"id": 1, "title": "Bought", "classification": "game"}]
        self.world.itch["collections_fail"] = True
        self.world.write()
        client = self.signed_in()
        state = client.wait_owned()
        self.assertEqual((state["owned"], state["ownedNote"]), (1, "Could not ask itch.io for your collections just now."))

    def with_hardware(self, words: str) -> None:
        """This console, as STORE_HARDWARE says it, for the tests that follow."""
        was = os.environ.get("STORE_HARDWARE")
        os.environ["STORE_HARDWARE"] = words
        self.addCleanup(lambda: os.environ.pop("STORE_HARDWARE") if was is None
                        else os.environ.__setitem__("STORE_HARDWARE", was))

    def an_untested_game(self) -> None:
        """Mushroom Oasis on the account, not in the index: a Linux build for x86-64 in a
        folder of its own, beside a Windows one and a soundtrack."""
        self.world.add_runtime("box64-0.4.4", {"exec": "{runtime}/box64", "env": {"BOX64_LOG": "0"}})
        self.world.itch["games"]["701"] = {
            "game": {"id": 701, "title": "Mushroom Oasis", "url": "https://deer.itch.io/mushroom-oasis",
                     "classification": "game", "platforms": {"linux": "all", "windows": "all"}},
            "uploads": [
                {"id": 71, "filename": "mushroom-windows.zip", "size": 500, "type": "default",
                 "platforms": {"windows": "all"}},
                {"id": 72, "filename": "mushroom-linux.zip", "size": 800, "type": "default",
                 "platforms": {"linux": "all"}},
                {"id": 73, "filename": "mushroom-music.zip", "size": 90, "type": "soundtrack", "platforms": {}},
            ],
            "files": {"72": {
                "MushroomOasis/MushroomOasis.x86_64": elf(0x3E),
                "MushroomOasis/UnityCrashHandler64": elf(0x3E),
                "MushroomOasis/MushroomOasis_Data/Plugins/libsteam.so": elf(0x3E),
                "MushroomOasis/README.txt": "Have fun",
            }},
        }
        self.world.itch["owned"] = [dict(self.world.itch["games"]["701"]["game"], shortText="Grow a garden.")]
        self.world.write()

    def test_a_game_nobody_tested_installs_from_the_accounts_games(self) -> None:
        self.with_hardware("Raspberry Pi 4 Model B:4")
        self.an_untested_game()
        client = self.signed_in()
        client.wait_owned()
        row = client.owned()["games"][0]
        self.assertEqual((row["title"], row["can"], row["fit"]["level"]), ("Mushroom Oasis", "install", "untested"))
        self.assertEqual(client.post("/api/install", {"itch": 701}), (200, {"ok": True}))
        game = client.wait("mushroom-oasis", "installed")
        self.assertEqual((game["untested"], game["itch"], game["fit"]["level"], game["update"]),
                         (True, 701, "untested", False))
        # In the menu: played with phones as game controllers, the x86 program through Box64.
        listing = self.entry("mushroom-oasis")
        self.assertEqual(listing["input"], ["pad"])
        self.assertNotIn("keys", listing)
        self.assertEqual({k: listing["store"][k] for k in ("untested", "itch", "file", "program", "built")},
                         {"untested": True, "itch": 701, "file": "mushroom-linux.zip",
                          "program": "MushroomOasis/MushroomOasis.x86_64", "built": "x86_64"})
        script = (self.world.games_dir / "itch-mushroom-oasis" / "run.sh").read_text()
        self.assertIn("box64-0.4.4/box64 ./MushroomOasis.x86_64", script)
        self.assertIn("export BOX64_LD_LIBRARY_PATH=", script)
        self.assertIn("mushroom-oasis: not tested; starts MushroomOasis/MushroomOasis.x86_64 (x86_64) "
                      "through box64-0.4.4", self.world.logged)
        # The store opens again: still installed, still not tested, its row says so.
        self.world.shut()
        client = self.world.open()
        game = client.wait("mushroom-oasis", "installed")
        self.assertTrue(game["untested"])
        client.wait_owned()
        # Removed: gone from the menu and from the store's games, back to a row.
        self.assertEqual(client.post("/api/remove", {"id": "mushroom-oasis"})[0], 200)
        end = time.monotonic() + 10
        while any(g["id"] == "mushroom-oasis" for g in client.state()["games"]) and time.monotonic() < end:
            time.sleep(0.02)
        self.assertFalse((self.world.games_dir / "itch-mushroom-oasis").exists())
        self.assertEqual(self.world.caves(701), [])
        self.assertEqual(client.owned()["games"][0]["can"], "install")

    def test_a_game_portmaster_has_ported_is_played_with_its_keys(self) -> None:
        self.an_untested_game()
        keys = {"dup": "up", "ddown": "down", "dleft": "left", "dright": "right", "a": "z", "start": "enter"}
        maps = self.world.root / "portmaster-keys.json"
        maps.write_text(json.dumps({"games": {"deer.itch.io/mushroom-oasis": {
            "title": "Mushroom Oasis", "port": "mushroomoasis", "keys": dict(keys, l2="q")}}}))
        client = self.signed_in(keymaps=maps)
        client.wait_owned()
        self.assertEqual(client.post("/api/install", {"itch": 701}), (200, {"ok": True}))
        client.wait("mushroom-oasis", "installed")
        # Phones' gamepads press its keys (no L2 on a phone), and the menu says whose they are.
        listing = self.entry("mushroom-oasis")
        self.assertEqual((listing["keys"], listing["input"], listing["info"], listing["store"]["keyed"]),
                         (keys, ["pad"], store_module.UNTESTED_KEYED, True))
        self.assertTrue(any(line.startswith("mushroom-oasis: not tested;") and line.endswith("; PortMaster's keys")
                            for line in self.world.logged), self.world.logged)
        # Opened again, it still says so.
        self.world.shut()
        client = self.world.open(keymaps=maps)
        self.assertEqual(client.wait("mushroom-oasis", "installed")["controls"], store_module.UNTESTED_KEYED)

    def test_a_download_is_tried_again_when_the_network_fails(self) -> None:
        import store as store_module
        was = store_module.NETWORK_WAIT
        store_module.NETWORK_WAIT = 0.01
        self.addCleanup(setattr, store_module, "NETWORK_WAIT", was)
        self.world.itch["queue_fails"] = 2  # the third try gets through
        self.world.write()
        client = self.signed_in()
        self.assertEqual(client.post("/api/install", {"id": "cave-game"})[0], 200)
        client.wait("cave-game", "installed")
        tries = [line for line in self.world.logged if "trying again" in line]
        self.assertEqual(len(tries), 2, tries)
        self.assertIn("Install.Queue: There is no Internet connection (try 1 of 3)", tries[0])

    def test_a_download_the_network_never_lets_through_says_so(self) -> None:
        import store as store_module
        was = store_module.NETWORK_WAIT
        store_module.NETWORK_WAIT = 0.01
        self.addCleanup(setattr, store_module, "NETWORK_WAIT", was)
        self.world.itch["queue_fails"] = 99
        self.world.write()
        client = self.signed_in()
        self.assertEqual(client.post("/api/install", {"id": "cave-game"})[0], 200)
        end = time.monotonic() + 10
        while not client.game("cave-game")["error"] and time.monotonic() < end:
            time.sleep(0.02)
        game = client.game("cave-game")
        self.assertEqual((game["state"], game["error"]), ("get", "It did not work: There is no Internet connection"))
        self.assertTrue(any("install cave-game: Install.Queue: " in line for line in self.world.logged))

    def test_an_untested_download_with_nothing_to_start_is_taken_off(self) -> None:
        self.an_untested_game()
        self.world.itch["games"]["701"]["files"]["72"] = {"Mushroom/README.txt": "x", "Mushroom/data.pck": "y"}
        self.world.write()
        client = self.signed_in()
        client.wait_owned()
        self.assertEqual(client.post("/api/install", {"itch": 701})[0], 200)
        end = time.monotonic() + 10
        while client.game("mushroom-oasis")["state"] != "get" and time.monotonic() < end:
            time.sleep(0.02)
        game = client.game("mushroom-oasis")
        self.assertEqual(game["error"], "The download holds no program this console can start.")
        self.assertEqual(self.world.caves(701), [], "nothing half-installed is left")
        self.assertFalse((self.world.games_dir / "itch-mushroom-oasis").exists())

    def test_what_cannot_be_installed_says_why(self) -> None:
        self.world.itch["owned"] = [
            {"id": 801, "title": "Windows Only", "classification": "game", "platforms": {"windows": "all"},
             "url": "https://a.itch.io/windows-only"},
            {"id": 802, "title": "Browser Only", "classification": "game", "type": "html", "platforms": {},
             "url": "https://a.itch.io/browser-only"},
        ]
        self.world.itch["collections"] = [{"id": 1, "title": "Wish list", "games": [
            {"id": 803, "title": "Paid One", "classification": "game", "platforms": {"linux": "all"},
             "minPrice": 500, "url": "https://a.itch.io/paid-one"},
            {"id": 804, "title": "Free One", "classification": "game", "platforms": {"linux": "all"},
             "minPrice": 0, "url": "https://a.itch.io/free-one"}]}]
        self.world.write()
        client = self.signed_in()
        client.wait_owned()
        rows = {g["title"]: (g["can"], g["why"]) for g in client.owned()["games"]}
        self.assertEqual(rows["Windows Only"][0], "no")
        self.assertIn("no download for Linux", rows["Windows Only"][1])
        self.assertEqual(rows["Browser Only"], ("no", "It plays in a web browser, which this console does not have."))
        self.assertEqual(rows["Paid One"][0], "buy")
        self.assertEqual(rows["Free One"], ("install", ""), "free, so it downloads without being bought")
        status, answer = client.post("/api/install", {"itch": 803})
        self.assertEqual(status, 400)
        self.assertIn("buy it on itch.io", answer["error"])
        self.assertEqual(client.post("/api/install", {"itch": 999})[1]["error"],
                         "That game is not on your itch.io account.")
        self.assertEqual([g["id"] for g in client.state()["games"]], ["cave-game", "old-game"], "nothing was added")

    def test_each_game_says_how_its_tests_bear_on_this_console(self) -> None:
        self.world.games[0]["tested_on"] = [{"board": "Raspberry Pi 4 Model B", "memory": 1, "os": "Pi OS",
                                             "date": "2026-11-20", "result": "It ran."}]
        self.world.write()
        for console, level, words in (("Raspberry Pi 4 Model B:4", "certified", "a Raspberry Pi 4 Model B with 4 GB"),
                                      ("Raspberry Pi 5:4", "likely", "a Raspberry Pi 5 with 4 GB"),
                                      ("Raspberry Pi 4 Model B:0.5", "unknown", "a Raspberry Pi 4 Model B with 512 MB"),
                                      ("none", "unknown", "")):
            self.with_hardware(console)
            client = self.world.open()
            state = client.state()
            self.assertEqual((client.game("cave-game")["fit"]["level"], state["hardware"]), (level, words), console)
            self.world.shut()

    def test_a_game_bought_meanwhile_shows_when_a_phone_asks_again(self) -> None:
        self.world.itch["owned"] = [{"id": 555, "title": "zebra run", "url": "https://z.itch.io/zebra-run"}]
        self.world.write()
        client = self.signed_in()
        self.assertEqual(client.wait_owned()["owned"], 1)
        # Bought on itch.io since: not seen until asked again, and asking is held to
        # once every OWNED_AGAIN seconds, whoever asks.
        self.world.itch["owned"].append({"id": 556, "title": "Irena", "url": "https://maker.itch.io/irena"})
        self.world.write()
        import store as store_module
        self.assertEqual(client.post("/api/owned/again"), (200, {"ok": True, "asking": False}), "asked too lately")
        client.store._owned_asked -= store_module.OWNED_AGAIN
        self.assertEqual(client.post("/api/owned/again"), (200, {"ok": True, "asking": True}))
        end = time.monotonic() + 10
        while client.state()["owned"] != 2 and time.monotonic() < end:
            time.sleep(0.02)
        owned = client.owned()
        self.assertEqual(([g["title"] for g in owned["games"]], owned["asking"]), (["Irena", "zebra run"], False))
        # Asked again and itch.io out of reach: the list is kept, and the page told.
        self.world.itch["owned_fails"] = True
        self.world.write()
        client.store._owned_asked -= store_module.OWNED_AGAIN
        rev = client.state()["ownedRev"]
        self.assertTrue(client.post("/api/owned/again")[1]["asking"])
        while (client.state()["ownedRev"] < rev + 2 or client.owned()["asking"]) and time.monotonic() < end:
            time.sleep(0.02)
        self.assertEqual(client.state()["owned"], 2)
        self.assertEqual(client.owned()["note"], "Could not ask itch.io again just now.")

    def test_the_accounts_own_games_when_itch_cannot_send_them(self) -> None:
        self.world.itch["owned_fails"] = True
        self.world.write()
        client = self.signed_in()
        state = client.wait_owned()
        self.assertEqual(state["owned"], 0)  # not still asking: the page says why there are none
        self.assertEqual(state["ownedNote"], "Could not ask itch.io for your games just now.")
        self.assertFalse(client.owned()["asking"])
        self.assertTrue(any(line.startswith("your games: ") and "no such host" in line for line in self.world.logged))
        self.assertEqual(client.game("cave-game")["state"], "get", "the tested list is unaffected")

    def test_signing_out_forgets_the_account(self) -> None:
        client = self.signed_in()
        self.assertEqual(client.post("/api/signout")[0], 200)
        self.assertIsNone(client.state()["account"])
        self.world.shut()
        self.assertIsNone(self.world.open().state()["account"])

    def test_with_an_app_id_sign_in_is_a_code_from_itch(self) -> None:
        client = self.world.open(client_id="app-123")
        self.assertEqual(client.state()["signin"], "code")
        self.assertEqual(client.post("/api/signin", {"code": "good-code"})[0], 400, "no page was opened yet")
        status, answer = client.post("/api/signin/start")
        self.assertEqual(status, 200)
        url = answer["url"]
        self.assertTrue(url.startswith("https://itch.io/user/oauth?"))
        for part in ("client_id=app-123", "scope=itch", "response_type=code", "code_challenge_method=S256",
                     "redirect_uri=urn%3Aietf%3Awg%3Aoauth%3A2.0%3Aoob", "code_challenge=", "state="):
            self.assertIn(part, url)
        self.assertEqual(client.post("/api/signin", {"code": "wrong"}), (400, {"error": "invalid authorization code"}))
        self.assertEqual(client.post("/api/signin", {"code": " good-code "}), (200, {"name": "Tess Ter"}))
        self.assertEqual(client.post("/api/signin", {"key": "good-key"})[0], 400, "a key is not taken here")

    def test_another_sites_page_cannot_press_the_buttons(self) -> None:
        client = self.signed_in()
        for kind in ("text/plain", "application/x-www-form-urlencoded", ""):
            self.assertEqual(client.post("/api/install", {"id": "cave-game"}, kind=kind)[0], 400)
        self.assertEqual(client.game("cave-game")["state"], "get")

    def test_leave_is_how_a_phone_goes_back_to_the_menu(self) -> None:
        client = self.world.open()
        self.assertFalse(client.hub.leave.is_set())
        self.assertEqual(client.post("/api/leave")[0], 200)
        self.assertTrue(client.hub.leave.is_set())

    def test_play_closes_the_store_for_an_installed_game(self) -> None:
        client = self.signed_in()
        self.assertEqual(client.post("/api/play", {"id": "cave-game"})[0], 400, "not installed yet")
        self.assertFalse(client.hub.leave.is_set())
        client.post("/api/install", {"id": "cave-game"})
        client.wait("cave-game", "installed")
        self.assertEqual(client.state()["starting"], "")
        # Any phone may: starting a game changes nothing on the console, as in the menu.
        self.assertEqual(client.post("/api/play", {"id": "cave-game"}), (200, {"title": "Cave Game", "ok": True}))
        self.assertTrue(client.hub.leave.is_set(), "the store closes")
        self.assertEqual(client.hub.starting, {"entry": "itch-cave-game", "title": "Cave Game"},
                         "and names the game's menu entry for the console to start")
        self.assertEqual(client.state()["starting"], "Cave Game", "every screen is told what is starting")

    def test_play_waits_for_an_install_it_would_cut_short(self) -> None:
        self.world.add_runtime("emu-1", {"exec": "{runtime}/emu"})
        client = self.signed_in()
        client.post("/api/install", {"id": "cave-game"})
        client.wait("cave-game", "installed")
        self.world.itch.update(steps=200, pace=0.02)
        self.world.write()
        client.post("/api/install", {"id": "old-game"})
        status, answer = client.post("/api/play", {"id": "cave-game"})
        self.assertEqual(status, 400)
        self.assertIn("Wait for it to finish, or stop it", answer["error"])
        self.assertFalse(client.hub.leave.is_set())
        client.post("/api/cancel", {"id": "old-game"})
        client.wait("old-game", "get")
        self.assertEqual(client.post("/api/play", {"id": "cave-game"})[0], 200)

    def test_play_refuses_a_game_whose_menu_entry_has_gone(self) -> None:
        client = self.signed_in()
        client.post("/api/install", {"id": "cave-game"})
        client.wait("cave-game", "installed")
        (self.world.games_dir / "itch-cave-game" / "game.json").unlink()
        status, answer = client.post("/api/play", {"id": "cave-game"})
        self.assertEqual(status, 400)
        self.assertIn("install it again", answer["error"])
        self.assertIsNone(client.hub.starting)

    # ------------------------------------------------- opened from the menu, on one game

    def at(self, client: Client, source: str = "") -> dict:
        """What a screen is told: the choice of sources, or one source."""
        with urllib.request.urlopen(f"{client.base}/api/state?source={source}", timeout=5) as answer:
            return json.loads(answer.read())

    def test_the_menu_opens_get_games_on_an_installed_games_page(self) -> None:
        client = self.signed_in()
        client.post("/api/install", {"id": "cave-game"})
        client.wait("cave-game", "installed")
        # Wherever the store was left: its certified games narrowed to the paid ones,
        # which Cave Game is not shown among, and another section chosen.
        self.assertEqual(client.post("/api/section", {"section": "certified", "filter": "paid"})[0], 200)
        self.assertEqual(client.post("/api/section", {"section": "purchased"})[0], 200)
        self.assertIsNone(self.at(client)["show"])
        self.assertTrue(client.hub.show(self.world.games_dir / "itch-cave-game"))
        choice = self.at(client)
        self.assertEqual(choice["source"], "itch", "the TV opens on the game's source")
        self.assertEqual(choice["show"], {"source": "itch", "section": "certified", "key": "cave-game", "n": 1})
        state = self.at(client, "itch")
        self.assertEqual((state["section"], state["filter"], state["notice"]), ("certified", "all", ""))
        self.assertEqual(state["show"], choice["show"], "and a phone that comes is sent to it")
        with urllib.request.urlopen(client.base + "/api/shelf?source=itch&section=certified&filter=all", timeout=5) as answer:
            rows = json.loads(answer.read())["rows"]
        self.assertIn("cave-game", [row["key"] for row in rows], "its row is in the section named")
        # Pressing a game's own buttons leaves it there; going elsewhere does not.
        self.assertEqual(client.post("/api/cancel", {"id": "cave-game"})[0], 400)
        self.assertIsNotNone(self.at(client)["show"])
        self.assertEqual(client.post("/api/section", {"section": "purchased"})[0], 200)
        self.assertIsNone(self.at(client)["show"], "a phone that comes now is not sent to it")
        self.assertIsNone(self.at(client, "itch")["show"])

    def test_a_game_with_no_page_in_get_games_is_said_so(self) -> None:
        client = self.signed_in()
        folder = self.world.games_dir / "usb-blocks"
        folder.mkdir()
        (folder / "game.json").write_text(json.dumps({"title": "Blocks", "command": "./blocks"}))
        was = self.at(client)["rev"]
        self.assertFalse(client.hub.show(folder))
        choice = self.at(client)
        self.assertEqual((choice["source"], choice["show"]), ("", None), "the choice of sources, as ever")
        self.assertEqual(choice["notice"], "Get Games has no page for Blocks.")
        self.assertNotEqual(choice["rev"], was, "the screens draw it")
        # A note that names a game of the store's, in a folder that is not the store's.
        (folder / "game.json").write_text(json.dumps({"title": "Blocks", "command": "./blocks",
                                                      "store": {"id": "cave-game"}}))
        self.assertFalse(client.hub.show(folder))
        # One that is not installed, and no folder at all.
        self.assertFalse(client.hub.show(self.world.games_dir / "itch-cave-game"))
        self.assertEqual(self.at(client)["notice"], "Get Games has no page for that game.")
        # Read, once anything is pressed.
        self.assertEqual(client.post("/api/source", {"source": "itch"})[0], 200)
        self.assertEqual(self.at(client)["notice"], "")

    def test_an_accounts_game_with_nobody_signed_in_says_to_sign_in(self) -> None:
        self.an_untested_game()
        client = self.signed_in()
        client.wait_owned()
        client.post("/api/install", {"itch": 701})
        client.wait("mushroom-oasis", "installed")
        self.assertTrue(client.hub.show(self.world.games_dir / "itch-mushroom-oasis"))
        self.assertEqual(self.at(client)["show"]["section"], "purchased")
        self.assertEqual(client.post("/api/signout")[0], 200)
        self.assertFalse(client.hub.show(self.world.games_dir / "itch-mushroom-oasis"))
        state = self.at(client, "itch")
        self.assertEqual(state["source"], "itch", "its source all the same")
        self.assertEqual(state["notice"], "Sign in to itch.io to see Mushroom Oasis here.")

    def test_a_game_from_a_source_that_is_off_says_so(self) -> None:
        from hub import Offer
        client = self.world.open()
        hub = Hub([client.store], log=lambda _m: None, offers=[
            Offer("gog", "GOG", "Your GOG games.", ["Why it is off."], setup=lambda _tell: "no", make=lambda: None)])
        folder = self.world.games_dir / "gog-keen"
        folder.mkdir()
        (folder / "game.json").write_text(json.dumps({"title": "Commander Keen", "command": "sh run.sh",
                                                      "store": {"source": "gog", "id": "keen"}}))
        self.assertFalse(hub.show(folder))
        self.assertEqual(hub.state("")["notice"], "Commander Keen is from GOG, which is off on this console.")
        self.assertEqual(hub.state("")["source"], "")

    def test_a_source_closed_for_children_says_why_and_nothing_turns_it_on(self) -> None:
        """On a console set for children the Internet Archive is closed: listed with its
        reason, and refused to a phone the TV trusts, whose setup never runs."""
        import archive
        import main as store_main
        from hub import Offer
        client = self.world.open()
        ran = []
        closed = store_main.closed_for("archive", True)
        offer = Offer("archive", "Internet Archive", archive.Archive.about, archive.Archive.terms,
                      setup=lambda _tell: ran.append(1) or "", make=lambda: None, closed=closed)
        hub = Hub([client.store], log=lambda _m: None, offers=[offer])
        phones = {"a" * 32}
        server = web.serve(hub, HERE.parent / "pi" / "page" / "index.html", 0, lambda _m: None,
                           trusted=lambda token: token in phones, trust_this_machine=False)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        hub.open(([], "from a test"))
        phone = Client(client.store, server.server_address[1], hub)
        with urllib.request.urlopen(phone.base + "/api/state?source=", timeout=5) as answer:
            listed = json.loads(answer.read())["sources"]
        self.assertEqual([(s["id"], s.get("off", False), s.get("closed")) for s in listed],
                         [("itch", False, None), ("archive", True, closed)])
        self.assertIn("set for children", closed)
        self.assertIn("For children", closed)  # where it is changed
        self.assertEqual(phone.post("/api/turn-on", {"source": "archive"}, token="a" * 32), (400, {"error": closed}))
        self.assertEqual(phone.post("/api/source", {"source": "archive"})[0], 400)
        time.sleep(0.1)
        self.assertEqual(ran, [])
        self.assertTrue(hub.listing()[1]["off"])
        # A game installed from it before: the menu's Store page button says why there is no page.
        folder = self.world.games_dir / "archive-keen"
        folder.mkdir()
        (folder / "game.json").write_text(json.dumps({"title": "Commander Keen", "command": "sh run.sh",
                                                      "store": {"source": "archive", "id": "keen"}}))
        self.assertFalse(hub.show(folder))
        self.assertEqual(hub.state("")["notice"],
                         "Commander Keen is from Internet Archive, which is closed while this console is set for children.")
        # An offer that is only off says nothing of the kind.
        self.assertEqual(Hub([client.store], offers=[Offer("gog", "GOG", "", [], setup=lambda _t: "", make=lambda: None)],
                             log=lambda _m: None).listing()[1]["closed"], "")

    def test_the_menus_answer_about_children_closes_the_internet_archive_alone(self) -> None:
        """main.py reads the menu's children.json: set for children unless it says false,
        and then the Internet Archive is closed, whatever config.json says, and GOG not."""
        import main as store_main
        folder = self.world.root / "console-state"
        folder.mkdir()
        with unittest.mock.patch.dict(os.environ, {"CONSOLE_STATE_DIR": str(folder)}):
            self.assertTrue(store_main.for_children(), "never asked: set for children")
            for text, expected in (('{"children": false}', False), ('{"children": true}', True),
                                   ('{"children": "no"}', True), ('{"children": 0}', True), ("[]", True),
                                   ("nonsense", True), ("", True)):
                (folder / "children.json").write_text(text)
                self.assertEqual(store_main.for_children(), expected, text)
        self.assertEqual(store_main.closed_for("archive", True), store_main.CLOSED_FOR_CHILDREN)
        self.assertEqual(store_main.closed_for("archive", False), "")
        self.assertEqual(store_main.closed_for("gog", True), "")

    def test_the_pages_tv_menu_is_done_by_the_console(self) -> None:
        client = self.world.open()
        self.assertEqual(client.post("/api/tv", {"do": "volume-up"}),
                         (200, {"ok": False, "say": "This console cannot reach the TV."}), "a store with no TV")
        asked = []
        server = web.serve(client.hub, HERE.parent / "pi" / "page" / "index.html", 0, lambda _m: None,
                           trusted=lambda _token: False, trust_this_machine=False,
                           tv=lambda action, arg="": asked.append((action, arg)) or {
                               "ok": True, "say": "Done.", "settings": {"wake_with_phones": arg.endswith("on")},
                               "secret": "not passed on"})
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        phone = Client(client.store, server.server_address[1], client.hub)
        # Any phone may: the TV's volume and power change nothing on the console.
        self.assertEqual(phone.post("/api/tv", {"do": "volume-up"}),
                         (200, {"ok": True, "say": "Done.", "settings": {"wake_with_phones": False}}))
        self.assertEqual(phone.post("/api/tv", {"do": "set", "arg": "wake_with_phones=on"})[1]["settings"],
                         {"wake_with_phones": True})
        self.assertEqual(phone.post("/api/tv", {"do": "reboot"})[0], 400)
        self.assertEqual(phone.post("/api/tv", {})[0], 400)
        self.assertEqual(phone.post("/api/tv", {"do": "set", "arg": 7})[0], 400)
        self.assertEqual(asked, [("volume-up", ""), ("set", "wake_with_phones=on")])

    def test_the_tv_is_reached_through_the_consoles_own_program(self) -> None:
        import main as store_main
        folder = Path(tempfile.mkdtemp(prefix="store-tv-"))
        self.addCleanup(lambda: shutil.rmtree(folder, ignore_errors=True))
        script = folder / "tv_remote.py"
        script.write_text("import json, sys\nprint('cec-ctl says things')\n"
                          "print(json.dumps({'ok': True, 'say': 'did ' + ' '.join(sys.argv[1:])}))\n")
        tv = store_main.tv_through(script, self.fail)
        self.assertEqual(tv("off"), {"ok": True, "say": "did off"})
        self.assertEqual(tv("set", "wake_with_phones=on"), {"ok": True, "say": "did set wake_with_phones=on"})
        self.assertEqual(store_main.tv_through(folder / "none.py", self.fail)("off"),
                         {"ok": False, "say": "This console cannot reach the TV."})
        script.write_text("print('not json')\n")
        logged = []
        self.assertFalse(store_main.tv_through(script, logged.append)("on")["ok"])
        self.assertTrue(logged)

    def test_the_game_to_start_is_handed_on_whole(self) -> None:
        import main as store_main
        folder = Path(tempfile.mkdtemp(prefix="store-runtime-"))
        self.addCleanup(lambda: shutil.rmtree(folder, ignore_errors=True))
        was = store_main.PLAY_NEXT
        store_main.PLAY_NEXT = folder / "console-play-next.json"
        self.addCleanup(lambda: setattr(store_main, "PLAY_NEXT", was))
        store_main.hand_on({"entry": "itch-cave-game", "title": "Cave Game"}, self.fail)
        self.assertEqual(json.loads(store_main.PLAY_NEXT.read_text()), {"id": "itch-cave-game"})
        self.assertEqual([p.name for p in folder.iterdir()], ["console-play-next.json"], "no part left behind")

    def test_the_page_is_served_and_is_not_the_menus_remote(self) -> None:
        client = self.world.open()
        with urllib.request.urlopen(client.base + "/", timeout=5) as answer:
            page = answer.read().decode()
        # The menu's remote opens whatever answers here without these words in it.
        self.assertFalse('name="console-remote"' in page, "a phone would take this page for the menu's remote")
        # And the page opens whatever answers here without its own, once the store has
        # gone: they are in its tag, and nowhere else whole.
        self.assertEqual(page.count('name="console-store"'), 1)
        self.assertIn('<meta name="console-store">', page)
        self.assertTrue("/api/state" in page)
        with urllib.request.urlopen(client.base + "/jersey25.ttf", timeout=5) as answer:
            self.assertEqual(answer.headers["Content-Type"], "font/ttf")

    # ------------------------------------------------------------ room on the card

    def sized(self, cave: int, old: int = 0) -> None:
        """Give Cave Game (and Old Game) a size on itch.io and in the index."""
        self.world.itch["games"]["101"]["uploads"][1]["size"] = cave
        self.world.games[0]["itch"]["size"] = cave
        if old:
            self.world.itch["games"]["202"]["uploads"][0]["size"] = old
            self.world.games[1]["itch"]["size"] = old
        self.world.write()

    def test_both_screens_are_told_the_room_left_on_the_card(self) -> None:
        self.assertEqual(self.world.open(free=1_234_000_000).state()["free"], 1_234_000_000)
        self.world.shut()
        disk = shutil.disk_usage(self.world.home).free
        self.assertAlmostEqual(self.world.open(free=None).state()["free"], disk, delta=50_000_000,
                               msg="without a test's number, it is what the disk has")

    def test_a_full_card_refuses_an_install_before_anything_downloads(self) -> None:
        self.sized(120_000_000)
        client = self.signed_in(free=300_000_000)
        status, answer = client.post("/api/install", {"id": "cave-game"})
        words = "Not enough room: it needs about 360 MB, the card has 300 MB free, and 1 GB must stay free."
        self.assertEqual((status, answer), (400, {"error": words}))
        game = client.game("cave-game")
        self.assertEqual((game["state"], game["error"]), ("get", words), "the card says so too, on both screens")
        self.assertNotIn("Fetch.Game", self.world.calls(), "refused before itch.io was even asked")
        self.assertEqual(list((self.world.home / "installs").iterdir()), [])

    def test_a_nearly_full_card_takes_a_small_game_and_refuses_a_big_one(self) -> None:
        self.world.add_runtime("emu-1", {"exec": "{runtime}/emu"})
        self.sized(120_000_000, old=50_000_000)
        client = self.signed_in(free=1_200_000_000)
        status, answer = client.post("/api/install", {"id": "cave-game"})
        self.assertEqual((status, answer["error"]), (400, "Not enough room: it needs about 360 MB, the card has "
                                                          "1.2 GB free, and 1 GB must stay free."))
        self.assertEqual(client.post("/api/install", {"id": "old-game"})[0], 200, "150 MB leaves 1.05 GB")
        client.wait("old-game", "installed")
        self.assertEqual(client.game("cave-game")["state"], "get")

    def test_the_margin_can_be_set(self) -> None:
        self.sized(120_000_000)
        client = self.signed_in(free=1_200_000_000, keep_free=500_000_000)
        self.assertEqual(client.post("/api/install", {"id": "cave-game"})[0], 200)
        client.wait("cave-game", "installed")

    def test_without_a_size_in_the_index_itchs_own_size_is_checked_before_the_download(self) -> None:
        self.world.itch["games"]["101"]["uploads"][1]["size"] = 120_000_000   # the index says nothing
        self.world.write()
        client = self.signed_in(free=1_200_000_000)
        self.assertEqual(client.post("/api/install", {"id": "cave-game"})[0], 200, "nothing to go on yet")
        game = client.wait("cave-game", "get")
        self.assertEqual(game["error"], "Not enough room: it needs about 360 MB, the card has 1.2 GB free, "
                                        "and 1 GB must stay free.")
        calls = self.world.calls()
        self.assertIn("Fetch.GameUploads", calls)
        self.assertNotIn("Install.Queue", calls, "butler was never told to download it")

    def test_without_a_size_in_the_index_a_game_installs_and_its_real_size_is_logged(self) -> None:
        client = self.signed_in(free=1_200_000_000)
        client.post("/api/install", {"id": "cave-game"})
        client.wait("cave-game", "installed")
        said = [line for line in self.world.logged if line.startswith("cave-game: installed upload")]
        self.assertEqual(len(said), 1)
        # 1200 bytes as itch.io gives it; TheGame (20) and assets/data (50) once unpacked.
        self.assertIn("installed upload 12 cave-linux-arm64.zip: 1200 bytes to download, 70 bytes unpacked", said[0])

    # --------------------------------------------------------------------- updates

    def installed_then_moved(self, free: int = PLENTY, **changes) -> Client:
        """Cave Game installed from its first file, then the index moved to a second one
        and the store started again, as it is each time it is chosen in the menu."""
        client = self.signed_in()
        client.post("/api/install", {"id": "cave-game"})
        client.wait("cave-game", "installed")
        self.world.shut()
        self.world.move_to_version_two(**changes)
        return self.world.open(free=free)

    def test_a_game_whose_index_names_another_file_shows_update(self) -> None:
        client = self.installed_then_moved()
        game = client.game("cave-game")
        self.assertEqual((game["state"], game["update"]), ("installed", True))
        self.assertFalse(client.game("old-game")["update"])
        self.assertEqual(self.entry()["store"]["file"], "cave-linux-arm64.zip", "the menu still has the first")
        # The same name pinned to another of itch.io's numbers is another file as well.
        self.world.shut()
        self.world.games[0]["itch"] = {"game": 101, "file": "cave-linux-arm64.zip", "upload": 14}
        self.world.write()
        self.assertTrue(self.world.open().game("cave-game")["update"])
        self.world.shut()
        self.world.games[0]["itch"] = {"game": 101, "file": "cave-linux-arm64.zip", "upload": 12, "size": 1200}
        self.world.write()
        client = self.world.open()
        self.assertFalse(client.game("cave-game")["update"])
        self.assertEqual(client.post("/api/update", {"id": "cave-game"}),
                         (400, {"error": "That game has no newer version to install."}))

    def test_an_update_installs_the_new_file_and_rewrites_the_menu_entry(self) -> None:
        client = self.installed_then_moved(title="Cave Game Two", description="Now with two caves.",
                                           controls="Keyboard or pad", input=["keyboard", "pad"])
        first = self.started_in()
        self.assertEqual(client.post("/api/update", {"id": "cave-game"})[0], 200)
        game = client.wait("cave-game", "installed")
        self.assertEqual((game["update"], game["error"]), (False, ""))

        listing = self.entry()
        self.assertEqual((listing["title"], listing["description"], listing["info"], listing["input"]),
                         ("Cave Game Two", "Now with two caves.", "Keyboard or pad", ["pad", "keyboard"]))
        self.assertEqual(listing["store"], {"id": "cave-game", "cave": self.world.caves(101)[0]["id"],
                                            "file": "cave-linux-arm64-v2.zip", "upload": 13, "size": 1300})
        self.assertNotEqual(self.started_in(), first)
        self.assertFalse(first.exists(), "the first version was taken off")
        self.assertEqual(len(self.world.caves(101)), 1)
        self.assertEqual(self.play(), "cave two\n")
        # And at the next start it is simply installed.
        self.world.shut()
        game = self.world.open().game("cave-game")
        self.assertEqual((game["state"], game["update"]), ("installed", False))

    def test_saves_and_settings_the_game_wrote_outlast_an_update(self) -> None:
        # The first version comes with a file the second does not, and with first settings.
        self.world.itch["games"]["101"]["files"]["12"]["assets/first-only"] = "old"
        self.world.games[0]["run"]["seed"] = [{"file": "~/.config/CaveGame/settings.ini", "text": "fresh\n"}]
        self.world.write()
        client = self.signed_in()
        client.post("/api/install", {"id": "cave-game"})
        client.wait("cave-game", "installed")
        # What the game wrote: beside its program, over one of its own files, and at home.
        first = self.started_in()
        (first / "saves").mkdir()
        (first / "saves" / "slot1.sav").write_text("level 7")
        (first / "assets" / "data").write_text("changed by the game")
        home_save = self.world.user_home / ".local" / "share" / "CaveGame" / "save.dat"
        home_save.parent.mkdir(parents=True)
        home_save.write_text("gold 300")
        settings = self.world.user_home / ".config" / "CaveGame" / "settings.ini"
        settings.write_text("mine\n")
        self.world.shut()
        self.world.move_to_version_two()

        client = self.world.open()
        client.post("/api/update", {"id": "cave-game"})
        client.wait("cave-game", "installed")
        now = self.started_in()
        self.assertNotEqual(now, first)
        self.assertEqual((now / "saves" / "slot1.sav").read_text(), "level 7")
        self.assertEqual((now / "assets" / "data").read_text(), "y" * 60, "the new version's own file is its own")
        self.assertFalse((now / "assets" / "first-only").exists(), "what the old version came with stays behind")
        self.assertEqual(home_save.read_text(), "gold 300")
        self.assertEqual(settings.read_text(), "mine\n")
        self.assertTrue(any("carried over what the game wrote in its folder: saves/slot1.sav" in line
                            for line in self.world.logged))

    def kept_the_old_version(self, client: Client, listing: dict) -> None:
        game = client.game("cave-game")
        self.assertEqual((game["state"], game["update"]), ("installed", True))
        self.assertEqual(self.entry(), listing, "the menu entry is as it was")
        self.assertEqual(self.play(), "cave\n", "and the old version still plays")
        self.assertEqual(len(self.world.caves(101)), 1)
        left = sorted(p.name for p in (self.world.home / "installs").iterdir() if p.name != "downloads")
        self.assertEqual(left, ["cave-game"], "nothing of the new version is left on the card")

    def test_an_update_that_fails_while_unpacking_leaves_the_old_version_playable(self) -> None:
        client = self.installed_then_moved()
        self.world.itch["broken"] = [13]
        self.world.write()
        listing = self.entry()
        client.post("/api/update", {"id": "cave-game"})
        game = client.wait("cave-game", "installed")
        self.assertEqual(game["error"], "It did not work: unexpected EOF")
        self.kept_the_old_version(client, listing)
        # Once itch.io's file is whole again, the update goes through.
        self.world.itch["broken"] = []
        self.world.write()
        client.post("/api/update", {"id": "cave-game"})
        self.assertFalse(client.wait("cave-game", "installed")["update"])

    def test_an_update_without_the_tested_program_leaves_the_old_version_playable(self) -> None:
        client = self.installed_then_moved()
        self.world.itch["games"]["101"]["files"]["13"] = {"SomethingElse": "x"}
        self.world.write()
        listing = self.entry()
        client.post("/api/update", {"id": "cave-game"})
        game = client.wait("cave-game", "installed")
        self.assertEqual(game["error"], "The download does not hold the program that was tested.")
        self.kept_the_old_version(client, listing)

    def test_stopping_an_update_keeps_the_old_version(self) -> None:
        client = self.installed_then_moved()
        self.world.itch.update(steps=200, pace=0.02)
        self.world.write()
        listing = self.entry()
        client.post("/api/update", {"id": "cave-game"})
        end = time.monotonic() + 5
        while client.game("cave-game")["step"] != "Downloading" and time.monotonic() < end:
            time.sleep(0.01)
        self.assertEqual(client.post("/api/cancel", {"id": "cave-game"})[0], 200)
        self.assertEqual(client.wait("cave-game", "installed")["error"], "")
        self.kept_the_old_version(client, listing)

    def test_an_update_needs_the_room_of_an_install(self) -> None:
        client = self.installed_then_moved(free=300_000_000)
        status, answer = client.post("/api/update", {"id": "cave-game"})
        self.assertEqual((status, answer["error"]), (400, "Not enough room: the card has 300 MB free, "
                                                          "and 1 GB must stay free."))
        game = client.game("cave-game")
        self.assertEqual((game["state"], game["update"]), ("installed", True))

    def test_an_update_unpacked_over_the_old_version_loses_no_files(self) -> None:
        self.world.itch["one_folder"] = True
        client = self.installed_then_moved()
        first = self.started_in()
        client.post("/api/update", {"id": "cave-game"})
        game = client.wait("cave-game", "installed")
        self.assertEqual((game["update"], game["error"]), (False, ""))
        self.assertEqual(self.started_in(), first)
        self.assertEqual(self.play(), "cave two\n")
        self.assertEqual(len(self.world.caves(101)), 2, "the old record is left: taking it off takes the folder")
        self.world.shut()
        client = self.world.open()
        time.sleep(0.5)  # time for a wrong tidy to happen
        self.assertEqual(len(self.world.caves(101)), 2)
        self.assertEqual(self.play(), "cave two\n")

    def test_a_second_install_left_by_an_update_cut_short_is_taken_off(self) -> None:
        client = self.installed_then_moved()
        listing = self.entry()
        # butler installed the new version, but the store stopped before the swap.
        butler = client.store.butler
        upload = self.world.itch["games"]["101"]["uploads"][2]
        queued = butler.call("Install.Queue", {"game": self.world.itch["games"]["101"]["game"], "upload": upload,
                                               "installLocationId": "console", "profileId": 7}, timeout=5)
        butler.call("Install.Perform", {"id": queued["id"], "stagingFolder": queued["stagingFolder"]}, timeout=10)
        self.assertEqual(len(self.world.caves(101)), 2)
        self.world.shut()

        client = self.world.open()
        game = client.game("cave-game")
        self.assertEqual((game["state"], game["update"]), ("installed", True), "the menu's version is kept")
        end = time.monotonic() + 5
        # The stand-in drops its record of an install, then its folder: wait for both.
        while ((len(self.world.caves(101)) > 1 or Path(queued["installFolder"]).exists())
               and time.monotonic() < end):
            time.sleep(0.02)
        self.assertEqual([cave["id"] for cave in self.world.caves(101)], [listing["store"]["cave"]])
        self.assertFalse(Path(queued["installFolder"]).exists())
        self.assertEqual(self.entry(), listing)


class ButlerdTest(unittest.TestCase):
    """The line to the daemon on its own."""

    def setUp(self) -> None:
        self.world = World(self)
        command = daemon_command(str(HERE / "fake_butlerd.py"), str(self.world.home / "butler.db"), "test/0")
        self.butler = Butlerd([sys.executable] + command, log=lambda _m: None)
        self.butler.start()
        self.addCleanup(self.butler.close)

    def test_an_error_carries_itchs_words_when_it_sent_some(self) -> None:
        with self.assertRaises(ButlerError) as caught:
            self.butler.call("Profile.LoginWithAPIKey", {"apiKey": "nope"}, timeout=5)
        self.assertEqual((caught.exception.status, caught.exception.messages), (401, ["invalid key"]))
        with self.assertRaises(ButlerError) as caught:
            self.butler.call("Fetch.Game", {"gameId": 101}, timeout=5)
        self.assertEqual((str(caught.exception), caught.exception.messages), ("No profiles found", []))

    def test_the_daemons_own_question_is_answered_mid_call(self) -> None:
        self.butler.call("Profile.LoginWithAPIKey", {"apiKey": "good-key"}, timeout=5)
        (self.world.home / "installs").mkdir()
        self.butler.call("Install.Locations.Add", {"id": "console", "path": str(self.world.home / "installs")}, timeout=5)
        asked = []

        def answer(method: str, params: dict):
            asked.append((method, [u["filename"] for u in params["uploads"]]))
            return {"index": 1}

        game = self.world.itch["games"]["101"]["game"]
        queued = self.butler.call("Install.Queue", {"game": game, "installLocationId": "console"},
                                  answer=answer, timeout=5)
        self.assertEqual(asked, [("PickUpload", ["cave-windows.zip", "cave-linux-arm64.zip"])])
        self.assertEqual(queued["upload"]["id"], 12)

    def test_a_question_nobody_handles_is_refused_and_does_not_hang(self) -> None:
        self.butler.call("Profile.LoginWithAPIKey", {"apiKey": "good-key"}, timeout=5)
        (self.world.home / "installs").mkdir()
        self.butler.call("Install.Locations.Add", {"id": "console", "path": str(self.world.home / "installs")}, timeout=5)
        game = self.world.itch["games"]["101"]["game"]
        with self.assertRaises(ButlerError) as caught:
            self.butler.call("Install.Queue", {"game": game, "installLocationId": "console"}, timeout=5)
        self.assertIn("refused PickUpload", str(caught.exception))

    def test_calls_fail_at_once_when_the_daemon_has_gone(self) -> None:
        self.butler.process.kill()
        self.butler.process.wait()
        time.sleep(0.2)
        with self.assertRaises(ButlerGone):
            self.butler.call("Version.Get", timeout=5)

    def test_a_missing_program_is_reported_not_raised_as_a_crash(self) -> None:
        with self.assertRaises(ButlerGone):
            Butlerd(["/no/such/butler", "daemon"], log=lambda _m: None).start()


class CatalogueTest(unittest.TestCase):
    def test_the_index_that_ships_is_all_usable(self) -> None:
        problems: list = []
        text = (HERE.parent / "index" / "games.json").read_text()
        games = catalogue.parse(text, problems.append)
        self.assertEqual(problems, [])
        self.assertEqual(len(games), len(json.loads(text)["games"]))
        sonic = next(game for game in games if game["id"] == "sonic-time-twisted")
        self.assertEqual(sonic["run"]["needs"], ["box64-0.4.4", "x11"], "what wraps a game is needed too")
        self.assertTrue(all(game["tested_on"] for game in games), "each says what it was tested on")

    def test_entries_that_could_reach_outside_the_game_are_left_out(self) -> None:
        bad = [
            entry("up-and-out", 1, "a.zip", program="../../bin/sh"),
            entry("rooted", 1, "a.zip", program="/bin/sh"),
            entry("home", 1, "a.zip", program="~/x"),
            entry("newline", 1, "a.zip", program="a\nrm -rf x"),
            entry("env-name", 1, "a.zip", env={"bad name": "x"}),
            entry("env-value", 1, "a.zip", env={"A": "x\ny"}),
            entry("seed-out", 1, "a.zip", seed=[{"file": "~/.ssh/authorized_keys", "text": "x"}]),
            entry("seed-up", 1, "a.zip", seed=[{"file": "~/.config/../.bashrc", "text": "x"}]),
            entry("runtime-name", 1, "a.zip", **{"with": "../x"}),
            entry("file-with-slash", 1, "a/b.zip"),
            dict(entry("no-game-number", 1, "a.zip"), itch={"file": "a.zip"}),
            dict(entry("Bad Id", 1, "a.zip")),
            dict(entry("http-cover", 1, "a.zip"), cover="http://example.com/x.png"),
            dict(entry("odd-input", 1, "a.zip"), input=["keyboard", "joystick"]),
            dict(entry("input-not-a-list", 1, "a.zip"), input="pad"),
        ]
        problems: list = []
        text = json.dumps({"format": 1, "games": bad + [entry("fine", 1, "a.zip")]})
        self.assertEqual([g["id"] for g in catalogue.parse(text, problems.append)], ["fine"])
        self.assertEqual(len(problems), len(bad))

    def test_the_index_that_ships_says_how_each_game_is_played(self) -> None:
        for game in json.loads((HERE.parent / "index" / "games.json").read_text())["games"]:
            if "archive" in game:
                continue  # played as the Internet Archive source plays every game (archive.py)
            self.assertIsInstance(game.get("input"), list, game["id"])
            self.assertTrue(set(game["input"]) <= set(catalogue.INPUTS), game["id"])

    def test_how_a_game_is_played_is_kept_in_one_order_and_may_be_left_out(self) -> None:
        said = dict(entry("said", 1, "a.zip"), input=["keyboard", "pad", "pad"])
        self.assertEqual(catalogue.checked(said)["input"], ["pad", "keyboard"])
        silent = entry("silent", 1, "a.zip")
        del silent["input"]
        self.assertEqual(catalogue.checked(silent)["input"], [])

    def test_the_phone_keys_are_checked_on_both_sides(self) -> None:
        bad = [
            entry("home-button", 1, "a.zip", keys={"home": "esc"}),    # Home is the console's
            entry("stick-button", 1, "a.zip", keys={"l3": "a"}),       # not on the phone's page
            entry("no-such-key", 1, "a.zip", keys={"a": "f1"}),
            entry("upper-case", 1, "a.zip", keys={"a": "Z"}),
            entry("two-keys", 1, "a.zip", keys={"a": "z x"}),
            entry("not-text", 1, "a.zip", keys={"a": 44}),
            entry("not-a-map", 1, "a.zip", keys=[["a", "z"]]),
        ]
        good = {"a": "z", "b": "x", "x": "d", "y": "5", "lb": "shift", "rb": "ctrl", "select": "tab",
                "start": "enter", "dup": "up", "ddown": "down", "dleft": "left", "dright": "right"}
        problems: list = []
        text = json.dumps({"format": 1, "games": bad + [entry("fine", 1, "a.zip", keys=good)]})
        games = catalogue.parse(text, problems.append)
        self.assertEqual([g["id"] for g in games], ["fine"])
        self.assertEqual(games[0]["run"]["keys"], good)
        self.assertEqual(len(problems), len(bad))
        self.assertTrue(all("run.keys" in problem for problem in problems), problems)
        self.assertEqual(catalogue.checked(entry("none", 1, "a.zip"))["run"]["keys"], {})

    def test_the_index_that_ships_says_where_a_phone_plays_a_game(self) -> None:
        games = catalogue.parse((HERE.parent / "index" / "games.json").read_text(), print)
        # A game for the camera has no "run": it starts as its own game.json says. Nor has
        # a game from the Internet Archive: its source starts it.
        games = [game for game in games if "motion" not in game and "archive" not in game]
        self.assertEqual({g["id"] for g in games if g["run"]["keys"]},
                         {"spelunky-classic-hd", "sonic-time-twisted", "freedoom-phase-1", "freedoom-phase-2",
                          "simons-quest-revamped"})
        for game in games:
            if game["run"]["keys"]:
                # Its card, its TV note and its menu line are this line.
                self.assertTrue(game["controls"].startswith("Phone: "), game["id"])

    def test_a_newer_format_is_not_guessed_at(self) -> None:
        with self.assertRaises(ValueError):
            catalogue.parse(json.dumps({"format": 2, "games": []}), print)

    def test_values_in_the_start_script_are_quoted(self) -> None:
        game = catalogue.checked(entry("quote-me", 1, "a.zip", program="My Game $(id)",
                                       env={"WORDS": "two words; $HOME `x`"}))
        text = entries.script(game, Path("/games/My Folder/My Game $(id)"), Path("/rt"), Path("/logs"))
        self.assertIn("cd '/games/My Folder' || exit 1", text)
        self.assertIn("export WORDS='two words; $HOME `x`'", text)
        self.assertIn("exec ./'My Game $(id)' >/logs/quote-me.log 2>&1", text)

    def test_a_fetched_index_is_kept_for_when_the_address_is_down(self) -> None:
        import http.server
        import threading
        body = json.dumps({"format": 1, "games": [entry("fetched", 1, "a.zip")]}).encode()

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_a) -> None:
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        address = f"http://127.0.0.1:{server.server_address[1]}/games.json"
        with tempfile.TemporaryDirectory() as scratch:
            saved = Path(scratch) / "index-saved.json"
            games, note = catalogue.load(address, saved, lambda _m: None)
            self.assertEqual(([g["id"] for g in games], note), (["fetched"], ""))
            server.shutdown()
            server.server_close()
            games, note = catalogue.load(address, saved, lambda _m: None)
            self.assertEqual([g["id"] for g in games], ["fetched"])
            self.assertIn("saved earlier", note)

    def test_a_fetched_index_must_be_signed_with_the_release_key(self) -> None:
        import http.server
        import threading
        with tempfile.TemporaryDirectory() as folder:
            scratch = Path(folder)
            key = scratch / "key"
            subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "test", "-f", str(key)], check=True)
            signers = scratch / "signers"
            signers.write_text('release@open-game-console namespaces="open-game-console-release,open-game-console-index" '
                               + (scratch / "key.pub").read_text())

            def signed(body: bytes, namespace: str = "open-game-console-index") -> bytes:
                (scratch / "games.json").write_bytes(body)
                (scratch / "games.json.sig").unlink(missing_ok=True)
                subprocess.run(["ssh-keygen", "-q", "-Y", "sign", "-f", str(key), "-n", namespace,
                                str(scratch / "games.json")], check=True)
                return (scratch / "games.json.sig").read_bytes()

            body = json.dumps({"format": 1, "games": [entry("signed", 1, "a.zip")]}).encode()
            files = {"/games.json": body, "/games.json.sig": signed(body)}

            class Handler(http.server.BaseHTTPRequestHandler):
                def do_GET(self) -> None:
                    data = files.get(self.path)
                    self.send_response(200 if data is not None else 404)
                    self.send_header("Content-Length", str(len(data or b"")))
                    self.end_headers()
                    self.wfile.write(data or b"")

                def log_message(self, *_a) -> None:
                    pass

            server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            address = f"http://127.0.0.1:{server.server_address[1]}/games.json"
            saved = scratch / "index-saved.json"
            bundled = scratch / "shipped.json"
            bundled.write_text(json.dumps({"format": 1, "games": [entry("shipped", 1, "b.zip")]}))
            said: list[str] = []

            def load(with_signers: Path = signers) -> tuple[list[str], str]:
                games, note = catalogue.load(address, saved, said.append, bundled=bundled, signers=with_signers)
                return [g["id"] for g in games], note

            self.assertEqual(load(), (["signed"], ""))
            self.assertIn("signature good", said[-1])
            # Changed after signing: refused, and the good copy kept, not overwritten.
            files["/games.json"] = body.replace(b"signed", b"forged")
            ids, note = load()
            self.assertEqual(ids, ["signed"])
            self.assertIn("saved earlier", note)
            self.assertTrue(any("not signed with the console's release key" in line for line in said))
            self.assertIn(b'"signed"', saved.read_bytes())
            # A release's signature passed off as an index's: another namespace, refused.
            files["/games.json"] = body
            files["/games.json.sig"] = signed(body, "open-game-console-release")
            self.assertEqual(load()[0], ["signed"])
            self.assertIn("saved earlier", load()[1])
            # No signature at all, or no list of signers to check it by: refused.
            del files["/games.json.sig"]
            self.assertIn("saved earlier", load()[1])
            files["/games.json.sig"] = signed(body)
            self.assertIn("saved earlier", load(scratch / "no-such-signers")[1])
            self.assertEqual(load(), (["signed"], ""))  # and good again
            # Nothing saved and nothing answering: the index that shipped.
            saved.unlink()
            server.shutdown()
            server.server_close()
            ids, note = load()
            self.assertEqual(ids, ["shipped"])
            self.assertIn("came with", note)

    def test_an_address_with_nothing_published_yet_is_not_a_failure(self) -> None:
        # A new console whose index address answers "not found": nothing has been
        # published there, so the list it shipped with is the newest, said without a
        # warning. A signature that is missing, or a copy saved earlier, still is told.
        import http.server
        import threading
        files: dict[str, bytes] = {}

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                data = files.get(self.path)
                self.send_response(200 if data is not None else 404)
                self.send_header("Content-Length", str(len(data or b"")))
                self.end_headers()
                self.wfile.write(data or b"")

            def log_message(self, *_a) -> None:
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        address = f"http://127.0.0.1:{server.server_address[1]}/games.json"
        try:
            with tempfile.TemporaryDirectory() as folder:
                scratch = Path(folder)
                saved = scratch / "index-saved.json"
                bundled = scratch / "shipped.json"
                bundled.write_text(json.dumps({"format": 1, "games": [entry("shipped", 1, "b.zip")]}))
                said: list[str] = []
                games, note = catalogue.load(address, saved, said.append, bundled=bundled,
                                             signers=scratch / "signers")
                self.assertEqual(([g["id"] for g in games], note), (["shipped"], ""))
                self.assertTrue(any("404" in line for line in said), said)  # the log still says
                # The list there, its signature not: that is a failure, and told.
                files["/games.json"] = json.dumps({"format": 1, "games": [entry("unsigned", 1, "a.zip")]}).encode()
                games, note = catalogue.load(address, saved, said.append, bundled=bundled,
                                             signers=scratch / "signers")
                self.assertEqual([g["id"] for g in games], ["shipped"])
                self.assertIn("came with", note)
                # A copy fetched before, and the list gone since: told, with the copy.
                del files["/games.json"]
                saved.write_text(json.dumps({"format": 1, "games": [entry("earlier", 1, "c.zip")]}))
                games, note = catalogue.load(address, saved, said.append, bundled=bundled,
                                             signers=scratch / "signers")
                self.assertEqual([g["id"] for g in games], ["earlier"])
                self.assertIn("saved earlier", note)
        finally:
            server.shutdown()
            server.server_close()


def elf(machine: int, kind: int = 2) -> str:
    """The first bytes of a 64-bit ELF program for `machine`, as the stand-in writes them."""
    head = b"\x7fELF" + bytes([2, 1, 1]) + bytes(9) + kind.to_bytes(2, "little") + machine.to_bytes(2, "little")
    return "base64:" + base64.b64encode(head + bytes(44)).decode()


class FitTest(unittest.TestCase):
    PI4 = {"board": "Raspberry Pi 4 Model B", "memory": 1, "os": "Pi OS", "date": "2026-11-20", "result": "Ran.",
           "note": "", "by": ""}

    def test_the_four_levels(self) -> None:
        pi5 = dict(self.PI4, board="Raspberry Pi 5", memory=4)
        cases = [
            ([self.PI4], {"board": "Raspberry Pi 4 Model B", "memory": 4}, "certified"),  # more memory: still it
            ([self.PI4], {"board": "Raspberry Pi 400", "memory": 1}, "certified"),  # the same generation
            ([self.PI4], {"board": "Raspberry Pi 5", "memory": 4}, "likely"),
            ([self.PI4], {"board": "Raspberry Pi 3 Model B+", "memory": 1}, "unknown"),
            ([self.PI4], {"board": "Raspberry Pi 4 Model B", "memory": 0.5}, "unknown"),
            ([pi5], {"board": "Raspberry Pi 4 Model B", "memory": 4}, "unknown"),
            ([pi5, self.PI4], {"board": "Raspberry Pi 5", "memory": 8}, "certified"),
            ([self.PI4], None, "unknown"),
        ]
        for records, console, level in cases:
            self.assertEqual(catalogue.fit(records, console)["level"], level, (console, records))
        self.assertEqual(catalogue.fit([], None, tested=False)["level"], "untested")
        self.assertIn("This console is a Raspberry Pi 3 Model B+ with 1 GB",
                      catalogue.fit([self.PI4], {"board": "Raspberry Pi 3 Model B+", "memory": 1})["detail"])

    def test_a_test_report_is_checked(self) -> None:
        good = entry("x", 1, "x.zip", **{})
        for bad, words in (({"board": "Raspberry Pi 6"}, "not one of"), ({"memory": 3}, "the GB it ran with"),
                           ({"memory": True}, "the GB it ran with"), ({"date": "20 Nov"}, "the day"),
                           ({"result": ""}, "result")):
            with self.assertRaises(catalogue.BadEntry) as raised:
                catalogue.checked(dict(good, tested_on=[dict(self.PI4, **bad)]))
            self.assertIn(words, str(raised.exception))
        good.pop("tested")  # with no line of its own, the first test's result is shown
        self.assertEqual(catalogue.checked(dict(good, tested_on=[self.PI4]))["tested"], "Ran.")


class HardwareTest(unittest.TestCase):
    def test_the_board_and_the_memory_it_runs_with(self) -> None:
        os.environ.pop("STORE_HARDWARE", None)
        with tempfile.TemporaryDirectory() as folder:
            proc = Path(folder)
            for revision, total, board, memory in (("c03112", 927380, "Raspberry Pi 4 Model B", 1),  # held to 1 GB
                                                   ("c03112", 3884000, "Raspberry Pi 4 Model B", 4),
                                                   ("d04170", 8139000, "Raspberry Pi 5", 8),
                                                   ("c03130", 3884000, "Raspberry Pi 400", 4)):
                (proc / "cpuinfo").write_text(f"processor\t: 0\nRevision\t: {revision}\nModel\t: x\n")
                (proc / "meminfo").write_text(f"MemTotal:       {total} kB\nMemFree: 1 kB\n")
                self.assertEqual(hardware.detect(proc), {"board": board, "memory": memory}, revision)
            (proc / "cpuinfo").write_text("Revision\t: a02082\n")  # a Pi 3 Model B, which is named
            self.assertEqual(hardware.detect(proc)["board"], "Raspberry Pi 3 Model B")
            (proc / "cpuinfo").write_text("model name: Intel\n")  # not a Pi
            self.assertIsNone(hardware.detect(proc))

    def test_a_stand_in(self) -> None:
        for words, expected in (("Raspberry Pi 5:4", {"board": "Raspberry Pi 5", "memory": 4}),
                                ("Raspberry Pi 4 Model B:0.5", {"board": "Raspberry Pi 4 Model B", "memory": 0.5}),
                                ("none", None), ("Raspberry Pi 9:4", None)):
            os.environ["STORE_HARDWARE"] = words
            try:
                self.assertEqual(hardware.detect(), expected, words)
            finally:
                os.environ.pop("STORE_HARDWARE")


class UntestedTest(unittest.TestCase):
    def test_the_file_it_downloads(self) -> None:
        def upload(number: int, name: str, linux: str = "all", **more) -> dict:
            return dict({"id": number, "filename": name, "type": "default", "platforms": {"linux": linux}}, **more)
        windows = {"id": 1, "filename": "game-win.zip", "type": "default", "platforms": {"windows": "all"}}
        x86 = upload(2, "game-linux.zip", "amd64")
        arm = upload(3, "game-linux-arm64.zip")
        old32 = upload(4, "game-linux32.tar.gz", "386")
        demo_arm = upload(5, "demo-aarch64.zip", demo=True)
        armhf = upload(6, "game-armhf.zip")
        self.assertEqual(untested.choose_upload([windows, x86, arm, old32])["id"], 3)
        self.assertEqual(untested.choose_upload([windows, x86, old32, armhf])["id"], 2)
        self.assertEqual(untested.choose_upload([old32, demo_arm, armhf])["id"], 5)  # a demo, but ARM64
        self.assertEqual(untested.choose_upload([dict(x86, type="soundtrack"), old32])["id"], 4)
        # The plain build before its variants, though they are newer: as on Mushroom Oasis's page.
        # The names as itch.io sent them on 2026-11-22: the words in the file's name.
        plain = upload(11521339, "Mushroom-Oasis-3.0-pc.zip")
        spanish = upload(14671713, "(Spanish) Mushroom-Oasis-3.0-pc.zip")
        italian = upload(13674131, "(Italian)Mushroom-Oasis-3.0-pc.zip")
        self.assertEqual(untested.choose_upload([plain, spanish, italian])["id"], 11521339)
        self.assertEqual(untested.choose_upload([spanish, dict(plain, displayName="[EN] build")])["id"], 14671713,
                         "both variants: the newest")
        with self.assertRaisesRegex(ValueError, "no download for Linux"):
            untested.choose_upload([windows])
        with self.assertRaisesRegex(ValueError, "web browser"):
            untested.choose_upload([{"id": 9, "type": "html", "platforms": {}}])

    def program(self, files: dict, title: str = "Star Garden") -> tuple:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name, text in files.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                if text.startswith("base64:"):
                    (root / name).write_bytes(base64.b64decode(text[7:]))
                else:
                    (root / name).write_text(text)
            return untested.choose_program(root, title)

    def test_the_program_it_starts(self) -> None:
        x86, arm, i386 = elf(0x3E), elf(0xB7), elf(0x03)
        self.assertEqual(self.program({"StarGarden.x86_64": x86, "UnityCrashHandler64": x86,
                                       "StarGarden_Data/MonoBleedingEdge/x86_64/libmono.so": x86}),
                         ("StarGarden.x86_64", "x86_64"))
        self.assertEqual(self.program({"bin/game.x86_64": x86, "bin/game.arm64": arm}), ("bin/game.arm64", "arm64"))
        self.assertEqual(self.program({"star-garden": i386, "tools/editor": i386, "data.pck": "x"}),
                         ("star-garden", "x86"))
        self.assertEqual(self.program({"launch.sh": "#!/bin/sh\n", "README": "x"}), ("launch.sh", "script"))
        # A manifest saying what to start wins.
        self.assertEqual(self.program({".itch.toml": '[[actions]]\nname = "play"\npath = "go/run.x86_64"\n',
                                       "go/run.x86_64": x86, "Star Garden.arm64": arm}),
                         ("go/run.x86_64", "x86_64"))
        with self.assertRaisesRegex(ValueError, "32-bit ARM"):
            self.program({"game": elf(0x28)})
        with self.assertRaisesRegex(ValueError, "no program"):
            self.program({"game.exe": "MZ", "lib/thing.so": x86, "notes.txt": "x"})
        with self.assertRaisesRegex(ValueError, "no program"):
            self.program({"libgame.so": elf(0xB7, kind=3)})

    def test_of_two_versions_side_by_side_the_newest_starts(self) -> None:
        # As Forsworn_1.3_arm64.zip on 2026-12-10: 1.2's program and pack beside 1.3's,
        # the same size, and 1.2's closed as play began on a Pi 5.
        arm = elf(0xB7)
        self.assertEqual(self.program({"Linux arm64/Forsworn_1.2_arm64.arm64": arm, "Linux arm64/Forsworn_1.2_arm64.pck": "x",
                                       "Linux arm64/Forsworn_1.3_arm64.arm64": arm, "Linux arm64/Forsworn_1.3_arm64.pck": "x"},
                                      "Forsworn"),
                         ("Linux arm64/Forsworn_1.3_arm64.arm64", "arm64"))
        # By number, not by letter, and a version with more parts after its own start.
        self.assertEqual(self.program({"Game-1.9.arm64": arm, "Game-1.10.arm64": arm}, "Game")[0], "Game-1.10.arm64")
        self.assertEqual(self.program({"Game-2.1.1.arm64": arm, "Game-2.1.arm64": arm}, "Game")[0], "Game-2.1.1.arm64")
        # Programs whose names differ in more than a version are ranked as before.
        self.assertEqual(self.program({"game_1.0.arm64": arm, "editor_2.0.arm64": arm}, "Game")[0], "game_1.0.arm64")
        # In other folders they are not taken for versions of one another.
        self.assertEqual(self.program({"Game-1.2.arm64": arm, "old/Game-1.3.arm64": arm}, "Game")[0], "Game-1.2.arm64")

    def test_a_renpy_game_starts_renpys_own_python_with_the_game(self) -> None:
        # As Mushroom Oasis's "pc" build: BASE.sh looks for lib/py3-linux-aarch64, which
        # is not there, and BASE.py needs Ren'Py's Python, not the system's.
        files = {"Oasis/Oasis.py": "#!/usr/bin/env python\n",
                 "Oasis/Oasis.sh": '#!/bin/sh\nLIB="$ROOT/lib/$PYTHON-$RENPY_PLATFORM"\nexec $RENPY_GDB "$LIB/$BASEFILE" "$@"\n',
                 "Oasis/Oasis.exe": "MZ", "Oasis/renpy/__init__.py": "",
                 "Oasis/lib/py3-linux-x86_64/Oasis": elf(0x3E), "Oasis/lib/py3-linux-x86_64/librenpython.so": elf(0x3E, 3),
                 "Oasis/lib/py3-windows-x86_64/Oasis.exe": "MZ", "Oasis/game/script.rpyc": "x"}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "download"
            for name, text in files.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                if text.startswith("base64:"):
                    (root / name).write_bytes(base64.b64decode(text[7:]))
                else:
                    (root / name).write_text(text)
            runtimes = Path(folder) / "runtimes"
            (runtimes / "box64-0.4.4").mkdir(parents=True)
            (runtimes / "box64-0.4.4" / "runtime.json").write_text(json.dumps({"exec": "{runtime}/box64", "env": {}}))
            # Ren'Py 8, as Mushroom Oasis: its program finds Oasis.py itself.
            run = untested.run_for(root, runtimes, "Oasis")
            self.assertEqual((run["program"], run["built"], run["with"], run["args"]),
                             ("Oasis/lib/py3-linux-x86_64/Oasis", "x86_64", "box64-0.4.4", []))
            # Ren'Py's older renderer, beside what Box64 needs.
            self.assertEqual(run["env"]["RENPY_RENDERER"], "gl")
            self.assertIn("BOX64_LD_LIBRARY_PATH", run["env"])
            game = {"id": "oasis", "title": "Oasis", "run": run}
            script = entries.script(game, root / run["program"], runtimes, Path(folder) / "logs")
            self.assertIn("box64-0.4.4/box64 ./Oasis >", script)
            # An older Ren'Py's launcher hands it the script, and so does run.sh.
            (root / "Oasis/Oasis.sh").write_text('#!/bin/sh\nexec "$LIB/$BASEFILE" $RENPY_PYARGS -EO "$ROOT/$BASEFILE.py" "$@"\n')
            run = untested.run_for(root, runtimes, "Oasis")
            self.assertEqual(run["args"], ["-EO", "../../Oasis.py"])
            script = entries.script(dict(game, run=run), root / run["program"], runtimes, Path(folder) / "logs")
            self.assertIn("box64-0.4.4/box64 ./Oasis -EO ../../Oasis.py >", script)
            # An ARM64 build of Ren'Py beside it is started as it is.
            (root / "Oasis/lib/py3-linux-aarch64").mkdir()
            (root / "Oasis/lib/py3-linux-aarch64/Oasis").write_bytes(base64.b64decode(elf(0xB7)[7:]))
            run = untested.run_for(root, runtimes, "Oasis")
            self.assertEqual((run["program"], run["with"]), ("Oasis/lib/py3-linux-aarch64/Oasis", ""))
            # Not Ren'Py, a Python script is never what starts the game.
            with self.assertRaisesRegex(ValueError, "no program"):
                self.program({"Game.py": "#!/usr/bin/env python\n"})

    def test_godot_4_2_and_later_start_on_opengl_es(self) -> None:
        def pack(major: int, minor: int) -> bytes:
            return b"GDPC" + (2).to_bytes(4, "little") + major.to_bytes(4, "little") + minor.to_bytes(4, "little") \
                + bytes(40)
        arm = base64.b64decode(elf(0xB7)[7:])
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            program = root / "Game.x86_64.arm64"
            program.write_bytes(arm)
            self.assertEqual(untested.godot_version(program), (0, 0))
            self.assertEqual(untested.run_for(root, root / "runtimes", "Game")["args"], [])
            # A pack beside it, as most Godot games ship.
            (root / "Game.x86_64.pck").write_bytes(pack(4, 5))
            self.assertEqual(untested.godot_version(program), (4, 5))
            self.assertEqual(untested.run_for(root, root / "runtimes", "Game")["args"], untested.GODOT_GL)
            # Before 4.2 Godot had no OpenGL ES on Linux, and Godot 3 is left as it is.
            for major, minor in ((4, 1), (3, 5)):
                (root / "Game.x86_64.pck").write_bytes(pack(major, minor))
                self.assertEqual(untested.run_for(root, root / "runtimes", "Game")["args"], [])
            # Built into the program: the pack, its size, then the magic again.
            (root / "Game.x86_64.pck").unlink()
            built_in = pack(4, 7)
            program.write_bytes(arm + built_in + len(built_in).to_bytes(8, "little") + b"GDPC")
            self.assertEqual(untested.godot_version(program), (4, 7))
            self.assertEqual(untested.run_for(root, root / "runtimes", "Game")["args"], untested.GODOT_GL)
            # The magic at the end, but a size that points nowhere.
            program.write_bytes(arm + (10 ** 9).to_bytes(8, "little") + b"GDPC")
            self.assertEqual(untested.godot_version(program), (0, 0))

    def test_a_ports_keys_are_found_by_its_page(self) -> None:
        full = {"dup": "up", "ddown": "down", "dleft": "left", "dright": "right", "a": "z", "start": "enter"}
        maps = {"maker.itch.io/game": {"keys": dict(full, l2="q", x="mouse_left")},
                "maker.itch.io/half": {"keys": {"start": "esc", "a": "z"}}}
        self.assertEqual(untested.keys_for(maps, "https://Maker.itch.io/Game/"), full)
        self.assertEqual(untested.keys_for(maps, "http://www.maker.itch.io/game?from=x"), full)
        self.assertEqual(untested.keys_for(maps, "https://maker.itch.io/half"), {}, "leaves moving to the pad")
        self.assertEqual(untested.keys_for(maps, "https://maker.itch.io/other"), {})
        self.assertEqual(untested.keys_for({}, ""), {})

    def test_a_gptk_file_in_the_consoles_names(self) -> None:
        import portmaster_keys
        text = 'back = esc\nstart = \\"\na = Return\nb = leftshift\nl2 = q\nup = up\nleft_analog_up = up\nx = mouse_left\n'
        self.assertEqual(portmaster_keys.read_gptk(text), {"select": "esc", "a": "enter", "b": "shift", "dup": "up"})
        self.assertEqual(portmaster_keys.gptk_names('gptk_filename="kk.gptk"\n$GPTOKEYB "x" -c "$GAMEDIR/$gptk_filename"'),
                         ["kk.gptk"])

    def test_box64_around_an_x86_program(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "game").mkdir()
            (root / "game" / "Run.x86_64").write_bytes(base64.b64decode(elf(0x3E)[7:]))
            runtimes = root / "runtimes"
            runtimes.mkdir()
            with self.assertRaisesRegex(ValueError, "no Box64"):
                untested.run_for(root / "game", runtimes, "Run")
            (runtimes / "box64-0.4.4").mkdir()
            run = untested.run_for(root / "game", runtimes, "Run")
            self.assertEqual((run["program"], run["with"], run["needs"], run["built"]),
                             ("Run.x86_64", "box64-0.4.4", ["box64-0.4.4"], "x86_64"))
            self.assertIn("{runtime:box64-0.4.4}/x64lib", run["env"]["BOX64_LD_LIBRARY_PATH"])


CAVE_SCRIPT = """#!/bin/bash
XDG_DATA_HOME=${XDG_DATA_HOME:-$HOME/.local/share}
if [ -d "/opt/system/Tools/PortMaster/" ]; then
  controlfolder="/opt/system/Tools/PortMaster"
elif [ -d "$XDG_DATA_HOME/PortMaster/" ]; then
  controlfolder="$XDG_DATA_HOME/PortMaster"
else
  controlfolder="/roms/ports/PortMaster"
fi
source $controlfolder/control.txt
[ -f "${controlfolder}/mod_${CFW_NAME}.txt" ] && source "${controlfolder}/mod_${CFW_NAME}.txt"
get_controls
GAMEDIR="/$directory/ports/cave"
cd $GAMEDIR
$ESUDO chmod +x ./cave
$GPTOKEYB "cave" -c "./cave.$ANALOG_STICKS.gptk" &
pm_platform_helper "$GAMEDIR/cave"
./cave
pm_finish
"""
CAVE_GPTK = "back = esc\nstart = enter\na = z\nb = x\nup = up\ndown = down\nleft = left\nright = right\nl2 = mouse_left\n"


def zipped(files: dict, modes: dict = None) -> bytes:
    """A zip of `files` (name -> text), made on Unix, with `modes` (name -> mode)."""
    import io
    import zipfile
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for name, text in files.items():
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = (modes or {}).get(name, 0o100644) << 16
            archive.writestr(info, text)
    return out.getvalue()


class PortWorld:
    """A stand-in PortMaster (its list, its zips and its pictures, served on this
    machine) and a console with the PortMaster source, served as the phones reach it."""

    def __init__(self, case: unittest.TestCase) -> None:
        import functools
        import hashlib
        import http.server
        self.case = case
        self.root = Path(tempfile.mkdtemp(prefix="portmaster-test-"))
        case.addCleanup(shutil.rmtree, self.root, True)
        self.served = self.root / "served"
        self.home = self.root / "store"
        self.games_dir = self.root / "games"
        self.user_home = self.root / "home"
        for folder in (self.served, self.home, self.games_dir, self.user_home, self.served / "raw" / "cave"):
            folder.mkdir(parents=True)
        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *_args) -> None:
                pass
        handler = functools.partial(Quiet, directory=str(self.served))
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        case.addCleanup(self.server.server_close)
        case.addCleanup(self.server.shutdown)
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}/"
        self._md5 = lambda data: hashlib.md5(data).hexdigest()
        self.ports = {}
        self.logged: list = []
        self.index: list = []
        self._env = os.environ.get("HOME")
        os.environ["HOME"] = str(self.user_home)
        case.addCleanup(self._put_home_back)
        (self.served / "raw" / "cave" / "cover.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"x" * 40)
        self.add("cave", {"Cave.sh": CAVE_SCRIPT, "cave/cave": "#!/bin/sh\necho cave runs in $PWD on $CFW_NAME\n",
                          "cave/cave.2.gptk": CAVE_GPTK}, title="Cave Story", genres=["platformer"],
                 modes={"cave/cave": 0o100755})
        # Made on a handheld's FAT card: nothing in the zip says what runs.
        self.add("puzzle-box", {"Puzzle Box.sh": "#!/bin/bash\ncd \"/$PM_CONSOLE_PORTS/ports/puzzlebox\"\n./puzzle\n",
                                "puzzlebox/puzzle": "#!/bin/sh\necho puzzle runs\n", "puzzlebox/data": "x"},
                 title="Puzzle Box", genres=["puzzle"], folder="puzzlebox")
        self.add("own-files", {"Own.sh": "", "own/readme": ""}, rtr=False)
        self.add("handheld-x86", {"X.sh": "", "x/x": ""}, arch=["x86_64"])
        self.add("sticks", {"S.sh": "", "s/s": ""}, reqs=["analog_2"])
        self.add("love-game", {"Love.sh": '#!/bin/bash\n$controlfolder/runtimes/love_11.5/love .\n', "lovegame/main.lua": ""},
                 title="Love Game", genres=["puzzle"], folder="lovegame")

    def _put_home_back(self) -> None:
        os.environ["HOME"] = self._env

    def add(self, name: str, files: dict, title: str = "", genres: list = None, rtr: bool = True,
            arch: list = None, reqs: list = None, modes: dict = None, folder: str = "") -> None:
        data = zipped(files, modes)
        (self.served / (name + ".zip")).write_bytes(data)
        items = sorted({f.split("/")[0] + ("/" if "/" in f else "") for f in files})
        self.ports[name + ".zip"] = {
            "name": name + ".zip", "items": items,
            "attr": {"title": title or name, "porter": ["Porter"], "desc": f"About {title or name}.",
                     "genres": genres or [], "rtr": rtr, "arch": arch or ["aarch64"], "runtime": [],
                     "reqs": reqs or [], "image": {"screenshot": "", "covers": ["cover.png"]}},
            "source": {"url": self.base + name + ".zip", "md5": self._md5(data), "size": len(data)},
        }
        self.write()

    def write(self) -> None:
        (self.served / "ports.json").write_text(json.dumps({"ports": self.ports}))

    def tested(self, game_id: str, port: str, **run) -> dict:
        entry = {"id": game_id, "title": game_id.replace("-", " ").title(), "description": "Tested.",
                 "controls": "Phone: A jumps", "input": ["pad"],
                 "portmaster": {"port": port, "url": "https://github.com/PortsMaster/PortMaster-New/releases/download/x/"
                                + port + ".zip", "md5": self.ports[port + ".zip"]["source"]["md5"],
                                "size": self.ports[port + ".zip"]["source"]["size"]},
                 "run": dict({"program": "cave/cave", "dir": "cave"}, **run),
                 "tested_on": [{"board": "Raspberry Pi 4 Model B", "memory": 4, "os": "Raspberry Pi OS", "date": "2026-11-23",
                                "result": "It ran."}]}
        self.index.append(catalogue.checked(entry))
        return entry

    def open(self, free: int = PLENTY, list_url: str = None) -> "PortClient":
        import portmaster
        source = portmaster.PortMaster(
            home=self.home, games_dir=self.games_dir, shim=HERE.parent / "pi" / "portmaster",
            control=self.user_home / ".local" / "share" / "PortMaster", log=self.logged.append,
            hardware={"board": "Raspberry Pi 4 Model B", "memory": 4}, free_space=lambda: free,
            list_url=list_url or self.base + "ports.json", downloads=(self.base,), raw=self.base + "raw/")
        hub = Hub([source], log=self.logged.append)
        server = web.serve(hub, HERE.parent / "pi" / "page" / "index.html", 0, lambda _m: None)
        self.case.addCleanup(server.server_close)
        self.case.addCleanup(server.shutdown)
        self.case.addCleanup(source.close)
        hub.open((list(self.index), ""))
        client = PortClient(source, server.server_address[1], hub)
        client.wait_listed()
        return client


class PortClient(Client):
    def state(self) -> dict:
        with urllib.request.urlopen(self.base + "/api/state?source=portmaster", timeout=5) as answer:
            return json.loads(answer.read())

    def shelf(self, section: str) -> dict:
        with urllib.request.urlopen(f"{self.base}/api/shelf?source=portmaster&section={section}", timeout=5) as answer:
            return json.loads(answer.read())

    def row(self, game_id: str) -> dict:
        return next(r for r in self.shelf("all")["rows"] + self.shelf("installed")["rows"] if r["id"] == game_id)

    def wait_listed(self) -> None:
        end = time.monotonic() + 10
        while time.monotonic() < end:
            if self.state()["ready"]:
                return
            time.sleep(0.02)
        raise AssertionError("PortMaster's list never came")

    def wait(self, game_id: str, state: str, seconds: float = 10.0) -> dict:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            row = self.row(game_id)
            if row["state"] == state:
                return row
            time.sleep(0.02)
        raise AssertionError(f"{game_id} never became {state}: {self.row(game_id)}")

    def press(self, path: str, game_id: str) -> tuple:
        return self.post(path, {"source": "portmaster", "id": game_id})


class PortMasterTest(unittest.TestCase):
    def setUp(self) -> None:
        self.world = PortWorld(self)

    def entry(self, game_id: str) -> dict:
        return json.loads((self.world.games_dir / ("portmaster-" + game_id) / "game.json").read_text())

    def play(self, game_id: str) -> str:
        folder = self.world.games_dir / ("portmaster-" + game_id)
        done = subprocess.run(json.loads((folder / "game.json").read_text())["command"], shell=True, cwd=folder,
                              timeout=20)
        self.assertEqual(done.returncode, 0)
        return (self.world.home / "logs" / ("portmaster-" + game_id + ".log")).read_text()

    def test_lists_only_what_runs_here_as_it_comes_by_section(self) -> None:
        client = self.world.open()
        state = client.state()
        self.assertFalse(state["signsIn"])
        self.assertEqual([s["id"] for s in state["sections"]], ["all", "g-puzzle", "g-platformer"])
        titles = [row["title"] for row in client.shelf("all")["rows"]]
        self.assertEqual(titles, ["Cave Story", "Love Game", "Puzzle Box"])  # not own-files, x86, sticks
        self.assertEqual([r["title"] for r in client.shelf("g-puzzle")["rows"]], ["Love Game", "Puzzle Box"])
        row = client.row("cave")
        self.assertEqual(row["badge"]["level"], "untested")
        self.assertIn("Ported by Porter.", row["description"])
        self.assertTrue(any("3 of 6 ports" in line for line in self.world.logged), self.world.logged)

    def test_a_port_installs_and_starts_through_its_own_script_with_the_stand_in(self) -> None:
        client = self.world.open()
        self.assertEqual(client.press("/api/install", "cave")[0], 200)
        client.wait("cave", "installed")
        self.assertTrue((self.world.home / "portmaster" / "ports" / "Cave.sh").is_file())
        self.assertFalse(any((self.world.home / "portmaster" / "downloads").iterdir()))  # the zip is gone
        entry = self.entry("cave")
        self.assertEqual(entry["input"], ["pad"])
        # The script's gptokeyb map, in the console's names, for phones to press.
        self.assertEqual(entry["keys"], {"select": "esc", "start": "enter", "a": "z", "b": "x", "dup": "up",
                                         "ddown": "down", "dleft": "left", "dright": "right"})
        self.assertEqual(entry["info"], "Not tested: phones press the keys PortMaster's version of it uses.")
        self.assertEqual(entry["store"]["port"], "cave")
        self.assertEqual(entry["cover"], "cover.png")
        printed = self.play("cave")
        self.assertIn("cave runs in " + str(self.world.home / "portmaster" / "ports" / "cave"), printed)
        self.assertIn("on OpenGameConsole", printed)

    def test_programs_and_scripts_run_though_the_zip_does_not_say_so(self) -> None:
        client = self.world.open()
        client.press("/api/install", "puzzle-box")
        client.wait("puzzle-box", "installed")
        ports = self.world.home / "portmaster" / "ports"
        self.assertTrue(os.access(ports / "puzzlebox" / "puzzle", os.X_OK))
        self.assertFalse(os.access(ports / "puzzlebox" / "data", os.X_OK))
        self.assertIn("puzzle runs", self.play("puzzle-box"))

    def test_a_download_that_is_not_the_one_listed_is_refused(self) -> None:
        self.world.ports["cave.zip"]["source"]["md5"] = "0" * 32
        self.world.write()
        client = self.world.open()
        client.press("/api/install", "cave")
        row = client.wait("cave", "get")
        self.assertEqual(row["error"], "The download is not the one PortMaster's list names.")
        self.assertFalse((self.world.games_dir / "portmaster-cave").exists())
        self.assertEqual(list((self.world.home / "portmaster" / "ports").iterdir()), [])

    def test_a_script_that_needs_what_the_console_lacks_is_refused_and_taken_off(self) -> None:
        client = self.world.open()
        client.press("/api/install", "love-game")
        row = client.wait("love-game", "get")
        self.assertEqual(row["error"], "It needs a runtime from PortMaster, which this console does not have yet.")
        self.assertEqual(list((self.world.home / "portmaster" / "ports").iterdir()), [])

    def test_a_zip_reaching_outside_its_folder_is_refused(self) -> None:
        self.world.add("sneaky", {"Sneaky.sh": "", "sneaky/../../evil": "x"}, title="Sneaky")
        self.world.ports["sneaky.zip"]["items"] = ["Sneaky.sh", "sneaky/"]
        self.world.write()
        client = self.world.open()
        client.press("/api/install", "sneaky")
        row = client.wait("sneaky", "get")
        self.assertEqual(row["error"], "The download holds a file outside its own folder.")
        self.assertFalse((self.world.home / "portmaster" / "evil").exists())

    def test_remove_takes_the_entry_and_the_ports_files(self) -> None:
        client = self.world.open()
        client.press("/api/install", "cave")
        client.wait("cave", "installed")
        self.assertEqual([s["id"] for s in client.state()["sections"]][:2], ["installed", "all"])
        self.assertEqual(client.press("/api/remove", "cave")[0], 200)
        client.wait("cave", "get")
        self.assertFalse((self.world.games_dir / "portmaster-cave").exists())
        self.assertEqual(list((self.world.home / "portmaster" / "ports").iterdir()), [])

    def test_installed_ports_outlast_a_restart_even_without_the_list(self) -> None:
        client = self.world.open()
        client.press("/api/install", "cave")
        client.wait("cave", "installed")
        (self.world.served / "ports.json").unlink()  # PortMaster cannot be reached now
        again = self.world.open()
        self.assertEqual(again.row("cave")["state"], "installed")
        self.assertEqual(again.state()["notice"], "Could not fetch PortMaster's list. This is the one fetched earlier.")

    def test_a_tested_port_is_listed_as_its_tests_and_starts_as_tested(self) -> None:
        self.world.tested("cave-tested", "cave", args=["--from", "{dir}"], env={"CAVE_HOME": "{home}/cave"},
                          keys={"a": "space", "dup": "up", "ddown": "down", "dleft": "left", "dright": "right"},
                          seed=[{"file": "~/.config/cave/settings.ini", "text": "fast=1\n"}])
        self.world.tested("cave-again", "cave", program="cave/cave", dir="cave")
        client = self.world.open()
        self.assertEqual([s["id"] for s in client.state()["sections"]][0], "tested")
        tested = client.shelf("tested")["rows"]
        self.assertEqual([r["id"] for r in tested], ["cave-tested", "cave-again"])
        self.assertEqual(tested[0]["badge"]["level"], "certified")
        self.assertNotIn("cave", [r["id"] for r in client.shelf("all")["rows"]])  # listed as its tests instead
        client.press("/api/install", "cave-tested")
        client.wait("cave-tested", "installed")
        entry = self.entry("cave-tested")
        self.assertEqual(entry["keys"]["a"], "space")
        self.assertEqual(entry["info"], "Phone: A jumps")
        script = (self.world.games_dir / "portmaster-cave-tested" / "run.sh").read_text()
        self.assertIn("./cave --from " + str(self.world.home / "portmaster" / "ports" / "cave"), script)
        self.assertIn("export CAVE_HOME=" + str(self.world.user_home / "cave"), script)
        self.assertEqual((self.world.user_home / ".config" / "cave" / "settings.ini").read_text(), "fast=1\n")
        self.assertIn("cave runs in", self.play("cave-tested"))
        # A second entry of the same port uses its files; they go with the last of them.
        client.press("/api/install", "cave-again")
        client.wait("cave-again", "installed")
        client.press("/api/remove", "cave-tested")
        client.wait("cave-tested", "get")
        self.assertTrue((self.world.home / "portmaster" / "ports" / "cave" / "cave").is_file())
        client.press("/api/remove", "cave-again")
        client.wait("cave-again", "get")
        self.assertFalse((self.world.home / "portmaster" / "ports" / "cave").exists())

    def said_by(self, game_id: str, words: str, **given: str) -> list[str]:
        """What a game's start script would have in `words` of its environment as it
        starts its program, given this much from the session."""
        script = self.world.games_dir / ("portmaster-" + game_id) / "run.sh"
        said = script.read_text().replace("exec ", f'echo "{words}"; exit 0; exec ')
        kept = {k: v for k, v in os.environ.items()
                if k not in ("DISPLAY", "WAYLAND_DISPLAY", "LD_PRELOAD", "CONSOLE_LIBS_FIRST", "CONSOLE_ES_FIRST")}
        done = subprocess.run(["sh", "-c", said], env={**kept, **given}, capture_output=True, text=True, check=True)
        return done.stdout.strip().split("|")

    def test_a_tested_port_that_uses_hands_adds_the_camera_test(self) -> None:
        self.world.tested("cave-tested", "cave")
        self.world.index[-1]["input"] = ["hands", "pad"]
        client = self.world.open()
        client.press("/api/install", "cave-tested")
        client.wait("cave-tested", "installed")
        self.assertTrue((self.world.games_dir / "motion-tracking" / "game.json").is_file())

    def test_a_port_told_to_draw_for_wayland_draws_for_x11_on_an_x_server(self) -> None:
        self.world.tested("cave-tested", "cave", env={"SDL_VIDEODRIVER": "wayland"})
        client = self.world.open()
        client.press("/api/install", "cave-tested")
        client.wait("cave-tested", "installed")
        driver = lambda **screen: self.said_by("cave-tested", "$SDL_VIDEODRIVER", **screen)[0]  # noqa: E731
        self.assertEqual(driver(WAYLAND_DISPLAY="wayland-0"), "wayland")
        self.assertEqual(driver(WAYLAND_DISPLAY="wayland-0", DISPLAY=":0"), "wayland")  # cage, with Xwayland
        self.assertEqual(driver(DISPLAY=":0"), "x11")                                   # an X server alone
        self.assertEqual(driver(), "wayland")                                           # no screen: as written

    def test_a_ports_script_keeps_the_boards_graphics_libraries_first(self) -> None:
        self.world.tested("cave-tested", "cave", env={"LD_LIBRARY_PATH": "/usr/lib/somewhere:{dir}/libs"})
        client = self.world.open()
        client.press("/api/install", "cave-tested")
        client.wait("cave-tested", "installed")
        libs = str(self.world.home / "portmaster" / "ports" / "cave" / "libs")
        words = "$LD_LIBRARY_PATH|${LD_PRELOAD:-none}"
        self.assertEqual(self.said_by("cave-tested", words), ["/usr/lib/somewhere:" + libs, "none"])  # a Raspberry Pi
        self.assertEqual(self.said_by("cave-tested", words, CONSOLE_LIBS_FIRST="/usr/local/lib",
                                      CONSOLE_ES_FIRST="/opt/es-first.so"),
                         ["/usr/local/lib:/usr/lib/somewhere:" + libs, "none"])  # not GameMaker's loader

    def test_gamemakers_loader_is_started_with_the_library_that_asks_for_opengl_es_first(self) -> None:
        self.world.add("loaded", {"Loaded.sh": "#!/bin/bash\ncd \"/$PM_CONSOLE_PORTS/ports/loaded\"\n./gmloadernext.aarch64 -c gmloader.json\n",
                            "loaded/gmloadernext.aarch64": "#!/bin/sh\necho loaded runs\n"})
        client = self.world.open()
        client.press("/api/install", "loaded")
        client.wait("loaded", "installed")
        client.press("/api/install", "cave")
        client.wait("cave", "installed")
        words = "${LD_PRELOAD:-none}"
        self.assertEqual(self.said_by("loaded", words), ["none"])
        self.assertEqual(self.said_by("loaded", words, CONSOLE_ES_FIRST="/opt/es-first.so"), ["/opt/es-first.so"])
        self.assertEqual(self.said_by("loaded", words, CONSOLE_ES_FIRST="/opt/es-first.so", LD_PRELOAD="/a.so"),
                         ["/opt/es-first.so:/a.so"])
        self.assertEqual(self.said_by("cave", words, CONSOLE_ES_FIRST="/opt/es-first.so"), ["none"])

    def test_a_full_card_refuses_before_anything_downloads(self) -> None:
        client = self.world.open(free=1_100_000_000)
        self.assertEqual(client.press("/api/install", "cave")[0], 200)  # small
        client.wait("cave", "installed")
        big = self.world.ports["puzzle-box.zip"]["source"]
        big["size"] = 60_000_000
        self.world.write()
        (self.world.home / "portmaster" / "ports.json").unlink()  # so the list it reads is this one
        again = self.world.open(free=1_100_000_000)
        status, answer = again.press("/api/install", "puzzle-box")
        self.assertEqual(status, 400)
        self.assertIn("Not enough room", answer["error"])

    def test_the_hub_offers_each_source_and_the_tv_follows_a_phone(self) -> None:
        import portmaster
        itch_world = World(self)
        itch_client = itch_world.open()
        ports = portmaster.PortMaster(home=self.world.home, games_dir=self.world.games_dir,
                                      shim=HERE.parent / "pi" / "portmaster", control=self.world.user_home / "pm",
                                      list_url=self.world.base + "ports.json", downloads=(self.world.base,),
                                      log=lambda _m: None)
        hub = Hub([itch_client.store, ports])
        server = web.serve(hub, HERE.parent / "pi" / "page" / "index.html", 0, lambda _m: None)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        hub.open(([], ""))
        self.addCleanup(ports.close)
        client = Client(itch_client.store, server.server_address[1], hub)
        with urllib.request.urlopen(client.base + "/api/state?source=", timeout=5) as answer:
            choice = json.loads(answer.read())
        self.assertEqual(choice["source"], "")
        self.assertEqual([(s["id"], s["title"]) for s in choice["sources"]], [("itch", "itch.io"), ("portmaster", "PortMaster")])
        self.assertEqual(client.post("/api/source", {"source": "portmaster"})[0], 200)
        with urllib.request.urlopen(client.base + "/api/state?source=portmaster", timeout=5) as answer:
            self.assertEqual(json.loads(answer.read())["source"], "portmaster")
        self.assertEqual(client.post("/api/source", {"source": "steam"})[0], 400)
        # A call that names no source is itch.io's, as before there were others.
        self.assertIn("account", client.state())
        status, _ = client.post("/api/install", {"source": "portmaster", "id": "nothing"})
        self.assertEqual(status, 400)

    def test_the_menu_opens_get_games_on_an_installed_ports_page(self) -> None:
        client = self.world.open()
        client.press("/api/install", "cave")
        client.wait("cave", "installed")
        client.post("/api/section", {"source": "portmaster", "section": "g-puzzle"})
        self.assertTrue(client.hub.show(self.world.games_dir / "portmaster-cave"))
        state = client.state()
        self.assertEqual(state["source"], "portmaster")
        self.assertEqual(state["section"], "installed", "the section that lists what is on the console")
        self.assertEqual(state["show"], {"source": "portmaster", "section": "installed", "key": "cave", "n": 1})
        self.assertEqual([row["key"] for row in client.shelf("installed")["rows"]], ["cave"])
        # Opened on another game later: a new asking, for the screens to take up.
        self.assertTrue(client.hub.show(self.world.games_dir / "portmaster-cave"))
        self.assertEqual(client.state()["show"]["n"], 2)

    def test_a_source_that_is_off_is_listed_and_a_trusted_phone_turns_it_on(self) -> None:
        """GOG and the Internet Archive are off on a new console, whose card has no way
        in but its phones: each is in the choice of sources, saying what turning it on
        means, and a phone the TV's code has trusted turns it on."""
        import archive
        from hub import Offer
        itch_client = World(self).open()
        made, gate, ran = [], threading.Event(), []

        class Shelf:  # what turning on makes: a source with nothing in it yet
            id, title, about = archive.Archive.id, archive.Archive.title, archive.Archive.about

            def open(self, loaded): made.append(loaded)
            def close(self): pass
            def summary(self): return {"installed": 0, "busy": False}
            def snapshot(self): return {"rev": 1, "games": [], "sections": [], "section": "", "filter": "all",
                                        "notice": "", "ready": True, "badges": []}

        def setup(tell) -> str:
            ran.append(1)
            tell({"stage": 2, "stages": 4, "words": "Downloading DOSBox", "detail": "dosbox (1,234 kB), file 1 of 3",
                  "part": 0.4, "overall": 0.35})
            gate.wait(10)
            return "" if len(ran) > 1 else "The console could not fetch the programs it needs."

        offer = Offer(Shelf.id, Shelf.title, Shelf.about, archive.Archive.terms, setup=setup, make=Shelf)
        after = Offer("later", "Later", "A source left off.", ["Why it is off."], setup=lambda _tell: "no", make=Shelf)
        hub = Hub([itch_client.store], offers=[offer, after], log=lambda _m: None)
        phones = {"a" * 32}
        server = web.serve(hub, HERE.parent / "pi" / "page" / "index.html", 0, lambda _m: None,
                           trusted=lambda token: token in phones, trust_this_machine=False)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        hub.open((["the index"], "from a test"))
        client = Client(itch_client.store, server.server_address[1], hub)

        def choice() -> list:
            with urllib.request.urlopen(client.base + "/api/state?source=", timeout=5) as answer:
                return json.loads(answer.read())["sources"]

        def wait_for(test, seconds: float = 10.0) -> list:
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                now = choice()
                if test(now):
                    return now
                time.sleep(0.02)
            raise AssertionError(f"never: {choice()}")

        listed = choice()
        self.assertEqual([(s["id"], s.get("off", False)) for s in listed],
                         [("itch", False), ("archive", True), ("later", True)])
        self.assertTrue(any("copyright" in words for words in listed[1]["terms"]))  # why it is off, to read first
        # It cannot be opened while it is off, and a phone the TV has not trusted cannot turn it on.
        self.assertEqual(client.post("/api/source", {"source": "archive"})[0], 400)
        status, answer = client.post("/api/turn-on", {"source": "archive"}, token="b" * 32)
        self.assertEqual((status, answer.get("untrusted")), (403, True))
        self.assertEqual(ran, [])
        self.assertEqual(client.post("/api/turn-on", {"source": "steam"}, token="a" * 32)[0], 400)

        # The first try fails (no network, say): it stays off, and says why.
        self.assertEqual(client.post("/api/turn-on", {"source": "archive"}, token="a" * 32)[0], 200)
        self.assertTrue(wait_for(lambda now: now[1]["busy"])[1]["off"])
        # Meanwhile it says how far it has got, for the phone's bars and the TV's.
        going = wait_for(lambda now: now[1]["progress"])[1]["progress"]
        self.assertEqual((going["stage"], going["stages"], going["words"], going["part"], going["overall"]),
                         (2, 4, "Downloading DOSBox", 0.4, 0.35))
        self.assertIsNone(choice()[2]["progress"])  # the other one is not being turned on
        self.assertEqual(client.post("/api/turn-on", {"source": "archive"}, token="a" * 32)[0], 200)  # asked twice: once
        gate.set()
        failed = wait_for(lambda now: not now[1]["busy"])
        self.assertEqual((failed[1]["off"], failed[1]["said"]), (True, "The console could not fetch the programs it needs."))
        self.assertIsNone(failed[1]["progress"])  # nothing is in hand any more
        self.assertEqual((len(ran), made), (1, []))

        # The second works: the source joins the others, opened with the index, and can be chosen.
        self.assertEqual(client.post("/api/turn-on", {"source": "archive"}, token="a" * 32)[0], 200)
        on = wait_for(lambda now: not now[1].get("off"))
        # It keeps its place in the list: nothing moves under a finger.
        self.assertEqual([(s["id"], s.get("off", False)) for s in on], [("itch", False), ("archive", False), ("later", True)])
        self.assertEqual(on[1]["title"], "Internet Archive")
        self.assertEqual(made, [(["the index"], "from a test")])
        self.assertEqual(client.post("/api/source", {"source": "archive"})[0], 200)
        self.assertEqual(client.post("/api/turn-on", {"source": "archive"}, token="a" * 32)[0], 200)  # on already: nothing
        self.assertEqual(len(ran), 2)

        # Before the sources have opened (the list of games is still being fetched), nothing is turned on.
        early = Hub([itch_client.store], offers=[Offer("later", "Later", "", [], setup=lambda _tell: "", make=Shelf)])
        with self.assertRaises(store_module.Refused):
            early.turn_on("later")

    def test_the_scripts_that_turn_a_source_on_run_from_get_games(self) -> None:
        """main.py runs setup-gog.sh or setup-archive.sh for a phone, and gives the phone
        plain words when the script fails."""
        import main as store_main
        said = []
        stand_in = self.world.root / "setup-stand-in"
        stand_in.write_text('#!/bin/sh\necho "@progress 1 2 Downloading DOSBox"\n'
                            'echo "dlstatus:1:50.0000:Retrieving file 1 of 2"\n'
                            'for n in 1 2 3 4 5 6 7 8 9; do echo "apt line $n"; done\n'
                            'echo "@progress 2 2 Checking that it runs"\n'
                            'echo "ran $1 for $STORE_HOME, asked by Get Games: $GET_GAMES"\n[ "$1" = setup-archive.sh ]\n')
        stand_in.chmod(0o755)
        told = []
        with unittest.mock.patch.dict(os.environ, {"STORE_SETUP": str(stand_in)}):
            self.assertEqual(store_main.run_setup(Path("/nowhere/setup-archive.sh"), self.world.home, said.append,
                                                  told.append), "")
            wrong = store_main.run_setup(Path("/nowhere/setup-gog.sh"), self.world.home, said.append)
        # How far it got, each time that changed: the stage, then how far apt was in it.
        self.assertEqual([(t["stage"], t["stages"], t["words"], t["part"], t["overall"]) for t in told],
                         [(1, 2, "Downloading DOSBox", None, 0.0), (1, 2, "Downloading DOSBox", 0.5, 0.25),
                          (2, 2, "Checking that it runs", None, 0.5)])
        self.assertFalse(any("@progress" in line or "dlstatus" in line for line in said))  # not the log's business
        self.assertIn("could not fetch the programs", wrong)
        # apt's many lines: the log keeps the end of what a script that worked said, and
        # all ten lines of one that failed, with how it ended.
        self.assertEqual(said[:6], [f"setup-archive.sh: apt line {n}" for n in (5, 6, 7, 8, 9)]
                         + [f"setup-archive.sh: ran setup-archive.sh for {self.world.home}, asked by Get Games: 1"])
        self.assertEqual(said[6], "setup-gog.sh: apt line 1")
        self.assertEqual(said[-2:], [f"setup-gog.sh: ran setup-gog.sh for {self.world.home}, asked by Get Games: 1",
                                     "setup-gog.sh: ended with 1"])
        self.assertEqual(len(said), 6 + 10 + 1)
        said.clear()
        with unittest.mock.patch.dict(os.environ, {"STORE_SETUP": str(self.world.root / "not-there")}):
            self.assertIn("could not start", store_main.run_setup(Path("setup-gog.sh"), self.world.home, said.append))
        # Both scripts are there, and are sound shell: Get Games runs them by name.
        for name in ("setup-gog.sh", "setup-archive.sh"):
            script = HERE.parent / "pi" / name
            self.assertEqual(subprocess.run(["sh", "-n", str(script)]).returncode, 0, name)
            self.assertIn("sudo -n", script.read_text(), name)  # with no terminal it must not wait for a password

    def test_how_far_a_setup_script_has_got_is_read_from_its_lines(self) -> None:
        """hub.Stages: the script's own stages, and apt's lines within one (as apt 3.0
        prints them with APT::Status-Fd, on Debian 13)."""
        from hub import Stages
        stages = Stages()
        self.assertIsNone(stages.shown())
        self.assertFalse(stages.read("Reading package lists..."))  # for the log, and nothing to show yet
        self.assertIsNone(stages.shown())
        self.assertTrue(stages.read("@progress 2 5 Downloading ScummVM, innoextract"))
        self.assertEqual(stages.shown(), {"stage": 2, "stages": 5, "words": "Downloading ScummVM, innoextract",
                                          "detail": "", "part": None, "overall": 0.2})
        # apt names a package as it fetches it, and says how far the whole download is.
        self.assertFalse(stages.read("Get:3 http://deb.debian.org/debian trixie/main arm64 scummvm-data all 2.9.0+dfsg-1 [62.8 MB]"))
        self.assertTrue(stages.read("dlstatus:3:42.5131:Retrieving file 3 of 40 (1min 5s remaining)"))
        self.assertEqual(stages.shown(), {"stage": 2, "stages": 5, "words": "Downloading ScummVM, innoextract",
                                          "detail": "scummvm-data (62.8 MB), file 3 of 40, 1min 5s left",
                                          "part": 0.43, "overall": 0.29})
        # A list of packages is not a package: fetching the lists names nothing.
        fresh = Stages()
        fresh.read("@progress 1 5 Fetching the list of programs")
        self.assertFalse(fresh.read("Get:5 http://deb.debian.org/debian trixie/main arm64 Packages [9,670 kB]"))
        fresh.read("dlstatus:5:80.0000:Retrieving file 5 of 6")
        self.assertEqual((fresh.shown()["detail"], fresh.shown()["part"], fresh.shown()["overall"]), ("file 5 of 6", 0.8, 0.16))
        # Installing: what dpkg is doing, without the processor's name.
        self.assertTrue(stages.read("@progress 3 5 Installing ScummVM, innoextract"))
        self.assertEqual((stages.shown()["detail"], stages.shown()["part"]), ("", None))  # a new stage starts clean
        self.assertTrue(stages.read("pmstatus:scummvm-data:37.5000:Unpacking scummvm-data (all)"))
        self.assertEqual((stages.shown()["detail"], stages.shown()["part"], stages.shown()["overall"]),
                         ("Unpacking scummvm-data", 0.38, 0.47))
        self.assertTrue(stages.read("pmstatus:dpkg-exec:100.0000:Running dpkg"))
        self.assertEqual(stages.shown()["overall"], 0.6)
        # Lines that make no sense change nothing, and stay out of the log.
        before = stages.shown()
        for line in ("@progress", "@progress x y z", "@progress 9 5 Too far", "dlstatus:1:half:what", "pmstatus:",
                     "@shares", "@shares a b", "@shares 50 0 50", "@shares 50 50"):  # the last: not one for each stage
            self.assertTrue(stages.read(line), line)
        self.assertEqual(stages.shown(), before)
        # A script that says what share of the wait each stage is: the whole is counted so.
        shared = Stages()
        for line in ("@shares 5 70 12 11 2", "@progress 2 5 Downloading ScummVM", "dlstatus:9:50.0000:Retrieving file 9 of 40"):
            self.assertTrue(shared.read(line), line)
        self.assertEqual((shared.shown()["part"], shared.shown()["overall"]), (0.5, 0.4))
        shared.read("@progress 5 5 Checking that they run")
        self.assertEqual(shared.shown()["overall"], 0.98)

    def test_a_port_whose_programs_lack_libraries_is_found_out(self) -> None:
        import portmaster
        folder = self.world.root / "lacking"
        (folder / "libs").mkdir(parents=True)
        arm64 = b"\x7fELF\x02\x01\x01" + bytes(9) + b"\x03\x00\xb7\x00" + bytes(40)
        (folder / "game").write_bytes(arm64)
        (folder / "tool").write_bytes(arm64)               # not started by the script
        (folder / "libs" / "libown.so.1").write_bytes(arm64)
        ldd = self.world.root / "ldd"
        ldd.write_text('#!/bin/sh\ncase "$1" in */game) echo "\tlibjpeg.so.8 => not found"; '
                       'echo "\tlibown.so.1 => $LD_LIBRARY_PATH/libown.so.1";; *) echo "\tlibother.so => not found";; esac\n')
        ldd.chmod(0o755)
        self.assertEqual(portmaster.missing_libraries("cd $GAMEDIR\n./game\n", folder, str(ldd)), ["libjpeg.so.8"])
        self.assertEqual(portmaster.missing_libraries("./game\n", folder, None), [])  # nothing to ask

    def test_the_maps_a_script_hands_gptokeyb(self) -> None:
        import portmaster
        folder = self.world.root / "port"
        folder.mkdir()
        (folder / "game.2.gptk").write_text(CAVE_GPTK)
        (folder / "game.ini").write_text("[controls]\nup = up\ndown = down\nleft = left\nright = right\na = return\n"
                                         "[controls:menu]\na = escape\n")
        control = self.world.root / "control"
        self.assertEqual(portmaster.map_file('$GPTOKEYB "g" -c "$GAMEDIR/game.$ANALOG_STICKS.gptk" &', folder, control),
                         folder / "game.2.gptk")
        self.assertIsNone(portmaster.map_file('$GPTOKEYB "g" &', folder, control))  # the game reads the pad
        keys = portmaster.keys_for('$GPTOKEYB2 "g" -c "./game.ini" &', folder, control)
        self.assertEqual(keys["a"], "enter")  # gptokeyb2's [controls], not its other modes
        self.assertEqual(portmaster.keys_for('$GPTOKEYB "g" -c ./missing.gptk &', folder, control), {})
        self.assertEqual(portmaster.needs("source $controlfolder/runtimes/frt.squashfs"), "a runtime from PortMaster")
        self.assertEqual(portmaster.needs('$raloc/retroarch -L "$GAMEDIR/core.so"'), "RetroArch")
        self.assertEqual(portmaster.needs("./game"), "")


class TestedGamesTest(unittest.TestCase):
    """The list of tested games is written in tested-games/, one file a game, and built
    into index/games.json, which consoles read."""
    BUILD = HERE.parent.parent / "tested-games" / "build.py"

    def test_the_shipped_list_is_built_from_the_files(self) -> None:
        done = subprocess.run([sys.executable, str(self.BUILD), "--check"], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_a_file_with_a_mistake_is_refused_with_the_reason(self) -> None:
        import importlib.util
        spec = importlib.util.spec_from_file_location("tested_games_build", self.BUILD)
        build = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(build)
        good = (self.BUILD.parent / "spelunky-classic-hd.toml").read_text()
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "spelunky-classic-hd.toml"
            for text, words in ((good.replace("[[tested_on]]", "[[tested_one]]"), "fields a console does not read"),
                                (good.replace("memory = 1", "memory = 3"), "the GB it ran with"),
                                (good[:good.index("[[tested_on]]")], "has no [[tested_on]]"),
                                ('id = "x"\n' + good, "the file's name is the game's id"),
                                (good.replace('board = "Raspberry Pi 4 Model B"', 'board = "Pi 4"'), "not one of"),
                                (good.replace("free = true", ""), "whether it is free"),
                                (good.replace("free = true", 'free = "yes"'), "whether it is free")):
                file.write_text(text)
                with self.assertRaises(build.Failed) as raised:
                    build.entry(file)
                self.assertIn(words, str(raised.exception))
            file.write_text(good)
            self.assertEqual(build.entry(file)["tested_on"][0]["date"], "2026-11-20")


if __name__ == "__main__":
    unittest.main()
