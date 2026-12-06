#!/usr/bin/env python3
"""Tests of Get Games' Motion Tracking source (pi/backend/motion.py) and of the hand
tracker it fetches (pi/backend/tracker.py). From the store folder:

    python3 -m unittest discover -s dev -v

They run the real source, tracker and web server against a stand-in for GitHub's
releases served on this machine (the games' zips, their pictures and the tracker's
file), with a stand-in for `python3 -m venv` whose environment holds a stand-in pip
(fake_tracker.py). Nothing reaches GitHub or PyPI, and nothing is installed.
"""
import hashlib
import http.server
import json
import os
import shutil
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

import catalogue  # noqa: E402
import motion  # noqa: E402
import tracker  # noqa: E402
import web  # noqa: E402
from fake_tracker import cartridge, put, zipped  # noqa: E402
from hub import Hub  # noqa: E402
from store import Refused  # noqa: E402
from test_store import PLENTY, Client  # noqa: E402

PI4 = {"board": "Raspberry Pi 4 Model B", "memory": 4}
TESTED = [{"board": "Raspberry Pi 4 Model B", "memory": 4, "os": "Raspberry Pi OS Lite 64-bit (Debian 13)",
           "date": "2026-11-25", "result": "60 frames a second beside the tracker.", "note": "", "by": ""}]
class Files:
    """GitHub's releases, on this machine: files by name."""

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
        self.games: dict[str, dict] = {}
        self.add("punch-quarry", "Punch Quarry", cartridge("Punch Quarry"))
        self.add("spark-parade", "Spark Parade", cartridge("Spark Parade", inside="spark-parade/"))

    def add(self, game_id: str, title: str, data: bytes, tracker_needed: str = "0.3.0", version: str = "0.1.0") -> dict:
        name = f"{game_id}-{version}.zip"
        entry = catalogue.checked({
            "id": game_id, "title": title, "author": "David Norman", "input": ["hands"],
            "description": f"{title}, played with the hands.", "controls": "Camera. A gamepad leaves.",
            "page": f"https://github.com/normand1/{game_id}",
            "cover": f"https://raw.githubusercontent.com/normand1/{game_id}/abc/pi/cover.png",
            "tested_on": TESTED,
            "motion": dict(self.files.put(name, data), tracker=tracker_needed,
                           url=f"https://github.com/normand1/{game_id}/releases/download/v{version}/{name}")})
        self.files.put(f"{game_id}-cover.png", b"\x89PNG\r\n\x1a\n" + b"p" * 30)
        self.games[game_id] = entry
        return entry

    def tracker(self, **more) -> tracker.Tracker:
        options = dict(root=self.root / "console-motion", work=self.home / "motion" / "downloads",
                       log=self.logged.append, wheel=self.wheel, needs=("numpy==2.5.5",), python=str(self.python),
                       mirror=self.files.base)
        options.update(more)
        return tracker.Tracker(**options)

    def pip_log(self) -> list[str]:
        log = self.root / "console-motion" / "venv" / "pip.log"
        return log.read_text().splitlines() if log.exists() else []

    def open(self, free: int = PLENTY, **more) -> "MotionClient":
        source = motion.Motion(home=self.home, games_dir=self.games_dir, tracker=more.pop("tracker", None) or self.tracker(),
                               log=self.logged.append, hardware=PI4, free_space=lambda: free, mirror=self.files.base,
                               camera=lambda: self.camera, **more)
        hub = Hub([source], log=self.logged.append)
        server = web.serve(hub, HERE.parent / "pi" / "page" / "index.html", 0, lambda _m: None)
        self.case.addCleanup(server.server_close)
        self.case.addCleanup(server.shutdown)
        self.case.addCleanup(source.close)
        hub.open((list(self.games.values()), ""))
        return MotionClient(source, server.server_address[1], hub)


