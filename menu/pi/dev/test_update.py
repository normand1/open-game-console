#!/usr/bin/env python3
"""Tests for update.py, the helper the Update screen runs. They run on any computer
with ssh-keygen:

    python3 dev/test_update.py

Each test has a made-up home folder (CONSOLE_HOME) with a console, a store and games
in it, a throwaway signing key that the console trusts, and a web server on a port the
system picks. The releases are made here in release.sh's form; one test makes one with
release.sh itself.
"""
import hashlib
import http.server
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import threading
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
UPDATE = HERE.parent / "update.py"
RELEASE_SH = HERE.parent.parent / "release.sh"
NAMESPACE = "open-game-console-release"
SIGNER = "release@open-game-console"


class Key:
    """A throwaway Ed25519 key, and the allowed-signers line that trusts it."""

    def __init__(self, folder: Path, name: str = "key") -> None:
        self.path = folder / name
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "throwaway", "-f", str(self.path)],
                       check=True)
        public = " ".join(self.path.with_suffix(".pub").read_text().split()[:2])
        self.signers = f'{SIGNER} namespaces="{NAMESPACE}" {public}\n'

    def sign(self, manifest: Path) -> None:
        subprocess.run(["ssh-keygen", "-q", "-Y", "sign", "-f", str(self.path), "-n", NAMESPACE, str(manifest)],
                       check=True, capture_output=True)


def make_release(folder: Path, version: str, key: Key, *, url: str = "", bulk: int = 0,
                 unpacked: int | None = None, extra: dict | None = None) -> dict:
    """A release as release.sh makes one: the archive, manifest.json and its signature.
    `url` is the address the new copy looks for updates at. `bulk` bytes of noise make
    the archive big enough to cut a download of it short; `extra` adds archive members
    by name."""
    folder.mkdir(parents=True, exist_ok=True)
    files = {
        "console/VERSION": f"{version}\n".encode(),
        "console/session.py": f"# the session of {version}\n".encode(),
        "console/release-signers": key.signers.encode(),
        "console/update-url": f"{url}\n".encode(),
        "console/bulk": os.urandom(bulk),
        "get-games/game.json": json.dumps({"title": "Get Games", "version": version}).encode(),
        "get-games/index/games.json": b'{"games": []}',
        **(extra or {}),
    }
    name = f"console-{version}.tar.gz"
    with tarfile.open(folder / name, "w:gz") as tar:
        for path, data in files.items():
            info = tarfile.TarInfo(path)
            info.size = len(data)
            info.mode = 0o644
            tar.addfile(info, io.BytesIO(data))
    archive = (folder / name).read_bytes()
    manifest = {"format": 1, "version": version, "archive": name, "size": len(archive),
                "sha256": hashlib.sha256(archive).hexdigest(),
                "unpacked": unpacked if unpacked is not None else sum(len(d) + 4096 for d in files.values())}
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    key.sign(folder / "manifest.json")
    return manifest


def flip(path: Path, at: int) -> None:
    """Changes one byte."""
    data = bytearray(path.read_bytes())
    data[at] ^= 0x01
    path.write_bytes(bytes(data))


