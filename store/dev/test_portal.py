#!/usr/bin/env python3
"""Tests of the console's receiver for games sent from a computer (pi/portal). From the
store folder:

    python3 -m unittest discover -s dev -v

They run the real receiver and its web server, and press on it as a computer's page
does: the TV's code, files sent in pieces, and what becomes of each. RetroArch and its
cores, ScummVM, DOSBox and innoextract are stand-ins, GOG's public pages are the GOG
tests' stand-in, and the script that fetches programs is a function here. Nothing
reaches the network.
"""
import hashlib
import http.client
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pi" / "portal"))
sys.path.insert(0, str(HERE.parent / "pi" / "backend"))
sys.path.insert(0, str(HERE))

import gog  # noqa: E402
import gogfile  # noqa: E402
import kinds  # noqa: E402
import receiver  # noqa: E402
import roms  # noqa: E402
from portal import Portal, clean_name  # noqa: E402
from test_gog import DOS_FILES, FAKE_DOSBOX, FAKE_SCUMMVM, GogWorld, linux_installer, zipped  # noqa: E402
from test_store import PLENTY  # noqa: E402

CODE = "482913"
NES = b"NES\x1a" + bytes(12) + b"a game for the NES" * 100
GENESIS = bytes(0x100) + b"SEGA GENESIS    (C)T-00 1991.JAN" + bytes(0x100) + b"a game" * 300
FAKE_RETROARCH = '#!/bin/sh\necho "retroarch $* in $PWD"\n'
# innoextract: the "installer" is a zip. It says GOG's number for the game from the
# goggame-*.info it holds, lists its files, and unpacks into --output-dir's app folder,
# as innoextract does with what an installer puts in {app}.
FAKE_INNOEXTRACT = """#!{python}
import os, re, sys, zipfile
args = sys.argv[1:]
try:
    archive = zipfile.ZipFile(args[-1])
except Exception:
    sys.stderr.write("Not a supported Inno Setup installer!\\n")
    sys.exit(1)
names = archive.namelist()
if "--gog-game-id" in args:
    found = [m[1] for m in (re.search(r"goggame-(\\d+)\\.info$", n) for n in names) if m]
    print('GOG.com game ID is "%s"' % found[0] if found else "No GOG.com game ID found!")
elif "--list" in args:
    for name in names:
        print(' - "app\\\\%s"' % name.replace("/", "\\\\"))
else:
    archive.extractall(os.path.join(args[args.index("--output-dir") + 1], "app"))
"""
DOS_GAME = 1207650102  # GOG's numbers for games are this long
DOS_QUEST = {name.replace("goggame-102.", f"goggame-{DOS_GAME}."): data for name, data in DOS_FILES.items()}
GAME_JSON = json.dumps({"title": "Cave Hop", "description": "Hop.", "input": ["pad"], "command": "sh start.sh"})