class MotionClient(Client):
    def state(self) -> dict:
        with urllib.request.urlopen(self.base + "/api/state?source=motion", timeout=5) as answer:
            return json.loads(answer.read())

    def shelf(self, section: str = "all") -> dict:
        with urllib.request.urlopen(f"{self.base}/api/shelf?source=motion&section={section}", timeout=5) as answer:
            return json.loads(answer.read())

    def row(self, game_id: str) -> dict:
        for row in self.shelf()["rows"]:
            if row["id"] == game_id:
                return row
        raise AssertionError(f"no row {game_id}")

    def press(self, path: str, game_id: str) -> tuple:
        return self.post(path, {"source": "motion", "id": game_id})

    def wait(self, game_id: str, state: str, seconds: float = 10.0) -> dict:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            row = self.row(game_id)
            if row["state"] == state:
                return row
            time.sleep(0.02)
        raise AssertionError(f"{game_id} never became {state}: {self.row(game_id)}")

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

    def entry(self, game_id: str) -> dict:
        return json.loads((self.world.games_dir / ("motion-" + game_id) / "game.json").read_text())

    def test_it_lists_the_indexs_games_for_the_camera_by_title(self) -> None:
        client = self.world.open()
        state = client.state()
        self.assertEqual([one["title"] for one in state["sources"]], ["Motion Tracking"])
        self.assertEqual(state["sources"][0]["about"], "Games played with your hands and arms, in front of a camera.")
        self.assertEqual([s["title"] for s in state["sections"]], ["All games"])
        self.assertIn("hand tracker", state["notice"])
        self.assertIn("45 MB", state["notice"])
        rows = client.shelf()["rows"]
        self.assertEqual([row["title"] for row in rows], ["Punch Quarry", "Spark Parade"])
        row = rows[0]
        self.assertEqual((row["author"], row["state"], row["free"], row["update"]), ("David Norman", "get", True, False))
        self.assertEqual(row["size"], self.world.games["punch-quarry"]["motion"]["size"])
        self.assertEqual(row["badge"]["level"], "certified")
        self.assertIsNone(row["stages"])
        with urllib.request.urlopen(client.base + "/covers/" + row["cover"], timeout=5) as answer:
            self.assertTrue(answer.read().startswith(b"\x89PNG"))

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
        pin = self.world.games["punch-quarry"]["motion"]
        self.assertEqual(listing["store"], {"source": "motion", "id": "punch-quarry", "sha256": pin["sha256"],
                                            "url": pin["url"], "title": "Punch Quarry", "tracker": "0.3.0"})
        folder = self.world.games_dir / "motion-punch-quarry"
        self.assertTrue((folder / "app" / "project.godot").is_file() and (folder / "cover.png").is_file())
        self.assertEqual(client.hub.get("motion").entry("punch-quarry"), folder)
        self.assertEqual([p.name for p in self.world.games_dir.iterdir()], ["motion-punch-quarry"])
        self.assertEqual(list((self.world.home / "motion" / "downloads").iterdir()), [])
        state = client.state()
        self.assertEqual(state["notice"], "")
        self.assertEqual(state["sources"][0]["installed"], 1)
        self.assertEqual([s["title"] for s in state["sections"]], ["All games", "Installed"])
        self.assertEqual([row["id"] for row in client.shelf("installed")["rows"]], ["punch-quarry"])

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

    def test_a_download_that_is_not_the_file_pinned_is_refused(self) -> None:
        self.world.tracker().install()
        client = self.world.open()
        other = bytearray(self.world.files.files["punch-quarry-0.1.0.zip"])
        other[-1] ^= 1  # the same size, and not the same file
        self.world.files.files["punch-quarry-0.1.0.zip"] = bytes(other)
        client.press("/api/install", "punch-quarry")
        client.wait("punch-quarry", "get")
        end = time.monotonic() + 5
        while not client.row("punch-quarry")["error"] and time.monotonic() < end:
            time.sleep(0.02)
        self.assertEqual(client.row("punch-quarry")["error"], "The download is not the file the list of games names.")
        self.assertEqual(list(self.world.games_dir.iterdir()), [])

    def failing(self, data: bytes) -> str:
        """Installs a game whose zip is `data`, and returns what its row says went wrong."""
        self.world.tracker().install()
        self.world.add("odd", "Odd", data)
        client = self.world.open()
        client.press("/api/install", "odd")
        end = time.monotonic() + 5
        while time.monotonic() < end:
            row = client.row("odd")
            if row["state"] == "get" and row["error"]:
                break
            time.sleep(0.02)
        self.assertEqual(list(self.world.games_dir.iterdir()), [])
        return client.row("odd")["error"]

    def test_a_zip_may_not_write_outside_its_own_folder(self) -> None:
        self.assertIn("outside its own folder", self.failing(zipped({"game.json": "{}", "../../evil.sh": "x"})))

    def test_a_zip_may_not_hold_a_link(self) -> None:
        self.assertIn("a link", self.failing(zipped({"game.json": '{"command": "x"}'}, {"app": "/etc"})))

    def test_a_zip_with_no_game_json_or_nothing_to_start_is_no_game(self) -> None:
        self.assertIn("no game.json", self.failing(zipped({"readme.txt": "hello", "other.txt": "x"})))

    def test_a_game_json_with_no_command_is_refused(self) -> None:
        self.assertIn('no "command"', self.failing(zipped({"game.json": '{"title": "Odd"}'})))

    def test_room_is_asked_for_the_tracker_too_while_it_is_not_there(self) -> None:
        size = self.world.games["punch-quarry"]["motion"]["size"]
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

    def test_removing_takes_the_game_and_leaves_the_tracker(self) -> None:
        client = self.world.open()
        client.press("/api/install", "punch-quarry")
        client.wait("punch-quarry", "installed")
        self.assertEqual(client.press("/api/remove", "punch-quarry")[0], 200)
        client.wait("punch-quarry", "get")
        self.assertEqual(list(self.world.games_dir.iterdir()), [])
        self.assertEqual(client.store.tracker.version(), "0.3.0")
        self.assertEqual(client.press("/api/remove", "punch-quarry")[0], 400)

    def test_a_newer_file_in_the_index_is_offered_as_an_update(self) -> None:
        client = self.world.open()
        client.press("/api/install", "punch-quarry")
        client.wait("punch-quarry", "installed")
        self.assertFalse(client.row("punch-quarry")["update"])
        self.assertEqual(client.press("/api/update", "punch-quarry")[0], 400)
        client.store.close()
        # The index names another file now; the store is opened again, as it is each time.
        self.world.add("punch-quarry", "Punch Quarry", cartridge("Punch Quarry", {"app/new.gd": "extends Node\n"}),
                       version="0.2.0")
        client = self.world.open()
        row = client.row("punch-quarry")
        self.assertEqual((row["state"], row["update"]), ("installed", True))
        self.assertEqual(client.press("/api/update", "punch-quarry")[0], 200)
        end = time.monotonic() + 10
        while time.monotonic() < end:
            row = client.row("punch-quarry")
            if row["state"] == "installed" and not row["update"]:
                break
            time.sleep(0.02)
        self.assertEqual((row["state"], row["update"], row["error"]), ("installed", False, ""))
        self.assertTrue((self.world.games_dir / "motion-punch-quarry" / "app" / "new.gd").is_file())
        self.assertTrue(self.entry("punch-quarry")["store"]["url"].endswith("punch-quarry-0.2.0.zip"))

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
        for device, name in (("video10", "bcm2835-codec-decode"), ("video19", "pispbe-output"), ("video20", "rpi-hevc-dec")):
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
            end = time.monotonic() + 10
            while not client.row("punch-quarry")["error"] and time.monotonic() < end:
                time.sleep(0.02)
        row = client.row("punch-quarry")
        self.assertEqual(row["state"], "get")
        self.assertIn("hand tracker runs on could not be fetched", row["error"])
        self.assertEqual(list(self.world.games_dir.iterdir()), [])

    def test_an_installed_game_gone_from_the_index_is_still_listed_and_removed(self) -> None:
        client = self.world.open()
        client.press("/api/install", "punch-quarry")
        client.wait("punch-quarry", "installed")
        client.store.close()
        del self.world.games["punch-quarry"]
        client = self.world.open()
        self.assertEqual([(row["id"], row["title"], row["state"]) for row in client.shelf("installed")["rows"]],
                         [("punch-quarry", "Punch Quarry", "installed")])
        client.press("/api/remove", "punch-quarry")
        end = time.monotonic() + 5
        while (self.world.games_dir / "motion-punch-quarry").exists() and time.monotonic() < end:
            time.sleep(0.02)
        self.assertEqual([row["id"] for row in client.shelf()["rows"]], ["spark-parade"])


