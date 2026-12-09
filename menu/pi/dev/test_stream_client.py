#!/usr/bin/env python3
"""The console's side of Console Stream (streaming/stream_client.py). From menu/pi:

    python3 -m unittest dev.test_stream_client -v

A stand-in for the Mac answers on this machine as Wire.swift does, so this needs no
Mac, no player and no /dev/input: finding a Mac in an answer from the network, what a
console remembers, a keyboard's, a mouse's and a gamepad's events as a Mac is told
them, how the player is started for the build of it there is, being added by a code
and known again without one, and a stream played to a file. The real Mac app, the real
player and real devices are tried by hand: the README's "Spawn, from a Mac" has what
was seen.
"""
import argparse
import hashlib
import hmac
import json
import os
import socket
import stat
import struct
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "streaming"))

import stream_client as sc  # noqa: E402

sc.log = lambda *words: None  # a test says nothing unless it fails


def name(text: str) -> bytes:
    return sc.dns_name(text)


def answer_with(instance: str = "Study Mac", port: int = 4264) -> bytes:
    """What a Mac answers when asked who runs Console Stream: a PTR to its service,
    whose name points back at the service's own (as Bonjour packs it), and an SRV."""
    header = struct.pack(">6H", 0, 0x8400, 0, 1, 0, 1)
    service = name("_ogcstream._tcp.local")
    at = len(header)  # where the service's name is
    pointed = bytes([len(instance.encode())]) + instance.encode() + struct.pack(">H", 0xC000 | at)
    ptr = service + struct.pack(">HHIH", 12, 1, 4500, len(pointed)) + pointed
    where = name("study-mac.local")
    srv_body = struct.pack(">HHH", 0, 0, port) + where
    instance_at = at + len(service) + 10
    srv = struct.pack(">H", 0xC000 | instance_at) + struct.pack(">HHIH", 33, 0x8001, 120, len(srv_body)) + srv_body
    return header + ptr + srv


class Finding(unittest.TestCase):
    def test_a_mac_is_read_from_its_answer(self):
        self.assertEqual(sc.services_in(answer_with()), [("Study Mac", 4264)])
        self.assertEqual(sc.services_in(answer_with("Den’s Mac (2)", 5000)), [("Den’s Mac (2)", 5000)])

    def test_another_kind_of_service_is_not_one(self):
        other = answer_with().replace(b"_ogcstream", b"_ogconsole")
        self.assertEqual(sc.services_in(other), [])

    def test_what_is_not_an_answer_is_nothing(self):
        for junk in (b"", b"\0" * 5, b"\xff" * 40, answer_with()[:30], os.urandom(200)):
            self.assertEqual(sc.services_in(junk), [])

    def test_a_name_that_points_at_itself_is_refused(self):
        ring = struct.pack(">6H", 0, 0, 0, 0, 0, 0) + struct.pack(">H", 0xC000 | 12)
        with self.assertRaises(ValueError):
            sc.dns_read_name(ring, 12)

    def test_the_question_asks_for_the_service_and_to_be_answered_alone(self):
        asked = sc.dns_question(sc.SERVICE)
        self.assertEqual(struct.unpack_from(">6H", asked), (0, 0, 1, 0, 0, 0))
        self.assertEqual(sc.dns_read_name(asked, 12)[0], "_ogcstream._tcp.local")
        self.assertEqual(struct.unpack(">2H", asked[-4:]), (12, 0x8001))


