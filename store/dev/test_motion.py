#!/usr/bin/env python3
"""Tests of Get Games' Motion Tracking source (pi/backend/motion.py), of the lists of
games it reads (pi/backend/feeds.py), and of the hand tracker it fetches
(pi/backend/tracker.py). From the store folder:

    python3 -m unittest discover -s dev -v

They run the real source, tracker and web server against stand-ins served on this
machine: lists of games, the games' zips and pictures, and the tracker's file, with a
stand-in for `python3 -m venv` whose environment holds a stand-in pip
(fake_tracker.py). Nothing reaches GitHub, PyPI or opengameconsole.org, and nothing
is installed.
"""
import hashlib
import http.server
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pi" / "backend"))
sys.path.insert(0, str(HERE))

import feeds  # noqa: E402
import motion  # noqa: E402
import tracker  # noqa: E402
import web  # noqa: E402
from fake_tracker import cartridge, feed, put, zipped  # noqa: E402
from hub import Hub  # noqa: E402
from store import Refused  # noqa: E402
from test_store import PLENTY, Client  # noqa: E402

PI4 = {"board": "Raspberry Pi 4 Model B", "memory": 4}
TESTED = [{"board": "Raspberry Pi 4 Model B", "memory": "4", "os": "Raspberry Pi OS Lite 64-bit (Debian 13)",
           "date": "2026-11-25", "result": "60 frames a second beside the tracker."}]


class Files:
    """The web, on this machine: files by name, and a count of what was asked for."""

    def __init__(self, case: unittest.TestCase) -> None:
        self.files: dict[str, bytes] = {}
        self.asked: list[str] = []
        world = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_args) -> None:
                pass

            def do_GET(self) -> None:
                name = self.path.strip("/")
                world.asked.append(name)
                body = world.files.get(name)
                self.send_response(200 if body is not None else 404)
                self.send_header("Content-Length", str(len(body or b"")))
                self.end_headers()
                self.wfile.write(body or b"")

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        case.addCleanup(self.server.server_close)
        case.addCleanup(self.server.shutdown)
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def put(self, name: str, data: bytes) -> dict:
        """Serves a file, and returns what pins it."""
        self.files[name] = data
        return {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}


class World:
    """A console with the console's own list at /motion-tracking.xml, served with the
    games' zips and pictures: Punch Quarry, and Spark Parade, whose zip holds one folder."""

    def __init__(self, case: unittest.TestCase) -> None:
        self.case = case
        self.files = Files(case)
        self.root = Path(tempfile.mkdtemp(prefix="motion-test-"))
        case.addCleanup(shutil.rmtree, self.root, True)
        self.home, self.games_dir = self.root / "store", self.root / "games"
        for folder in (self.home, self.games_dir):
            folder.mkdir(parents=True)
        self.python = put(self.root)
        self.logged: list = []
        self.camera = True
        name = "open_game_console_motion-0.3.0-py3-none-any.whl"
        self.wheel = dict(self.files.put(name, b"PK tracker 0.3.0"), version="0.3.0",
                          url="https://github.com/normand1/open-game-console-motion/releases/download/v0.3.0/" + name)
        self.lists: dict[str, dict] = {"motion-tracking.xml": {}}
        self.titles = {"motion-tracking.xml": "Open Game Console"}
        self.add("punch-quarry", "Punch Quarry", cartridge("Punch Quarry"))
        self.add("spark-parade", "Spark Parade", cartridge("Spark Parade", inside="spark-parade/"))

    @property
    def games(self) -> dict:
        return self.lists["motion-tracking.xml"]

    def add(self, game_id: str, title: str, data: bytes, tracker_needed: str = "0.3.0", version: str = "0.1.0",
            to: str = "motion-tracking.xml", **more) -> dict:
        """A game in a list (the console's own, unless `to` names another), served."""
        name = f"{to.split('.')[0]}-{game_id}-{version}.zip"
        game = dict(self.files.put(name, data), id=game_id, title=title, version=version, author="David Norman",
                    url=f"{self.files.base}/{name}", input=["hands"], tracker=tracker_needed,
                    description=f"{title}, played with the hands.", controls="Camera. A gamepad leaves.",
                    page=f"https://github.com/normand1/{game_id}", cover=f"{self.files.base}/{game_id}-cover.png",
                    tested=TESTED)
        game.update(more)
        self.files.put(f"{game_id}-cover.png", b"\x89PNG\r\n\x1a\n" + b"p" * 30)
        self.lists.setdefault(to, {})[game_id] = game
        self.serve()
        return game

    def serve(self) -> None:
        for name, games in self.lists.items():
            self.files.put(name, feed(self.titles.get(name, name.split(".")[0].title()), list(games.values())))

    def tracker(self, **more) -> tracker.Tracker:
        options = dict(root=self.root / "console-motion", work=self.home / "motion" / "downloads",
                       log=self.logged.append, wheel=self.wheel, needs=("numpy==2.5.5",), python=str(self.python),
                       mirror=self.files.base)
        options.update(more)
        return tracker.Tracker(**options)

    def pip_log(self) -> list[str]:
        log = self.root / "console-motion" / "venv" / "pip.log"
        return log.read_text().splitlines() if log.exists() else []

    def open(self, free: int = PLENTY, wait: bool = True, trusted=None, **more) -> "MotionClient":
        options = dict(feed=self.files.base + "/motion-tracking.xml", http=True)
        options.update(more)
        source = motion.Motion(home=self.home, games_dir=self.games_dir, tracker=options.pop("tracker", None) or self.tracker(),
                               log=self.logged.append, hardware=PI4, free_space=lambda: free,
                               camera=lambda: self.camera, **options)
        hub = Hub([source], log=self.logged.append)
        server = web.serve(hub, HERE.parent / "pi" / "page" / "index.html", 0, lambda _m: None,
                           **({"trusted": trusted, "trust_this_machine": False} if trusted else {}))
        self.case.addCleanup(server.server_close)
        self.case.addCleanup(server.shutdown)
        self.case.addCleanup(source.close)
        hub.open(([], ""))
        client = MotionClient(source, server.server_address[1], hub)
        if wait:
            client.fetched()
        return client


