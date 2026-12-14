#!/usr/bin/env python3
"""Tests of Get Games' GOG source (pi/backend/gog.py). From the store folder:

    python3 -m unittest discover -s dev -v

They run the real source and web server against a stand-in GOG served on this machine
(its sign-in, the account's list, its product pages and signed downloads), with
stand-ins for ScummVM, DOSBox and innoextract. Nothing reaches GOG.
"""
import hashlib
import http.server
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
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pi" / "backend"))
sys.path.insert(0, str(HERE))

import gog  # noqa: E402
import web  # noqa: E402
from hub import Hub  # noqa: E402
from test_store import PLENTY, Client  # noqa: E402

CODE = "good-code-0123456789abcdef"


def zipped(files: dict, modes: dict = None) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for name, data in files.items():
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = (modes or {}).get(name, 0o100644) << 16
            archive.writestr(info, data)
    return out.getvalue()


def linux_installer(files: dict, modes: dict = None) -> bytes:
    """A GOG Linux installer as GOG makes one: a shell script, then MojoSetup, then a zip
    whose data/noarch is the game."""
    head = b"#!/bin/sh\n# This script was generated using Makeself 2.4.0\nexit 0\n" + b"\x1f\x8b mojosetup" * 50
    inside = {"data/noarch/" + name: data for name, data in files.items()}
    inside["scripts/config.lua"] = "-- mojosetup"
    return head + zipped(inside, {"data/noarch/" + k: v for k, v in (modes or {}).items()})


# GOG's DOSBox game as its Windows installer lays it out (innoextract's output).
DOS_INFO = json.dumps({"gameId": "102", "playTasks": [
    {"isPrimary": True, "type": "FileTask", "path": "DOSBOX\\dosbox.exe", "workingDir": "DOSBOX",
     "arguments": '-conf "..\\dosboxQUEST.conf" -conf "..\\dosboxQUEST_single.conf" -noconsole -c "exit"',
     "category": "game", "name": "Dos Quest"}]})
# As a real DOS game's from GOG (2026-11-26): GOG's launcher menu, which
# waits for a number key, and a mount of the cloud_saves folder its script makes.
DOS_SINGLE = ('[autoexec]\r\n@echo off\r\nmount C ".."\r\nc:\r\ngoto launcher\r\n:launcher\r\ncls\r\n'
              'ECHO 1) Dos Quest\r\nECHO 2) Exit\r\nchoice /c12 /s Which program do you want to run? [1-2]: /n\r\n'
              'if errorlevel 2 goto exit\r\nif errorlevel 1 goto game\r\n:game\r\n'
              'mount C "..\\cloud_saves" -t overlay\r\nimgmount d "..\\GAME.CUE" -t iso -fs iso\r\n'
              'cd \\QUEST\r\ncall C:\\QUEST\\QUEST.BAT\r\ngoto exit\r\n:exit\r\nexit\r\n')
# What GOG's installer does after unpacking (goggame-*.script), which innoextract does not.
DOS_SCRIPT = json.dumps({"actions": [
    {"install": {"action": "supportData", "arguments": {"overwrite": True, "source": "{supportDir}/app",
                                                        "target": "{app}", "type": "folder"}}, "name": "DOSBoxConfig"},
    {"install": {"action": "setRegistry", "arguments": {"root": "HKEY_LOCAL_MACHINE"}}, "name": "DOSBoxConfigLegacy1"},
    {"install": {"action": "supportData", "arguments": {"target": "{app}/cloud_saves", "type": "folder"}},
     "name": "DOSBoxCSFolder"}]})
DOS_FILES = {
    "goggame-102.info": DOS_INFO,
    "goggame-102.script": DOS_SCRIPT,
    "__support/app/dosboxQUEST.conf": "[sdl]\r\nfullscreen=true\r\noutput=ddraw\r\n[cpu]\r\ncycles=fixed 20000\r\n",
    "__support/app/dosboxQUEST_single.conf": DOS_SINGLE,
    "__redist/DirectX/dx.cab": "windows only",
    "DOSBOX/DOSBox.exe": "MZ windows dosbox",
    "game.cue": 'FILE "game.bin" BINARY\r\n  TRACK 01 MODE1/2352\r\nFILE "music\\quest_02.ogg" MP3\r\n  TRACK 02 AUDIO\r\n',
    "GAME.BIN": "disc",
    "MUSIC/quest_02.ogg": "a track",
    "QUEST/QUEST.BAT": "quest.exe",
}

