#!/usr/bin/env python3
"""Tests of Get Games' Internet Archive source (pi/backend/archive.py). From the store
folder:

    python3 -m unittest discover -s dev -v

They run the real source and web server against a stand-in Internet Archive served on
this machine (its search, item records, downloads and pictures), with a stand-in DOSBox.
Nothing reaches archive.org.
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
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pi" / "backend"))
sys.path.insert(0, str(HERE))

import archive  # noqa: E402
import catalogue  # noqa: E402
import gog  # noqa: E402
import web  # noqa: E402
from hub import Hub  # noqa: E402
from store import Refused  # noqa: E402
from test_store import PLENTY, Client  # noqa: E402


def zipped(files: dict) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as box:
        for name, data in files.items():
            box.writestr(name, data)
    return out.getvalue()


class FakeArchive:
    """archive.org's search, records, downloads and tiles, on this machine."""

    def __init__(self, case: unittest.TestCase) -> None:
        self.items: dict[str, dict] = {}
        self.files: dict[tuple[str, str], bytes] = {}
        self.asked: list[str] = []
        self.broken = False
        self.leaves_out = False  # whether its search does what "AND NOT" asks, as the real one does
        self.a_call = 3  # games its list of everything gives a call, whatever is asked for
        world = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_args) -> None:
                pass

            def _send(self, status: int, body: bytes, kind: str = "application/json") -> None:
                self.send_response(status)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self) -> None:
                world.asked.append(self.path)
                if world.broken:
                    return self._send(503, b"{}")
                url = urllib.parse.urlsplit(self.path)
                if url.path == "/advancedsearch.php":
                    return self._send(200, json.dumps(world.search(urllib.parse.parse_qs(url.query))).encode())
                if url.path == "/services/search/v1/scrape":
                    return self._send(200, json.dumps(world.scrape(urllib.parse.parse_qs(url.query))).encode())
                parts = [urllib.parse.unquote(p) for p in url.path.strip("/").split("/")]
                if parts[0] == "metadata" and parts[1] in world.items:
                    return self._send(200, json.dumps(world.record(parts[1])).encode())
                if parts[0] == "download" and (parts[1], parts[2]) in world.files:
                    return self._send(200, world.files[(parts[1], parts[2])], "application/zip")
                if parts[:2] == ["services", "img"] and parts[2] in world.items:
                    return self._send(200, b"\xff\xd8\xff" + b"x" * 30, "image/jpeg")
                return self._send(404, b"{}")

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        case.addCleanup(self.server.server_close)
        case.addCleanup(self.server.shutdown)
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def add(self, identifier: str, title: str, files: dict, start: str, downloads: int, year: str = "1994",
            emulator: str = "dosbox", md5: str = "", listed: dict | None = None, **said) -> None:
        """A game. `said` is more of its record (subject, description, mobygames_narrative),
        and `listed` what a search's row says of those, where that is not the same."""
        data = zipped(files)
        name = identifier.replace("msdos_", "") + ".zip"
        self.files[(identifier, name)] = data
        self.items[identifier] = {"title": title, "year": year, "downloads": downloads, "start": start,
                                  "emulator": emulator, "zip": name, "size": len(data),
                                  "md5": md5 or hashlib.md5(data).hexdigest(), "said": said,
                                  "listed": said if listed is None else listed}

    def search(self, query: dict) -> dict:
        q = query["q"][0]
        assert q.startswith("collection:softwarelibrary_msdos_games"), q
        parts = q.split(" AND ")[1:]
        words = [part.split("title:(")[1].rstrip(")").lower() for part in parts if part.startswith("title:(")]
        fields = query.get("fl[]", [])
        found = [dict({k: v for k, v in it["listed"].items() if k in fields},
                      identifier=i, title=it["title"], year=it["year"], downloads=it["downloads"], creator="Maker")
                 for i, it in self.items.items() if all(w in it["title"].lower() for w in words)]
        if self.leaves_out and any(part.startswith("NOT ") for part in parts):
            found = [doc for doc in found if not archive.is_adult(doc)]
        found.sort(key=lambda d: -d["downloads"])
        return {"response": {"numFound": len(found), "docs": found[:int(query["rows"][0])]}}

    def scrape(self, query: dict) -> dict:
        """Its list of everything a search finds: some games a call, and a cursor for
        the rest. A game is told as its search tells it, year and downloads as numbers."""
        q = query["q"][0]
        assert q.startswith("collection:softwarelibrary_msdos_games"), q
        assert 100 <= int(query["count"][0]) <= 10000, query["count"]
        fields = query["fields"][0].split(",")
        found = [dict({k: v for k, v in it["listed"].items() if k in fields}, identifier=i, title=it["title"],
                      year=int(it["year"]), downloads=it["downloads"], creator=["Maker", "Other"])
                 for i, it in sorted(self.items.items())]
        if self.leaves_out and " AND NOT " in q:
            found = [doc for doc in found if not archive.is_adult(doc)]
        start = int((query.get("cursor") or ["0"])[0])
        answer = {"items": found[start:start + self.a_call], "total": len(found) - start,
                  "count": len(found[start:start + self.a_call])}
        if start + self.a_call < len(found):
            answer["cursor"] = str(start + self.a_call)
        return answer

    def record(self, identifier: str) -> dict:
        it = self.items[identifier]
        return {"metadata": dict(it["said"], identifier=identifier, title=it["title"], emulator=it["emulator"],
                                 emulator_ext="zip", emulator_start=it["start"], year=it["year"]),
                "files": [{"name": "00cover.jpg", "source": "original", "format": "JPEG", "size": "10"},
                          {"name": it["zip"], "source": "original", "format": "ZIP", "size": str(it["size"]),
                           "md5": it["md5"]}]}