class Host:
    """A web server for one folder of releases, at /releases/. It takes Range, and can
    drop the line partway through an archive, once."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.cut_after: int | None = None
        self.asked: list[tuple[str, str]] = []  # (file, its Range header)
        self.sent = 0  # archive bytes sent
        host = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                name = self.path.removeprefix("/releases/")
                host.asked.append((name, self.headers.get("Range", "")))
                path = host.folder / name
                if "/" in name or not path.is_file():
                    self.send_error(404)
                    return
                data = path.read_bytes()
                start = 0
                asked = re.fullmatch(r"bytes=(\d+)-", self.headers.get("Range", ""))
                if asked:
                    start = int(asked.group(1))
                    if start >= len(data):
                        self.send_response(416)
                        self.send_header("Content-Range", f"bytes */{len(data)}")
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                        return
                    self.send_response(206)
                    self.send_header("Content-Range", f"bytes {start}-{len(data) - 1}/{len(data)}")
                else:
                    self.send_response(200)
                body = data[start:]
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if name.endswith(".tar.gz") and host.cut_after is not None:
                    body, host.cut_after = body[:host.cut_after], None
                    self.wfile.write(body)
                    self.wfile.flush()
                    host.sent += len(body)
                    self.connection.shutdown(socket.SHUT_RDWR)
                    self.close_connection = True
                    return
                self.wfile.write(body)
                if name.endswith(".tar.gz"):
                    host.sent += len(body)

            def log_message(self, *args) -> None:
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}/releases"

    def stop(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def archive_asked(self) -> list[str]:
        return [rng for name, rng in self.asked if name.endswith(".tar.gz")]


class Console:
    """A made-up home folder with a console of `version` in it, trusting `key`."""

    def __init__(self, home: Path, version: str, key: Key, url: str = "") -> None:
        self.home = home
        (home / "console").mkdir(parents=True)
        (home / "console/VERSION").write_text(version + "\n")
        (home / "console/session.py").write_text(f"# the session of {version}\n")
        (home / "console/release-signers").write_text(key.signers)
        (home / "console/update-url").write_text(f"# where releases are\n\n{url}\n" if url else "# none\n")
        (home / "console/console.log").write_text("open game console " + version + "\n")
        for path, text in {
            "games/get-games/game.json": json.dumps({"title": "Get Games", "version": version}),
            "games/get-games/index/games.json": '{"games": ["old"]}',
            "games/wizard-siege/game.json": '{"title": "Wizard Siege"}',
            "games/wizard-siege/saves/slot1": "level 4",
            "games/itch-123/game.json": '{"title": "A game from itch.io"}',
            "store/config.json": '{"index_url": ""}',
            "store/butler/current/butler": "#!/bin/sh\n",
            "store/installs/123/game.x86_64": "a game",
            ".config/console/guide-seen": "",
            ".config/itch/butler_creds": "a sign-in",
            ".config/NetworkManager/Home.nmconnection": "a saved network",
        }.items():
            (home / path).parent.mkdir(parents=True, exist_ok=True)
            (home / path).write_text(text)
        self.answers = home.parent / "answers"
        self.answers.mkdir(exist_ok=True)

    def run(self, command: str, url: str | None = None) -> dict:
        out = self.answers / f"{command}.json"
        self.progress = self.answers / "progress.json"
        env = {k: v for k, v in os.environ.items() if k not in ("GAMES_DIR", "CONSOLE_UPDATE_URL")}
        env["CONSOLE_HOME"] = str(self.home)
        if url is not None:
            env["CONSOLE_UPDATE_URL"] = url
        subprocess.run([sys.executable, str(UPDATE), command, f"--out={out}", f"--progress={self.progress}"],
                       env=env, check=True, timeout=120)
        answer = json.loads(out.read_text())
        out.unlink()
        return answer

    def version(self, folder: str) -> str:
        return (self.home / folder / "VERSION").read_text().strip()

    def untouched(self) -> dict:
        """Every file and folder an update must leave alone, with what it holds and when
        it last changed."""
        seen = {}
        roots = [self.home / "store", self.home / ".config"]
        roots += [p for p in (self.home / "games").iterdir() if p.name not in ("get-games", ".get-games.new",
                                                                               ".get-games.old")]
        for root in roots:
            for path in [root, *sorted(root.rglob("*"))]:
                status = path.stat()
                seen[str(path)] = (status.st_mtime_ns, path.read_bytes() if path.is_file() else None)
        return seen

    def left_behind(self) -> list[str]:
        """What a refused fetch might leave."""
        found = [p.name for p in (self.home / "console.new", self.home / "games/.get-games.new") if p.exists()]
        release = self.home / "console.release"
        if release.is_dir():
            found += [p.name for p in release.iterdir() if p.name != "lock"]
        return found


class UpdateTest(unittest.TestCase):

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="test-update-"))
        self.key = Key(self.tmp)
        self.served = self.tmp / "host"
        self.host = Host(self.served)
        self.console = Console(self.tmp / "home", "0.1.0", self.key, self.host.url)

    def tearDown(self) -> None:
        self.host.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def release(self, version: str, key: Key | None = None, **more) -> dict:
        """Puts a release of `version` on the host, in place of the one there."""
        shutil.rmtree(self.served, ignore_errors=True)
        return make_release(self.served, version, key or self.key, url=self.host.url, **more)

    # ---------------------------------------------------------------- #1 check

    def test_check_says_whether_the_host_has_a_newer_version(self) -> None:
        self.release("0.2.0")
        answer = self.console.run("check")
        self.assertEqual(answer, {"ok": True, "installed": "0.1.0", "latest": "0.2.0", "newer": True,
                                  "size": (self.served / "console-0.2.0.tar.gz").stat().st_size, "ready": "",
                                  "taken_back": False})
        for version, is_newer in (("0.1.0", False), ("0.0.9", False), ("0.10.0", True), ("1.0", True)):
            self.release(version)
            answer = self.console.run("check")
            self.assertTrue(answer["ok"], answer)
            self.assertEqual((answer["latest"], answer["newer"]), (version, is_newer))
        self.assertEqual(self.host.archive_asked(), [], "check downloaded the archive")

    def test_check_says_when_the_newest_version_is_one_this_console_took_back(self) -> None:
        # What update-check.sh keeps of an update whose menu would not start.
        (self.console.home / "console.bad").mkdir()
        (self.console.home / "console.bad/VERSION").write_text("0.2.0\n")
        self.release("0.2.0")
        answer = self.console.run("check")
        self.assertEqual((answer["newer"], answer["taken_back"]), (True, True))
        self.release("0.2.1")  # the release that mends it is asked about as any other
        answer = self.console.run("check")
        self.assertEqual((answer["newer"], answer["taken_back"]), (True, False))

    def test_the_address_comes_from_the_file_and_the_variable_over_it(self) -> None:
        self.release("0.2.0")
        self.assertTrue(self.console.run("check")["ok"])  # from ~/console/update-url
        (self.console.home / "console/update-url").write_text("http://127.0.0.1:9/nothing-here\n")
        self.assertTrue(self.console.run("check", url=self.host.url + "/")["ok"])
        self.assertIn(self.console.run("check")["why"], ("network", "offline"))
        (self.console.home / "console/update-url").write_text("# none yet\n")
        self.assertEqual(self.console.run("check")["why"], "no host")

    def test_check_refuses_a_manifest_not_signed_by_a_trusted_key(self) -> None:
        self.release("0.2.0", Key(self.tmp, "stranger"))
        self.assertEqual(self.console.run("check")["why"], "signature")

    # --------------------------------------------------------- #2 a bad release

    def test_fetch_refuses_a_bad_signature_and_leaves_nothing(self) -> None:
        before = self.console.untouched()
        self.release("0.2.0")
        text = (self.served / "manifest.json").read_text()
        (self.served / "manifest.json").write_text(text.replace("0.2.0", "0.3.0", 1))
        answer = self.console.run("fetch")
        self.assertEqual(answer["why"], "signature", answer)
        self.assertEqual(self.console.left_behind(), [])
        self.assertEqual(self.host.archive_asked(), [], "the archive was fetched before the signature was checked")

        self.release("0.2.0", Key(self.tmp, "stranger"))
        self.assertEqual(self.console.run("fetch")["why"], "signature")
        self.assertEqual(self.console.left_behind(), [])
        self.assertEqual(self.console.version("console"), "0.1.0")
        self.assertEqual(self.console.untouched(), before)

    def test_fetch_refuses_an_archive_whose_hash_is_wrong_and_leaves_nothing(self) -> None:
        manifest = self.release("0.2.0", bulk=50_000)
        flip(self.served / manifest["archive"], manifest["size"] // 2)
        answer = self.console.run("fetch")
        self.assertEqual(answer["why"], "hash", answer)
        self.assertEqual(self.console.left_behind(), [])
        self.assertEqual(self.console.version("console"), "0.1.0")
        self.assertEqual(self.console.run("apply")["why"], "nothing fetched")
        self.assertEqual(self.console.version("console"), "0.1.0")

    def test_fetch_refuses_an_archive_with_files_outside_its_two_folders(self) -> None:
        # Unpacked in ~/console.release/unpacked, four folders up is this test's own.
        for name in ("elsewhere/x", "console/../../../../escaped"):
            self.release("0.2.0", extra={name: b"x"})
            answer = self.console.run("fetch")
            self.assertEqual(answer["why"], "format", answer)
            self.assertEqual(self.console.left_behind(), [])
        self.assertFalse((self.console.home / "elsewhere").exists())
        self.assertFalse((self.tmp / "escaped").exists())

    def test_fetch_refuses_a_version_that_is_not_newer(self) -> None:
        self.release("0.1.0")
        self.assertEqual(self.console.run("fetch")["why"], "up to date")
        self.assertEqual(self.host.archive_asked(), [])

    # -------------------------------------------------------- #3 fetch and apply

    def test_apply_swaps_by_rename_and_keeps_the_old_ones(self) -> None:
        manifest = self.release("0.2.0")
        old_console = (self.console.home / "console").stat().st_ino
        old_store = (self.console.home / "games/get-games").stat().st_ino

        answer = self.console.run("fetch")
        self.assertEqual(answer, {"ok": True, "version": "0.2.0", "size": manifest["size"], "already": False})
        # Unpacked beside the running copy, which is as it was.
        self.assertEqual(self.console.version("console"), "0.1.0")
        self.assertEqual(self.console.version("console.new"), "0.2.0")
        self.assertTrue((self.console.home / "games/.get-games.new/index/games.json").is_file())
        self.assertEqual(sorted(p.name for p in (self.console.home / "console.release").iterdir()),
                         ["console-0.2.0.tar.gz", "lock", "manifest.json", "manifest.json.sig"])
        self.assertEqual(json.loads(self.console.progress.read_text()),
                         {"step": "unpack", "version": "0.2.0", "done": manifest["size"], "size": manifest["size"]})
        self.assertEqual(self.console.run("check")["ready"], "0.2.0")
        self.assertEqual(self.console.run("fetch")["already"], True)
        self.assertEqual(len(self.host.archive_asked()), 1)

        answer = self.console.run("apply")
        self.assertEqual(answer, {"ok": True, "version": "0.2.0", "was": "0.1.0"})
        home = self.console.home
        self.assertEqual(self.console.version("console"), "0.2.0")
        self.assertEqual(self.console.version("console.old"), "0.1.0")
        # Renamed, not copied: the old folders are the very ones that ran.
        self.assertEqual((home / "console.old").stat().st_ino, old_console)
        self.assertEqual((home / "games/.get-games.old").stat().st_ino, old_store)
        self.assertEqual(json.loads((home / "games/get-games/game.json").read_text())["version"], "0.2.0")
        self.assertEqual(json.loads((home / "games/.get-games.old/game.json").read_text())["version"], "0.1.0")
        self.assertFalse((home / "console.new").exists())
        self.assertFalse((home / "games/.get-games.new").exists())
        self.assertEqual(self.console.run("check")["newer"], False)
        self.assertEqual(self.console.run("apply")["why"], "nothing fetched")

        # The next update keeps 0.2.0 as the old one.
        self.release("0.3.0")
        self.assertTrue(self.console.run("fetch")["ok"])
        self.assertEqual(sorted(p.name for p in (home / "console.release").iterdir()),
                         ["console-0.3.0.tar.gz", "lock", "manifest.json", "manifest.json.sig"])
        self.assertEqual(self.console.run("apply"), {"ok": True, "version": "0.3.0", "was": "0.2.0"})
        self.assertEqual(self.console.version("console.old"), "0.2.0")

    def test_apply_finishes_a_swap_that_a_power_cut_stopped(self) -> None:
        self.release("0.2.0")
        self.assertTrue(self.console.run("fetch")["ok"])
        home = self.console.home
        # Cut between the renames: get-games swapped, ~/console renamed away, the new
        # one not yet in its place.
        os.rename(home / "games/get-games", home / "games/.get-games.old")
        os.rename(home / "games/.get-games.new", home / "games/get-games")
        os.rename(home / "console", home / "console.old")
        self.assertEqual(self.console.run("apply"), {"ok": True, "version": "0.2.0", "was": "0.1.0"})
        self.assertEqual(self.console.version("console"), "0.2.0")
        self.assertEqual(self.console.version("console.old"), "0.1.0")
        self.assertEqual(json.loads((home / "games/.get-games.old/game.json").read_text())["version"], "0.1.0")

    def test_apply_does_not_undo_a_newer_copy_put_on_since(self) -> None:
        self.release("0.2.0")
        self.assertTrue(self.console.run("fetch")["ok"])
        (self.console.home / "console/VERSION").write_text("0.5.0\n")  # deploy.sh meanwhile
        self.assertEqual(self.console.run("apply")["why"], "up to date")
        self.assertEqual(self.console.version("console"), "0.5.0")
        self.assertFalse((self.console.home / "console.new").exists())

    # ---------------------------------------------------- #4 a download cut off

    def test_a_download_cut_off_halfway_is_taken_up_where_it_stopped(self) -> None:
        manifest = self.release("0.2.0", bulk=3_000_000)
        size = manifest["size"]
        self.host.cut_after = size // 2
        answer = self.console.run("fetch")
        self.assertEqual(answer["why"], "network", answer)
        part = self.console.home / "console.release" / f"download-{manifest['sha256']}.part"
        self.assertEqual(part.stat().st_size, size // 2)
        self.assertFalse((self.console.home / "console.new").exists())

        answer = self.console.run("fetch")
        self.assertTrue(answer["ok"], answer)
        self.assertEqual(self.host.archive_asked(), ["", f"bytes={size // 2}-"])
        self.assertEqual(self.host.sent, size, "more was downloaded than the archive's size")
        self.assertFalse(part.exists())
        self.assertEqual(self.console.version("console.new"), "0.2.0")

    def test_a_part_left_by_another_release_is_not_carried_on(self) -> None:
        manifest = self.release("0.2.0", bulk=100_000)
        stale = self.console.home / "console.release" / ("download-" + "0" * 64 + ".part")
        stale.parent.mkdir()
        stale.write_bytes(b"x" * 1000)
        self.assertTrue(self.console.run("fetch")["ok"])
        self.assertFalse(stale.exists())
        self.assertEqual(self.host.archive_asked(), [""])
        self.assertEqual(self.host.sent, manifest["size"])

    # ----------------------------------------------------------------- #5 room

    def test_fetch_refuses_without_room_for_the_archive_and_its_unpacked_copy(self) -> None:
        free = shutil.disk_usage(self.console.home).free
        self.release("0.2.0", unpacked=free)
        answer = self.console.run("fetch")
        self.assertEqual(answer["why"], "room", answer)
        self.assertGreater(answer["need"], answer["free"])
        self.assertEqual(self.host.archive_asked(), [], "it downloaded without room")
        self.assertEqual(self.console.left_behind(), [])

    # ---------------------------------------------------------- #6 untouched

    def test_store_other_games_and_config_are_never_touched(self) -> None:
        before = self.console.untouched()
        self.release("0.2.0")
        self.assertTrue(self.console.run("check")["ok"])
        self.assertTrue(self.console.run("fetch")["ok"])
        self.assertTrue(self.console.run("apply")["ok"])
        self.release("0.3.0")
        self.host.cut_after = 10
        self.assertEqual(self.console.run("fetch")["why"], "network")
        self.assertTrue(self.console.run("fetch")["ok"])
        self.assertTrue(self.console.run("apply")["ok"])
        self.assertEqual(self.console.untouched(), before)
        # The rest of the home folder holds only the console's own.
        self.assertEqual(sorted(p.name for p in self.console.home.iterdir()),
                         [".config", "console", "console.old", "console.release", "games", "store"])
        self.assertEqual(sorted(p.name for p in (self.console.home / "games").iterdir()),
                         [".get-games.old", "get-games", "itch-123", "wizard-siege"])

    # ------------------------------------------------------------------ others

    def test_one_fetch_at_a_time(self) -> None:
        import fcntl
        self.release("0.2.0")
        (self.console.home / "console.release").mkdir()
        with open(self.console.home / "console.release/lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.assertEqual(self.console.run("fetch")["why"], "busy")
            self.assertEqual(self.console.run("apply")["why"], "busy")
        self.assertTrue(self.console.run("fetch")["ok"])

    @unittest.skipUnless(RELEASE_SH.is_file(), "release.sh is in the repo, not on a console")
    def test_a_release_made_by_release_sh(self) -> None:
        """release.sh and update.py agree on what a release is."""
        version = (HERE.parent / "VERSION").read_text().strip()
        signers = self.tmp / "signers"
        signers.write_text(self.key.signers)
        env = dict(os.environ, RELEASE_KEY=str(self.key.path), RELEASE_SIGNERS=str(signers))
        subprocess.run(["sh", str(RELEASE_SH), str(self.served)], env=env, check=True, capture_output=True)
        console = Console(self.tmp / "home2", "0.0.1", self.key, self.host.url)
        answer = console.run("fetch")
        self.assertTrue(answer["ok"], answer)
        self.assertEqual(console.run("apply"), {"ok": True, "version": version, "was": "0.0.1"})
        for path in ("console/update.py", "console/session.py", "console/launcher/launcher.gd",
                     "console/release-signers", "games/get-games/game.json",
                     "games/get-games/backend/main.py", "games/get-games/index/games.json"):
            self.assertTrue((console.home / path).is_file(), path)
        self.assertTrue(os.access(console.home / "console/start-console.sh", os.X_OK))
        self.assertEqual(list(console.home.rglob("__pycache__")), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