class MotionClient(Client):
    token = ""

    def state(self) -> dict:
        with urllib.request.urlopen(self.base + "/api/state?source=motion", timeout=5) as answer:
            return json.loads(answer.read())

    def fetched(self, seconds: float = 10.0) -> dict:
        """The state once every list has been fetched again."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            state = self.state()
            if not state["listsBusy"]:
                return state
            time.sleep(0.02)
        raise AssertionError("the lists were never fetched")

    def shelf(self, section: str = "all") -> dict:
        with urllib.request.urlopen(f"{self.base}/api/shelf?source=motion&section={section}", timeout=5) as answer:
            return json.loads(answer.read())

    def row(self, key: str) -> dict:
        for row in self.shelf()["rows"]:
            if row["id"] == key:
                return row
        raise AssertionError(f"no row {key}")

    def press(self, path: str, key: str) -> tuple:
        return self.post(path, {"source": "motion", "id": key}, token=self.token)

    def add_list(self, url: str) -> tuple:
        return self.post("/api/lists/add", {"source": "motion", "url": url}, token=self.token)

    def wait(self, key: str, state: str, seconds: float = 10.0) -> dict:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            row = self.row(key)
            if row["state"] == state and (state != "installed" or not row["update"] or row["installed"]):
                return row
            time.sleep(0.02)
        raise AssertionError(f"{key} never became {state}: {self.row(key)}")

    def wait_error(self, key: str, seconds: float = 5.0) -> str:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            row = self.row(key)
            if row["state"] == "get" and row["error"]:
                return row["error"]
            time.sleep(0.02)
        raise AssertionError(f"{key} never said what went wrong: {self.row(key)}")

    def watch(self) -> list:
        """Every status the source sets from now on, in order: what the screens are shown."""
        seen: list = []
        real = self.store._set

        def spy(game_id: str, **changes) -> None:
            real(game_id, **changes)
            seen.append(dict(self.store._status[game_id], id=game_id))

        self.store._set = spy
        return seen


class TrackerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.world = World(self)

    def test_it_is_fetched_step_by_step_and_says_how_far_it_is(self) -> None:
        hands, told = self.world.tracker(), []
        self.assertEqual(hands.version(), "")
        self.assertFalse(hands.covers("0.3.0"))
        hands.install(told.append)
        self.assertEqual(hands.version(), "0.3.0")
        self.assertTrue(hands.covers("0.3.0") and hands.covers("0.2.9") and not hands.covers("0.3.1"))
        self.assertEqual([now["stage"] for now in told if now["part"] is None and not now["detail"]], [2, 3, 5])
        self.assertEqual({now["stages"] for now in told}, {5})
        words = {now["stage"]: now["words"] for now in told}
        self.assertEqual(words, {1: "Downloading the hand tracker", 2: "Making a place for it",
                                 3: "Downloading what it runs on", 4: "Installing it", 5: "Checking that it runs"})
        # The thing in hand, and how far its download is, as pip says them.
        numpy = [now for now in told if now["stage"] == 3 and now["detail"]]
        self.assertEqual(numpy[0]["detail"], "numpy 2.5.5 (14.6 MB), file 1 of 1")
        self.assertEqual([now["part"] for now in numpy], [0.0, 0.5, 1.0])
        self.assertIn("console-motion 0.3.0", next(now["detail"] for now in told if now["stage"] == 1))
        overall = [now["overall"] for now in told]
        self.assertEqual(overall, sorted(overall))
        self.assertLessEqual(overall[-1], 1.0)
        # What it runs on first, at its pinned versions; then the tracker alone.
        asked = self.world.pip_log()
        self.assertEqual(len(asked), 2)
        self.assertTrue(asked[0].endswith("--progress-bar raw numpy==2.5.5"), asked[0])
        self.assertIn("--no-deps --force-reinstall", asked[1])
        self.assertEqual(list((self.world.home / "motion" / "downloads").iterdir()), [])

    def test_an_older_pip_downloads_without_saying_how_far(self) -> None:
        with mock.patch.dict(os.environ, {"PIP_IS": "23.0.1"}):
            self.world.tracker().install()
        self.assertIn("--progress-bar off", self.world.pip_log()[0])

    def test_the_test_app_can_fetch_the_tracker_with_progress_on_the_menu(self) -> None:
        hands = self.world.tracker()
        with mock.patch.object(tracker, "Tracker", return_value=hands), mock.patch.object(sys, "argv", ["tracker.py"]), \
                mock.patch.dict(os.environ, {"CONSOLE_PROGRESS": "1"}), \
                mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(tracker.main(), 0)
        lines = out.getvalue().splitlines()
        self.assertEqual(lines[0], "@shares 8 7 50 30 5")
        self.assertEqual([line.split()[1] for line in lines if line.startswith("@progress ")], list("12345"))
        self.assertTrue(any(line.startswith("pmstatus:tracker:50:numpy") for line in lines))
        self.assertEqual(hands.version(), "0.3.0")

    def test_a_file_that_is_not_the_one_pinned_is_refused(self) -> None:
        self.world.files.files["open_game_console_motion-0.3.0-py3-none-any.whl"] = b"PK another file."
        hands = self.world.tracker()
        with self.assertRaises(Refused) as refused:
            hands.install()
        self.assertIn("not the file", str(refused.exception))
        self.assertFalse(hands.venv.exists())

    def test_what_went_wrong_is_said_and_the_next_try_starts_clean(self) -> None:
        hands = self.world.tracker()
        with mock.patch.dict(os.environ, {"PIP_FAILS": "1"}), self.assertRaises(Refused) as refused:
            hands.install()
        self.assertIn("could not be fetched", str(refused.exception))
        self.assertEqual(hands.version(), "")
        self.assertTrue(hands.venv.exists())
        self.assertTrue(any("Could not find a version" in line for line in self.world.logged))
        hands.install()
        self.assertEqual(hands.version(), "0.3.0")
        self.assertTrue(any("never finished" in line for line in self.world.logged))
        self.assertEqual(len(self.world.pip_log()), 2)  # the half-made one's log went with it

    def test_it_stops_when_asked_while_pip_is_downloading(self) -> None:
        hands, told = self.world.tracker(), []
        began = time.monotonic()
        with mock.patch.dict(os.environ, {"PIP_SLOW": "30"}), self.assertRaises(Refused) as refused:
            hands.install(told.append, lambda: any(now["stage"] == 3 and now["part"] for now in told))
        self.assertEqual(str(refused.exception), "Stopped.")
        self.assertLess(time.monotonic() - began, 10)
        self.assertEqual(hands.version(), "")

    def test_it_must_come_from_its_own_releases(self) -> None:
        hands = self.world.tracker(mirror="", wheel=dict(self.world.wheel, url=self.world.files.base + "/x.whl"))
        with self.assertRaises(Refused):
            hands.install()

    def test_a_newer_one_is_fetched_over_an_older(self) -> None:
        self.world.tracker().install()
        name = "open_game_console_motion-0.4.0-py3-none-any.whl"
        newer = dict(self.world.files.put(name, b"PK tracker 0.4.0"), version="0.4.0",
                     url=self.world.wheel["url"].replace("0.3.0", "0.4.0"))
        hands = self.world.tracker(wheel=newer)
        self.assertTrue(hands.can("0.4.0") and not hands.covers("0.4.0"))
        hands.install()
        self.assertEqual(hands.version(), "0.4.0")


class MotionTest(unittest.TestCase):
    def setUp(self) -> None:
        self.world = World(self)

    def entry(self, folder: str) -> dict:
        return json.loads((self.world.games_dir / ("motion-" + folder) / "game.json").read_text())

    def test_it_lists_the_consoles_own_list_by_title(self) -> None:
        client = self.world.open()
        state = client.state()
        self.assertEqual([one["title"] for one in state["sources"]], ["Motion Tracking"])
        self.assertEqual(state["sources"][0]["about"], "Games played with your hands and arms, in front of a camera.")
        self.assertEqual([s["title"] for s in state["sections"]], ["All games"])
        self.assertIn("hand tracker", state["notice"])
        self.assertIn("Motion Tracking Test", state["notice"])
        self.assertIn("45 MB", state["notice"])
        self.assertTrue(state["addsLists"])
        self.assertEqual([(one["title"], one["official"], one["games"], one["url"]) for one in state["lists"]],
                         [("Open Game Console", True, 2, "")])
        rows = client.shelf()["rows"]
        self.assertEqual([row["title"] for row in rows], ["Punch Quarry", "Spark Parade"])
        row = rows[0]
        self.assertEqual((row["author"], row["state"], row["free"], row["update"]), ("David Norman", "get", True, False))
        self.assertEqual((row["version"], row["installed"], row["list"], row["official"]),
                         ("0.1.0", "", "Open Game Console", True))
        self.assertEqual(row["size"], self.world.games["punch-quarry"]["size"])
        self.assertEqual(row["badge"]["level"], "certified")
        self.assertIsNone(row["stages"])
        with urllib.request.urlopen(client.base + "/covers/" + row["cover"], timeout=5) as answer:
            self.assertTrue(answer.read().startswith(b"\x89PNG"))
        # The list is kept, and shown at once the next time, before it is fetched again.
        self.assertTrue((self.world.home / "motion" / "lists" / "official.xml").is_file())

    def test_the_first_game_fetches_the_tracker_too_and_says_each_step(self) -> None:
        client = self.world.open()
        seen = client.watch()
        self.assertEqual(client.press("/api/install", "punch-quarry")[0], 200)
        client.wait("punch-quarry", "installed")
        self.assertEqual(client.store.tracker.version(), "0.3.0")
        staged = [status["stages"] for status in seen if status["stages"]]
        # The tracker's five steps, then the game's two, as one count.
        self.assertEqual({stages["stages"] for stages in staged}, {7})
        self.assertEqual(sorted({stages["stage"] for stages in staged}), [1, 2, 3, 4, 5, 6, 7])
        words = {stages["stage"]: stages["words"] for stages in staged}
        self.assertEqual((words[3], words[6], words[7]),
                         ("Downloading what it runs on", "Downloading the game", "Adding it to the menu"))
        self.assertTrue(any(stages["detail"].startswith("numpy 2.5.5 (14.6 MB)") for stages in staged))
        self.assertTrue(any(stages["detail"].startswith("Punch Quarry (") for stages in staged if stages["stage"] == 6))
        overall = [stages["overall"] for stages in staged]
        self.assertEqual(overall, sorted(overall))
        self.assertLessEqual(max(s["overall"] for s in staged if s["stage"] <= 5), 0.9)
        self.assertGreaterEqual(min(s["overall"] for s in staged if s["stage"] >= 6), 0.9)
        self.assertEqual(seen[0]["step"], "Getting the hand tracker")
        # The entry is the game's own folder, with whose it is noted in its game.json.
        listing = self.entry("punch-quarry")
        self.assertEqual(listing["title"], "Punch Quarry")
        self.assertEqual(listing["input"], ["hands"])
        self.assertTrue(listing["command"].startswith("$GODOT "))
        game = self.world.games["punch-quarry"]
        self.assertEqual(listing["store"], {"source": "motion", "id": "punch-quarry",
                                            "list": self.world.files.base + "/motion-tracking.xml", "version": "0.1.0",
                                            "sha256": game["sha256"], "url": game["url"], "title": "Punch Quarry",
                                            "tracker": "0.3.0"})
        folder = self.world.games_dir / "motion-punch-quarry"
        self.assertTrue((folder / "app" / "project.godot").is_file() and (folder / "cover.png").is_file())
        self.assertEqual(client.hub.get("motion").entry("punch-quarry"), folder)
        self.assertCountEqual([p.name for p in self.world.games_dir.iterdir()], ["motion-punch-quarry", "motion-tracking"])
        app = self.world.games_dir / "motion-tracking"
        self.assertTrue(app.samefile(HERE.parent / "pi" / "motion-tracking"))
        test = self.entry("tracking")
        self.assertEqual((test["title"], test["app"], test["input"]), ("Motion Tracking Test", True, ["hands"]))
        self.assertNotIn("store", test)
        self.assertTrue((app / "cover.png").is_file() and (app / "app" / "project.godot").is_file())
        self.assertEqual(list((self.world.home / "motion" / "downloads").iterdir()), [])
        state = client.state()
        self.assertEqual(state["notice"], "")
        self.assertEqual(state["sources"][0]["installed"], 1)
        self.assertEqual([s["title"] for s in state["sections"]], ["All games", "Installed"])
        self.assertEqual([row["id"] for row in client.shelf("installed")["rows"]], ["punch-quarry"])
        self.assertEqual(client.row("punch-quarry")["installed"], "0.1.0")

    def test_the_next_game_is_only_downloaded_and_a_zip_of_one_folder_is_that_folder(self) -> None:
        self.world.tracker().install()
        asked = len(self.world.pip_log())
        client = self.world.open()
        self.assertEqual(client.state()["notice"], "")
        seen = client.watch()
        client.press("/api/install", "spark-parade")
        client.wait("spark-parade", "installed")
        self.assertEqual(len(self.world.pip_log()), asked)
        self.assertFalse(any(status["stages"] for status in seen))
        self.assertEqual([status["step"] for status in seen if status["step"]][0], "Downloading")
        self.assertEqual(self.entry("spark-parade")["title"], "Spark Parade")
        self.assertTrue((self.world.games_dir / "motion-spark-parade" / "app" / "main.gd").is_file())
        self.assertEqual(self.entry("tracking")["title"], "Motion Tracking Test")

    def test_a_missing_test_app_returns_with_the_next_game(self) -> None:
        client = self.world.open()
        client.press("/api/install", "punch-quarry")
        client.wait("punch-quarry", "installed")
        app = self.world.games_dir / "motion-tracking"
        app.unlink()
        client.press("/api/install", "spark-parade")
        client.wait("spark-parade", "installed")
        self.assertTrue((app / "app" / "main.gd").is_file())
        self.assertEqual(client.store.summary()["installed"], 2)

    def test_a_test_app_installed_by_hand_is_left_alone(self) -> None:
        app = self.world.games_dir / "motion-tracking"
        app.mkdir()
        listing = {"title": "Motion Tracking Test", "command": "my-test", "app": True}
        (app / "game.json").write_text(json.dumps(listing))
        client = self.world.open()
        client.press("/api/install", "punch-quarry")
        client.wait("punch-quarry", "installed")
        self.assertEqual(self.entry("tracking"), listing)
        self.assertFalse(app.is_symlink())

    def test_a_game_cannot_take_the_test_apps_place(self) -> None:
        self.world.add("tracking", "Tracking", cartridge("Tracking"))
        client = self.world.open()
        status, answer = client.press("/api/install", "tracking")
        self.assertEqual(status, 400)
        self.assertIn("Motion Tracking Test", answer["error"])
        self.assertEqual(self.world.pip_log(), [])

    def test_a_hands_game_without_a_tracker_pin_adds_the_app_without_fetching_the_tracker(self) -> None:
        self.world.add("wave", "Wave", cartridge("Wave"), tracker_needed="", input=["pad", "hands"])
        client = self.world.open()
        client.press("/api/install", "wave")
        client.wait("wave", "installed")
        self.assertEqual(self.world.pip_log(), [])
        self.assertEqual(self.entry("tracking")["needs"]["program"], "~/console-motion/venv/bin/console-motion")

    def test_a_game_can_name_the_camera_in_its_game_json_when_the_list_omits_inputs(self) -> None:
        self.world.add("wave", "Wave", cartridge("Wave"), tracker_needed="", input=[])
        client = self.world.open()
        client.press("/api/install", "wave")
        client.wait("wave", "installed")
        self.assertEqual(self.entry("tracking")["title"], "Motion Tracking Test")

    def test_a_failed_menu_install_does_not_leave_the_test_app_behind(self) -> None:
        client = self.world.open()
        with mock.patch.object(Path, "rename", side_effect=OSError("card full")):
            client.press("/api/install", "punch-quarry")
            self.assertIn("card full", client.wait_error("punch-quarry"))
        self.assertEqual(list(self.world.games_dir.iterdir()), [])

    def test_an_unrelated_file_cannot_be_replaced_by_the_test(self) -> None:
        occupied = self.world.games_dir / "motion-tracking"
        occupied.write_text("keep")
        client = self.world.open()
        client.press("/api/install", "punch-quarry")
        self.assertIn("Motion Tracking Test", client.wait_error("punch-quarry"))
        self.assertEqual(occupied.read_text(), "keep")
        self.assertEqual(list(self.world.games_dir.iterdir()), [occupied])

    def test_an_unrelated_game_cannot_be_mistaken_for_the_test(self) -> None:
        occupied = self.world.games_dir / "motion-tracking"
        occupied.mkdir()
        listing = {"title": "Another game", "command": "./start"}
        (occupied / "game.json").write_text(json.dumps(listing))
        client = self.world.open()
        client.press("/api/install", "punch-quarry")
        self.assertIn("Motion Tracking Test", client.wait_error("punch-quarry"))
        self.assertEqual(self.entry("tracking"), listing)

    def test_a_game_that_needs_no_tracker_is_installed_without_it(self) -> None:
        self.world.add("puzzle", "Puzzle", cartridge("Puzzle"), tracker_needed="", input=["pad"])
        client = self.world.open()
        client.press("/api/install", "puzzle")
        client.wait("puzzle", "installed")
        self.assertEqual(client.store.tracker.version(), "")
        self.assertEqual(self.world.pip_log(), [])
        self.assertFalse((self.world.games_dir / "motion-tracking").exists())
        self.assertIn("hand tracker", client.state()["notice"])  # the others still need it

    def test_a_download_that_is_not_the_file_listed_is_refused(self) -> None:
        self.world.tracker().install()
        client = self.world.open()
        name = self.world.games["punch-quarry"]["url"].rsplit("/", 1)[1]
        other = bytearray(self.world.files.files[name])
        other[-1] ^= 1  # the same size, and not the same file
        self.world.files.files[name] = bytes(other)
        client.press("/api/install", "punch-quarry")
        self.assertEqual(client.wait_error("punch-quarry"), "The download is not the file the list of games names.")
        self.assertEqual(list(self.world.games_dir.iterdir()), [])

    def failing(self, data: bytes, **more) -> str:
        """Installs a game whose zip is `data`, and returns what its row says went wrong."""
        self.world.tracker().install()
        self.world.add("odd", "Odd", data, **more)
        client = self.world.open()
        client.press("/api/install", "odd")
        error = client.wait_error("odd")
        self.assertEqual(list(self.world.games_dir.iterdir()), [])
        return error

    def test_a_zip_may_not_write_outside_its_own_folder(self) -> None:
        self.assertIn("outside its own folder", self.failing(zipped({"game.json": "{}", "../../evil.sh": "x"})))

    def test_a_zip_may_not_hold_a_link(self) -> None:
        self.assertIn("a link", self.failing(zipped({"game.json": '{"command": "x"}'}, {"app": "/etc"})))

    def test_a_zip_with_no_game_json_or_nothing_to_start_is_no_game(self) -> None:
        self.assertIn("no game.json", self.failing(zipped({"readme.txt": "hello", "other.txt": "x"})))

    def test_a_game_json_with_no_command_is_refused(self) -> None:
        self.assertIn('no "command"', self.failing(zipped({"game.json": '{"title": "Odd"}'})))

    def test_a_game_json_that_says_another_version_than_the_list_is_refused(self) -> None:
        error = self.failing(zipped({"game.json": '{"command": "x", "version": "0.2.0"}'}), version="0.1.0")
        self.assertEqual(error, "The download says it is version 0.2.0, and the list says 0.1.0.")

    def test_a_game_json_that_says_the_lists_version_is_taken(self) -> None:
        self.world.tracker().install()
        self.world.add("odd", "Odd", zipped({"game.json": '{"command": "x", "version": "1.2"}'}),
                       version="1.2.0", input=[])
        client = self.world.open()
        client.press("/api/install", "odd")
        self.assertEqual(client.wait("odd", "installed")["installed"], "1.2.0")
        self.assertTrue(self.entry("tracking")["app"])  # the tracker alone identified a camera game

    def test_room_is_asked_for_the_tracker_too_while_it_is_not_there(self) -> None:
        size = self.world.games["punch-quarry"]["size"]
        keep = 1_000_000_000
        client = self.world.open(free=keep + size * 3 + tracker.ROOM - 1, keep_free=keep)
        status, answer = client.press("/api/install", "punch-quarry")
        self.assertEqual(status, 400)
        self.assertIn("Not enough room", answer["error"])
        self.assertEqual(client.row("punch-quarry")["state"], "get")
        self.world.tracker().install()
        client = self.world.open(free=keep + size * 3 + 1, keep_free=keep)
        self.assertEqual(client.press("/api/install", "punch-quarry")[0], 200)
        client.wait("punch-quarry", "installed")

    def test_removing_takes_the_game_and_leaves_the_tracker_and_test_app(self) -> None:
        client = self.world.open()
        client.press("/api/install", "punch-quarry")
        client.wait("punch-quarry", "installed")
        self.assertEqual(client.press("/api/remove", "punch-quarry")[0], 200)
        client.wait("punch-quarry", "get")
        self.assertEqual([p.name for p in self.world.games_dir.iterdir()], ["motion-tracking"])
        self.assertEqual(self.entry("tracking")["title"], "Motion Tracking Test")
        self.assertEqual(client.store.tracker.version(), "0.3.0")
        self.assertEqual(client.press("/api/remove", "punch-quarry")[0], 400)

    def install_then_list(self, version: str, data: bytes = b"") -> "MotionClient":
        """Punch Quarry installed at 0.1.0, then the list naming `version` (another file,
        unless `data` says which) as the store opens again."""
        client = self.world.open()
        client.press("/api/install", "punch-quarry")
        client.wait("punch-quarry", "installed")
        self.assertFalse(client.row("punch-quarry")["update"])
        self.assertEqual(client.press("/api/update", "punch-quarry")[0], 400)
        client.store.close()
        self.world.add("punch-quarry", "Punch Quarry",
                       data or cartridge("Punch Quarry", {"app/new.gd": "extends Node\n"}), version=version)
        return self.world.open()

    def test_a_higher_version_in_the_list_is_offered_as_an_update(self) -> None:
        client = self.install_then_list("0.10.0")
        row = client.row("punch-quarry")
        self.assertEqual((row["state"], row["update"], row["version"], row["installed"]),
                         ("installed", True, "0.10.0", "0.1.0"))
        self.assertEqual(client.press("/api/update", "punch-quarry")[0], 200)
        row = client.wait("punch-quarry", "installed")
        self.assertEqual((row["update"], row["installed"], row["error"]), (False, "0.10.0", ""))
        self.assertTrue((self.world.games_dir / "motion-punch-quarry" / "app" / "new.gd").is_file())
        self.assertEqual(self.entry("punch-quarry")["store"]["version"], "0.10.0")

    def test_the_same_version_or_a_lower_one_is_no_update(self) -> None:
        for version in ("0.1", "0.0.9"):
            with self.subTest(version=version):
                self.world = World(self)
                client = self.install_then_list(version)
                row = client.row("punch-quarry")
                self.assertEqual((row["state"], row["update"], row["installed"]), ("installed", False, "0.1.0"))
                self.assertEqual(client.press("/api/update", "punch-quarry")[0], 400)

    def test_a_game_installed_before_lists_had_versions_takes_the_lists_when_its_file_is_the_same(self) -> None:
        client = self.world.open()
        client.press("/api/install", "punch-quarry")
        client.wait("punch-quarry", "installed")
        client.store.close()
        # As Motion Tracking wrote it before (release 0.3.7): no version, no list.
        listing = self.entry("punch-quarry")
        for key in ("version", "list"):
            del listing["store"][key]
        (self.world.games_dir / "motion-punch-quarry" / "game.json").write_text(json.dumps(listing))
        client = self.world.open()
        row = client.row("punch-quarry")
        self.assertEqual((row["installed"], row["update"]), ("0.1.0", False))
        client.store.close()
        listing["store"]["sha256"] = "00" * 32  # a file the list does not have
        (self.world.games_dir / "motion-punch-quarry" / "game.json").write_text(json.dumps(listing))
        row = self.world.open().row("punch-quarry")
        self.assertEqual((row["installed"], row["update"]), ("", True))

    def test_a_game_that_needs_a_newer_tracker_than_the_store_fetches_waits_for_an_update(self) -> None:
        self.world.add("later", "Later", cartridge("Later"), tracker_needed="0.9.0")
        client = self.world.open()
        row = client.row("later")
        self.assertEqual(row["state"], "no")
        self.assertIn("Update the console", row["why"])
        status, answer = client.press("/api/install", "later")
        self.assertEqual(status, 400)
        self.assertIn("newer hand tracker", answer["error"])
        self.assertEqual(client.row("punch-quarry")["state"], "get")

    def test_an_older_tracker_is_brought_up_to_what_a_game_needs(self) -> None:
        older = dict(self.world.files.put("open_game_console_motion-0.2.0-py3-none-any.whl", b"PK tracker 0.2.0"),
                     version="0.2.0", url=self.world.wheel["url"].replace("0.3.0", "0.2.0"))
        self.world.tracker(wheel=older).install()
        client = self.world.open()
        self.assertEqual(client.store.tracker.version(), "0.2.0")
        self.assertIn("hand tracker", client.state()["notice"])
        client.press("/api/install", "punch-quarry")
        client.wait("punch-quarry", "installed")
        self.assertEqual(client.store.tracker.version(), "0.3.0")

    def test_with_no_camera_it_says_so(self) -> None:
        self.world.camera = False
        self.assertIn("No camera", self.world.open().state()["notice"])

    def test_the_boards_own_video_devices_are_no_camera(self) -> None:
        folder = self.world.root / "video4linux"
        for device, name in (("video10", "bcm2835-codec-decode"), ("video19", "pispbe-output"), ("video20", "rpi-hevc-dec"),
                             # an Orange Pi 5's: its scaler, its decoders and its encoder
                             ("video1", "rockchip-rga"), ("video2", "rkvdec"), ("video3", "rockchip,rk3588-av1-vpu-dec"),
                             ("video4", "rockchip,rk3588-vepu121-enc")):
            (folder / device).mkdir(parents=True)
            (folder / device / "name").write_text(name + "\n")
        self.assertFalse(motion.has_camera(folder))
        (folder / "video0").mkdir()
        (folder / "video0" / "name").write_text("unicam\n")
        self.assertTrue(motion.has_camera(folder))
        self.assertTrue(motion.has_camera(self.world.root / "no-such-folder"))

    def test_stopping_while_the_tracker_is_fetched_puts_the_game_back(self) -> None:
        client = self.world.open()
        with mock.patch.dict(os.environ, {"PIP_SLOW": "30"}):
            client.press("/api/install", "punch-quarry")
            end = time.monotonic() + 10
            while time.monotonic() < end:
                stages = client.row("punch-quarry")["stages"]
                if stages and stages["stage"] == 3 and stages["part"]:
                    break
                time.sleep(0.02)
            self.assertEqual(client.row("punch-quarry")["stages"]["stage"], 3)
            self.assertEqual(client.press("/api/cancel", "punch-quarry")[0], 200)
            row = client.wait("punch-quarry", "get")
        self.assertEqual((row["error"], row["stages"], row["step"]), ("", None, ""))
        self.assertEqual(client.store.tracker.version(), "")
        self.assertEqual(list(self.world.games_dir.iterdir()), [])

    def test_a_tracker_that_cannot_be_fetched_is_said_on_the_game(self) -> None:
        client = self.world.open()
        with mock.patch.dict(os.environ, {"PIP_FAILS": "1"}):
            client.press("/api/install", "punch-quarry")
            error = client.wait_error("punch-quarry", 10)
        self.assertIn("hand tracker runs on could not be fetched", error)
        self.assertEqual(list(self.world.games_dir.iterdir()), [])

    def test_an_installed_game_gone_from_the_list_is_still_listed_and_removed(self) -> None:
        client = self.world.open()
        client.press("/api/install", "punch-quarry")
        client.wait("punch-quarry", "installed")
        client.store.close()
        del self.world.games["punch-quarry"]
        self.world.serve()
        client = self.world.open()
        self.assertEqual([(row["id"], row["title"], row["state"], row["installed"])
                          for row in client.shelf("installed")["rows"]],
                         [("punch-quarry", "Punch Quarry", "installed", "0.1.0")])
        client.press("/api/remove", "punch-quarry")
        end = time.monotonic() + 5
        while (self.world.games_dir / "motion-punch-quarry").exists() and time.monotonic() < end:
            time.sleep(0.02)
        self.assertEqual([row["id"] for row in client.shelf()["rows"]], ["spark-parade"])

    def test_a_download_that_is_not_there_is_said_at_once(self) -> None:
        del self.world.files.files[self.world.games["punch-quarry"]["url"].rsplit("/", 1)[1]]
        self.world.tracker().install()
        client = self.world.open()
        began = time.monotonic()
        client.press("/api/install", "punch-quarry")
        self.assertIn("not where the list of games says (404)", client.wait_error("punch-quarry"))
        self.assertLess(time.monotonic() - began, 3)


class OwnListTest(unittest.TestCase):
    """The console's own list: fetched with its signature, kept, and the shipped copy
    when there is nothing better."""

    def setUp(self) -> None:
        self.world = World(self)

    def test_with_no_network_the_copy_saved_last_is_shown_and_said(self) -> None:
        self.world.open()
        del self.world.files.files["motion-tracking.xml"]
        self.world.files.files["motion-tracking.xml"] = b"<html>a page that is not a list</html>"
        client = self.world.open()
        self.assertEqual([row["id"] for row in client.shelf()["rows"]], ["punch-quarry", "spark-parade"])
        self.assertIn("saved earlier", client.state()["notice"])

    def test_the_copy_that_shipped_is_shown_while_nothing_is_published(self) -> None:
        shipped = self.world.root / "motion-tracking.xml"
        shipped.write_bytes(self.world.files.files["motion-tracking.xml"])
        del self.world.files.files["motion-tracking.xml"]
        client = self.world.open(bundled=shipped)
        self.assertEqual([row["id"] for row in client.shelf()["rows"]], ["punch-quarry", "spark-parade"])
        self.assertIn("hand tracker", client.state()["notice"])  # and not that the list is missing
        client.store.close()
        shipped.unlink()
        self.assertEqual(self.world.open().state()["notice"],
                         "Could not fetch the list: There is no list at that address (404).")

    def test_a_fetched_list_must_be_signed_with_the_release_key_for_lists(self) -> None:
        scratch = self.world.root / "keys"
        scratch.mkdir()
        key = scratch / "key"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "test", "-f", str(key)], check=True)
        signers = scratch / "signers"
        signers.write_text('release@open-game-console namespaces="open-game-console-release,open-game-console-index,'
                           'open-game-console-feed" ' + (scratch / "key.pub").read_text())

        def sign(namespace: str) -> bytes:
            (scratch / "list.xml").write_bytes(self.world.files.files["motion-tracking.xml"])
            (scratch / "list.xml.sig").unlink(missing_ok=True)
            subprocess.run(["ssh-keygen", "-q", "-Y", "sign", "-f", str(key), "-n", namespace, str(scratch / "list.xml")],
                           check=True)
            return (scratch / "list.xml.sig").read_bytes()

        shipped = self.world.root / "shipped.xml"
        shipped.write_bytes(feed("Open Game Console", [self.world.games["spark-parade"]]))
        for signature, taken in ((sign("open-game-console-feed"), True), (sign("open-game-console-index"), False),
                                 (None, False)):
            with self.subTest(signed=signature is not None and taken):
                shutil.rmtree(self.world.home / "motion", ignore_errors=True)
                self.world.files.files.pop("motion-tracking.xml.sig", None)
                if signature is not None:
                    self.world.files.files["motion-tracking.xml.sig"] = signature
                client = self.world.open(signers=signers, bundled=shipped)
                ids = [row["id"] for row in client.shelf()["rows"]]
                if taken:
                    self.assertEqual((ids, client.state()["notice"][:13]), (["punch-quarry", "spark-parade"], "The hand trac"))
                else:
                    self.assertEqual(ids, ["spark-parade"])
                    self.assertIn("the one the console came with", client.state()["notice"])
                client.store.close()


class ListsTest(unittest.TestCase):
    """Lists the console's owner adds, from a phone."""

    def setUp(self) -> None:
        self.world = World(self)
        self.world.titles["more.xml"] = "Robin's games"
        self.world.add("snake", "Snake", cartridge("Snake"), tracker_needed="", to="more.xml", input=["pad"])
        self.world.add("punch-quarry", "Punch Quarry, Robin's", cartridge("Punch Quarry"), to="more.xml")
        self.url = self.world.files.base + "/more.xml"
        self.key = motion.list_key(self.url)

    def test_a_list_added_shows_its_games_beside_the_consoles_own_and_a_section_for_each(self) -> None:
        client = self.world.open()
        status, answer = client.add_list(self.url)
        self.assertEqual((status, answer), (200, {"id": self.key, "title": "Robin's games", "games": 2, "ok": True}))
        state = client.state()
        self.assertEqual([(one["title"], one["official"], one["games"]) for one in state["lists"]],
                         [("Open Game Console", True, 2), ("Robin's games", False, 2)])
        self.assertEqual(state["lists"][1]["url"], self.url)
        self.assertEqual([s["title"] for s in state["sections"]],
                         ["All games", "Open Game Console", "Robin's games"])
        rows = client.shelf()["rows"]
        self.assertEqual([(row["title"], row["id"]) for row in rows],
                         [("Punch Quarry", "punch-quarry"), ("Punch Quarry, Robin's", self.key + ".punch-quarry"),
                          ("Snake", self.key + ".snake"), ("Spark Parade", "spark-parade")])
        theirs = client.row(self.key + ".snake")
        self.assertEqual((theirs["badge"]["level"], theirs["list"], theirs["official"]),
                         ("untested", "Robin's games", False))
        self.assertEqual([row["id"] for row in client.shelf("list-" + self.key)["rows"]],
                         [self.key + ".punch-quarry", self.key + ".snake"])
        self.assertEqual(json.loads((self.world.home / "motion" / "lists.json").read_text()),
                         {"lists": [{"url": self.url}]})
        # Kept: the next time, it is there again, and fetched again.
        client.store.close()
        asked = self.world.files.asked.count("more.xml")
        client = self.world.open()
        self.assertEqual(len(client.state()["lists"]), 2)
        self.assertEqual(self.world.files.asked.count("more.xml"), asked + 1)

    def test_a_game_from_a_list_added_has_an_entry_of_its_own(self) -> None:
        client = self.world.open()
        client.add_list(self.url)
        key = self.key + ".punch-quarry"
        client.press("/api/install", key)
        client.wait(key, "installed")
        app = self.world.games_dir / "motion-tracking"
        self.assertTrue((app / "game.json").is_file())
        before = app.lstat().st_ino
        client.press("/api/install", "punch-quarry")
        client.wait("punch-quarry", "installed")
        self.assertEqual(app.lstat().st_ino, before)
        self.assertCountEqual([p.name for p in self.world.games_dir.iterdir()],
                              ["motion-" + self.key + "-punch-quarry", "motion-punch-quarry", "motion-tracking"])
        listing = json.loads((self.world.games_dir / f"motion-{self.key}-punch-quarry" / "game.json").read_text())
        self.assertEqual((listing["store"]["id"], listing["store"]["list"], listing["store"]["version"]),
                         (key, self.url, "0.1.0"))
        self.assertEqual(client.hub.get("motion").entry(key).name, f"motion-{self.key}-punch-quarry")

    def test_taking_a_list_away_leaves_its_installed_games_in_the_menu(self) -> None:
        client = self.world.open()
        client.add_list(self.url)
        client.press("/api/install", self.key + ".snake")
        client.wait(self.key + ".snake", "installed")
        self.assertEqual(client.post("/api/lists/remove", {"source": "motion", "id": self.key})[0], 200)
        state = client.state()
        self.assertEqual(len(state["lists"]), 1)
        self.assertEqual([s["title"] for s in state["sections"]], ["All games", "Installed"])
        self.assertEqual([row["id"] for row in client.shelf()["rows"]],
                         ["punch-quarry", "spark-parade", self.key + ".snake"])
        self.assertTrue((self.world.games_dir / f"motion-{self.key}-snake").is_dir())
        self.assertEqual(json.loads((self.world.home / "motion" / "lists.json").read_text()), {"lists": []})
        self.assertFalse((self.world.home / "motion" / "lists" / f"{self.key}.xml").exists())
        status, answer = client.post("/api/lists/remove", {"source": "motion", "id": "official"})
        self.assertEqual((status, answer["error"]), (400, "The console's own list cannot be taken away."))

    def test_what_is_not_a_list_of_games_is_not_added(self) -> None:
        self.world.files.put("page.html", b"<!DOCTYPE html><html><body>hello</body></html>")
        self.world.files.put("blog.xml", b'<?xml version="1.0"?><rss version="2.0"><channel><title>A blog</title>'
                                         b"<item><title>A post</title></item></channel></rss>")
        client = self.world.open()
        for url, words in ((self.world.files.base + "/page.html", "declares things of its own"),
                           (self.world.files.base + "/blog.xml", "lists no games made for the console"),
                           (self.world.files.base + "/missing.xml", "There is no list at that address (404)"),
                           ("ftp://example.com/games.xml", "not the whole address"),
                           ("https://", "not the whole address"),
                           ("", "Type the list's address"),
                           (self.world.files.base + "/motion-tracking.xml", "here already")):
            with self.subTest(url=url):
                status, answer = client.add_list(url)
                self.assertEqual(status, 400)
                self.assertIn(words, answer["error"])
        self.assertEqual(len(client.state()["lists"]), 1)
        self.assertFalse((self.world.home / "motion" / "lists.json").exists())

    def test_a_plain_http_list_is_refused_unless_the_console_allows_it(self) -> None:
        client = self.world.open(http=False, feed=str(self.world.root / "none.xml"))
        status, answer = client.add_list(self.url)
        self.assertEqual(status, 400)
        self.assertIn("https://example.com/games.xml", answer["error"])

    def test_only_a_trusted_phone_adds_or_takes_away_a_list(self) -> None:
        client = self.world.open(trusted=lambda token: token == "good")
        status, answer = client.add_list(self.url)
        self.assertEqual((status, answer.get("untrusted")), (403, True))
        client.token = "good"
        self.assertEqual(client.add_list(self.url)[0], 200)
        client.token = ""
        self.assertEqual(client.post("/api/lists/remove", {"source": "motion", "id": self.key})[0], 403)


