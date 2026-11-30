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

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pi" / "backend"))
sys.path.insert(0, str(HERE))

import archive  # noqa: E402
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
            emulator: str = "dosbox", md5: str = "") -> None:
        data = zipped(files)
        name = identifier.replace("msdos_", "") + ".zip"
        self.files[(identifier, name)] = data
        self.items[identifier] = {"title": title, "year": year, "downloads": downloads, "start": start,
                                  "emulator": emulator, "zip": name, "size": len(data),
                                  "md5": md5 or hashlib.md5(data).hexdigest()}

    def search(self, query: dict) -> dict:
        q = query["q"][0]
        assert q.startswith("collection:softwarelibrary_msdos_games"), q
        words = [part.split("title:(")[1].rstrip(")").lower() for part in q.split(" AND ")[1:]]
        found = [dict(identifier=i, title=it["title"], year=it["year"], downloads=it["downloads"], creator="Maker")
                 for i, it in self.items.items() if all(w in it["title"].lower() for w in words)]
        found.sort(key=lambda d: -d["downloads"])
        return {"response": {"numFound": len(found), "docs": found[:int(query["rows"][0])]}}

    def record(self, identifier: str) -> dict:
        it = self.items[identifier]
        return {"metadata": {"identifier": identifier, "title": it["title"], "emulator": it["emulator"],
                             "emulator_ext": "zip", "emulator_start": it["start"], "year": it["year"]},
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

    def open(self, free: int = PLENTY) -> "ArchiveClient":
        source = archive.Archive(home=self.home, games_dir=self.games_dir, log=self.logged.append,
                                 hardware={"board": "Raspberry Pi 4 Model B", "memory": 4}, free_space=lambda: free,
                                 archive=self.ia.base, dosbox=str(self.dosbox))
        hub = Hub([source], log=self.logged.append)
        server = web.serve(hub, HERE.parent / "pi" / "page" / "index.html", 0, lambda _m: None)
        self.case.addCleanup(server.server_close)
        self.case.addCleanup(server.shutdown)
        self.case.addCleanup(source.close)
        hub.open(([], ""))
        client = ArchiveClient(source, server.server_address[1], hub)
        end = time.monotonic() + 5
        while not client.shelf("popular")["rows"] and not client.state()["notice"] and time.monotonic() < end:
            time.sleep(0.02)
        return client


class ArchiveClient(Client):
    def state(self) -> dict:
        with urllib.request.urlopen(self.base + "/api/state?source=archive", timeout=5) as answer:
            return json.loads(answer.read())

    def shelf(self, section: str) -> dict:
        with urllib.request.urlopen(f"{self.base}/api/shelf?source=archive&section={section}", timeout=5) as answer:
            return json.loads(answer.read())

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
        self.assertEqual([s["id"] for s in state["sections"]], ["popular"])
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
        conf = (folder / "console-dosbox.conf").read_text()
        self.assertIn("[joystick]\njoysticktype=none", conf)
        self.assertIn("[cpu]\ncore=auto\ncycles=max", conf)  # a game from 1994
        self.assertEqual(entry["store"]["year"], 1994)
        self.assertFalse(any((self.world.home / "archive" / "downloads").iterdir()))
        self.assertEqual(client.state()["sections"][-1]["id"], "installed")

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
                         "collection:softwarelibrary_msdos_games AND title:(traffic) AND title:(OR) AND title:(x)")
        self.assertEqual(archive.query_for(""), "collection:softwarelibrary_msdos_games")


if __name__ == "__main__":
    unittest.main()