class MotionEntryTest(unittest.TestCase):
    """What the index may say of a game for the camera (catalogue.checked)."""

    GOOD = {"id": "punch-quarry", "title": "Punch Quarry", "author": "David Norman", "input": ["hands"],
            "tested_on": TESTED,
            "motion": {"url": "https://github.com/normand1/punch-quarry/releases/download/v0.1.0/punch-quarry-0.1.0.zip",
                       "sha256": "ab" * 32, "size": 1035362, "tracker": "0.3.0"}}

    def bad(self, **changes) -> str:
        entry = json.loads(json.dumps(self.GOOD))
        for key, value in changes.items():
            if key in entry["motion"] or key == "extra":
                entry["motion"][key] = value
            else:
                entry[key] = value
        with self.assertRaises(catalogue.BadEntry) as wrong:
            catalogue.checked(entry)
        return str(wrong.exception)

    def test_a_good_entry_is_kept_with_what_the_source_uses(self) -> None:
        entry = catalogue.checked(self.GOOD)
        self.assertEqual(entry["motion"], self.GOOD["motion"])
        self.assertEqual((entry["author"], entry["input"], entry["free"]), ("David Norman", ["hands"], True))
        self.assertNotIn("run", entry)

    def test_its_zip_must_be_in_a_release_on_github(self) -> None:
        for url in ("https://example.com/punch-quarry.zip", "http://github.com/a/b/releases/download/v1/x.zip",
                    "https://github.com/a/b/archive/main.zip", "https://github.com/a/b/releases/download/v1/x.tar.gz",
                    "https://github.com/a/b/releases/download/v1/../x.zip", 7):
            self.assertIn("motion.url", self.bad(url=url))

    def test_its_pins_must_be_whole(self) -> None:
        self.assertIn("motion.sha256", self.bad(sha256="AB" * 32))
        self.assertIn("motion.sha256", self.bad(sha256="ab" * 16))
        self.assertIn("motion.size", self.bad(size=0))
        self.assertIn("motion.tracker", self.bad(tracker="newest"))

    def test_it_is_played_with_the_hands_and_starts_as_its_own_game_json_says(self) -> None:
        self.assertIn("hands", self.bad(input=["pad"]))
        self.assertIn("no \"run\"", self.bad(run={"program": "x"}))
        self.assertIn("not more than one", self.bad(itch={"game": 1, "file": "x.zip"}))

    def test_an_index_with_such_entries_loads_whole_and_a_bad_one_is_left_out_alone(self) -> None:
        logged: list = []
        bad = dict(self.GOOD, id="bad", motion=dict(self.GOOD["motion"], url="https://example.com/x.zip"))
        index = {"format": catalogue.FORMAT, "games": [self.GOOD, bad, dict(self.GOOD, id="other")]}
        games = catalogue.parse(json.dumps(index), logged.append)
        self.assertEqual([game["id"] for game in games], ["punch-quarry", "other"])
        self.assertEqual(len(logged), 1)
        self.assertIn("leaving out bad", logged[0])

    def test_a_download_that_is_not_there_is_said_at_once(self) -> None:
        world = World(self)
        del world.files.files["punch-quarry-0.1.0.zip"]
        world.tracker().install()
        client = world.open()
        began = time.monotonic()
        client.press("/api/install", "punch-quarry")
        while not client.row("punch-quarry")["error"] and time.monotonic() < began + 5:
            time.sleep(0.02)
        self.assertIn("not where the list of games says (404)", client.row("punch-quarry")["error"])
        self.assertLess(time.monotonic() - began, 3)


if __name__ == "__main__":
    unittest.main()