class Computer:
    """Presses on the receiver the way a computer's page does: over its web server."""

    def __init__(self, port: int, token: str = "") -> None:
        self.port, self.token = port, token

    def ask(self, method: str, path: str, body=None, kind: str = "application/json", host: str = "",
            token=None) -> tuple:
        link = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        headers = {}
        if host:
            headers["Host"] = host
        token = self.token if token is None else token
        if token:
            headers["X-Console-Computer"] = token
        data = None
        if method == "PUT":
            data, headers["Content-Type"] = body, "application/octet-stream"
        elif method == "POST":
            data, headers["Content-Type"] = json.dumps(body or {}).encode(), kind
        try:
            link.request(method, path, body=data, headers=headers)
            answer = link.getresponse()
            text = answer.read()
            said = json.loads(text) if text and answer.getheader("Content-Type") == "application/json" else text
            return answer.status, said
        finally:
            link.close()

    def get(self, path: str, **more) -> tuple:
        return self.ask("GET", path, **more)

    def post(self, path: str, body=None, **more) -> tuple:
        return self.ask("POST", path, body, **more)

    def state(self) -> dict:
        return self.get("/api/state")[1]

    def pair(self, name: str = "Tess's laptop", code: str = CODE) -> dict:
        status, asked = self.post("/api/pair/start", {"name": name})
        assert status == 200, asked
        status, done = self.post("/api/pair/finish", {"pairing": asked["pairing"], "code": code})
        assert status == 200, done
        self.token = done["token"]
        return done

    def send(self, files: dict, piece: int = 1000, done: bool = True) -> str:
        """Sends files (name -> bytes) as the page does: named, in pieces, then done."""
        status, batch = self.post("/api/batches", {"files": [{"name": n, "size": len(d)} for n, d in files.items()]})
        assert status == 200, batch
        for one in batch["files"]:
            data = files[one["name"]]
            for offset in range(0, len(data), piece):
                status, said = self.ask("PUT", f"/api/batches/{batch['batch']}/{one['n']}?offset={offset}",
                                        data[offset:offset + piece])
                assert status == 200, said
        if done:
            status, said = self.post(f"/api/batches/{batch['batch']}/done")
            assert status == 200, said
        return batch["batch"]

    def wait(self, name: str, state: str = "done", seconds: float = 15.0) -> dict:
        """The job for a file, once it is in that state."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            for job in self.state().get("jobs", []):
                if job["name"] == name and job["state"] == state:
                    return job
            time.sleep(0.02)
        raise AssertionError(f"{name} never became {state}: {self.state().get('jobs')}")


class World:
    """A console with the receiver up, and stand-ins for everything it starts."""

    def __init__(self, case: unittest.TestCase, cores: bool = True) -> None:
        self.case = case
        self.gog = GogWorld(case)  # its folders, its stand-in programs and GOG's stand-in pages
        self.root, self.home, self.games_dir = self.gog.root, self.gog.home, self.gog.games_dir
        self.state_dir, self.runtime = self.root / "config", self.root / "run"
        self.cores = self.root / "cores"
        for folder in (self.state_dir, self.runtime, self.cores):
            folder.mkdir()
        (self.gog.bin / "retroarch").write_text(FAKE_RETROARCH)
        (self.gog.bin / "retroarch").chmod(0o755)
        inno = self.gog.bin / "innoextract"
        inno.write_text(FAKE_INNOEXTRACT.replace("{python}", sys.executable))
        if cores:
            self.add_cores()
        for name, value in (("PORTAL_RETROARCH", str(self.gog.bin / "retroarch")), ("PORTAL_CORES", str(self.cores))):
            before = os.environ.get(name)
            os.environ[name] = value
            case.addCleanup(lambda name=name, before=before: os.environ.pop(name, None) if before is None
                            else os.environ.__setitem__(name, before))
        self.logged: list = []
        self.asked_setup: list = []
        self.setup_says = ""       # what fetching programs answers: "" is that it worked
        self.setup_reports: list = []   # what it says of how far it is, as it goes
        self.setup_hold: threading.Event = None  # set, to let a fetch that waits go on
        self.playing = False
        self.free = PLENTY
        self.programs = dict(self.gog.programs)

    def add_cores(self) -> None:
        for about in roms.SYSTEMS.values():
            (self.cores / f"{about['core']}_libretro.so").write_bytes(b"\x7fELF core")

    def setup(self, kind: str, report) -> str:
        self.asked_setup.append(kind)
        for said in self.setup_reports:
            report(*said)
        if self.setup_hold:
            self.setup_hold.wait(10)
        if not self.setup_says and kind == "roms":
            self.add_cores()
        return self.setup_says

    def make_gog(self) -> gog.Gog:
        base = self.gog.gog.base
        return gog.Gog(home=self.home, games_dir=self.games_dir, log=self.logged.append,
                       hardware={"board": "Raspberry Pi 4 Model B", "memory": 4}, free_space=lambda: self.free,
                       auth=base, embed=base, api=base, downloads=(base,), images=(base,), programs=self.programs)

    def open(self, pair: bool = True) -> Computer:
        self.portal = Portal(home=self.home, games_dir=self.games_dir, state_dir=self.state_dir,
                             runtime=self.runtime, log=self.logged.append, console="test console", version="9.9",
                             free_space=lambda: self.free, make_gog=self.make_gog, setup=self.setup,
                             playing=lambda: self.playing, code=CODE)
        self.portal.open()
        server = receiver.serve(self.portal, HERE.parent / "pi" / "portal" / "page" / "index.html", 0,
                                self.logged.append)
        self.case.addCleanup(server.server_close)
        self.case.addCleanup(server.shutdown)
        self.case.addCleanup(self.portal.close)
        self.server = server
        computer = Computer(server.server_address[1])
        if pair:
            computer.pair()
        return computer

    def close(self) -> None:
        self.portal.close()
        self.server.shutdown()
        self.server.server_close()

    def menu(self) -> dict:
        return json.loads((self.runtime / "console-portal.json").read_text())

    def entry(self, name: str) -> dict:
        return json.loads((self.games_dir / name / "game.json").read_text())

    def play(self, name: str, log: str = "") -> str:
        """Starts a game as the menu does, and returns what its program said."""
        folder = self.games_dir / name
        done = subprocess.run(self.entry(name)["command"], shell=True, cwd=folder, timeout=20,
                              capture_output=True, text=True)
        self.case.assertEqual(done.returncode, 0, done.stderr)
        return (self.home / "logs" / (log or name + ".log")).read_text() if log is not False else done.stdout


class PortalTests(unittest.TestCase):
    def setUp(self) -> None:
        self.world = World(self)

    # ------------------------------------------------------------- who may send

    def test_a_computer_that_is_not_trusted_is_told_only_what_the_console_is(self) -> None:
        computer = self.world.open(pair=False)
        state = computer.state()
        self.assertEqual(state["console"], {"name": "test console", "version": "9.9", "free": PLENTY})
        self.assertFalse(state["paired"])
        self.assertNotIn("games", state)
        self.assertIn(".sfc", next(s for s in state["takes"]["systems"] if s["id"] == "snes")["endings"])
        for path, body in (("/api/batches", {"files": [{"name": "a.nes", "size": 1}]}), ("/api/remove", {"entry": "x"}),
                           ("/api/unpair", {})):
            status, said = computer.post(path, body)
            self.assertEqual((status, said.get("unpaired")), (403, True), path)
        status, said = computer.ask("PUT", "/api/batches/abc/0?offset=0", b"data")
        self.assertEqual((status, said.get("unpaired")), (403, True))
        self.assertEqual(computer.get("/api/batches/abc")[0], 403)

    def test_the_code_on_the_tv_typed_at_the_computer_makes_it_trusted(self) -> None:
        computer = self.world.open(pair=False)
        status, asked = computer.post("/api/pair/start", {"name": "  Tess's\tlaptop  "})
        self.assertEqual(status, 200, asked)
        shown = self.world.menu()["pairing"]
        self.assertEqual((shown["code"], shown["name"]), (CODE, "Tess's laptop"))
        status, said = computer.post("/api/pair/finish", {"pairing": asked["pairing"], "code": "000000"})
        self.assertEqual(status, 400)
        self.assertIn("4 tries left", said["error"])
        # Typed with a gap, as the TV shows it.
        status, done = computer.post("/api/pair/finish", {"pairing": asked["pairing"], "code": "482 913"})
        self.assertEqual(status, 200, done)
        self.assertEqual(done["computer"]["name"], "Tess's laptop")
        menu = self.world.menu()
        self.assertIsNone(menu["pairing"])
        self.assertIn("Tess's laptop can send games", menu["notice"]["text"])
        computer.token = done["token"]
        self.assertTrue(computer.state()["paired"])
        # The console keeps what the token hashes to, for its owner alone, not the token.
        kept = self.world.state_dir / "computers.json"
        self.assertNotIn(done["token"], kept.read_text())
        self.assertEqual(json.loads(kept.read_text())["computers"][0]["key"],
                         hashlib.sha256(done["token"].encode()).hexdigest())
        self.assertEqual(stat.S_IMODE(kept.stat().st_mode), 0o600)
        # A code is good once.
        self.assertEqual(computer.post("/api/pair/finish", {"pairing": asked["pairing"], "code": CODE})[0], 400)
        # And the computer is still trusted after the console restarts.
        self.world.close()
        again = self.world.open(pair=False)
        again.token = done["token"]
        self.assertTrue(again.state()["paired"])
        # Until it asks to be forgotten.
        self.assertEqual(again.post("/api/unpair")[0], 200)
        self.assertFalse(again.state()["paired"])

    def test_it_answers_on_both_kinds_of_address(self) -> None:
        # A console's name gives a computer both, and a browser may try IPv6 first.
        port = self.world.open(pair=False).port
        for host in ("127.0.0.1", "::1"):
            talk = http.client.HTTPConnection(host, port, timeout=5)
            try:
                talk.request("GET", "/api/state", headers={"Host": f"console.local:{port}"})
                self.assertEqual(talk.getresponse().status, 200, host)
            finally:
                talk.close()
        self.assertEqual(receiver.caller("::ffff:192.168.1.8"), "192.168.1.8")
        self.assertEqual(receiver.caller("fe80::1"), "fe80::1")
        self.assertEqual(receiver.caller("192.168.1.8"), "192.168.1.8")

    def test_a_computer_that_gives_up_takes_its_code_off_the_tv(self) -> None:
        computer = self.world.open(pair=False)
        asked = computer.post("/api/pair/start", {"name": "Workshop Mac"})[1]
        self.assertEqual(self.world.menu()["pairing"]["code"], CODE)
        # Not another computer's code: only the one that asked knows which it is.
        self.assertEqual(computer.post("/api/pair/stop", {"pairing": "someone-elses"})[0], 200)
        self.assertEqual(self.world.menu()["pairing"]["code"], CODE)
        self.assertEqual(computer.post("/api/pair/stop", {"pairing": asked["pairing"]})[0], 200)
        self.assertIsNone(self.world.menu()["pairing"])
        self.assertEqual(computer.post("/api/pair/finish", {"pairing": asked["pairing"], "code": CODE})[0], 400)

    def test_five_wrong_codes_and_that_computer_waits(self) -> None:
        computer = self.world.open(pair=False)
        asked = computer.post("/api/pair/start", {"name": "Guesser"})[1]
        for _ in range(4):
            self.assertEqual(computer.post("/api/pair/finish", {"pairing": asked["pairing"], "code": "111111"})[0], 400)
        status, said = computer.post("/api/pair/finish", {"pairing": asked["pairing"], "code": "111111"})
        self.assertIn("Too many wrong codes", said["error"])
        self.assertIsNone(self.world.menu()["pairing"])  # the TV stops showing it
        status, said = computer.post("/api/pair/start", {"name": "Guesser"})
        self.assertEqual(status, 400)
        self.assertIn("try again in", said["error"])

    def test_no_code_while_a_game_is_on_the_tv(self) -> None:
        computer = self.world.open(pair=False)
        self.world.playing = True
        status, said = computer.post("/api/pair/start", {"name": "Tess"})
        self.assertEqual(status, 400)
        self.assertIn("A game is on the TV", said["error"])

    def test_a_page_on_another_site_cannot_send(self) -> None:
        computer = self.world.open()
        # A form a page elsewhere posts is not JSON; and a name of that site's own,
        # pointed at the console, is not an address of the home network.
        self.assertEqual(computer.post("/api/remove", {"entry": "x"}, kind="text/plain")[0], 400)
        self.assertEqual(computer.get("/api/state", host="games.example.com")[0], 403)
        self.assertEqual(computer.post("/api/pair/start", {"name": "x"}, host="games.example.com:4263")[0], 403)
        for host in ("192.168.1.20:4263", "open-game-console.local:4263", "open-game-console", "[fe80::1]:4263"):
            self.assertEqual(computer.get("/api/state", host=host)[0], 200, host)

    # --------------------------------------------------------------------- ROMs

    def test_a_rom_sent_in_pieces_is_in_the_menu_and_starts_in_retroarch(self) -> None:
        computer = self.world.open()
        before = self.world.menu()["games"]
        computer.send({"Legend of Mira, The - Lost Keys (USA) (Rev 1).nes": NES}, piece=700)
        job = computer.wait("Legend of Mira, The - Lost Keys (USA) (Rev 1).nes")
        self.assertEqual(job["entry"], "rom-nes-legend-of-mira-the-lost-keys-usa-rev-1")
        entry = self.world.entry(job["entry"])
        self.assertEqual(entry["title"], "The Legend of Mira - Lost Keys")
        self.assertEqual(entry["description"], "NES (USA, Rev 1). Sent from Tess's laptop.")
        self.assertEqual(entry["input"], ["pad"])
        folder = self.world.games_dir / job["entry"]
        self.assertEqual((folder / entry["store"]["file"]).read_bytes(), NES)
        said = self.world.play(job["entry"])
        self.assertIn("-L " + str(self.world.cores / "nestopia_libretro.so"), said)
        self.assertIn("--config " + str(self.world.home / "roms" / "retroarch.cfg"), said)
        self.assertIn("Legend of Mira, The - Lost Keys (USA) (Rev 1).nes in " + os.path.realpath(folder), said)
        # RetroArch's settings are the console's, with the profile it knows a phone by.
        settings = (self.world.home / "roms" / "retroarch.cfg").read_text()
        self.assertIn(f'savefile_directory = "{self.world.home / "roms" / "saves"}"', settings)
        self.assertIn('input_vendor_id = "1118"',
                      (self.world.home / "runtimes" / "retroarch-profiles" / "udev" / roms.PAD_PROFILE_NAME).read_text())
        # The menu is told its games changed, and what to say.
        menu = self.world.menu()
        self.assertNotEqual(menu["games"], before)
        self.assertEqual(menu["notice"]["text"], "The Legend of Mira - Lost Keys is in, sent from Tess's laptop.")
        # The page lists it as sent, and nothing of the batch is left on the card.
        row = next(g for g in computer.state()["games"] if g["entry"] == job["entry"])
        self.assertEqual((row["sent"], row["from"], row["by"], row["size"]), (True, "NES", "Tess's laptop", len(NES)))
        self.assertEqual(list((self.world.home / "sent" / "inbox").iterdir()), [])
        self.assertEqual(self.world.asked_setup, [])

    def test_a_piece_out_of_place_is_told_where_the_file_stands(self) -> None:
        computer = self.world.open()
        batch = computer.send({"game.gb": b"x" * 2500}, done=False, piece=5000)
        self.assertEqual(computer.get(f"/api/batches/{batch}")[1]["files"][0]["have"], 2500)
        status, new = computer.post("/api/batches", {"files": [{"name": "Tiles.gbc", "size": 3000}]})
        path = f"/api/batches/{new['batch']}/0"
        self.assertEqual(computer.ask("PUT", path + "?offset=0", b"a" * 1000)[1], {"have": 1000, "size": 3000})
        # The same piece again, as after a connection that dropped before the answer.
        status, said = computer.ask("PUT", path + "?offset=0", b"a" * 1000)
        self.assertEqual((status, said["have"]), (409, 1000))
        # Going on from there; and no more than was said.
        self.assertEqual(computer.ask("PUT", path + "?offset=1000", b"b" * 1500)[0], 200)
        self.assertEqual(computer.ask("PUT", path + "?offset=2500", b"c" * 600)[0], 400)
        # Not done until it has all arrived.
        status, said = computer.post(f"/api/batches/{new['batch']}/done")
        self.assertEqual(status, 400)
        self.assertIn("Tiles.gbc has not all arrived", said["error"])
        self.assertEqual(computer.ask("PUT", path + "?offset=2500", b"c" * 500)[0], 200)
        self.assertEqual(computer.post(f"/api/batches/{new['batch']}/done")[0], 200)
        job = computer.wait("Tiles.gbc")
        folder = self.world.games_dir / job["entry"]
        self.assertEqual((folder / "Tiles.gbc").read_bytes(), b"a" * 1000 + b"b" * 1500 + b"c" * 500)
        self.assertEqual(self.world.entry(job["entry"])["description"], "Game Boy Color. Sent from Tess's laptop.")
        # Another computer has no hand in this one's batches.
        other = Computer(computer.port)
        time.sleep(2.1)  # a code is asked for at most every two seconds
        other.pair("Another")
        self.assertEqual(other.get(f"/api/batches/{batch}")[0], 400)
        self.assertEqual(other.post(f"/api/batches/{batch}/cancel")[0], 400)
        self.assertEqual(computer.post(f"/api/batches/{batch}/cancel")[0], 200)
        self.assertFalse((self.world.home / "sent" / "inbox" / batch).exists())

    def test_retroarch_is_fetched_the_first_time_a_rom_arrives(self) -> None:
        self.world = World(self, cores=False)
        computer = self.world.open()
        self.world.setup_says = "The console could not fetch the programs it needs."
        computer.send({"Sonic Speed (Europe).md": GENESIS})
        job = computer.wait("Sonic Speed (Europe).md", "failed")
        self.assertEqual((job["error"], job["again"]), (self.world.setup_says, True))
        self.assertEqual(self.world.asked_setup, ["roms"])
        # What arrived is kept, to try again without sending it once more.
        self.world.setup_says = ""
        self.assertEqual(computer.post("/api/jobs/again", {"job": job["id"]})[0], 200)
        job = computer.wait("Sonic Speed (Europe).md")
        self.assertEqual(self.world.entry(job["entry"])["description"], "Genesis (Europe). Sent from Tess's laptop.")
        self.assertIn("genesis_plus_gx_libretro.so", self.world.play(job["entry"]))
        # The next needs no fetching.
        computer.send({"Blocks.gb": b"gb" * 400})
        computer.wait("Blocks.gb")
        self.assertEqual(self.world.asked_setup, ["roms", "roms"])

    def test_a_fetch_of_minutes_says_what_it_is_doing_and_how_far_it_is(self) -> None:
        self.world = World(self, cores=False)
        computer = self.world.open()
        self.world.setup_reports = [("Downloading RetroArch and its cores", "", None, 0.04),
                                    ("Downloading RetroArch and its cores",
                                     "retroarch-assets (108 MB), file 3 of 70, 1min 5s left", 0.4, 0.26)]
        self.world.setup_hold = threading.Event()
        computer.send({"Blocks.gb": b"gb" * 400})
        job = computer.wait("Blocks.gb", "working")
        end = time.monotonic() + 5
        while job["overall"] != 0.26 and time.monotonic() < end:
            time.sleep(0.02)
            job = computer.wait("Blocks.gb", "working")
        # The computer that sent it: the step, the thing in hand, a measure of each.
        self.assertEqual((job["step"], job["detail"], job["progress"], job["overall"]),
                         ("Downloading RetroArch and its cores",
                          "retroarch-assets (108 MB), file 3 of 70, 1min 5s left", 0.4, 0.26))
        # And the TV: the menu is told the same, with whose game it is.
        doing = self.world.menu()["doing"]
        self.assertEqual((doing["title"], doing["step"], doing["from"]),
                         ("Blocks", "Downloading RetroArch and its cores", "Tess's laptop"))
        self.assertIn(doing["overall"], (0.04, 0.26))  # told at each new step, then twice a second
        self.assertEqual(self.world.menu()["waiting"], 1)
        self.world.setup_hold.set()
        job = computer.wait("Blocks.gb")
        self.assertEqual((job["detail"], job["progress"], job["overall"]), ("", None, None))
        self.assertIsNone(self.world.menu()["doing"])

    def test_what_arrives_while_a_game_is_on_the_tv_waits_for_it_to_end(self) -> None:
        computer = self.world.open()
        self.world.playing = True
        computer.send({"Racer.sfc": b"s" * 4000})
        time.sleep(0.3)
        state = computer.state()
        self.assertTrue(state["holding"])
        self.assertEqual([(j["state"], j["step"]) for j in state["jobs"]],
                         [("waiting", "Waiting for the game on the TV to end")])
        self.assertFalse((self.world.games_dir / "rom-snes-racer").exists())
        self.world.playing = False
        computer.wait("Racer.sfc")
        self.assertTrue((self.world.games_dir / "rom-snes-racer" / "Racer.sfc").is_file())

    def test_a_zip_of_roms_a_cover_beside_one_and_files_of_no_use(self) -> None:
        computer = self.world.open()
        pack = zipped({"pack/Alpha (Japan).gba": b"a" * 900, "pack/Beta.sms": b"b" * 800, "pack/readme.txt": b"hi",
                       "__MACOSX/pack/._Alpha (Japan).gba": b"mac"})
        png = b"\x89PNG\r\n\x1a\n" + b"p" * 200
        computer.send({"pack.zip": pack, "Gamma.gg": b"g" * 700, "Gamma.png": png, "notes.md": b"# notes, not a game",
                       "disc.7z": b"7z", "setup_x-1.bin": b"part", ".DS_Store": b"mac"})
        for name, entry, described in (("Alpha (Japan).gba", "rom-gba-alpha-japan", "Game Boy Advance (Japan)"),
                                       ("Beta.sms", "rom-sms-beta", "Master System"),
                                       ("Gamma.gg", "rom-gg-gamma", "Game Gear")):
            job = computer.wait(name)
            self.assertEqual(job["entry"], entry)
            self.assertTrue(self.world.entry(entry)["description"].startswith(described), described)
        self.assertEqual((self.world.games_dir / "rom-gba-alpha-japan" / "Alpha (Japan).gba").read_bytes(), b"a" * 900)
        # The picture of the same name is the game's cover, and the page can show it.
        self.assertEqual(self.world.entry("rom-gg-gamma")["cover"], "cover.png")
        status, picture = computer.get("/covers/rom-gg-gamma", token="")
        self.assertEqual((status, picture), (200, png))
        self.assertEqual(computer.get("/covers/..%2F..%2Fstore", token="")[0], 404)
        # Each file of no use says why, in words.
        failed = {j["name"]: j["error"] for j in computer.state()["jobs"] if j["state"] == "failed"}
        self.assertIn("does not know what notes.md is", failed["notes.md"])
        self.assertIn("Unpack disc.7z on the computer", failed["disc.7z"])
        self.assertIn("Send it together with the installer's .exe", failed["setup_x-1.bin"])
        self.assertNotIn(".DS_Store", failed)
        self.assertEqual(list((self.world.home / "sent" / "inbox").iterdir()), [])
        # They leave the page when asked to.
        self.assertEqual(computer.post("/api/jobs/dismiss")[0], 200)
        self.assertEqual(computer.state()["jobs"], [])

    # --------------------------------------------------------- GOG's installers

    def test_a_gog_installer_for_windows_starts_on_the_consoles_dosbox_with_nobody_signed_in(self) -> None:
        self.world.gog.gog.add(DOS_GAME, "Dos Quest", "dos_quest", {}, dosbox=True, tags=["shooter", "action"])
        computer = self.world.open()
        name = f"setup_dos_quest_1.0_({DOS_GAME % 100000}).exe"
        computer.send({name: zipped(DOS_QUEST), name[:-4] + "-1.bin": b"the installer's second part"}, piece=300)
        job = computer.wait(name)
        self.assertEqual((job["entry"], job["title"]), ("gog-dos-quest", "Dos Quest"))
        entry = self.world.entry("gog-dos-quest")
        self.assertEqual(entry["store"]["source"], "gog")      # Get Games' GOG source lists it, where it is on
        self.assertEqual(entry["store"]["product"], DOS_GAME)
        self.assertEqual(entry["keys"]["a"], "ctrl")            # an action game: the gamepad presses DOS keys
        self.assertEqual(entry["cover"], "cover.jpg")           # GOG's box, from its public pages
        self.assertIn("-c exit in", self.world.play("gog-dos-quest"))
        # Nothing was asked of GOG that needs an account, and none is on the console.
        self.assertFalse((self.world.home / "gog" / "auth.json").exists())
        self.assertFalse(any("getFilteredProducts" in path or "token" in path for path in self.world.gog.gog.asked))
        row = next(g for g in computer.state()["games"] if g["entry"] == "gog-dos-quest")
        self.assertEqual((row["sent"], row["from"]), (True, "GOG"))
        self.assertGreater(row["size"], 0)
        self.assertEqual(list((self.world.home / "sent" / "inbox").iterdir()), [])

    def test_a_gog_installer_for_linux_goes_by_what_it_holds_with_the_console_offline(self) -> None:
        computer = self.world.open()
        self.world.gog.gog.broken = True  # GOG's pages cannot be reached
        sky = linux_installer({"gameinfo": "Steel Sky\n2.0\n", "data/sky.dnr": "sky", "data/sky.dsk": "disk",
                               "scummvm/scummvm": "x86", "game/goggame-1207650101.info": "{}",
                               "start.sh": "#!/bin/sh\n"}, {"start.sh": 0o100755})
        computer.send({"steel_sky_en_gog_2_20150.sh": sky})
        job = computer.wait("steel_sky_en_gog_2_20150.sh")
        self.assertEqual((job["entry"], job["title"]), ("gog-steel-sky", "Steel Sky"))
        entry = self.world.entry("gog-steel-sky")
        self.assertEqual(entry["input"][0], "mouse")  # an adventure in ScummVM: phones get the touchpad
        self.assertIn("--fullscreen", self.world.play("gog-steel-sky"))

    def test_the_programs_for_gogs_games_are_fetched_when_they_are_missing(self) -> None:
        computer = self.world.open()
        having = dict(self.world.programs)
        self.world.programs = dict(having, dosbox="", innoextract="")

        def fetched(kind: str, report) -> str:
            self.world.asked_setup.append(kind)
            self.world.programs = having
            return ""
        self.world.portal.setup = fetched
        name = "setup_dos_quest_1.0.exe"
        computer.send({name: zipped(DOS_QUEST)})
        computer.wait(name)
        self.assertEqual(self.world.asked_setup, ["gog"])
        self.assertTrue((self.world.games_dir / "gog-dos-quest").is_dir())

    def test_a_windows_game_and_a_file_that_is_no_installer_are_refused_with_words(self) -> None:
        computer = self.world.open()
        computer.send({"setup_big_windows_game_2.1.exe": zipped({"goggame-1207650104.info": "{}", "Big.exe": "MZ"}),
                       "setup_something.exe": b"MZ not an installer at all", "run_me.sh": b"#!/bin/sh\necho hi\n"})
        self.assertIn("It is a Windows game", computer.wait("setup_big_windows_game_2.1.exe", "failed")["error"])
        self.assertIn("not an installer the console can unpack", computer.wait("setup_something.exe", "failed")["error"])
        self.assertIn("not one of GOG's Linux installers", computer.wait("run_me.sh", "failed")["error"])
        self.assertEqual([g for g in computer.state()["games"] if g["sent"]], [])
        self.assertEqual(list((self.world.home / "sent" / "inbox").iterdir()), [])

    # ----------------------------------------------------------- console games

    def test_a_console_game_as_a_zip_and_as_a_folder(self) -> None:
        computer = self.world.open()
        start = b"#!/bin/sh\necho cave hop runs\n"
        computer.send({"Cave Hop.zip": zipped({"cave-hop/game.json": GAME_JSON, "cave-hop/start.sh": start,
                                               "cave-hop/data/level1.txt": "a level"})})
        job = computer.wait("Cave Hop.zip")
        self.assertEqual((job["entry"], job["title"]), ("sent-cave-hop", "Cave Hop"))
        self.assertEqual((self.world.games_dir / "sent-cave-hop" / "data" / "level1.txt").read_text(), "a level")
        self.assertEqual(self.world.play("sent-cave-hop", log=False), "cave hop runs\n")
        # A folder, as a browser sends one: each file under the folder's name. A program
        # in it is made runnable, since a browser does not say that it was.
        computer.send({"moon-run/game.json": json.dumps({"title": "Moon Run", "command": "./moon"}).encode(),
                       "moon-run/moon": b"#!/bin/sh\necho moon run runs\n", "moon-run/art/sky.png": b"png"})
        job = computer.wait("moon-run")
        self.assertEqual((job["entry"], job["title"]), ("sent-moon-run", "Moon Run"))
        self.assertEqual(self.world.play("sent-moon-run", log=False), "moon run runs\n")
        self.assertEqual({g["entry"]: g["from"] for g in computer.state()["games"]},
                         {"sent-cave-hop": "Console game", "sent-moon-run": "Console game"})
        self.assertFalse((self.world.games_dir / "motion-tracking").exists())

    def test_a_camera_game_adds_the_test_to_apps_and_only_the_game_to_the_computers_list(self) -> None:
        computer = self.world.open()
        listing = {"title": "Wave", "input": ["hands", "pad"], "command": "./wave"}
        computer.send({"wave.zip": zipped({"game.json": json.dumps(listing)})})
        self.assertEqual(computer.wait("wave.zip")["entry"], "sent-wave")
        self.assertEqual(self.world.entry("motion-tracking")["title"], "Motion Tracking Test")
        self.assertEqual([g["entry"] for g in computer.state()["games"]], ["sent-wave"])

    def test_a_game_the_menu_could_not_start_is_refused(self) -> None:
        computer = self.world.open()
        computer.send({"no-command.zip": zipped({"game.json": json.dumps({"title": "Nothing"})}),
                       "odd-input.zip": zipped({"game.json": json.dumps({"command": "x", "input": ["wheel"]})}),
                       "climber.zip": zipped({"g/game.json": GAME_JSON, "g/../../outside.txt": "x"}),
                       "empty.zip": zipped({"readme.txt": "nothing here"})})
        self.assertIn('no "command"', computer.wait("no-command.zip", "failed")["error"])
        self.assertIn('"input" must be a list of', computer.wait("odd-input.zip", "failed")["error"])
        self.assertIn("outside its own folder", computer.wait("climber.zip", "failed")["error"])
        self.assertIn("holds no game the console knows", computer.wait("empty.zip", "failed")["error"])
        self.assertEqual([p.name for p in self.world.games_dir.iterdir()], [])
        self.assertFalse((self.world.root / "outside.txt").exists())

    # ------------------------------------------------------------- the rest

    def test_only_what_a_computer_sent_is_removed_from_one(self) -> None:
        computer = self.world.open()
        itch = self.world.games_dir / "itch-cave-game"
        itch.mkdir()
        (itch / "game.json").write_text(json.dumps({"title": "Cave Game", "command": "sh run.sh"}))
        app = self.world.games_dir / "get-games"
        app.mkdir()
        (app / "game.json").write_text(json.dumps({"title": "Get Games", "command": "x", "app": True}))
        name = "setup_dos_quest_1.0.exe"
        computer.send({"Racer.sfc": b"s" * 4000, name: zipped(DOS_QUEST)})
        computer.wait("Racer.sfc")
        computer.wait(name)
        games = {g["entry"]: g for g in computer.state()["games"]}
        self.assertEqual(sorted(games), ["gog-dos-quest", "itch-cave-game", "rom-snes-racer"])  # the console's own apps are not games
        self.assertEqual((games["itch-cave-game"]["sent"], games["itch-cave-game"]["from"]), (False, "itch.io"))
        status, said = computer.post("/api/remove", {"entry": "itch-cave-game"})
        self.assertEqual(status, 400)
        self.assertIn("was not sent from a computer", said["error"])
        self.assertEqual(computer.post("/api/remove", {"entry": "../store"})[0], 400)
        for entry in ("rom-snes-racer", "gog-dos-quest"):
            self.assertEqual(computer.post("/api/remove", {"entry": entry})[0], 200)
        computer.wait("rom-snes-racer")
        computer.wait("gog-dos-quest")
        self.assertEqual([p.name for p in self.world.games_dir.iterdir() if not p.name.startswith(".")],
                         ["get-games", "itch-cave-game"])
        self.assertFalse((self.world.home / "gog" / "games" / "dos-quest").exists())
        self.assertEqual(json.loads((self.world.home / "sent" / "sent.json").read_text()), {"entries": {}})
        self.assertIn("was removed", self.world.menu()["notice"]["text"])

    def test_a_restart_goes_on_with_what_had_arrived(self) -> None:
        computer = self.world.open()
        self.world.playing = True  # so that what arrives waits
        computer.send({"Racer.sfc": b"s" * 4000})
        half = computer.send({"Slow.gba": b"g" * 3000}, done=False)
        self.world.close()
        self.world.playing = False
        again = self.world.open(pair=False)
        again.token = computer.token
        again.wait("Racer.sfc")
        # And a file still arriving is gone on with from where it stood.
        self.assertEqual(again.get(f"/api/batches/{half}")[1]["files"][0]["have"], 3000)
        self.assertEqual(again.post(f"/api/batches/{half}/done")[0], 200)
        again.wait("Slow.gba")
        self.assertEqual(sorted(g["entry"] for g in again.state()["games"]), ["rom-gba-slow", "rom-snes-racer"])

    def test_a_card_without_room_refuses_before_anything_is_sent(self) -> None:
        computer = self.world.open()
        self.world.free = 1_000_500_000  # half a megabyte above what must stay free
        status, said = computer.post("/api/batches", {"files": [{"name": "Big.gba", "size": 600_000}]})
        self.assertEqual(status, 400)
        self.assertIn("Not enough room", said["error"])
        # An installer is unpacked beside itself, so it needs more than its own size.
        self.assertEqual(computer.post("/api/batches", {"files": [{"name": "Small.gba", "size": 400_000}]})[0], 200)
        self.assertEqual(computer.post("/api/batches", {"files": [{"name": "setup_x.exe", "size": 400_000}]})[0], 400)

    def test_names_that_reach_outside_the_batch_are_refused(self) -> None:
        computer = self.world.open()
        for name in ("../up.nes", "a/../../b.nes", "~/x.nes", "", "a\x00b.nes", "x" * 300):
            status, _said = computer.post("/api/batches", {"files": [{"name": name, "size": 1}]})
            self.assertEqual(status, 400, name)
        self.assertEqual(computer.post("/api/batches", {"files": [{"name": "a.nes", "size": 1},
                                                                  {"name": "A.NES", "size": 1}]})[0], 400)
        self.assertEqual(clean_name("folder\\sub/./game.gb"), "folder/sub/game.gb")
        self.assertEqual(clean_name("/etc/passwd"), "etc/passwd")  # a path of the batch's own, wherever it began

    def test_the_terminals_sender_pairs_once_sends_and_lists(self) -> None:
        self.world.open(pair=False)
        sender = HERE.parent / "pi" / "portal" / "send.py"
        at = f"127.0.0.1:{self.world.server.server_address[1]}"
        rom = self.world.root / "Racer (Europe).sfc"
        rom.write_bytes(b"racer" * 4000)
        folder = self.world.root / "Two Games"
        (folder / "inner").mkdir(parents=True)
        (folder / "Pond.gb").write_bytes(b"pond" * 300)
        (folder / "inner" / "Tower (USA).nes").write_bytes(b"NES\x1a" + b"tower" * 300)
        (folder / ".DS_Store").write_bytes(b"junk")
        env = {**os.environ, "XDG_CONFIG_HOME": str(self.world.root / "desk")}

        def run(*words: str, typed: str = "") -> subprocess.CompletedProcess:
            return subprocess.run([sys.executable, str(sender), "--console", at, *words], input=typed, env=env,
                                  capture_output=True, text=True, timeout=60)

        # The first time it asks for the TV's code; a wrong one is asked for again.
        done = run("--name", "Tess's laptop", str(rom), str(folder), typed=f"111111\n{CODE}\n")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("Racer: in the console's menu.", done.stdout)
        for name in ("rom-snes-racer-europe", "rom-gb-pond", "rom-nes-tower-usa"):
            self.assertTrue((self.world.games_dir / name / "game.json").is_file(), name)
        self.assertEqual((self.world.games_dir / "rom-snes-racer-europe" / "Racer (Europe).sfc").read_bytes(),
                         rom.read_bytes())
        kept = self.world.root / "desk" / "open-game-console" / "send.json"
        self.assertEqual(stat.S_IMODE(kept.stat().st_mode), 0o600)
        # After that it is trusted: nothing is asked, and it can say what is there.
        listed = run("--list")
        self.assertEqual(listed.returncode, 0, listed.stderr)
        for title in ("Racer", "Pond", "Tower"):
            self.assertIn(title, listed.stdout)
        # A file the console has no use for is said, and is the command's failure.
        nothing = self.world.root / "notes.txt"
        nothing.write_text("no game")
        refused = run(str(nothing))
        self.assertEqual(refused.returncode, 1, refused.stdout + refused.stderr)
        # Forgotten, it must be given a code again.
        self.assertEqual(run("--forget").returncode, 0)
        self.assertNotEqual(run("--list").returncode, 0)

    def test_the_page_and_its_fonts_are_served(self) -> None:
        computer = self.world.open(pair=False)
        status, page = computer.get("/")
        self.assertEqual(status, 200)
        self.assertIn(b"<title>", page)
        self.assertEqual(computer.get("/jersey10.ttf")[0], 200)
        self.assertEqual(computer.get("/icon.png")[0], 200)
        # And the sender for a terminal, which a desktop's installer fetches from here.
        status, sender = computer.get("/send.py")
        self.assertEqual(status, 200)
        self.assertTrue(sender.startswith(b"#!/usr/bin/env python3"))
        self.assertEqual(computer.get("/api/nothing")[0], 404)


class SetupTests(unittest.TestCase):
    def test_the_set_up_scripts_lines_are_read_for_how_far_it_is(self) -> None:
        progress = receiver.Progress()
        self.assertFalse(progress.read("Reading package lists..."))
        self.assertIsNone(progress.shown())
        for line in ("@shares 4 55 35 6", "@progress 2 4 Downloading RetroArch and its cores"):
            self.assertTrue(progress.read(line))
        self.assertEqual(progress.shown(), ("Downloading RetroArch and its cores", "", None, 0.04))
        self.assertFalse(progress.read("Get:3 http://deb.debian.org/debian trixie/main arm64 retroarch-assets all "
                                       "1.20.0+dfsg-1 [108 MB]"))
        self.assertTrue(progress.read("dlstatus:3:40.0000:Retrieving file 3 of 70 (1min 5s remaining)"))
        self.assertEqual(progress.shown(), ("Downloading RetroArch and its cores",
                                            "retroarch-assets (108 MB), file 3 of 70, 1min 5s left", 0.4, 0.26))
        progress.read("@progress 3 4 Installing RetroArch and its cores")
        progress.read("pmstatus:libretro-snes9x:50.0000:Unpacking libretro-snes9x (arm64)")
        self.assertEqual(progress.shown(), ("Installing RetroArch and its cores", "Unpacking libretro-snes9x",
                                            0.5, 0.765))
        # A script that gives no shares, or not one a stage: each stage counts the same.
        plain = receiver.Progress()
        plain.read("@shares 50 50")
        plain.read("@progress 2 4 Second")
        self.assertEqual(plain.shown(), ("Second", "", None, 0.25))
        # Lines that are not what they should be change nothing.
        for line in ("@progress x 4 Odd", "@progress 9 4 Past the end", "dlstatus:1:much:words", "@shares 0 -1"):
            self.assertTrue(plain.read(line))
        self.assertEqual(plain.shown(), ("Second", "", None, 0.25))

    def run_setup(self, script: str) -> tuple:
        folder = Path(tempfile.mkdtemp(prefix="portal-setup-"))
        self.addCleanup(shutil.rmtree, folder, True)
        stand_in = folder / "setup"
        stand_in.write_text(script)
        stand_in.chmod(0o755)
        before = os.environ.get("PORTAL_SETUP")
        os.environ["PORTAL_SETUP"] = str(stand_in)
        self.addCleanup(lambda: os.environ.pop("PORTAL_SETUP", None) if before is None
                        else os.environ.__setitem__("PORTAL_SETUP", before))
        logged, reported = [], []
        said = receiver.run_setup(folder / "setup-portal.sh", "roms", folder, logged.append,
                                  lambda *shown: reported.append(shown))
        return said, logged, reported

    def test_the_script_is_run_for_the_receiver_and_its_progress_passed_on(self) -> None:
        said, logged, reported = self.run_setup(
            '#!/bin/sh\necho "@shares 20 80"\necho "@progress 1 2 Fetching the list of programs for $1"\n'
            'echo "Hit:1 http://deb.debian.org/debian trixie InRelease"\necho "@progress 2 2 Installing"\n'
            'echo "pmstatus:retroarch:25.0:Unpacking retroarch (arm64)"\necho "roms: ready, PORTAL=$PORTAL"\n')
        self.assertEqual(said, "")
        self.assertEqual(reported, [("Fetching the list of programs for roms", "", None, 0.0),
                                    ("Installing", "", None, 0.2), ("Installing", "Unpacking retroarch", 0.25, 0.4)])
        # What was not about progress is in the log; what was is not.
        self.assertTrue(any("roms: ready, PORTAL=1" in line for line in logged))
        self.assertFalse(any("@progress" in line or "pmstatus" in line for line in logged))

    def test_a_script_that_fails_says_so_in_words_and_its_last_lines_are_logged(self) -> None:
        said, logged, _reported = self.run_setup('#!/bin/sh\necho "E: Unable to locate package retroarch"\nexit 100\n')
        self.assertIn("could not fetch the programs it needs", said)
        self.assertTrue(any("Unable to locate package" in line for line in logged))
        self.assertTrue(any("ended with 100" in line for line in logged))


class SortingTests(unittest.TestCase):
    def test_systems_by_ending_and_a_genesis_rom_by_its_own_words(self) -> None:
        self.assertEqual(roms.system_of("Game.SFC"), "snes")
        self.assertEqual(roms.system_of("game.gbc"), "gbc")
        self.assertEqual(roms.system_of("game.md", GENESIS[:roms.HEAD]), "genesis")
        self.assertIsNone(roms.system_of("README.md", b"# A page of notes"))
        self.assertEqual(roms.system_of("game.bin", GENESIS[:roms.HEAD]), "genesis")
        self.assertIsNone(roms.system_of("game.bin", b"anything else"))
        self.assertIsNone(roms.system_of("game.iso"))

    def test_a_roms_name_for_the_menu(self) -> None:
        self.assertEqual(roms.title_of("Legend of Zelda, The - A Link to the Past (USA) (Rev 1).sfc"),
                         ("The Legend of Zelda - A Link to the Past", "USA, Rev 1"))
        self.assertEqual(roms.title_of("super_mario_world.smc"), ("super mario world", ""))
        # A mark with no letter or digit in it says nothing on a TV, and is left out.
        self.assertEqual(roms.title_of("Tetris [!].gb"), ("Tetris", ""))
        self.assertEqual(roms.title_of("Tetris (U) [!].gb"), ("Tetris", "U"))
        self.assertEqual(roms.entry_id("snes", "Super Mario World (USA).sfc"), "rom-snes-super-mario-world-usa")
        self.assertLessEqual(len(roms.entry_id("gba", "x" * 200 + ".gba")), 64)

    def test_a_games_name_from_its_gog_installer(self) -> None:
        self.assertEqual(gogfile.name_from_file("setup_tyrian_2000_3.0_(28045).exe"), "Tyrian 2000")
        self.assertEqual(gogfile.name_from_file("beneath_a_steel_sky_en_gog_2_20150.sh"), "Beneath A Steel Sky")
        self.assertEqual(gogfile.name_from_file("setup_master_of_orion_1.3_(22933).exe"), "Master Of Orion")

    def test_what_an_installer_holds_says_what_runs_it(self) -> None:
        self.assertEqual(gogfile._route_in(' - "app\\DOSBOX\\dosbox.exe"\n - "app\\GAME.EXE"'), "dosbox")
        self.assertEqual(gogfile._route_in("dosbox_tyrian.conf\ndata/TYRIAN.EXE"), "dosbox")
        self.assertEqual(gogfile._route_in("scummvm/scummvm\ndata/sky.dnr"), "scummvm")
        self.assertEqual(gogfile._route_in("game/PenguinRun\ngame/lib/libfoo.so"), "")

    def test_a_batch_is_sorted_into_things_to_put_in(self) -> None:
        folder = Path(tempfile.mkdtemp(prefix="portal-sort-"))
        self.addCleanup(shutil.rmtree, folder, True)
        files = {"setup_quest.exe": b"MZ", "setup_quest-1.bin": b"1", "setup_quest-2.bin": b"2", "Other-1.bin": b"x",
                 "quest.sh": linux_installer({"gameinfo": "Quest\n"}), "sonic.bin": GENESIS, "Mira.nes": NES,
                 "mira.PNG": b"png", "my-game/game.json": b"{}", "my-game/pack.pck": b"pck", "my-game/music.nes": NES}
        for name, data in files.items():
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_bytes(data)
        items = {item["name"]: item for item in kinds.sort_out(folder, list(files))}
        self.assertEqual(items["setup_quest.exe"]["files"], ["setup_quest.exe", "setup_quest-1.bin", "setup_quest-2.bin"])
        self.assertEqual((items["quest.sh"]["kind"], items["quest.sh"]["os"]), ("gog", "linux"))
        self.assertEqual((items["sonic.bin"]["kind"], items["sonic.bin"]["system"]), ("rom", "genesis"))
        self.assertEqual(items["Mira.nes"]["cover"], "mira.PNG")
        # A game's folder is one thing, whatever it holds.
        self.assertEqual(sorted(items["my-game"]["files"]), ["my-game/game.json", "my-game/music.nes", "my-game/pack.pck"])
        self.assertEqual(items["Other-1.bin"]["kind"], "unknown")
        self.assertEqual(len(items), 6)


if __name__ == "__main__":
    unittest.main()