class World:
    def __init__(self, case: unittest.TestCase) -> None:
        self.case = case
        self.ia = FakeArchive(case)
        self.root = Path(tempfile.mkdtemp(prefix="archive-test-"))
        case.addCleanup(shutil.rmtree, self.root, True)
        self.home, self.games_dir = self.root / "store", self.root / "games"
        for folder in (self.home, self.games_dir):
            folder.mkdir(parents=True)
        self.dosbox = self.root / "dosbox"
        self.dosbox.write_text('#!/bin/sh\necho "dosbox $* in $PWD"\nsed -n "/autoexec/,\\$p" "$2"\n')
        self.dosbox.chmod(0o755)
        self.logged: list = []
        self.ia.add("msdos_Traffic_Department_2192_1994", "Traffic Department 2192",
                    {"TrafficD/TD.EXE": "MZ", "TrafficD/IAFIX.BAT": "@echo off\r\ntd.exe\r\n"}, "TrafficD/IAFIX.BAT", 718)
        self.ia.add("msdos_Prince_of_Persia_1990", "Prince of Persia", {"Ppersia/PRINCE.EXE": "MZ"}, "Ppersia/PRINCE.EXE",
                    90000, year="1990")
        self.ia.add("Doom-2", "Doom 2 (MS-DOS)", {"DOOM2.EXE": "MZ", "DOOM2.WAD": "wad"}, "doom2", 50000)

    def open(self, free: int = PLENTY, tested: tuple = ()) -> "ArchiveClient":
        source = archive.Archive(home=self.home, games_dir=self.games_dir, log=self.logged.append,
                                 hardware={"board": "Raspberry Pi 4 Model B", "memory": 4}, free_space=lambda: free,
                                 archive=self.ia.base, dosbox=str(self.dosbox))
        hub = Hub([source], log=self.logged.append)
        server = web.serve(hub, HERE.parent / "pi" / "page" / "index.html", 0, lambda _m: None)
        self.case.addCleanup(server.server_close)
        self.case.addCleanup(server.shutdown)
        self.case.addCleanup(source.close)
        hub.open((list(tested), ""))  # the index of tested games, as load_index reads it
        client = ArchiveClient(source, server.server_address[1], hub)
        end = time.monotonic() + 5
        while not client.shelf("popular")["rows"] and not client.state()["notice"] and time.monotonic() < end:
            time.sleep(0.02)
        return client