class FeedTest(unittest.TestCase):
    """What a list may say, as feeds.py reads it."""

    GAME = {"id": "snake", "title": "Snake", "version": "1.0.0", "url": "https://example.com/snake-1.0.0.zip",
            "size": 1000, "sha256": "ab" * 32, "input": ["pad"]}

    def read(self, *games, **options) -> tuple:
        said: list = []
        found = feeds.parse(feed("Robin's games", list(games)), said.append, **options)
        return found, said

    def test_versions_are_numbers_compared_one_by_one(self) -> None:
        self.assertTrue(feeds.newer("1.10", "1.9"))
        self.assertTrue(feeds.newer("2", "1.99.99"))
        self.assertFalse(feeds.newer("1.2", "1.2.0"))
        self.assertTrue(feeds.same("1.2", "1.2.0.0"))
        self.assertTrue(feeds.newer("0.0.1", ""))
        self.assertFalse(feeds.newer("", "0.0.1"))
        for wrong in ("v1.2", "1.2-beta", "1..2", "1.2.3.4.5", "", " 1.2", "latest"):
            with self.subTest(version=wrong), self.assertRaises(ValueError):
                feeds.version_key(wrong)

    def test_a_game_listed_more_than_once_is_its_highest_version(self) -> None:
        found, said = self.read(dict(self.GAME, version="1.9"), dict(self.GAME, version="1.10"),
                                dict(self.GAME, version="1.2"))
        self.assertEqual([(g["id"], g["version"]) for g in found["games"]], [("snake", "1.10")])
        self.assertEqual(said, [])

    def test_a_game_with_something_wrong_is_left_out_alone_and_said(self) -> None:
        for change, words in (({"sha256": "no"}, "sha256"), ({"version": "new"}, "not a version"),
                              ({"url": "http://example.com/x.zip"}, "https"), ({"size": 0}, "length"),
                              ({"id": "Snake!"}, "console:id"), ({"input": ["telepathy"]}, "console:input"),
                              ({"tracker": "soon"}, "not a version")):
            with self.subTest(change=change):
                found, said = self.read(dict(self.GAME, **change), dict(self.GAME, id="other"))
                self.assertEqual([g["id"] for g in found["games"]], ["other"])
                self.assertEqual(found["left_out"], 1)
                self.assertEqual(len(said), 1)
                self.assertIn(words, said[0])

    def test_plain_http_is_taken_only_where_the_console_allows_it(self) -> None:
        game = dict(self.GAME, url="http://192.168.1.20/snake.zip")
        self.assertEqual(self.read(game)[0]["games"], [])
        self.assertEqual(len(self.read(game, http=True)[0]["games"]), 1)

    def test_words_are_shown_plain_and_tests_count_only_in_the_consoles_own_list(self) -> None:
        tested = [{"board": "Raspberry Pi 5", "memory": "4", "os": "Debian 13", "date": "2026-12-01", "result": "Fine."}]
        game = dict(self.GAME, description="<p>A <b>fast</b> game &amp; more</p>", tested=tested)
        found, _ = self.read(game)
        self.assertEqual(found["games"][0]["description"], "A fast game & more")
        self.assertEqual(found["games"][0]["tested_on"], [])
        official, _ = self.read(game, official=True)
        self.assertEqual(official["games"][0]["tested_on"][0]["memory"], 4)

    def test_what_is_not_a_feed_is_said_in_words_for_a_player(self) -> None:
        for data, words in ((b"not xml", "not XML"), (b"<feed/>", "not an RSS feed"),
                            (b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><rss/>', "DOCTYPE"),
                            (b"<rss><channel></channel></rss>", "no title")):
            with self.subTest(data=data), self.assertRaises(feeds.FeedError) as wrong:
                feeds.parse(data, lambda _m: None)
            self.assertIn(words, str(wrong.exception))

    def test_the_consoles_own_list_as_built_is_read_whole(self) -> None:
        said: list = []
        shipped = HERE.parent / "index" / "motion-tracking.xml"
        found = feeds.parse(shipped.read_bytes(), said.append, official=True)
        self.assertEqual(said, [])
        self.assertEqual({g["id"] for g in found["games"]},
                         {"punch-quarry", "elbow-room", "spark-parade", "the-hollow-bell"})
        self.assertTrue(all(g["author"] == "David Norman" and g["tested_on"] and g["tracker"] for g in found["games"]))
        built = subprocess.run([sys.executable, str(HERE.parent.parent / "feeds" / "build.py"), "--check"],
                               capture_output=True, text=True)
        self.assertEqual(built.returncode, 0, built.stdout + built.stderr)


if __name__ == "__main__":
    unittest.main()