class Remembering(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / "deep" / "stream.json"

    def tearDown(self):
        self.folder.cleanup()

    def test_a_console_makes_its_id_once(self):
        first = sc.Store(self.path).id
        self.assertEqual(len(first), 16)
        self.assertEqual(sc.Store(self.path).id, first)

    def test_a_key_is_kept_where_only_the_console_reads_it(self):
        store = sc.Store(self.path)
        store.add("mac-1", "Study Mac", b"\x01" * 32)
        self.assertEqual(sc.Store(self.path).key("mac-1"), b"\x01" * 32)
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        self.assertIsNone(store.key("mac-2"))

    def test_the_macs_it_knows_are_tried_the_latest_first(self):
        store = sc.Store(self.path)
        store.add("mac-1", "Study Mac", b"\x01" * 32)
        store.add("mac-2", "Den Mac", b"\x02" * 32)
        store.seen("mac-1", "192.0.2.10", 4264)
        store.data["macs"]["mac-1"]["when"] = 100
        store.seen("mac-2", "192.0.2.20", 5000)
        store.data["macs"]["mac-2"]["when"] = 200
        self.assertEqual([place["address"] for place in store.last()], ["192.0.2.20", "192.0.2.10"])
        self.assertEqual(store.last()[0]["port"], 5000)
        store.forget("mac-2")
        self.assertEqual([place["name"] for place in sc.Store(self.path).last()], ["Study Mac"])

    def test_a_file_that_is_not_json_is_started_again(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("not json")
        self.assertEqual(sc.Store(self.path).data["macs"], {})


class Devices(unittest.TestCase):
    def test_a_keyboard_and_a_mouse(self):
        out, moved = [], [0, 0]
        for event in [(sc.EV_KEY, 30, 1), (sc.EV_KEY, 30, 2), (sc.EV_KEY, 30, 0),   # A: down, held, up
                      (sc.EV_KEY, sc.BTN_LEFT, 1), (sc.EV_KEY, sc.BTN_RIGHT, 1), (sc.EV_KEY, sc.BTN_MIDDLE, 0),
                      (sc.EV_REL, sc.REL_X, 5), (sc.EV_REL, sc.REL_Y, -2), (sc.EV_REL, sc.REL_X, 3),
                      (sc.EV_REL, sc.REL_WHEEL, -1), (sc.EV_REL, sc.REL_HWHEEL, 1),
                      (sc.EV_KEY, 0x2C0, 1), (sc.EV_SYN, 0, 0)]:                     # a button that is no key
            sc.translate(*event, out, moved)
        self.assertEqual(out, [["k", 30, 1], ["k", 30, 2], ["k", 30, 0], ["b", 0, 1], ["b", 1, 1], ["b", 2, 0],
                               ["w", 0, -1], ["w", 1, 0]])
        self.assertEqual(moved, [8, -2])  # added up, to be sent as one move

    def test_a_gamepad_is_told_as_a_page_knows_one(self):
        pad = sc.PadState(1, {0: (-32768, 32767), 3: (-32768, 32767), 2: (0, 255), 5: (0, 255)})
        out = []
        pad.take(sc.EV_KEY, 0x130, 1, out)      # A
        pad.take(sc.EV_KEY, 0x130, 1, out)      # said once
        pad.take(sc.EV_KEY, 0x13E, 1, out)      # the right stick, pressed
        pad.take(sc.EV_KEY, 0x13C, 1, out)      # Home is the console's: a page never hears it
        pad.take(sc.EV_ABS, 0, 32767, out)      # the left stick, right
        pad.take(sc.EV_ABS, 0, 900, out)        # let go, not quite to the middle
        pad.take(sc.EV_ABS, 5, 255, out)        # the right trigger
        pad.take(sc.EV_ABS, 16, -1, out)        # the D-pad, left
        pad.take(sc.EV_ABS, 16, 1, out)         # and right
        pad.take(sc.EV_ABS, 17, 1, out)         # and down
        self.assertEqual(out, [["p", 1, "b", 0, 1.0], ["p", 1, "b", 11, 1.0], ["p", 1, "a", 0, 1.0], ["p", 1, "a", 0, 0.0],
                               ["p", 1, "b", 7, 1.0], ["p", 1, "b", 14, 1.0], ["p", 1, "b", 14, 0.0],
                               ["p", 1, "b", 15, 1.0], ["p", 1, "b", 13, 1.0]])

    def test_a_pad_with_a_stick_of_its_own_range(self):
        pad = sc.PadState(0, {1: (0, 255)})
        out = []
        pad.take(sc.EV_ABS, 1, 0, out)
        pad.take(sc.EV_ABS, 1, 128, out)
        self.assertEqual(out, [["p", 0, "a", 1, -1.0], ["p", 0, "a", 1, 0.0]])


def pack(kind: int, body: bytes) -> bytes:
    return bytes([kind]) + struct.pack(">I", len(body)) + body


def words(message: dict) -> bytes:
    return pack(sc.JSON, json.dumps(message).encode())


def mac(key: bytes, *pieces: bytes) -> str:
    return hmac.new(key, b"".join(pieces), hashlib.sha256).hexdigest()


class Player(unittest.TestCase):
    """How the player is started. Its own options differ from one build of mpv to the
    next, and one it does not know stops it as it starts."""

    def command(self, *known: str) -> list[str]:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        player = Path(folder.name) / "mpv"
        lines = "".join(f" --{option}                 Flag (default: no)\\n" for option in known)
        player.write_text(f"#!/bin/sh\nprintf '{lines}'\n")
        player.chmod(0o755)
        before = os.environ.get("CONSOLE_STREAM_PLAYER")
        os.environ["CONSOLE_STREAM_PLAYER"] = str(player)
        self.addCleanup(lambda: os.environ.pop("CONSOLE_STREAM_PLAYER") if before is None
                        else os.environ.__setitem__("CONSOLE_STREAM_PLAYER", before))
        return sc.Screen(enabled=False).command()

    def test_a_console_draws_with_opengl_and_not_with_vulkan(self):
        # A Pi's own decoder hands Vulkan frames that mpv shows as a blue screen.
        command = self.command("wayland-internal-vsync", "wayland-disable-vsync", "gpu-context")
        self.assertIn("--gpu-context=wayland", command)
        self.assertIn("--wayland-internal-vsync=no", command)
        self.assertNotIn("--wayland-disable-vsync=yes", command)
        self.assertIn("--hwdec=auto", command)

    def test_an_older_player_is_asked_by_the_name_it_knows(self):
        command = self.command("wayland-disable-vsync", "gpu-context")
        self.assertIn("--wayland-disable-vsync=yes", command)
        self.assertIn("--gpu-context=wayland", command)
        self.assertFalse([flag for flag in command if flag.startswith("--wayland-internal-vsync")])

    def test_a_player_with_no_wayland_is_asked_for_none_of_it(self):
        # A Mac's, for a test: an option it lacks would stop it.
        command = self.command("gpu-context", "hwdec")
        self.assertFalse([flag for flag in command if "wayland" in flag])

    def test_the_picture_is_not_scaled_with_care(self):
        # It is the screen's own size, and the careful kind took a Pi 5 20 ms a frame.
        command = self.command("wayland-internal-vsync")
        for flag in ("--scale=bilinear", "--cscale=bilinear", "--dither-depth=no", "--untimed", "--no-audio"):
            self.assertIn(flag, command)

    def test_flags_given_by_hand_come_last_and_so_win(self):
        os.environ["CONSOLE_STREAM_PLAYER_FLAGS"] = "--gpu-context=waylandvk --fullscreen=no"
        self.addCleanup(lambda: os.environ.pop("CONSOLE_STREAM_PLAYER_FLAGS", None))
        command = self.command("wayland-internal-vsync")
        self.assertEqual(command[-2:], ["--gpu-context=waylandvk", "--fullscreen=no"])
        self.assertLess(command.index("--gpu-context=wayland"), command.index("--gpu-context=waylandvk"))


class Mac:
    """Stands in for Console Stream on a Mac, for one connection: what Wire.swift's
    Server does, as far as a console can tell."""

    ID = "0123456789abcdef"

    def __init__(self, test, serve):
        self.test = test
        self.listener = socket.socket()
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(1)
        self.port = self.listener.getsockname()[1]
        self.failed = None
        self.buffer = b""
        self.thread = threading.Thread(target=self.run, args=(serve,), daemon=True)
        self.thread.start()

    def run(self, serve):
        try:
            self.conn, _ = self.listener.accept()
            self.conn.settimeout(5)
            serve(self)
        except Exception as error:  # told to the test, which is on another thread
            self.failed = error
        finally:
            try:
                self.conn.close()
            except (OSError, AttributeError):
                pass
            self.listener.close()

    def heard(self) -> dict:
        while True:
            if len(self.buffer) >= 5:
                length = struct.unpack_from(">I", self.buffer, 1)[0]
                if len(self.buffer) >= 5 + length:
                    body = self.buffer[5:5 + length]
                    self.buffer = self.buffer[5 + length:]
                    return json.loads(body)
            chunk = self.conn.recv(65536)
            if not chunk:
                raise ConnectionError("the console hung up")
            self.buffer += chunk

    def heard_a(self, kind: str) -> dict:
        while True:
            said = self.heard()
            if said.get("t") == kind:
                return said

    def say(self, message: dict) -> None:
        self.conn.sendall(words(message))

    def welcome(self, known: bool = False, open_: bool = False) -> tuple[dict, bytes]:
        hello = self.heard_a("hello")
        nonce = os.urandom(16)
        self.say({"t": "welcome", "v": 1, "name": "Study Mac", "id": self.ID, "nonce": nonce.hex(),
                  "known": known, "open": open_})
        return hello, nonce

    def done(self):
        self.thread.join(5)
        if self.failed is not None:
            raise self.failed


class Joining(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.state = Path(self.folder.name) / "stream.json"
        os.environ["CONSOLE_STREAM_STATE"] = str(self.state)
        self.addCleanup(os.environ.pop, "CONSOLE_STREAM_STATE", None)
        self.addCleanup(self.folder.cleanup)

    def client(self, port: int, **more) -> sc.Client:
        args = argparse.Namespace(host=f"127.0.0.1:{port}", no_screen=True, no_sound=True, no_input=True,
                                  seconds=0, save="", script="")
        for key, value in more.items():
            setattr(args, key, value)
        client = sc.Client(args)
        client.link = sc.Link("127.0.0.1", port)
        self.addCleanup(client.link.close)
        return client

    def code_on_the_tv(self, client: sc.Client) -> str:
        until = time.monotonic() + 5
        while time.monotonic() < until:
            shown = client.screen.words
            if shown and shown[2]:
                return shown[2].replace(" ", "")
            time.sleep(0.01)
        raise AssertionError("no code was shown")

    def test_a_console_is_added_by_the_code_on_its_tv(self):
        box = {}

        def serve(host: Mac):
            hello, _ = host.welcome()
            box["hello"] = hello
            host.heard_a("pair")
            console = hello["id"].encode()
            # Somebody types a wrong code first: the console tells them nothing of the right one.
            code = self.code_on_the_tv(box["client"])
            wrong = "000000" if code != "000000" else "111111"
            salt = os.urandom(16)
            host.say({"t": "prove", "salt": salt.hex(), "mac": mac(wrong.encode(), b"mac", salt, console)})
            box["after wrong"] = host.heard_a("proof")["mac"]
            box["words after wrong"] = None
            until = time.monotonic() + 5
            while time.monotonic() < until and box["words after wrong"] is None:
                shown = box["client"].screen.words
                if shown and "not this code" in " ".join(shown[1]):
                    box["words after wrong"] = shown[1]
                time.sleep(0.01)
            # Then the right one: each side shows it knows the code, and the Mac sends a key.
            salt = os.urandom(16)
            host.say({"t": "prove", "salt": salt.hex(), "mac": mac(code.encode(), b"mac", salt, console)})
            box["proof"] = host.heard_a("proof")["mac"]
            box["right proof"] = mac(code.encode(), b"console", salt, console)
            host.say({"t": "paired", "key": (b"\x07" * 32).hex()})
            host.say({"t": "ok", "codec": "hevc", "w": 1920, "h": 1080, "fps": 60})

        host = Mac(self, serve)
        client = self.client(host.port)
        box["client"] = client
        stream = client.join({"address": "127.0.0.1", "port": host.port})
        host.done()
        self.assertEqual(stream["codec"], "hevc")
        self.assertEqual(box["hello"]["v"], 1)
        self.assertEqual(box["hello"]["id"], client.store.id)
        self.assertEqual(box["after wrong"], "")
        self.assertIsNotNone(box["words after wrong"])
        self.assertEqual(box["proof"], box["right proof"])
        kept = sc.Store(self.state)
        self.assertEqual(kept.key(Mac.ID), b"\x07" * 32)
        self.assertEqual(kept.last(), [{"name": "Study Mac", "address": "127.0.0.1", "port": host.port}])

    def test_a_console_the_mac_knows_shows_it_holds_their_key(self):
        store = sc.Store(self.state)
        store.add(Mac.ID, "Study Mac", b"\x09" * 32)
        box = {}

        def serve(host: Mac):
            hello, nonce = host.welcome(known=True)
            box["auth"] = host.heard_a("auth")["mac"]
            box["right"] = mac(b"\x09" * 32, nonce, hello["id"].encode())
            host.say({"t": "ok", "codec": "h264", "w": 1280, "h": 720, "fps": 60})

        host = Mac(self, serve)
        client = self.client(host.port)
        stream = client.join({"address": "127.0.0.1", "port": host.port})
        host.done()
        self.assertEqual(box["auth"], box["right"])
        self.assertEqual(stream["codec"], "h264")
        self.assertIsNone(client.screen.words)  # no code was shown

    def test_a_mac_that_has_forgotten_the_console_adds_it_again(self):
        sc.Store(self.state).add(Mac.ID, "Study Mac", b"\x09" * 32)
        box = {}

        def serve(host: Mac):
            hello, _ = host.welcome(known=True)
            host.heard_a("auth")
            host.say({"t": "stranger"})
            host.heard_a("pair")
            code = self.code_on_the_tv(box["client"])
            salt = os.urandom(16)
            host.say({"t": "prove", "salt": salt.hex(), "mac": mac(code.encode(), b"mac", salt, hello["id"].encode())})
            host.heard_a("proof")
            host.say({"t": "paired", "key": (b"\x0a" * 32).hex()})
            host.say({"t": "ok", "codec": "hevc"})

        host = Mac(self, serve)
        client = self.client(host.port)
        box["client"] = client
        client.join({"address": "127.0.0.1", "port": host.port})
        host.done()
        self.assertEqual(sc.Store(self.state).key(Mac.ID), b"\x0a" * 32)

    def test_a_mac_that_takes_anyone_from_itself_asks_for_nothing(self):
        def serve(host: Mac):
            host.welcome(open_=True)
            host.say({"t": "ok", "codec": "hevc"})

        host = Mac(self, serve)
        client = self.client(host.port)
        client.join({"address": "127.0.0.1", "port": host.port})
        host.done()
        self.assertIsNone(sc.Store(self.state).key(Mac.ID))

    def test_what_a_mac_says_as_it_refuses_is_for_the_tv(self):
        def serve(host: Mac):
            host.heard_a("hello")
            host.say({"t": "bye", "why": "Another console is playing."})

        host = Mac(self, serve)
        client = self.client(host.port)
        with self.assertRaises(sc.Lost) as lost:
            client.join({"address": "127.0.0.1", "port": host.port})
        host.done()
        self.assertEqual(str(lost.exception), "Another console is playing.")

    def test_something_else_on_the_port_is_not_played(self):
        def serve(host: Mac):
            host.heard_a("hello")
            host.say({"t": "hello"})

        host = Mac(self, serve)
        client = self.client(host.port)
        with self.assertRaises(sc.Lost):
            client.join({"address": "127.0.0.1", "port": host.port})
        host.done()

    def test_a_stream_is_played_until_the_mac_ends_it(self):
        saved = Path(self.folder.name) / "picture.hevc"
        frames = [b"\0\0\0\1" + bytes([40 + n]) * (50 + n) for n in range(5)]
        box = {}

        def serve(host: Mac):
            host.welcome(open_=True)
            host.say({"t": "ok", "codec": "hevc", "w": 1920, "h": 1080, "fps": 60})
            taken = int(time.time() * 1e6)
            whole = b""
            for n, frame in enumerate(frames):
                whole += pack(sc.VIDEO, struct.pack(">QB", taken + n * 16667, 1 if n == 0 else 0) + frame)
                whole += pack(sc.AUDIO, b"\0" * 1920)
            # In pieces that cut messages anywhere, as a network does.
            for at in range(0, len(whole), 37):
                host.conn.sendall(whole[at:at + 37])
            host.say({"t": "bye", "why": "Console Stream was closed on the Mac."})

        host = Mac(self, serve)
        client = self.client(host.port, save=str(saved))
        why = client.play({"address": "127.0.0.1", "port": host.port})
        host.done()
        self.assertEqual(why, "Console Stream was closed on the Mac.")
        self.assertEqual(saved.read_bytes(), b"".join(frames))  # the frames alone, with nothing of the message round them

    def test_the_presses_of_a_test_are_sent_as_a_console_sends_them(self):
        script = Path(self.folder.name) / "presses.json"
        script.write_text(json.dumps([[0.0, ["k", 30, 1]], [0.0, {"t": "go", "to": "home"}], [0.05, ["m", 4, -2]]]))
        box = {}

        def serve(host: Mac):
            host.welcome(open_=True)
            host.say({"t": "ok", "codec": "hevc"})
            box["first"] = host.heard_a("in")
            box["go"] = host.heard_a("go")
            box["second"] = host.heard_a("in")
            host.say({"t": "bye", "why": ""})

        host = Mac(self, serve)
        client = self.client(host.port, script=str(script))
        client.play({"address": "127.0.0.1", "port": host.port})
        host.done()
        self.assertEqual(box["first"]["e"], [["k", 30, 1]])
        self.assertEqual(box["go"]["to"], "home")
        self.assertEqual(box["second"]["e"], [["m", 4, -2]])


class BothEnds(unittest.TestCase):
    """The Mac's side is Swift, in desktop/mac/stream of the console's repository. A
    console carries only this side, so there this has nothing to read."""

    WIRE = HERE.parent.parent.parent / "desktop/mac/stream/Wire.swift"

    @unittest.skipUnless(WIRE.exists(), "the Mac's side is not here")
    def test_the_two_agree_on_the_version_the_port_and_the_service(self):
        swift = self.WIRE.read_text()
        self.assertIn(f"static let version = {sc.VERSION}\n", swift)
        self.assertIn(f"static let port: UInt16 = {sc.PORT}\n", swift)
        self.assertIn(f'static let service = "{sc.SERVICE.removesuffix(".local")}"', swift)
        self.assertIn("menu/pi/streaming/stream_client.py", swift)


if __name__ == "__main__":
    unittest.main()