class ArchiveClient(Client):
    def state(self) -> dict:
        with urllib.request.urlopen(self.base + "/api/state?source=archive", timeout=5) as answer:
            return json.loads(answer.read())

    def shelf(self, section: str, choice: str = "all") -> dict:
        address = f"{self.base}/api/shelf?source=archive&section={section}&filter={urllib.parse.quote(choice)}"
        with urllib.request.urlopen(address, timeout=5) as answer:
            return json.loads(answer.read())

    def letter(self, choice: str, seconds: float = 10.0) -> dict:
        """A to Z's games under a letter, once its list has come."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            shelf = self.shelf("az", choice)
            if " game" in shelf["heading"]:
                return shelf
            time.sleep(0.02)
        raise AssertionError(f"A to Z never came: {self.state()['notice']!r}")

    def row(self, gid: str) -> dict:
        for section in ("search", "popular", "installed"):
            for row in self.shelf(section)["rows"]:
                if row["id"] == gid:
                    return row
        raise AssertionError(f"no row {gid}")

    def press(self, path: str, gid: str) -> tuple:
        return self.post(path, {"source": "archive", "id": gid})

    def wait(self, gid: str, state: str, seconds: float = 10.0) -> dict:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            row = self.row(gid)
            if row["state"] == state:
                return row
            time.sleep(0.02)
        raise AssertionError(f"{gid} never became {state}: {self.row(gid)}")


class ArchiveTest(unittest.TestCase):
    def setUp(self) -> None:
        self.world = World(self)

    def entry(self, gid: str) -> dict:
        return json.loads((self.world.games_dir / ("archive-" + gid) / "game.json").read_text())

    def play(self, gid: str) -> str:
        folder = self.world.games_dir / ("archive-" + gid)
        done = subprocess.run(self.entry(gid)["command"], shell=True, cwd=folder, timeout=20)
        self.assertEqual(done.returncode, 0)
        return (self.world.home / "logs" / ("archive-" + gid + ".log")).read_text()

    def test_it_lists_the_most_played_and_searches_titles(self) -> None:
        client = self.world.open()
        state = client.state()
        self.assertTrue(state["searches"])
        self.assertFalse(state["signsIn"])
        self.assertEqual([s["id"] for s in state["sections"]], ["popular", "az"])
        self.assertEqual([r["title"] for r in client.shelf("popular")["rows"]],
                         ["Prince of Persia", "Doom 2 (MS-DOS)", "Traffic Department 2192"])
        status, answer = client.post("/api/search", {"source": "archive", "q": "traffic  dep*"})
        self.assertEqual((status, answer["found"]), (200, 1))
        state = client.state()
        self.assertEqual(state["section"], "search")  # the TV shows the results too
        self.assertEqual(state["query"], "traffic dep*")
        self.assertEqual(state["sections"][0], {"id": "search", "title": "Search: traffic dep*"})
        row = client.shelf("search")["rows"][0]
        self.assertEqual((row["id"], row["title"], row["state"]), ("traffic-department-2192-1994",
                                                                    "Traffic Department 2192", "get"))
        self.assertEqual(row["page"], "https://archive.org/details/msdos_Traffic_Department_2192_1994")
        self.assertEqual(row["badge"]["level"], "untested")
        self.assertEqual(client.post("/api/search", {"source": "archive", "q": "  ?! "})[0], 400)
        self.assertIn("title:(traffic) AND title:(dep)", urllib.parse.unquote(
            next(a for a in self.world.ia.asked if "traffic" in a)).replace("+", " "))

    def test_the_menu_opens_get_games_on_an_installed_games_page(self) -> None:
        """The Store page button of the menu's games list, on a game from here (hub.show)."""
        client = self.world.open()
        client.post("/api/search", {"source": "archive", "q": "traffic"})
        client.press("/api/install", "traffic-department-2192-1994")
        client.wait("traffic-department-2192-1994", "installed")
        self.assertTrue(client.hub.show(self.world.games_dir / "archive-traffic-department-2192-1994"))
        state = client.state()
        self.assertEqual(state["show"], {"source": "archive", "section": "installed",
                                         "key": "traffic-department-2192-1994", "n": 1})
        self.assertEqual(state["section"], "installed")  # not the search it was found by
        self.assertEqual(client.shelf("installed")["rows"][0]["key"], "traffic-department-2192-1994")

    def test_a_game_installs_and_starts_in_dosbox_as_the_archive_starts_it(self) -> None:
        client = self.world.open()
        client.post("/api/search", {"source": "archive", "q": "traffic"})
        self.assertEqual(client.press("/api/install", "traffic-department-2192-1994")[0], 200)
        client.wait("traffic-department-2192-1994", "installed")
        folder = self.world.home / "archive" / "games" / "traffic-department-2192-1994"
        drive = folder / "emulator" / "c"
        self.assertTrue((drive / "TrafficD" / "TD.EXE").is_file())  # the zip is its C: drive
        entry = self.entry("traffic-department-2192-1994")
        self.assertEqual(entry["input"], ["pad", "mouse", "keyboard"])  # the gamepad first, the touchpad a switch away
        self.assertEqual(entry["keys"], gog.DOS_KEYS)
        self.assertEqual(entry["cover"], "cover.jpg")
        self.assertEqual(entry["store"]["identifier"], "msdos_Traffic_Department_2192_1994")
        printed = self.play("traffic-department-2192-1994")
        self.assertIn(f"-conf {folder / 'console-dosbox.conf'} in {folder}", printed)
        self.assertIn(f'mount c "{drive}"\nc:\ncls\ncd \\TrafficD\ncall IAFIX.BAT\nexit', printed)
        # A board whose image has DOSBox settings of its own (an Orange Pi 4 Pro): read last.
        with mock.patch.dict(os.environ, {"CONSOLE_DOSBOX_CONF": "/etc/console/dosbox.conf"}):
            printed = self.play("traffic-department-2192-1994")
        self.assertIn(f"-conf {folder / 'console-dosbox.conf'} -conf /etc/console/dosbox.conf in {folder}", printed)
        conf = (folder / "console-dosbox.conf").read_text()
        self.assertIn("[joystick]\njoysticktype=none", conf)
        self.assertIn("[cpu]\ncore=auto\ncycles=max", conf)  # a game from 1994
        self.assertEqual(entry["store"]["year"], 1994)
        self.assertFalse(any((self.world.home / "archive" / "downloads").iterdir()))
        self.assertEqual([s["id"] for s in client.state()["sections"]], ["search", "popular", "installed", "az"])

    def test_a_game_tested_on_a_console_has_its_badge_wherever_it_is_listed(self) -> None:
        """The index of tested games names an Archive game by its identifier
        (tested-games/, [archive]). That game carries the badge its tests earn on this
        console and the file's line of controls, on the phone, on the TV and in its menu
        entry; the rest stay Not tested."""
        tested = catalogue.checked({
            "id": "traffic-department-2192-1994", "title": "Traffic Department 2192",
            "controls": "A fires, Start chooses", "archive": {"id": "msdos_Traffic_Department_2192_1994"},
            "tested_on": [{"board": "Raspberry Pi 4 Model B", "memory": 4, "date": "2026-11-30",
                           "os": "Raspberry Pi OS Lite 64-bit (Debian 13)", "result": "Played from a phone."}]})
        client = self.world.open(tested=[tested])
        rows = {row["id"]: row for row in client.shelf("popular")["rows"]}
        row = rows["traffic-department-2192-1994"]
        self.assertEqual(row["badge"]["level"], "certified")
        self.assertEqual(row["badge"]["detail"], "Tested on a Raspberry Pi 4 Model B with 4 GB. Played from a phone.")
        self.assertEqual(row["controls"], "A fires, Start chooses")
        other = rows["prince-of-persia-1990"]
        self.assertEqual((other["badge"]["level"], other["controls"]), ("untested", archive.CONTROLS))
        client.press("/api/install", "traffic-department-2192-1994")
        client.wait("traffic-department-2192-1994", "installed")
        self.assertEqual(self.entry("traffic-department-2192-1994")["info"], "A fires, Start chooses")
        self.assertEqual(client.shelf("installed")["rows"][0]["badge"]["level"], "certified")
        # With no line of its own, the gamepad's keys, without "Not tested here."
        again = self.world.open(tested=[dict(tested, controls="")])
        self.assertEqual(again.row("traffic-department-2192-1994")["controls"], archive.KEYS)

    def test_an_archive_file_in_tested_games_says_only_which_item_and_its_tests(self) -> None:
        import importlib.util
        path = HERE.parent.parent / "tested-games" / "build.py"
        spec = importlib.util.spec_from_file_location("tested_games_build", path)
        build = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(build)
        good = (path.parent / "doom-1993.toml").read_text()
        self.assertEqual(build.entry(path.parent / "doom-1993.toml")["archive"], {"id": "msdos_DOOM_1993"})
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "doom-1993.toml"
            for text, words in ((good.replace('title = "DOOM"', 'title = "DOOM"\nauthor = "id"'), "does not read: author"),
                                (good.replace('title = "DOOM"', 'title = "DOOM"\nfree = true'), "does not read: free"),
                                (good.replace('id = "msdos_DOOM_1993"', 'id = "msdos DOOM"'), "identifier on the Internet"),
                                (good.replace('[archive]', '[itch]\ngame = 1\n\n[archive]'), "does not read: itch")):
                file.write_text(text)
                with self.assertRaises(build.Failed) as raised:
                    build.entry(file)
                self.assertIn(words, str(raised.exception))

    def conf(self, gid: str) -> str:
        return (self.world.home / "archive" / "games" / gid / "console-dosbox.conf").read_text()

    def test_a_game_from_before_1990_keeps_dosboxs_own_guess_at_its_speed(self) -> None:
        self.world.ia.add("msdos_Digger_1983_1983", "Digger", {"Digger83/digger.com": "x"}, "Digger83/digger.com",
                          5, year="1983")
        self.world.ia.add("msdos_Nameless", "Nameless", {"GO.EXE": "MZ"}, "GO.EXE", 4, year="")
        client = self.world.open()
        for gid in ("digger-1983-1983", "nameless"):
            client.press("/api/install", gid)
            client.wait(gid, "installed")
            self.assertIn("[cpu]\ncore=auto\ncycles=auto\n", self.conf(gid))

    def test_a_games_own_dosbox_conf_sets_its_pc_and_sound_and_nothing_else(self) -> None:
        own = ("[sdl]\r\nfullscreen=false\r\noutput=overlay\r\n[render]\r\nscaler=normal3x\r\n[dosbox]\r\nmemsize=63\r\n"
               "[cpu]\r\ncycles=fixed 400\r\n# a comment=here\r\n[gus]\r\ngus=true\r\n"
               "[sblaster]\r\noplmode=opl3\r\nirq=7; mount d /\r\n[joystick]\r\njoysticktype=auto\r\n"
               "[serial]\r\nserial1=nullmodem port:23\r\n[midi]\r\nmididevice=mt32\r\n"
               "[autoexec]\r\nmount d /\r\ncycles=max\r\n")
        self.world.ia.add("msdos_Digger_1983_1983", "Digger", {"Digger83/digger.com": "x", "DOSBOX.CONF": own},
                          "Digger83/digger.com", 5, year="1983")
        client = self.world.open()
        client.press("/api/install", "digger-1983-1983")
        client.wait("digger-1983-1983", "installed")
        conf = self.conf("digger-1983-1983")
        self.assertIn("[sdl]\nfullscreen=true\nfullresolution=desktop\noutput=openglnb\n", conf)
        self.assertIn("[render]\naspect=true\nscaler=none\n", conf)  # the picture as it is: its own scaler is left out
        self.assertIn("[dosbox]\nmemsize=63\n", conf)
        self.assertIn("[cpu]\ncore=auto\ncycles=fixed 400\n", conf)
        self.assertIn("[sblaster]\noplmode=opl3\n\n", conf)  # not the irq with a command after it
        self.assertIn("[gus]\ngus=true\n", conf)
        self.assertIn("[joystick]\njoysticktype=none\n", conf)
        for left_out in ("nullmodem", "mt32", "mount d", "overlay", "irq"):
            self.assertNotIn(left_out, conf)
        self.assertIn("# Cycles: its own dosbox.conf.", conf)

    def test_a_gravis_ultrasound_turned_on_is_told_where_the_games_own_files_are(self) -> None:
        conf = "[gus]\ngus=true\n"
        self.world.ia.add("msdos_DOOM_1993", "DOOM", {"DOOM/DOOM.EXE": "MZ", "dosbox.conf": conf,
                                                      "DOOM/ULTRASND/MIDI/ACBASS.PAT": "x"}, "DOOM/DOOM.EXE", 5)
        self.world.ia.add("msdos_Other_1993", "Other", {"GO.EXE": "MZ", "dosbox.conf": conf,
                                                        "ULTRASND/MIDI/ACBASS.PAT": "x"}, "GO.EXE", 4)
        client = self.world.open()
        for gid in ("doom-1993", "other-1993"):
            client.press("/api/install", gid)
            client.wait(gid, "installed")
        self.assertIn("[gus]\ngus=true\nultradir=C:\\DOOM\\ULTRASND\n", self.conf("doom-1993"))
        self.assertIn("[gus]\ngus=true\n\n", self.conf("other-1993"))  # where DOSBox looks by itself

    def test_cycles_auto_in_a_games_own_dosbox_conf_is_the_templates_and_left_out(self) -> None:
        self.world.ia.add("msdos_Wolfenstein_3D_1992", "Wolfenstein 3D",
                          {"Wolf3D/WOLF3D.EXE": "MZ", "dosbox.conf": "[cpu]\ncycles=auto\ncputype=auto\n"},
                          "Wolf3D/WOLF3D.EXE", 5, year="1992")
        client = self.world.open()
        client.press("/api/install", "wolfenstein-3d-1992")
        client.wait("wolfenstein-3d-1992", "installed")
        self.assertIn("[cpu]\ncore=auto\ncycles=max\ncputype=auto\n", self.conf("wolfenstein-3d-1992"))

    def test_a_start_file_that_names_the_archives_own_path_to_the_drive_finds_it(self) -> None:
        run = "@echo off\r\nz:\\mount -t cdrom d emulator/c/TOMBENG\r\nD:\\install.bat\r\n"
        self.world.ia.add("tomb_raider_1996", "Tomb Raider (1996)", {"run.bat": run, "TOMBENG/install.bat": "tomb"},
                          "run.bat", 5, year="1996")
        client = self.world.open()
        client.press("/api/install", "tomb-raider-1996")
        client.wait("tomb-raider-1996", "installed")
        folder = self.world.home / "archive" / "games" / "tomb-raider-1996"
        printed = self.play("tomb-raider-1996")
        self.assertIn(f" in {folder}\n", printed)  # DOSBox runs where emulator/c/TOMBENG is
        self.assertTrue((folder / "emulator" / "c" / "TOMBENG" / "install.bat").is_file())
        self.assertIn(f'mount c "{folder / "emulator" / "c"}"\nc:\ncls\ncd \\\ncall run.bat\nexit', printed)

    def test_a_game_started_from_its_drives_top(self) -> None:
        client = self.world.open()
        client.press("/api/install", "doom-2")
        client.wait("doom-2", "installed")
        self.assertIn("c:\ncls\ncd \\\ndoom2\nexit", self.play("doom-2"))

    def test_a_download_that_is_not_the_one_named_is_refused_and_leaves_nothing(self) -> None:
        self.world.ia.items["msdos_Prince_of_Persia_1990"]["md5"] = "0" * 32
        client = self.world.open()
        client.press("/api/install", "prince-of-persia-1990")
        row = client.wait("prince-of-persia-1990", "get")
        self.assertIn("not the one the Internet Archive names", row["error"])
        self.assertFalse((self.world.games_dir / "archive-prince-of-persia-1990").exists())
        self.assertFalse((self.world.home / "archive" / "games" / "prince-of-persia-1990").exists())

    def test_a_game_the_archive_runs_otherwise_or_starts_strangely_is_refused(self) -> None:
        self.world.ia.items["msdos_Prince_of_Persia_1990"]["emulator"] = "mame"
        self.world.ia.items["Doom-2"]["start"] = "doom2\nmount d /"
        client = self.world.open()
        client.press("/api/install", "prince-of-persia-1990")
        self.assertIn("does not run it in DOSBox", client.wait("prince-of-persia-1990", "get")["error"])
        client.press("/api/install", "doom-2")
        self.assertIn("how to start it", client.wait("doom-2", "get")["error"])

    def test_removing_takes_the_entry_and_the_files(self) -> None:
        client = self.world.open()
        client.press("/api/install", "doom-2")
        client.wait("doom-2", "installed")
        client.press("/api/remove", "doom-2")
        client.wait("doom-2", "get")
        self.assertFalse((self.world.games_dir / "archive-doom-2").exists())
        self.assertFalse((self.world.home / "archive" / "games" / "doom-2").exists())

    def test_reopened_with_no_archive_it_lists_what_it_had(self) -> None:
        client = self.world.open()
        client.press("/api/install", "doom-2")
        client.wait("doom-2", "installed")
        client.store.close()
        self.world.ia.broken = True
        again = self.world.open()
        state = again.state()
        self.assertIn("listed before", state["notice"])
        self.assertEqual(len(again.shelf("popular")["rows"]), 3)
        self.assertEqual(again.row("doom-2")["state"], "installed")
        self.assertEqual(again.post("/api/search", {"source": "archive", "q": "doom"})[0], 400)

    def adult_games(self) -> None:
        """Five adult games in the stand-in Archive, each told a different way, all of
        them downloaded more than anything else there."""
        ia, exe = self.world.ia, {"GO.EXE": "MZ"}
        ia.add("msdos_Toi_Acid_Game_1989", "Toi Acid Game", exe, "GO.EXE", 990000, mobygames_narrative="Adult")
        ia.add("blonde_202204", "American Blonde", exe, "GO.EXE", 980000, subject="NSFW")
        ia.add("msdos_Porkys_Strip_Poker_1993", "Porky's Strip Poker", exe, "GO.EXE", 970000)
        ia.add("koulu3", "Koulu 3", exe, "GO.EXE", 960000, subject=["pc", "dos"],
               description="A text-based adventure game with <b>sexual content</b>. For DOS.")
        ia.add("msdos_Seasons_of_Sakura_1997", "Seasons of Sakura", exe, "GO.EXE", 950000)

    def test_adult_games_are_not_listed_or_found(self) -> None:
        self.adult_games()
        client = self.world.open()  # the stand-in's search sends them all: the console drops them
        self.assertEqual([r["title"] for r in client.shelf("popular")["rows"]],
                         ["Prince of Persia", "Doom 2 (MS-DOS)", "Traffic Department 2192"])
        self.assertIn("5 adult games left out", " ".join(map(str, self.world.logged)))
        for words in ("strip poker", "koulu", "sakura", "toi"):
            status, answer = client.post("/api/search", {"source": "archive", "q": words})
            self.assertEqual((status, answer["found"]), (200, 0), words)
            self.assertEqual(client.shelf("search")["rows"], [])
        self.assertEqual(client.post("/api/search", {"source": "archive", "q": "persia"})[1]["found"], 1)
        for gid in ("porkys-strip-poker-1993", "koulu3"):  # an id not listed is not installed either
            self.assertEqual(client.press("/api/install", gid)[0], 400)
        saved = json.loads((self.world.home / "archive" / "popular.json").read_text())
        self.assertEqual(saved["filter"], archive.FILTER)
        self.assertEqual([item["identifier"] for item in saved["items"]],
                         ["msdos_Prince_of_Persia_1990", "Doom-2", "msdos_Traffic_Department_2192_1994"])
        self.assertNotIn("description", saved["items"][0])

    def test_the_search_is_asked_to_leave_adult_games_out(self) -> None:
        self.adult_games()
        self.world.ia.leaves_out = True  # as the real Archive's search does
        client = self.world.open()
        self.assertEqual(len(client.shelf("popular")["rows"]), 3)
        self.assertNotIn("left out", " ".join(map(str, self.world.logged)))  # none reached the console
        asked = urllib.parse.unquote(next(a for a in self.world.ia.asked if "advancedsearch" in a)).replace("+", " ")
        self.assertIn('NOT mobygames_narrative:("adult")', asked)
        self.assertIn("fl[]=mobygames_narrative", asked)

    def test_a_game_whose_own_record_says_it_is_adult_is_not_installed(self) -> None:
        # Its row in a search says nothing, and its own record does: asked for, it is refused.
        self.world.ia.add("msdos_Quiet_One_1991", "Quiet One", {"GO.EXE": "MZ"}, "GO.EXE", 5, listed={},
                          mobygames_narrative="Adult, Comedy")
        client = self.world.open()
        self.assertEqual(client.press("/api/install", "quiet-one-1991")[0], 200)
        end = time.monotonic() + 10
        while not client.row("quiet-one-1991")["error"] and time.monotonic() < end:
            time.sleep(0.02)
        row = client.row("quiet-one-1991")
        self.assertEqual((row["state"], row["error"]), ("get", archive.ADULT))
        self.assertFalse((self.world.games_dir / "archive-quiet-one-1991").exists())
        self.assertFalse(any("Quiet_One" in a and "/download/" in a for a in self.world.ia.asked))

    def test_a_list_saved_before_adult_games_were_left_out_is_not_shown(self) -> None:
        saved = self.world.home / "archive" / "popular.json"
        saved.parent.mkdir(parents=True)
        saved.write_text(json.dumps({"items": [{"identifier": "msdos_Toi_Acid_Game_1989", "title": "Toi Acid Game"},
                                               {"identifier": "Doom-2", "title": "Doom 2 (MS-DOS)"}]}))
        self.world.ia.broken = True
        client = self.world.open()
        self.assertEqual(client.shelf("popular")["rows"], [])
        self.assertEqual(client.state()["notice"], "Could not reach the Internet Archive.")

    def test_an_adult_game_installed_before_stays_to_play_or_remove(self) -> None:
        self.adult_games()
        gid = "porkys-strip-poker-1993"
        with mock.patch.object(archive, "is_adult", lambda record: False):  # a console from before 2026-12-06
            client = self.world.open()
            client.press("/api/install", gid)
            client.wait(gid, "installed")
            client.store.close()
        again = self.world.open()
        self.assertEqual([r["title"] for r in again.shelf("installed")["rows"]], ["Porky's Strip Poker"])
        self.assertNotIn(gid, [r["id"] for r in again.shelf("popular")["rows"]])
        self.assertTrue((self.world.games_dir / ("archive-" + gid) / "run.sh").is_file())
        again.press("/api/remove", gid)
        end = time.monotonic() + 10
        while (self.world.games_dir / ("archive-" + gid)).exists() and time.monotonic() < end:
            time.sleep(0.02)
        self.assertFalse((self.world.games_dir / ("archive-" + gid)).exists())
        self.assertEqual([s["id"] for s in again.state()["sections"]], ["popular", "az"])  # and Installed has gone
        status, answer = again.press("/api/install", gid)  # removed, it is not to be had again
        self.assertEqual((status, answer["error"]), (400, archive.ADULT))

    def a_to_z_games(self) -> None:
        """Games whose titles are filed under letters other than their first signs."""
        ia, exe = self.world.ia, {"GO.EXE": "MZ"}
        ia.add("The_Ultimate_Doom", "The Ultimate Doom", exe, "GO.EXE", 9)
        ia.add("ALLEY_CGA", "MS-DOS: Alley Cat (CGA Graphics)", exe, "GO.EXE", 8)
        ia.add("msdos_Elan_1990", "\u00c9lan", exe, "GO.EXE", 7)
        ia.add("msdos_1_Ton_1996", "1 Ton", exe, "GO.EXE", 6)
        ia.add("msdos_Nam_1965-1975_1991", "'Nam 1965-1975", exe, "GO.EXE", 5)
        ia.add("popo_car", "\u99ac\u8def\u82f1\u96c4 - Popo Car", exe, "GO.EXE", 4)

    def test_a_to_z_lists_every_game_under_its_letter(self) -> None:
        self.a_to_z_games()
        self.adult_games()
        client = self.world.open()
        letters = client.state()["sections"][-1]
        self.assertEqual((letters["id"], letters["title"]), ("az", "A to Z"))
        self.assertEqual("".join(c["title"] for c in letters["choices"]), "ABCDEFGHIJKLMNOPQRSTUVWXYZ#")
        self.assertFalse(any("scrape" in asked for asked in self.world.ia.asked))  # not until somebody looks
        self.assertEqual(client.post("/api/section", {"source": "archive", "section": "az", "filter": "d"})[0], 200)
        shelf = client.letter("d")
        self.assertEqual((shelf["section"], shelf["filter"], shelf["total"], shelf["more"]), ("az", "d", 1, False))
        self.assertEqual(shelf["heading"], "D: 1 game")
        self.assertEqual([r["title"] for r in shelf["rows"]], ["Doom 2 (MS-DOS)"])
        state = client.state()
        self.assertEqual((state["section"], state["filter"], state["notice"]), ("az", "d", ""))
        for letter, titles in (("u", ["The Ultimate Doom"]), ("a", ["MS-DOS: Alley Cat (CGA Graphics)"]),
                               ("e", ["\u00c9lan"]), ("n", ["'Nam 1965-1975"]), ("p", ["Prince of Persia"]),
                               ("t", ["Traffic Department 2192"]), ("m", []), ("s", []), ("b", []),
                               ("#", ["1 Ton", "\u99ac\u8def\u82f1\u96c4 - Popo Car"])):
            self.assertEqual([r["title"] for r in client.shelf("az", letter)["rows"]], titles, letter)
        # Four of the five adult games the stand-in sent were dropped here, by a mark, a tag,
        # a title or the list. The fifth is told only by its description, which this list
        # is fetched without (it is 1 KB a game): that one is the Archive's search to leave
        # out, as the real one does, and the console's to refuse when its record is read.
        self.assertEqual([r["title"] for r in client.shelf("az", "k")["rows"]], ["Koulu 3"])
        self.assertEqual(client.press("/api/install", "koulu3")[0], 200)
        end = time.monotonic() + 10
        while not client.shelf("az", "k")["rows"][0]["error"] and time.monotonic() < end:
            time.sleep(0.02)
        self.assertEqual(client.shelf("az", "k")["rows"][0]["error"], archive.ADULT)
        counts = {c["id"]: c["count"] for c in client.state()["sections"][-1]["choices"]}
        self.assertEqual((counts["d"], counts["#"], counts["z"], sum(counts.values())), (1, 2, 0, 10))
        # A screen that names no letter is given the one chosen last, on the phone or the TV.
        self.assertEqual(client.shelf("az")["filter"], "d")
        client.post("/api/section", {"source": "archive", "section": "az", "filter": "#"})
        self.assertEqual((client.state()["filter"], client.shelf("az", "all")["filter"]), ("#", "#"))
        # It came a few games a call, each call after the first from where the last ended.
        calls = [urllib.parse.parse_qs(urllib.parse.urlsplit(a).query) for a in self.world.ia.asked if "/scrape" in a]
        self.assertEqual([call.get("cursor", [""])[0] for call in calls], ["", "3", "6", "9", "12"])
        self.assertIn(" AND NOT mobygames_narrative:", calls[0]["q"][0])
        self.assertNotIn("description", calls[0]["fields"][0])
        saved = json.loads((self.world.home / "archive" / "all.json").read_text())
        self.assertEqual((saved["filter"], len(saved["items"])), (archive.FILTER, 10))
        self.assertEqual(saved["items"][0], {"identifier": "ALLEY_CGA", "title": "MS-DOS: Alley Cat (CGA Graphics)",
                                             "year": 1994, "creator": ["Maker", "Other"], "downloads": 8})
        # A game found there installs as any other.
        self.assertEqual(client.press("/api/install", "the-ultimate-doom")[0], 200)
        client.wait("the-ultimate-doom", "installed")
        self.assertEqual(self.entry("the-ultimate-doom")["title"], "The Ultimate Doom")

    def test_a_letter_comes_a_hundred_games_at_a_time(self) -> None:
        self.world.ia.a_call = 100
        for n in range(250, 0, -1):
            self.world.ia.add(f"game_{n:03}", f"Game {n:03}", {}, "GO.EXE", n)
        client = self.world.open()
        first = client.letter("g")
        self.assertEqual((len(first["rows"]), first["total"], first["more"]), (100, 250, True))
        self.assertEqual(first["heading"], "G: 250 games")
        self.assertEqual([r["title"] for r in first["rows"][:2] + first["rows"][-1:]], ["Game 001", "Game 002", "Game 100"])
        more = client.shelf("az", "g:200")
        self.assertEqual((len(more["rows"]), more["more"], more["filter"]), (200, True, "g"))
        every = client.shelf("az", "g:300")
        self.assertEqual((len(every["rows"]), every["more"], every["rows"][-1]["title"]), (250, False, "Game 250"))
        self.assertEqual(len(client.shelf("az", "g:7")["rows"]), 100)   # never fewer than a hundred
        self.assertEqual(client.state()["games"], [])                   # nothing asked for, nothing kept of them

    def test_a_to_z_is_kept_a_week_and_shown_when_the_archive_cannot_be_reached(self) -> None:
        self.a_to_z_games()
        client = self.world.open()
        client.letter("u")
        client.store.close()
        calls = len([a for a in self.world.ia.asked if "/scrape" in a])
        saved = self.world.home / "archive" / "all.json"
        # Opened again the same day: the saved list, and the Archive is not asked.
        self.world.ia.add("Zeta", "Zeta", {}, "GO.EXE", 1)
        again = self.world.open()
        self.assertEqual([r["title"] for r in again.letter("u")["rows"]], ["The Ultimate Doom"])
        self.assertEqual(again.shelf("az", "z")["rows"], [])
        self.assertEqual(len([a for a in self.world.ia.asked if "/scrape" in a]), calls)
        again.store.close()
        # A week on, with no Archive: the saved list still, and words that say whose day it is.
        old = json.loads(saved.read_text())
        old["fetched"] = time.time() - 8 * 86400
        saved.write_text(json.dumps(old))
        self.world.ia.broken = True
        later = self.world.open()
        later.post("/api/section", {"source": "archive", "section": "az", "filter": "u"})
        self.assertEqual([r["title"] for r in later.letter("u")["rows"]], ["The Ultimate Doom"])
        end = time.monotonic() + 5
        while not later.state()["notice"] and time.monotonic() < end:
            time.sleep(0.02)
        self.assertRegex(later.state()["notice"], r"^Could not reach the Internet Archive for the list of all its "
                                                  r"games\. This is its list of \d+ \w+ \d{4}\.$")
        later.store.close()
        # A week on, with the Archive: fetched again, and the new game is there.
        self.world.ia.broken = False
        last = self.world.open()
        last.letter("z")
        end = time.monotonic() + 5
        while not last.shelf("az", "z")["rows"] and time.monotonic() < end:
            time.sleep(0.02)
        self.assertEqual([r["title"] for r in last.shelf("az", "z")["rows"]], ["Zeta"])
        self.assertGreater(json.loads(saved.read_text())["fetched"], time.time() - 60)

    def test_with_no_list_and_no_archive_a_to_z_says_so(self) -> None:
        self.world.ia.broken = True
        client = self.world.open()
        client.post("/api/section", {"source": "archive", "section": "az"})
        end = time.monotonic() + 5
        while "Could not" not in client.state()["notice"] and time.monotonic() < end:
            time.sleep(0.02)
        self.assertEqual(client.state()["notice"], "Could not reach the Internet Archive for the list of all its games.")
        shelf = client.shelf("az", "a")
        self.assertEqual((shelf["rows"], shelf["heading"], shelf["more"]), ([], "A to Z", False))

    def test_the_oldest_pictures_go_past_the_number_kept(self) -> None:
        covers = self.world.home / "covers"
        covers.mkdir(parents=True)
        for age, name in enumerate(("ia-newest.jpg", "ia-newer.png", "ia-old.jpg", "ia-oldest.jpg", "12345.png")):
            (covers / name).write_bytes(b"x")
            os.utime(covers / name, (1_700_000_000 - age * 1000, 1_700_000_000 - age * 1000))
        with mock.patch.object(archive, "KEPT_COVERS", 2):
            self.world.open()
            end = time.monotonic() + 5
            while (covers / "ia-old.jpg").exists() and time.monotonic() < end:
                time.sleep(0.02)
        self.assertEqual(sorted(f.name for f in covers.iterdir()), ["12345.png", "ia-newer.png", "ia-newest.jpg"])

    def test_without_dosbox_nothing_installs(self) -> None:
        client = self.world.open()
        client.store.dosbox = ""
        row = client.row("doom-2")
        self.assertEqual(row["state"], "no")
        self.assertIn("needs DOSBox", row["why"])
        self.assertEqual(client.press("/api/install", "doom-2")[0], 400)