FAKE_SCUMMVM = """#!/bin/sh
for a in "$@"; do case "$a" in --path=*) P="${a#--path=}";; esac; done
mkdir -p "$HOME/.config/scummvm" && touch "$HOME/.config/scummvm/scummvm.ini"  # as the real one does
if [ "$1" = "--detect" ]; then
  F=$(find "$P" -name sky.dnr | head -1)
  echo "GameID     Description                Full Path"
  echo "---------- -------------------------- ---------"
  [ -n "$F" ] && printf '%-10s %-26s %s\\n' "sky:sky" "Beneath a Steel Sky (CD)" "$(dirname "$F")"
  exit 0
fi
echo "scummvm $* in $PWD"
"""
FAKE_DOSBOX = '#!/bin/sh\necho "dosbox $* in $PWD"\n'
# innoextract: the "installer" is a zip, unpacked into --output-dir's app folder, as
# innoextract does with what an installer puts in {app}.
FAKE_INNOEXTRACT = """#!{python}
import sys, zipfile, os
out = sys.argv[sys.argv.index("--output-dir") + 1]
zipfile.ZipFile(sys.argv[-1]).extractall(os.path.join(out, "app"))
"""


class FakeGog:
    """GOG's sign-in, the account's games, product pages and downloads, on this machine."""

    def __init__(self, case: unittest.TestCase) -> None:
        self.case = case
        self.files: dict[str, bytes] = {}      # download name -> bytes
        self.games: dict[int, dict] = {}       # product -> what the stand-in says of it
        self.access, self.refresh = "access-1", "refresh-1"
        self.asked: list[str] = []
        self.cut_once: set[str] = set()        # downloads cut off half way, the first time
        self.broken = False                    # every answer a 500
        self.wrong_md5: set[str] = set()
        world = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_args) -> None:
                pass

            def _send(self, status: int, body: bytes, kind: str = "application/json", headers: dict = None) -> None:
                self.send_response(status)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                for name, value in (headers or {}).items():
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self) -> None:
                world.asked.append(self.path)
                if world.broken:
                    return self._send(500, b"{}")
                url = urllib.parse.urlsplit(self.path)
                query = dict(urllib.parse.parse_qsl(url.query))
                signed = self.headers.get("Authorization") == "Bearer " + world.access
                path = url.path
                if path == "/token":
                    return self._token(query)
                if path.startswith("/cdn/"):
                    return self._file(path[5:])
                if path.startswith("/sum/"):
                    name = path[5:-4]
                    data = world.files[name]
                    md5 = "0" * 32 if name in world.wrong_md5 else hashlib.md5(data).hexdigest()
                    xml = f'<file name="{name}" available="1" md5="{md5}" chunks="1" total_size="{len(data)}"></file>'
                    return self._send(200, xml.encode(), "application/xml")
                if path.startswith("/images/"):
                    return self._send(200, b"\xff\xd8\xff" + b"x" * 40, "image/jpeg")
                if path == "/products":
                    ids = [int(i) for i in query["ids"].split(",")]
                    return self._send(200, json.dumps([world.product(i) for i in ids if i in world.games]).encode())
                if path.startswith("/v2/games/"):
                    product = int(path.rsplit("/", 1)[1])
                    if product not in world.games:
                        return self._send(404, b"{}")
                    return self._send(200, json.dumps(world.v2(product)).encode())
                # Everything else needs the account.
                if not signed:
                    return self._send(401, b'{"error": "invalid_token"}')
                if path == "/userData.json":
                    return self._send(200, json.dumps({"username": "tess", "isLoggedIn": True}).encode())
                if path == "/account/getFilteredProducts":
                    page = int(query.get("page") or 1)
                    owned = sorted(world.games)
                    chunk = owned[(page - 1) * 2:page * 2]
                    body = {"totalPages": (len(owned) + 1) // 2, "page": page,
                            "products": [{"id": p, "title": world.games[p]["title"], "slug": world.games[p]["slug"],
                                          "image": "", "url": "/en/game/" + world.games[p]["slug"]} for p in chunk]}
                    return self._send(200, json.dumps(body).encode())
                if "/downlink/installer/" in path:
                    name = path.rsplit("/", 1)[1]
                    base = world.base
                    return self._send(200, json.dumps({"downlink": f"{base}/cdn/{name}",
                                                       "checksum": f"{base}/sum/{name}.xml"}).encode())
                return self._send(404, b"{}")

            def _token(self, query: dict) -> None:
                if query.get("client_id") != gog.CLIENT_ID or query.get("client_secret") != gog.CLIENT_SECRET:
                    return self._send(401, b"{}")
                good = (query.get("grant_type") == "authorization_code" and query.get("code") == CODE
                        and query.get("redirect_uri") == gog.REDIRECT) or (
                    query.get("grant_type") == "refresh_token" and query.get("refresh_token") == world.refresh)
                if not good:
                    return self._send(400, b'{"error": "invalid_grant"}')
                number = int(world.access.rsplit("-", 1)[1]) + (query.get("grant_type") == "refresh_token")
                world.access, world.refresh = f"access-{number}", f"refresh-{number}"
                return self._send(200, json.dumps({"access_token": world.access, "refresh_token": world.refresh,
                                                   "expires_in": 3600, "user_id": "4242", "token_type": "bearer"}).encode())

            def _file(self, name: str) -> None:
                data = world.files[name]
                start = 0
                wanted = self.headers.get("Range") or ""
                if wanted.startswith("bytes="):
                    start = int(wanted[6:].split("-")[0])
                body = data[start:]
                if name in world.cut_once:
                    world.cut_once.discard(name)
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body[:len(body) // 2])
                    self.wfile.flush()
                    self.connection.shutdown(2)
                    return
                status = 206 if start else 200
                headers = {"Content-Range": f"bytes {start}-{len(data) - 1}/{len(data)}"} if start else {}
                return self._send(status, body, "application/octet-stream", headers)

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        case.addCleanup(self.server.server_close)
        case.addCleanup(self.server.shutdown)
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def add(self, product: int, title: str, slug: str, installers: dict, dosbox: bool = False,
            scummvm: bool = False, tags: list = (), features: list = ()) -> None:
        """`installers` is os -> the installer's file name and bytes."""
        for name, data in installers.values():
            self.files[name] = data
        self.games[product] = {"title": title, "slug": slug, "installers": installers, "dosbox": dosbox,
                               "scummvm": scummvm, "tags": list(tags), "features": list(features)}

    def product(self, product: int) -> dict:
        game = self.games[product]
        installers = [{"id": f"en{n}installer0", "name": game["title"], "os": system, "language": "en",
                       "version": "1.0", "total_size": len(data),
                       "files": [{"id": "en1installer0", "size": len(data),
                                  "downlink": f"{self.base}/products/{product}/downlink/installer/{name}"}]}
                      for n, (system, (name, data)) in enumerate(game["installers"].items())]
        return {"id": product, "title": game["title"], "slug": game["slug"],
                "links": {"product_card": f"https://www.gog.com/game/{game['slug']}"},
                "description": {"lead": f"<p>About <b>{game['title']}</b>.</p>"},
                "downloads": {"installers": installers}}

    def v2(self, product: int) -> dict:
        game = self.games[product]
        return {"isUsingDosBox": game["dosbox"],
                "additionalRequirements": "This game is powered by <a href=http://scummvm.org>ScummVM</a>"
                if game["scummvm"] else "",
                "_links": {"boxArtImage": {"href": f"{self.base}/images/box{product}.jpg"}},
                "_embedded": {"developers": [{"name": "Maker Ltd"}], "supportedOperatingSystems": [],
                              "tags": [{"name": tag, "slug": tag} for tag in game["tags"]],
                              "features": [{"name": f, "id": f} for f in game["features"]]}}


class GogWorld:
    """A console with the GOG source, served as phones reach it, against FakeGog."""

    def __init__(self, case: unittest.TestCase) -> None:
        self.case = case
        self.gog = FakeGog(case)
        self.root = Path(tempfile.mkdtemp(prefix="gog-test-"))
        case.addCleanup(shutil.rmtree, self.root, True)
        self.home = self.root / "store"
        self.games_dir = self.root / "games"
        self.user_home = self.root / "home"
        self.bin = self.root / "bin"
        for folder in (self.home, self.games_dir, self.user_home, self.bin):
            folder.mkdir(parents=True)
        self._env = os.environ.get("HOME")
        os.environ["HOME"] = str(self.user_home)
        case.addCleanup(self._put_home_back)
        self.programs = {}
        for name, text in (("scummvm", FAKE_SCUMMVM), ("dosbox", FAKE_DOSBOX),
                           ("innoextract", FAKE_INNOEXTRACT.replace("{python}", sys.executable))):
            program = self.bin / name
            program.write_text(text)
            program.chmod(0o755)
            self.programs[name] = str(program)
        box = self.home / "runtimes" / "box64-0.4.4"
        box.mkdir(parents=True)
        (box / "box64").write_text('#!/bin/sh\necho "box64 $* in $PWD with $BOX64_LD_LIBRARY_PATH"\n')
        (box / "box64").chmod(0o755)
        (box / "runtime.json").write_text(json.dumps({"exec": "{runtime}/box64", "env": {"BOX64_NOBANNER": "1"}}))
        self.logged: list = []
        # The first bytes of an x86-64 program (ELF, an executable).
        elf = b"\x7fELF" + bytes([2, 1, 1]) + bytes(9) + (2).to_bytes(2, "little") + (0x3E).to_bytes(2, "little") + bytes(44)
        g = self.gog
        g.add(101, "Steel Sky", "steel_sky",
              {"linux": ("steel_sky_en_gog_2_20150.sh",
                         linux_installer({"data/sky.dnr": "sky", "data/sky.dsk": "disk", "scummvm/scummvm": "x86",
                                          "steel_sky.ini": "[sky]\ngameid=sky\n", "start.sh": "#!/bin/sh\n"},
                                         {"start.sh": 0o100755})),
               "windows": ("setup_steel_sky_1.0.exe", zipped({"sky.dnr": "sky"}))}, scummvm=True)
        g.add(102, "Dos Quest", "dos_quest", {"windows": ("setup_dos_quest_(102).exe", zipped(DOS_FILES))},
              dosbox=True, tags=["shooter", "action", "scifi"])
        g.add(103, "Penguin Run", "penguin_run",
              {"linux": ("penguin_run_1_0.sh", linux_installer({"game/PenguinRun": elf, "game/lib/libfoo.so": "lib",
                                                                "start.sh": "#!/bin/sh\n"}))})
        g.add(104, "Big Windows Game", "big_windows_game", {"windows": ("setup_big.exe", b"MZ" + b"x" * 100)})

    def _put_home_back(self) -> None:
        os.environ["HOME"] = self._env

    def open(self, free: int = PLENTY, programs: dict = None) -> "GogClient":
        source = gog.Gog(home=self.home, games_dir=self.games_dir, log=self.logged.append,
                         hardware={"board": "Raspberry Pi 4 Model B", "memory": 4}, free_space=lambda: free,
                         auth=self.gog.base, embed=self.gog.base, api=self.gog.base, downloads=(self.gog.base,),
                         images=(self.gog.base,),
                         programs=self.programs if programs is None else programs)
        hub = Hub([source], log=self.logged.append)
        server = web.serve(hub, HERE.parent / "pi" / "page" / "index.html", 0, lambda _m: None)
        self.case.addCleanup(server.server_close)
        self.case.addCleanup(server.shutdown)
        self.case.addCleanup(source.close)
        hub.open(([], ""))
        return GogClient(source, server.server_address[1], hub)


class GogClient(Client):
    def state(self) -> dict:
        with urllib.request.urlopen(self.base + "/api/state?source=gog", timeout=5) as answer:
            return json.loads(answer.read())

    def shelf(self, section: str) -> dict:
        with urllib.request.urlopen(f"{self.base}/api/shelf?source=gog&section={section}", timeout=5) as answer:
            return json.loads(answer.read())

    def row(self, game_id: str) -> dict:
        rows = self.shelf("all")["rows"] + self.shelf("installed")["rows"]
        return next(r for r in rows if r["id"] == game_id)

    def press(self, path: str, game_id: str) -> tuple:
        return self.post(path, {"source": "gog", "id": game_id})

    def sign_in(self, pasted: str = "") -> tuple:
        self.post("/api/signin/start", {"source": "gog"})
        pasted = pasted or f"https://embed.gog.com/on_login_success?origin=client&code={CODE}"
        return self.post("/api/signin", {"source": "gog", "code": pasted})

    def wait_listed(self, seconds: float = 10.0) -> dict:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            state = self.state()
            if state["owned"] and not self.store._asking:
                return state
            time.sleep(0.02)
        raise AssertionError(f"the account's games never came: {self.state()}")

    def wait(self, game_id: str, state: str, seconds: float = 15.0) -> dict:
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            row = self.row(game_id)
            if row["state"] == state:
                return row
            time.sleep(0.02)
        raise AssertionError(f"{game_id} never became {state}: {self.row(game_id)}")


class GogTest(unittest.TestCase):
    def setUp(self) -> None:
        self.world = GogWorld(self)

    def entry(self, game_id: str) -> dict:
        return json.loads((self.world.games_dir / ("gog-" + game_id) / "game.json").read_text())

    def play(self, game_id: str) -> str:
        folder = self.world.games_dir / ("gog-" + game_id)
        done = subprocess.run(self.entry(game_id)["command"], shell=True, cwd=folder, timeout=20)
        self.assertEqual(done.returncode, 0)
        return (self.world.home / "logs" / ("gog-" + game_id + ".log")).read_text()

    def signed_in(self, **kw) -> GogClient:
        client = self.world.open(**kw)
        status, answer = client.sign_in()
        self.assertEqual(status, 200, answer)
        client.wait_listed()
        return client

    def test_signs_in_from_the_pasted_address_and_sorts_the_account_by_what_runs_it(self) -> None:
        client = self.world.open()
        state = client.state()
        self.assertTrue(state["signsIn"])
        self.assertEqual(state["signin"], "address")
        self.assertIsNone(state["account"])
        status, start = client.post("/api/signin/start", {"source": "gog"})
        address = urllib.parse.urlsplit(start["url"])
        asked = dict(urllib.parse.parse_qsl(address.query))
        self.assertEqual(asked["client_id"], gog.CLIENT_ID)
        self.assertEqual(asked["redirect_uri"], gog.REDIRECT)
        self.assertEqual(client.sign_in()[0], 200)
        state = client.wait_listed()
        self.assertEqual(state["account"], {"name": "tess"})
        self.assertEqual([s["id"] for s in state["sections"]], ["runs", "all"])
        # The tokens stay on the console: on the card for its owner alone, never shown.
        auth = self.world.home / "gog" / "auth.json"
        self.assertEqual(stat.S_IMODE(auth.stat().st_mode), 0o600)
        self.assertNotIn("access-1", json.dumps(state))
        self.assertNotIn("refresh-1", json.dumps(state))
        runs = client.shelf("runs")["rows"]
        self.assertEqual([r["title"] for r in runs], ["Dos Quest", "Penguin Run", "Steel Sky"])
        self.assertTrue(all(r["state"] == "get" and r["badge"]["level"] == "untested" for r in runs))
        sky = client.row("steel-sky")
        self.assertEqual(sky["author"], "Maker Ltd")
        self.assertEqual(sky["description"], "About Steel Sky.")
        self.assertEqual(sky["cover"], "gog-101")
        self.assertIn("Touchpad: drag to point", sky["controls"])            # ScummVM's games: a mouse
        self.assertIn("A Ctrl, B Alt", client.row("dos-quest")["controls"])  # a shooter: the gamepad's keys
        big = client.row("big-windows-game")
        self.assertEqual(big["state"], "no")
        self.assertIn("only Windows and Mac", big["why"])
        # Two pages of GOG's list, and each game's details asked for once.
        self.assertEqual(sum("getFilteredProducts" in a for a in self.world.gog.asked), 2)
        self.assertTrue(any("signed in" in line for line in self.world.logged))

    def test_the_code_alone_signs_in_too_and_a_spent_one_is_refused_with_words(self) -> None:
        client = self.world.open()
        status, answer = client.sign_in("https://embed.gog.com/on_login_success?origin=client&code=used-code-000000000000")
        self.assertEqual(status, 400)
        self.assertIn("Codes work once", answer["error"])
        status, answer = client.post("/api/signin", {"source": "gog", "code": "hello"})
        self.assertEqual(status, 400)
        self.assertIn("Paste the whole address", answer["error"])
        self.assertEqual(client.post("/api/signin", {"source": "gog", "code": CODE})[0], 200)

    def test_a_scummvm_game_installs_from_its_linux_installer_and_starts_on_the_consoles_scummvm(self) -> None:
        client = self.signed_in()
        self.assertEqual(client.press("/api/install", "steel-sky")[0], 200)
        client.wait("steel-sky", "installed")
        folder = self.world.home / "gog" / "games" / "steel-sky"
        self.assertTrue((folder / "data" / "sky.dnr").is_file())       # data/noarch, and nothing else
        self.assertFalse((folder / "scripts").exists())
        self.assertTrue(os.access(folder / "start.sh", os.X_OK))
        self.assertFalse(any((self.world.home / "gog" / "downloads").iterdir()))  # the installer is gone
        entry = self.entry("steel-sky")
        self.assertEqual(entry["input"], ["mouse", "pad"])  # the console's touchpad first, and its gamepad
        self.assertNotIn("keys", entry)
        self.assertIn("Touchpad: drag to point", entry["info"])
        self.assertEqual(entry["store"]["route"], "scummvm")
        self.assertEqual(entry["store"]["os"], "linux")
        self.assertEqual(entry["cover"], "cover.jpg")  # GOG's box, from its vertical cover
        self.assertTrue(any(a.startswith("/images/box101_glx_vertical_cover.jpg") for a in self.world.gog.asked))
        printed = self.play("steel-sky")
        self.assertIn(f"--fullscreen --path={folder / 'data'} sky:sky in {folder}", printed)
        # ScummVM's first settings: the pointer on the D-pad.
        seeded = (self.world.user_home / ".config" / "scummvm" / "scummvm.ini").read_text()
        self.assertIn("keymap_global_VMOUSEUP=JOY_UP", seeded)
        self.assertEqual(client.row("steel-sky")["state"], "installed")

    def test_the_menu_opens_get_games_on_an_installed_games_page(self) -> None:
        """The Store page button of the menu's games list, on a game from GOG (hub.show)."""
        client = self.signed_in()
        client.press("/api/install", "steel-sky")
        client.wait("steel-sky", "installed")
        self.assertTrue(client.hub.show(self.world.games_dir / "gog-steel-sky"))
        state = client.state()
        self.assertEqual(state["show"], {"source": "gog", "section": "installed", "key": "steel-sky", "n": 1})
        self.assertEqual(state["section"], "installed")
        self.assertEqual(client.shelf("installed")["rows"][0]["key"], "steel-sky")
        # Another section chosen by hand: the screens have moved on, and a phone that
        # comes now is not sent to the game.
        client.post("/api/section", {"source": "gog", "section": "all"})
        self.assertIsNone(client.state()["show"])

    def test_a_dos_game_from_its_windows_installer_starts_on_the_consoles_dosbox_with_gogs_settings(self) -> None:
        client = self.signed_in()
        self.assertEqual(client.press("/api/install", "dos-quest")[0], 200)
        client.wait("dos-quest", "installed")
        folder = self.world.home / "gog" / "games" / "dos-quest"
        self.assertTrue((folder / "goggame-102.info").is_file())  # the app folder innoextract made
        entry = self.entry("dos-quest")
        self.assertEqual(entry["keys"], gog.DOS_KEYS)
        self.assertEqual(entry["input"], ["pad", "mouse", "keyboard"])  # a shooter: the gamepad first
        mine = folder / "console-dosbox"
        self.assertTrue((folder / "dosboxQUEST.conf").is_file())  # GOG's script, carried out
        self.assertTrue((folder / "cloud_saves").is_dir())
        self.assertFalse((folder / "__redist").exists())
        single = (mine / "1-dosboxQUEST_single.conf").read_text(encoding="latin-1")
        self.assertIn('mount C ".."', single)
        self.assertNotIn("choice", single.lower())                 # its launcher, passed by
        self.assertIn("goto game", single)
        self.assertIn('mount C "../cloud_saves" -t overlay', single)
        self.assertIn('imgmount d "../game.cue" -t iso -fs iso', single)  # the file as it is named
        self.assertIn("cd \\QUEST", single)                              # a DOS path keeps its backslash
        self.assertIn("call C:\\QUEST\\QUEST.BAT", single)
        cue = (folder / "game.cue").read_text(encoding="latin-1")
        self.assertIn('FILE "GAME.BIN" BINARY', cue)
        self.assertIn('FILE "MUSIC/quest_02.ogg" MP3', cue)
        printed = self.play("dos-quest")
        self.assertIn(f"-conf {mine / '0-dosboxQUEST.conf'} -conf {mine / '1-dosboxQUEST_single.conf'} "
                      f"-conf {mine / 'screen.conf'} -c exit in {folder / 'DOSBOX'}", printed)
        self.assertNotIn("-noconsole", printed)
        # A board whose image has DOSBox settings of its own: after the console's.
        with mock.patch.dict(os.environ, {"CONSOLE_DOSBOX_CONF": "/etc/console/dosbox.conf"}):
            self.assertIn(f"-conf {mine / 'screen.conf'} -conf /etc/console/dosbox.conf -c exit in", self.play("dos-quest"))
        screen = (mine / "screen.conf").read_text()
        self.assertIn("joysticktype=none", screen)  # phones press keys
        self.assertIn("output=openglnb", screen)  # the picture as it is, its pixels made bigger by OpenGL
        self.assertIn("scaler=none", screen)

    def test_a_dos_strategy_game_gets_the_touchpad_and_no_gamepad_keys(self) -> None:
        self.world.gog.games[102]["tags"] = ["strategy", "turnbased", "fantasy"]
        client = self.signed_in()
        self.assertIn("Touchpad: drag to point", client.row("dos-quest")["controls"])
        client.press("/api/install", "dos-quest")
        client.wait("dos-quest", "installed")
        entry = self.entry("dos-quest")
        self.assertEqual(entry["input"], ["mouse", "pad", "keyboard"])
        self.assertEqual(entry["keys"], gog.DOS_KEYS)  # for the gamepad, a switch away
        self.assertEqual(entry["store"]["controls"], gog.TOUCHPAD)

    def test_a_linux_build_that_plays_with_a_controller_keeps_the_gamepad(self) -> None:
        self.world.gog.games[103].update(tags=["strategy"], features=["controller_support"])
        client = self.signed_in()
        client.press("/api/install", "penguin-run")
        client.wait("penguin-run", "installed")
        self.assertEqual(self.entry("penguin-run")["input"], ["pad", "mouse"])

    def test_a_linux_build_runs_through_box64(self) -> None:
        client = self.signed_in()
        client.press("/api/install", "penguin-run")
        client.wait("penguin-run", "installed")
        printed = self.play("penguin-run")
        game = self.world.home / "gog" / "games" / "penguin-run" / "game"
        self.assertIn(f"box64 ./PenguinRun in {game}", printed)
        self.assertIn(f"{game}/lib", printed)
        self.assertEqual(self.entry("penguin-run")["input"], ["pad", "mouse"])

    def test_a_download_cut_off_goes_on_from_where_it_stopped(self) -> None:
        self.world.gog.cut_once.add("penguin_run_1_0.sh")
        client = self.signed_in()
        client.press("/api/install", "penguin-run")
        client.wait("penguin-run", "installed", seconds=30)
        ranges = [line for line in self.world.logged if "going on from where it stopped" in line]
        self.assertEqual(len(ranges), 1, self.world.logged)

    def test_a_download_that_is_not_the_one_gog_names_is_refused(self) -> None:
        self.world.gog.wrong_md5.add("penguin_run_1_0.sh")
        client = self.signed_in()
        client.press("/api/install", "penguin-run")
        row = client.wait("penguin-run", "get")
        self.assertIn("not the one GOG names", row["error"])
        self.assertFalse((self.world.games_dir / "gog-penguin-run").exists())
        self.assertFalse((self.world.home / "gog" / "games" / "penguin-run").exists())

    def test_without_scummvm_or_innoextract_the_rows_say_what_is_missing(self) -> None:
        client = self.signed_in(programs={"dosbox": self.world.programs["dosbox"]})
        self.assertIn("needs ScummVM", client.row("steel-sky")["why"])
        self.assertIn("innoextract", client.row("dos-quest")["why"])
        self.assertEqual([r["title"] for r in client.shelf("runs")["rows"]], ["Penguin Run"])
        status, answer = client.press("/api/install", "steel-sky")
        self.assertEqual(status, 400)

    def test_a_spent_access_token_is_refreshed_and_kept(self) -> None:
        client = self.signed_in()
        auth = self.world.home / "gog" / "auth.json"
        token = json.loads(auth.read_text())
        token["expires_at"] = time.time() - 10
        auth.write_text(json.dumps(token))
        client.store._token = token
        client.press("/api/install", "penguin-run")
        client.wait("penguin-run", "installed")
        self.assertEqual(json.loads(auth.read_text())["refresh_token"], "refresh-2")

    def test_a_refresh_token_gog_no_longer_takes_signs_the_console_out(self) -> None:
        client = self.signed_in()
        self.world.gog.refresh = "something-else"
        client.store._token["expires_at"] = 0
        client.store._asked_at = 0
        client.post("/api/owned/again", {"source": "gog"})
        end = time.monotonic() + 5
        while client.state()["account"] is not None and time.monotonic() < end:
            time.sleep(0.02)
        state = client.state()
        self.assertIsNone(state["account"])
        self.assertIn("signed this console out", state["notice"])
        self.assertFalse((self.world.home / "gog" / "auth.json").exists())

    def test_reopened_it_lists_the_games_fetched_before_when_gog_cannot_be_reached(self) -> None:
        client = self.signed_in()
        client.press("/api/install", "penguin-run")
        client.wait("penguin-run", "installed")
        client.store.close()
        self.world.gog.broken = True
        again = self.world.open()
        state = again.state()
        self.assertEqual(state["account"], {"name": "tess"})
        self.assertEqual(len(again.shelf("all")["rows"]), 4)
        end = time.monotonic() + 5
        while again.store._asking and time.monotonic() < end:
            time.sleep(0.02)
        state = again.state()
        self.assertTrue(state["offline"])
        self.assertIn("as fetched before", state["notice"])
        self.assertEqual(again.row("penguin-run")["state"], "installed")

    def test_signing_out_forgets_the_account_and_keeps_what_is_installed(self) -> None:
        client = self.signed_in()
        client.press("/api/install", "penguin-run")
        client.wait("penguin-run", "installed")
        self.assertEqual(client.post("/api/signout", {"source": "gog"})[0], 200)
        state = client.state()
        self.assertIsNone(state["account"])
        self.assertFalse((self.world.home / "gog" / "auth.json").exists())
        self.assertEqual([s["id"] for s in state["sections"]], ["installed"])
        self.assertEqual([r["id"] for r in client.shelf("installed")["rows"]], ["penguin-run"])
        self.assertEqual(client.press("/api/remove", "penguin-run")[0], 200)
        end = time.monotonic() + 5
        while (self.world.games_dir / "gog-penguin-run").exists() and time.monotonic() < end:
            time.sleep(0.02)
        self.assertFalse((self.world.games_dir / "gog-penguin-run").exists())
        self.assertFalse((self.world.home / "gog" / "games" / "penguin-run").exists())

    def test_removing_takes_the_entry_and_the_files(self) -> None:
        client = self.signed_in()
        client.press("/api/install", "steel-sky")
        client.wait("steel-sky", "installed")
        client.press("/api/remove", "steel-sky")
        row = client.wait("steel-sky", "get")
        self.assertEqual(row["error"], "")
        self.assertFalse((self.world.games_dir / "gog-steel-sky").exists())
        self.assertFalse((self.world.home / "gog" / "games" / "steel-sky").exists())

    def test_a_full_card_refuses_before_anything_downloads(self) -> None:
        client = self.signed_in(free=1_000_000_100)
        status, answer = client.press("/api/install", "steel-sky")
        self.assertEqual(status, 400)
        self.assertIn("Not enough room", answer["error"])
        self.assertFalse(any("/cdn/" in a for a in self.world.gog.asked))

    def test_an_installer_already_on_the_console_installs_the_same_way(self) -> None:
        client = self.world.open()
        installer = self.world.root / "setup_dos_quest_(102).exe"
        installer.write_bytes(self.world.gog.files["setup_dos_quest_(102).exe"])
        game_id = client.store.install_file(installer, "dosbox", "Dos Quest")
        self.assertEqual(game_id, "dos-quest")
        self.assertIn("-c exit in", self.play("dos-quest"))
        self.assertEqual(client.row("dos-quest")["state"], "installed")
        self.assertTrue(installer.is_file())  # the player's own file is left where it was
        # Another file, by another run of the tool (a new source, as try_gog.py makes),
        # is a game of its own.
        client.store.close()
        again = self.world.open()
        other = self.world.root / "penguin_run_1_0.sh"
        other.write_bytes(self.world.gog.files["penguin_run_1_0.sh"])
        self.assertEqual(again.store.install_file(other, "linux", "Penguin Run"), "penguin-run")
        self.assertEqual(self.entry("dos-quest")["store"]["product"], -1)
        self.assertEqual(self.entry("penguin-run")["store"]["product"], -2)
        self.assertIn("-c exit in", self.play("dos-quest"))

    def test_itch_io_is_still_the_source_a_call_names_when_it_names_none(self) -> None:
        client = self.world.open()
        status, answer = client.post("/api/signin/start", {})
        self.assertEqual(status, 400)
        self.assertIn("no such place", answer["error"])  # this hub has GOG alone


class PartsTest(unittest.TestCase):
    def test_code_from(self) -> None:
        self.assertEqual(gog.code_from(f"https://embed.gog.com/on_login_success?origin=client&code={CODE}"), CODE)
        self.assertEqual(gog.code_from(f"  {CODE}\n"), CODE)
        self.assertEqual(gog.code_from("https://embed.gog.com/on_login_success?origin=client"), "")
        self.assertEqual(gog.code_from("short"), "")

    def test_mount_lines_are_made_this_consoles(self) -> None:
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        (root / "DOSBOX").mkdir()
        (root / "Cd").mkdir()
        (root / "Cd" / "Game.Iso").write_text("x")
        start = root / "DOSBOX"
        self.assertEqual(gog.fix_mount('mount C ".."', start), 'mount C ".."')
        self.assertEqual(gog.fix_mount('@imgmount D "..\\CD\\GAME.ISO" -t iso', start), '@imgmount D "../Cd/Game.Iso" -t iso')
        self.assertEqual(gog.fix_mount('mount D "..\\cd" -t cdrom -label "MY DISC"', start),
                         'mount D "../Cd" -t cdrom -label "MY DISC"')
        self.assertEqual(gog.fix_mount("mount -u C", start), "mount -u C")
        self.assertEqual(gog.fix_mount("cd \\GAME", start), "cd \\GAME")
        self.assertEqual(gog.fix_mount('mount C "..\\missing"', start), 'mount C "../missing"')

    def test_only_autoexec_is_changed(self) -> None:
        text = '[sdl]\noutput=ddraw\n[autoexec]\nmount C "..\\GAME"\nGAME.EXE\n'
        fixed = gog.fix_conf(text, Path("/nowhere"))
        self.assertIn("output=ddraw", fixed)
        self.assertIn('mount C "../GAME"', fixed)

    def test_scummvm_settings_are_added_to_what_is_there(self) -> None:
        self.assertEqual(gog.merge_ini("", "[a]\nx=1\n"), "[a]\nx=1\n")
        old = "[scummvm]\nfullscreen=false\nlastselectedgame=sky\n\n[keymapper]\nkeymap_global_VMOUSEUP=JOY_X\n"
        merged = gog.merge_ini(old, gog.SCUMMVM_SEED)
        self.assertIn("fullscreen=false", merged)               # the player's own stays
        self.assertNotIn("fullscreen=true", merged)
        self.assertIn("lastselectedgame=sky", merged)
        self.assertIn("keymap_global_VMOUSEUP=JOY_X", merged)
        self.assertIn("keymap_global_VMOUSEDOWN=JOY_DOWN JOY_LEFT_STICK_Y+", merged)
        self.assertIn("keymap_engine-default_UP=\n", merged)  # let go, an empty setting
        self.assertEqual(merged.count("[keymapper]"), 1)
        self.assertEqual(gog.merge_ini(merged, gog.SCUMMVM_SEED), merged)

    def test_gogs_launcher_menu_is_passed_by_for_its_first_entry(self) -> None:
        text = ("[sdl]\nchoice=1\n[autoexec]\n@echo off\n:launcher\nchoice /c12345 /s Which? [1-5]: /n \n"
                "if errorlevel 5 goto exit\nif errorlevel 1 goto game\n:music\nCHOICE /c123\nif errorlevel 1 goto sw\n")
        skipped = gog.skip_launcher(text)
        self.assertIn("[sdl]\nchoice=1\n", skipped)          # only [autoexec] is read
        self.assertIn(":launcher\ngoto game\n", skipped)
        self.assertIn("CHOICE /c123\n", skipped)              # a later menu stays
        self.assertEqual(gog.skip_launcher("[autoexec]\nchoice /c12\nexit\n"), "[autoexec]\nchoice /c12\nexit\n")

    def test_scummvm_detect_table(self) -> None:
        text = ("GameID                         Description                                                Full Path\n"
                "------------------------------ ---------------------------------------------------------- ---------\n"
                "sky:sky                        Beneath a Steel Sky (CD/DOS/English)                       /home/pi/My Games/sky\n")
        self.assertEqual(gog.scummvm_games(text), [("sky:sky", "/home/pi/My Games/sky")])
        self.assertEqual(gog.scummvm_games("WARNING: nothing found\n"), [])


if __name__ == "__main__":
    unittest.main()