class PartsTest(unittest.TestCase):
    def test_start_steps(self) -> None:
        self.assertEqual(archive.start_steps("TrafficD/IAFIX.BAT"), "cd \\TrafficD\ncall IAFIX.BAT")
        self.assertEqual(archive.start_steps("Wolf3D/WOLF3D/WOLF3D/WOLF3D.EXE"), "cd \\Wolf3D\\WOLF3D\\WOLF3D\nWOLF3D.EXE")
        self.assertEqual(archive.start_steps("S2.EXE"), "cd \\\nS2.EXE")
        self.assertEqual(archive.start_steps("game/GO.EXE -nosound"), "cd \\game\nGO.EXE -nosound")
        for bad in ("../x.exe", "a\nmount d /", "a & b", ""):
            with self.assertRaises(Refused):
                archive.start_steps(bad)

    def test_game_years(self) -> None:
        self.assertEqual(archive.game_year("1993"), 1993)
        self.assertEqual(archive.game_year(None, "1993-12"), 1993)
        self.assertEqual(archive.game_year(["1990"]), 1990)
        self.assertEqual(archive.game_year("", "unknown", "1987"), 1987)
        self.assertEqual(archive.game_year("19934", "c. 1990"), 0)

    def test_own_settings(self) -> None:
        own = archive.own_settings("[CPU]\n Cycles = 9000 \n[cpu]\ncycles=auto\n[gus]\nultradir=C:\\ULTRASND\n")
        self.assertEqual(own, {"gus": {"ultradir": "C:\\ULTRASND"}})
        self.assertEqual(archive.own_settings("[cpu]\ncycles=9000\n"), {"cpu": {"cycles": "9000"}})
        self.assertEqual(archive.own_settings("cycles=9000\n[dosbox]\nmemsize=16\ncaptures=/home\n"),
                         {"dosbox": {"memsize": "16"}})

    def test_game_ids(self) -> None:
        self.assertEqual(archive.game_id("msdos_Traffic_Department_2192_1994", set()), "traffic-department-2192-1994")
        long = archive.game_id("msdos_Where_in_the_World_is_Carmen_Sandiego_Enhanced_Deluxe_Edition_1990", set())
        self.assertLessEqual(len(long), 50)
        self.assertNotEqual(archive.game_id("Doom-2", {"doom-2"}), "doom-2")

    def test_queries_hold_only_words(self) -> None:
        self.assertEqual(archive.query_for('traffic") OR (x'),
                         "collection:softwarelibrary_msdos_games AND title:(traffic) AND title:(OR) AND title:(x)"
                         + archive.NOT_ADULT)
        self.assertEqual(archive.query_for(""), "collection:softwarelibrary_msdos_games" + archive.NOT_ADULT)
        self.assertIn(' AND NOT title:("sex" OR ', archive.NOT_ADULT)
        self.assertIn('"strip poker"', archive.NOT_ADULT)
        self.assertIn(' AND NOT subject:("nsfw" OR ', archive.NOT_ADULT)

    def test_titles_are_filed_under_their_first_word_that_counts(self) -> None:
        for title, filed, letter in (
            ("Prince of Persia", "prince of persia", "p"),
            ("The Ultimate Doom", "ultimate doom", "u"),
            ("MS-DOS: Prince of Persia (CGA Graphics and PC Speaker)", "prince of persia (cga graphics and pc speaker)", "p"),
            ("MS-DOS - The Secret of Monkey Island", "secret of monkey island", "s"),
            ("A Mind Forever Voyaging", "mind forever voyaging", "m"),
            ("An American Tail", "american tail", "a"),
            ("A-Train", "a-train", "a"),
            ("Oregon Trail, The", "oregon trail, the", "o"),
            ("'Nam 1965-1975", "nam 1965-1975", "n"),
            ("(Did I Ever Tell You)", "did i ever tell you)", "d"),
            ("$100,000 Pyramid", "100,000 pyramid", "#"),
            ("\u00c9lan  Vital", "elan vital", "e"),
            ("\ub300\ud56d\ud574\uc2dc\ub300 2", "\u1103\u1162\u1112\u1161\u11bc\u1112\u1162\u1109\u1175\u1103\u1162 2", "#"),
            ("The", "the", "t"),
            ("", "", "#"),
        ):
            self.assertEqual((archive.filed_as(title), archive.letter_of(archive.filed_as(title))), (filed, letter), title)

    def test_adult_games_are_told_by_their_records(self) -> None:
        # Records as the Archive gave them on 2026-12-06, cut down to what tells.
        for record in (
            {"identifier": "msdos_Cobra_Mission_1992", "title": "Cobra Mission", "mobygames_narrative": "Adult"},
            {"identifier": "msdos_Fascination_1991", "title": "Fascination",
             "mobygames_narrative": "Adult, Detective / Mystery"},
            {"identifier": "x", "title": "X", "mobygames_narrative": ["Comedy", "Adult"]},
            {"identifier": "x", "title": "X", "mobygames_esrb_rating": "Adults Only"},
            {"identifier": "blonde_202204", "title": "American Blonde", "subject": "NSFW"},
            {"identifier": "planet-of-lust-vga", "title": "Planet", "subject": ["dos", "vga", "adult"]},
            {"identifier": "x", "title": "X", "subject": "dos; erotica; shareware"},
            {"identifier": "msdos_Porkys_Strip_Poker_1993", "title": "Porky's Strip Poker "},
            {"identifier": "msdos_Playhouse_Strippoker_1988", "title": "Playhouse Strippoker"},
            {"identifier": "msdos_Softporn_II_1985", "title": "Softporn II"},
            {"identifier": "msdos_Biing_Sex_Intrigue_and_Scalpels_1995", "title": "Biing! Sex, Intrigue and Scalpels"},
            {"identifier": "larry_202209", "title": "larry_leisure_suit"},
            {"identifier": "LSL_EGA", "title": "MS-DOS: Leisure Suit Larry (EGA Graphics)"},
            {"identifier": "agi_fuck-quest-2", "title": "A quest"},  # by its identifier
            {"identifier": "Plumbers_Dont_Wear_Ties_PC_Version", "title": "Plumbers Dont Wear Ties PC Version",
             "description": "Audience: Not suitable for children under age 13, contains nudity and sexual content"},
            {"identifier": "x", "title": "X", "description": "<p>XXX-rated multimedia <i>shareware</i></p>"},
            {"identifier": "x", "title": "X", "description": ["A sequel.", "It&#39;s for Adults Only!"]},
            {"identifier": "msdos_Penthouse_-_Hot_Numbers_Deluxe_1993", "title": "Penthouse - Hot Numbers Deluxe"},
            {"identifier": "msdos_Leather_Goddesses_of_Phobos_1986", "title": "Leather Goddesses of Phobos"},
        ):
            self.assertTrue(archive.is_adult(record), record)
        for record in (
            {"identifier": "msdos_DOOM_1993", "title": "DOOM", "mobygames_esrb_rating": "Mature",
             "description": "ESRB Rating Mature Description The Union Aerospace Corporation"},
            {"identifier": "msdos_SimFarm_1993", "title": "SimFarm", "mobygames_esrb_rating": "Kids to Adults"},
            {"identifier": "msdos_Elvira_-_Mistress_of_the_Dark_1990", "title": "Elvira - Mistress of the Dark",
             "mobygames_narrative": "Horror"},
            {"identifier": "msdos_Titanic_1991", "title": "Titanic"},
            {"identifier": "msdos_Denarius_Avaricius_Sextus_1992", "title": "Denarius Avaricius Sextus"},
            {"identifier": "agt_thestrip", "title": "Cruising the Strip", "subject": "AGT games"},
            {"identifier": "passengers-on-the-wind-dos-es", "title": "Passengers On The Wind", "subject": ["comic strip"]},
            {"identifier": "msdos_Ante-Up_at_The_Friday_Night_Poker_Club_1990", "title": "Ante-Up at The Friday Night Poker Club"},
            {"identifier": "RM2P3", "title": "RoboMaze II Part 3: The Penthouse"},
            {"identifier": "MONOPOLYDXXXX", "title": "MS-DOS: Monopoly Deluxe (Pixelated Sound)"},
            {"identifier": "msdos_Night_Trap_1994", "title": "Night Trap",
             "description": "Although it didn't contain nudity or particularly gory scenes, it was considered"},
            {"identifier": "msdos_Moria_1992", "title": "Moria", "description": "choosing your sex and one of eight races"},
            {"identifier": "norms-fft-disk", "title": "Introduction to Fourier Analysis", "subject": "Fourier"},
            {"identifier": "Doom-2"},
        ):
            self.assertFalse(archive.is_adult(record), record)


if __name__ == "__main__":
    unittest.main()
