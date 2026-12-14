#!/usr/bin/env python3
"""The console's side of Console Stream: plays what a computer on the network draws.

Spawn's games draw with WebGPU, which no Raspberry Pi's browser gives a page, so a
console cannot draw them. A Mac can. Console Stream on the Mac (desktop/mac/stream in
the console's repository) is a browser window on Spawn's site; this finds that Mac,
shows the window's picture on the TV, plays its sound, and sends back what the
console's keyboards, mice and gamepads do, a phone's among them. spawn/run.sh starts
it, as the Spawn tape of the streaming row.

It is three programs and this one between them:

- mpv shows the picture, which arrives as HEVC a Pi decodes in hardware, and the few
  words there are before a picture comes (looking for a Mac, the code to type).
  setup-stream.sh fetches it.
- aplay plays the sound, through ALSA's default device, which follows the sound
  output chosen in the menu.
- Wire.swift, on the Mac, is the other end of the connection: change the two
  together. Its top has what a message is and how a console is added by a code.

Nothing here leaves: Home held on a gamepad does, as from any game with no page of
its own for phones.

    python3 stream_client.py                       find a Mac and play
    python3 stream_client.py --host 192.168.1.20   this one, without looking
    python3 stream_client.py --no-screen --no-sound --no-input --seconds 5 --host 127.0.0.1
                                                   count what comes, with no player (a test)
"""

import argparse
import fcntl
import glob
import hashlib
import hmac
import json
import os
import secrets
import select
import signal
import socket
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

VERSION = 1
PORT = 4264
SERVICE = "_ogcstream._tcp.local"
JSON, VIDEO, AUDIO = 0x4A, 0x56, 0x41
HERE = Path(__file__).resolve().parent


def log(*words) -> None:
    print("[stream]", *words, flush=True)


# ---------------------------------------------------------------- finding a Mac


def dns_name(name: str) -> bytes:
    return b"".join(bytes([len(label)]) + label.encode() for label in name.split(".")) + b"\0"


def dns_question(name: str) -> bytes:
    """A question for the name's PTR records, asking to be answered alone and not
    the whole network (the high bit of the class)."""
    return struct.pack(">6H", 0, 0, 1, 0, 0, 0) + dns_name(name) + struct.pack(">2H", 12, 0x8001)


def dns_read_name(data: bytes, at: int) -> tuple[str, int]:
    """The name at a place in a DNS message, and the place after it. A name may end
    by pointing at an earlier one."""
    labels, after, hops = [], None, 0
    while True:
        if at >= len(data):
            raise ValueError("a name runs off the end")
        length = data[at]
        if length == 0:
            at += 1
            break
        if length & 0xC0 == 0xC0:
            if at + 1 >= len(data):
                raise ValueError("a pointer runs off the end")
            if after is None:
                after = at + 2
            at = (length & 0x3F) << 8 | data[at + 1]
            hops += 1
            if hops > 20:
                raise ValueError("a name points round in a ring")
            continue
        labels.append(data[at + 1:at + 1 + length].decode("utf-8", "replace"))
        at += 1 + length
    return ".".join(labels), (after if after is not None else at)


def dns_answers(data: bytes) -> list[tuple[str, int, bytes, int]]:
    """Every record of a DNS message: its name, its type, its data, and where that
    data starts in the message (a name in it may point elsewhere)."""
    _, _, questions, answers, authority, extra = struct.unpack_from(">6H", data, 0)
    at = 12
    for _ in range(questions):
        _, at = dns_read_name(data, at)
        at += 4
    out = []
    for _ in range(answers + authority + extra):
        name, at = dns_read_name(data, at)
        kind, _, _, length = struct.unpack_from(">HHIH", data, at)
        at += 10
        out.append((name, kind, data[at:at + length], at))
        at += length
    return out


def services_in(data: bytes, service: str = SERVICE) -> list[tuple[str, int]]:
    """The services of our kind an answer names: each one's name and its port."""
    try:
        records = dns_answers(data)
    except (ValueError, struct.error):
        return []
    ports, named = {}, []
    for name, kind, body, at in records:
        if kind == 12 and name.lower() == service:  # PTR: the kind of service, to one of them
            try:
                named.append(dns_read_name(data, at)[0])
            except ValueError:
                pass
        elif kind == 33 and len(body) >= 6:  # SRV: where one is
            ports[name.lower()] = struct.unpack_from(">H", body, 4)[0]
    out = []
    for full in named:
        if full.lower() in ports:
            out.append((full[: -len(service) - 1] if full.lower().endswith("." + service) else full, ports[full.lower()]))
    return out


def find_macs(wait: float = 1.2) -> list[dict]:
    """The Macs running Console Stream that answer on the network: {name, address, port}.
    Each announces itself as Bonjour does; this asks once and listens for `wait` seconds.
    A Mac answers from its own address, which is the one it is reached at."""
    found: dict[tuple[str, int], dict] = {}
    try:
        asking = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        asking.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
        asking.settimeout(0.25)
        asking.sendto(dns_question(SERVICE), ("224.0.0.251", 5353))
    except OSError as error:
        log("could not ask the network:", error)
        return []
    until = time.monotonic() + wait
    while time.monotonic() < until:
        try:
            data, (address, _) = asking.recvfrom(9000)
        except socket.timeout:
            continue
        except OSError:
            break
        for name, port in services_in(data):
            found[(address, port)] = {"name": name, "address": address, "port": port}
    asking.close()
    return list(found.values())


# ------------------------------------------------------------- what is remembered


class Store:
    """The console's id, made once, and the Macs it has been added to: for each
    Mac's id, its name, the key the two share, and where it was last found."""

    def __init__(self, path: Path | None = None) -> None:
        given = os.environ.get("CONSOLE_STREAM_STATE")
        self.path = path or (Path(given) if given else Path.home() / ".config/console/stream.json")
        try:
            self.data = json.loads(self.path.read_text())
        except (OSError, ValueError):
            self.data = {}
        if not isinstance(self.data.get("macs"), dict):
            self.data["macs"] = {}
        if not isinstance(self.data.get("id"), str) or not self.data["id"]:
            self.data["id"] = secrets.token_hex(8)
            self.save()

    @property
    def id(self) -> str:
        return self.data["id"]

    def save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            part = self.path.with_suffix(".part")
            part.write_text(json.dumps(self.data, indent=1, sort_keys=True))
            os.chmod(part, 0o600)  # it holds keys
            part.replace(self.path)
        except OSError as error:
            log("could not keep", self.path, error)

    def key(self, mac: str) -> bytes | None:
        try:
            return bytes.fromhex(self.data["macs"][mac]["key"])
        except (KeyError, ValueError, TypeError):
            return None

    def add(self, mac: str, name: str, key: bytes) -> None:
        self.data["macs"][mac] = {**self.data["macs"].get(mac, {}), "name": name, "key": key.hex()}
        self.save()

    def forget(self, mac: str) -> None:
        if self.data["macs"].pop(mac, None) is not None:
            self.save()

    def seen(self, mac: str, address: str, port: int) -> None:
        entry = self.data["macs"].get(mac)
        if entry is not None and (entry.get("address"), entry.get("port")) != (address, port):
            entry.update(address=address, port=port, when=int(time.time()))
            self.save()

    def last(self) -> list[dict]:
        """Where the Macs it knows were last found, the latest first."""
        known = [entry for entry in self.data["macs"].values() if entry.get("address")]
        known.sort(key=lambda entry: -entry.get("when", 0))
        return [{"name": entry.get("name", "A Mac"), "address": entry["address"], "port": entry.get("port", PORT)}
                for entry in known]


def mac_of(key: bytes, *pieces: bytes) -> str:
    return hmac.new(key, b"".join(pieces), hashlib.sha256).hexdigest()


# ------------------------------------------------------------------ the screen


class Screen:
    """mpv, full screen: words while there is no picture, then the picture. It is
    told what to do down a socket of its own (its JSON IPC)."""

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled
        self.process = None
        self.socket = None
        self.words = None
        self.lock = threading.Lock()
        runtime = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
        self.ipc = os.path.join(runtime, f"console-stream-mpv-{os.getpid()}.sock")
        if enabled:
            self.start()

    def command(self) -> list[str]:
        fonts = HERE.parent / "launcher/fonts"
        player = os.environ.get("CONSOLE_STREAM_PLAYER", "mpv")
        extra = os.environ.get("CONSOLE_STREAM_PLAYER_FLAGS", "").split()
        # An option a build of mpv lacks stops it as it starts, and these are only in
        # a build for Wayland (the console's is; a Mac's, for a test, is not).
        try:
            known = subprocess.run([player, "--list-options"], capture_output=True, text=True, timeout=10).stdout
        except (OSError, subprocess.SubprocessError):
            known = ""
        wayland = []
        if " --wayland-internal-vsync " in known:  # mpv 0.40's name for it
            wayland = ["--wayland-internal-vsync=no"]
        elif " --wayland-disable-vsync " in known:
            wayland = ["--wayland-disable-vsync=yes"]
        if wayland:
            # Drawn with OpenGL. Left to choose, mpv draws with Vulkan, and a Pi's own
            # decoder hands Vulkan frames it shows as one colour, a blue screen: seen
            # on a Pi 5, at sixty frames a second.
            wayland.append("--gpu-context=wayland")
        if not os.environ.get("WAYLAND_DISPLAY") and os.environ.get("DISPLAY"):
            # A console whose session has an X server in the compositor's place (an
            # Orange Pi 4 Pro): OpenGL there too, through X. Tried on no such console.
            wayland = ["--gpu-context=x11egl"]
        return [
            player, "--no-config", "--no-terminal", "--idle=yes",
            "--force-window=immediate", "--fullscreen", "--no-border", "--background-color=#101418",
            f"--input-ipc-server={self.ipc}",
            # Nothing typed or clicked is mpv's: every key is the page's, on the Mac.
            "--no-input-default-bindings", "--input-vo-keyboard=no", "--no-input-cursor", "--cursor-autohide=always",
            "--no-osc", "--no-osd-bar", "--osd-level=0", f"--osd-fonts-dir={fonts}", "--osd-font=Jersey 10",
            # Each frame is shown as it comes: no clock of its own, no waiting for the
            # TV's next refresh with a queue behind it, nothing read ahead.
            "--profile=low-latency", "--untimed", "--no-cache", "--video-sync=desync",
            "--demuxer-lavf-o-add=framerate=60", "--demuxer-lavf-analyzeduration=0", "--demuxer-lavf-probesize=32",
            "--no-audio", "--hwdec=auto", "--keep-open=no", "--stop-screensaver=no",
            # The picture is the screen's own size, so nothing is gained by mpv's
            # careful scaling, which took a Pi 5 some 20 ms a frame against 4.
            "--vo=gpu", "--scale=bilinear", "--cscale=bilinear", "--dscale=bilinear", "--dither-depth=no",
            "--correct-downscaling=no", "--linear-downscaling=no", "--sigmoid-upscaling=no", "--hdr-compute-peak=no",
        ] + wayland + extra

    def start(self) -> None:
        try:
            os.unlink(self.ipc)
        except OSError:
            pass
        # The picture goes down the player's standard input, which it is told to play
        # once there is one (play(), below).
        self.process = subprocess.Popen(self.command(), stdin=subprocess.PIPE, bufsize=0)
        try:
            fcntl.fcntl(self.process.stdin.fileno(), 1031, 1 << 20)  # F_SETPIPE_SZ: room for a key frame
        except OSError:
            pass
        for _ in range(100):
            if os.path.exists(self.ipc):
                break
            if self.process.poll() is not None:
                break
            time.sleep(0.05)
        try:
            self.socket = socket.socket(socket.AF_UNIX)
            self.socket.connect(self.ipc)
            self.socket.setblocking(False)
        except OSError as error:
            log("the player did not start:", error)
            self.socket = None
            return
        # Words given to it before its window is up are never drawn: wait for the
        # window. say() repeats them too, for a player that says it is up too soon.
        until = time.monotonic() + 3
        while time.monotonic() < until and self.alive() and self.ask("vo-configured") is not True:
            time.sleep(0.05)

    def ask(self, name: str, wait: float = 0.5):
        """What the player says one of its properties is, or None."""
        if self.socket is None:
            return None
        with self.lock:
            self.asked = getattr(self, "asked", 0) + 1
            try:
                self.socket.setblocking(True)
                self.socket.sendall(json.dumps({"command": ["get_property", name], "request_id": self.asked}).encode() + b"\n")
                self.socket.settimeout(wait)
                heard = b""
                until = time.monotonic() + wait
                while time.monotonic() < until:
                    heard += self.socket.recv(65536)
                    for line in heard.split(b"\n"):
                        try:
                            said = json.loads(line)
                        except ValueError:
                            continue
                        if isinstance(said, dict) and said.get("request_id") == self.asked:
                            return said.get("data")
            except OSError:
                pass
            finally:
                try:
                    self.socket.setblocking(False)
                except OSError:
                    pass
        return None

    def alive(self) -> bool:
        return not self.enabled or (self.process is not None and self.process.poll() is None)

    def tell(self, command) -> None:
        if self.socket is None:
            return
        with self.lock:
            try:
                while True:  # what it said back is not wanted: empty it, or it fills
                    if not self.socket.recv(65536):
                        break
            except (BlockingIOError, OSError):
                pass
            try:
                self.socket.setblocking(True)
                self.socket.sendall(json.dumps({"command": command}).encode() + b"\n")
            except OSError:
                pass
            finally:
                try:
                    self.socket.setblocking(False)
                except OSError:
                    pass

    def say(self, title: str, *lines: str, big: str = "") -> None:
        """Words in the middle of the TV: a title, lines under it, and one thing large
        (the code)."""
        said = (title, lines, big)
        if said != self.words:
            self.words = said
            log("tv:", title, *lines, big)
        if not self.enabled:
            return
        esc = lambda text: text.replace("\\", "/").replace("{", "(").replace("}", ")")
        events = [f"{{\\an5\\pos(960,{330 if big else 420})\\fs92\\bord0\\shad0\\c&HF4F0E8&}}{esc(title)}"]
        y = 330 + 130 if big else 420 + 110
        if big:
            events.append(f"{{\\an5\\pos(960,{y + 60})\\fs220\\bord0\\shad0\\c&HA8B83F&\\fnJersey 25}}{esc(big)}")
            y += 220
        for line in lines:
            events.append(f"{{\\an5\\pos(960,{y})\\fs54\\bord0\\shad0\\c&HB8B0A8&}}{esc(line)}")
            y += 66
        self.tell({"name": "osd-overlay", "id": 1, "format": "ass-events", "data": "\n".join(events),
                   "res_x": 1920, "res_y": 1080})

    def clear(self) -> None:
        self.words = None
        self.tell({"name": "osd-overlay", "id": 1, "format": "none", "data": ""})

    def play(self, codec: str):
        """Starts the picture, and gives back the file to write it to. What is left
        in it of a stream before this one is passed over by the player: a stream
        starts with a whole picture, and the player looks for the start of one."""
        if not self.enabled or self.process is None or not self.alive():
            return None
        self.tell(["set_property", "options/demuxer-lavf-format", "hevc" if codec == "hevc" else "h264"])
        self.tell(["loadfile", "fd://0", "replace"])
        return self.process.stdin

    def stop(self) -> None:
        self.tell(["stop"])

    def close(self) -> None:
        if self.process is not None:
            self.tell(["quit"])
            try:
                self.process.wait(timeout=1.5)
            except subprocess.TimeoutExpired:
                self.process.kill()
        try:
            os.unlink(self.ipc)
        except OSError:
            pass


class Sound:
    """aplay, fed the Mac's sound as it comes. What cannot be written at once is
    dropped: sound that waits is sound that is late."""

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled
        self.process = None

    def start(self) -> None:
        if not self.enabled or (self.process is not None and self.process.poll() is None):
            return
        command = os.environ.get("CONSOLE_STREAM_SOUND", "aplay -q -t raw -f S16_LE -r 48000 -c 2 --buffer-time=120000 -").split()
        try:
            self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            os.set_blocking(self.process.stdin.fileno(), False)
            try:
                fcntl.fcntl(self.process.stdin.fileno(), 1031, 1 << 16)  # a third of a second, and no more
            except OSError:
                pass
        except OSError as error:
            log("no sound:", error)
            self.process = None

    def play(self, samples: bytes) -> None:
        if self.process is None or self.process.poll() is not None:
            return
        try:
            os.write(self.process.stdin.fileno(), samples)
        except (BlockingIOError, OSError):
            pass

    def stop(self) -> None:
        if self.process is not None:
            try:
                self.process.kill()
                self.process.wait(timeout=1)
            except (OSError, subprocess.TimeoutExpired):
                pass
            self.process = None


# -------------------------------------------------------- keys, mice and gamepads

INPUT_EVENT = struct.Struct("llHHi")
ABSINFO = struct.Struct("6i")  # value, minimum, maximum, fuzz, flat, resolution
EVIOCGABS = 0x80184540  # + the axis
EV_SYN, EV_KEY, EV_REL, EV_ABS = 0, 1, 2, 3
REL_X, REL_Y, REL_HWHEEL, REL_WHEEL = 0, 1, 6, 8
BTN_LEFT, BTN_RIGHT, BTN_MIDDLE = 0x110, 0x111, 0x112
BTN_SOUTH = 0x130
# A gamepad's buttons, as the kernel's xpad driver names an Xbox pad's, to their
# numbers in the layout browsers call "standard" (w3.org/TR/gamepad).
PAD_BUTTONS = {0x130: 0, 0x131: 1, 0x133: 2, 0x134: 3, 0x136: 4, 0x137: 5, 0x13A: 8, 0x13B: 9, 0x13D: 10, 0x13E: 11,
               0x220: 12, 0x221: 13, 0x222: 14, 0x223: 15}
PAD_STICKS = {0: 0, 1: 1, 3: 2, 4: 3}  # the axis as the kernel numbers it: as a page does
PAD_TRIGGERS = {2: 6, 5: 7}            # an axis to the kernel, a button to a page
PAD_HATS = {16: (14, 15), 17: (12, 13)}  # the D-pad: an axis, to the buttons at its ends


def key_bits(path: str) -> int:
    """The keys and buttons a /dev/input/event* device has, one bit each by code."""
    try:
        words = Path("/sys/class/input", os.path.basename(path), "device/capabilities/key").read_text().split()
    except OSError:
        return 0
    bits = 0
    for word in words:  # the highest first, a C long each
        bits = (bits << (struct.calcsize("l") * 8)) | int(word, 16)
    return bits


class PadState:
    """One gamepad: what the kernel says of it, turned into what a page is told."""

    def __init__(self, index: int, ranges: dict[int, tuple[int, int]]) -> None:
        self.index = index
        self.ranges = ranges
        self.sent: dict[tuple[str, int], float] = {}

    def put(self, out: list, what: str, number: int, value: float) -> None:
        value = round(value, 3)
        if self.sent.get((what, number), 0.0) != value:
            self.sent[(what, number)] = value
            out.append(["p", self.index, what, number, value])

    def take(self, kind: int, code: int, value: int, out: list) -> None:
        if kind == EV_KEY and code in PAD_BUTTONS:
            self.put(out, "b", PAD_BUTTONS[code], 1.0 if value else 0.0)
        elif kind == EV_ABS:
            low, high = self.ranges.get(code, (-32768, 32767))
            span = (high - low) or 1
            if code in PAD_STICKS:
                tilt = (value - low) / span * 2 - 1
                self.put(out, "a", PAD_STICKS[code], 0.0 if abs(tilt) < 0.08 else max(-1.0, min(1.0, tilt)))
            elif code in PAD_TRIGGERS:
                self.put(out, "b", PAD_TRIGGERS[code], max(0.0, min(1.0, (value - low) / span)))
            elif code in PAD_HATS:
                less, more = PAD_HATS[code]
                self.put(out, "b", less, 1.0 if value < 0 else 0.0)
                self.put(out, "b", more, 1.0 if value > 0 else 0.0)


def translate(kind: int, code: int, value: int, out: list, moved: list) -> None:
    """A keyboard's or a mouse's event, added to `out` as the Mac is told it. What a
    mouse moved is added up in `moved` until the kernel says the report is whole."""
    if kind == EV_KEY:
        if code in (BTN_LEFT, BTN_RIGHT, BTN_MIDDLE):
            if value in (0, 1):
                out.append(["b", code - BTN_LEFT, value])
        elif code < 0x100 and value in (0, 1, 2):  # 2: a key held down, typing again
            out.append(["k", code, value])
    elif kind == EV_REL:
        if code == REL_X:
            moved[0] += value
        elif code == REL_Y:
            moved[1] += value
        elif code == REL_WHEEL:
            out.append(["w", 0, value])
        elif code == REL_HWHEEL:
            out.append(["w", value, 0])


class Devices(threading.Thread):
    """Reads every keyboard, mouse and gamepad the console has, as they come and go,
    and hands what they did to `send`. It takes none of them for itself: the console
    still hears Home held, which leaves."""

    def __init__(self, send) -> None:
        super().__init__(daemon=True)
        self.send = send
        self.open: dict[str, int] = {}
        self.pads: dict[str, PadState] = {}
        self.moved: dict[str, list] = {}
        self.stopping = False

    def scan(self) -> None:
        present = set(glob.glob("/dev/input/event*"))
        for path in list(self.open):
            if path not in present:
                self.drop(path)
        for path in sorted(present - set(self.open)):
            try:
                fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
            except OSError:
                continue
            self.open[path] = fd
            self.moved[path] = [0, 0]
            if key_bits(path) >> BTN_SOUTH & 1:
                taken = {pad.index for pad in self.pads.values()}
                free = [index for index in range(4) if index not in taken]
                if free:
                    ranges = {}
                    for axis in list(PAD_STICKS) + list(PAD_TRIGGERS):
                        try:
                            _, low, high, *_ = ABSINFO.unpack(fcntl.ioctl(fd, EVIOCGABS + axis, bytes(ABSINFO.size)))
                            ranges[axis] = (low, high)
                        except OSError:
                            pass
                    self.pads[path] = PadState(free[0], ranges)
                    self.send([["p", free[0], "on", 1]])

    def drop(self, path: str) -> None:
        fd = self.open.pop(path, None)
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass
        self.moved.pop(path, None)
        pad = self.pads.pop(path, None)
        if pad is not None:
            self.send([["p", pad.index, "on", 0]])

    def announce(self) -> None:
        """Tells a Mac just joined which pads there are, and where they stand."""
        for pad in self.pads.values():
            self.send([["p", pad.index, "on", 1]] + [["p", pad.index, what, number, value]
                                                    for (what, number), value in pad.sent.items() if value])

    def run(self) -> None:
        looked = 0.0
        while not self.stopping:
            now = time.monotonic()
            if now - looked > 1.0:
                looked = now
                self.scan()
            fds = {fd: path for path, fd in self.open.items()}
            try:
                ready, _, _ = select.select(list(fds), [], [], 0.25)
            except (OSError, ValueError):
                looked = 0.0
                continue
            for fd in ready:
                path = fds[fd]
                try:
                    data = os.read(fd, INPUT_EVENT.size * 64)
                except BlockingIOError:
                    continue
                except OSError:
                    self.drop(path)
                    continue
                out, moved, pad = [], self.moved[path], self.pads.get(path)
                for at in range(0, len(data) - INPUT_EVENT.size + 1, INPUT_EVENT.size):
                    _, _, kind, code, value = INPUT_EVENT.unpack_from(data, at)
                    if pad is not None:
                        pad.take(kind, code, value, out)
                    else:
                        translate(kind, code, value, out, moved)
                if moved[0] or moved[1]:
                    out.append(["m", moved[0], moved[1]])
                    moved[0] = moved[1] = 0
                if out:
                    self.send(out)


# ------------------------------------------------------------------ the connection


class Lost(Exception):
    """The Mac cannot be played from, for now: the words are for the TV."""


class Link:
    def __init__(self, address: str, port: int) -> None:
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        # A small buffer: what waits in it is picture already late.
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 18)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.sock.settimeout(4)
        self.sock.connect((address, port))
        self.lock = threading.Lock()
        self.buffer = bytearray()

    def send(self, message: dict) -> None:
        body = json.dumps(message, separators=(",", ":")).encode()
        with self.lock:
            self.sock.sendall(bytes([JSON]) + struct.pack(">I", len(body)) + body)

    def read(self, timeout: float | None = None) -> tuple[int, bytes]:
        """The next message: its letter and its bytes. socket.timeout when none comes."""
        self.sock.settimeout(timeout)
        while True:
            if len(self.buffer) >= 5:
                length = struct.unpack_from(">I", self.buffer, 1)[0]
                if length > 16 << 20:
                    raise Lost("The Mac sent something that is not a stream.")
                if len(self.buffer) >= 5 + length:
                    kind, body = self.buffer[0], bytes(self.buffer[5:5 + length])
                    del self.buffer[:5 + length]
                    return kind, body
            chunk = self.sock.recv(1 << 17)
            if not chunk:
                raise ConnectionError("closed")
            self.buffer += chunk

    def words(self, timeout: float) -> dict:
        """The next message of words: anything else before it is passed over."""
        until = time.monotonic() + timeout
        while True:
            left = until - time.monotonic()
            if left <= 0:
                raise socket.timeout()
            kind, body = self.read(left)
            if kind == JSON:
                try:
                    said = json.loads(body)
                except ValueError:
                    continue
                if isinstance(said, dict):
                    return said

    def close(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass


class Client:
    def __init__(self, args) -> None:
        self.args = args
        self.store = Store()
        self.name = os.environ.get("CONSOLE_NAME") or socket.gethostname().split(".")[0] or "open game console"
        self.screen = Screen(not args.no_screen)
        self.sound = Sound(not args.no_sound)
        self.link: Link | None = None
        self.playing = False
        self.devices = Devices(self.pressed) if not args.no_input else None
        self.stopping = False
        self.offset = None   # the Mac's clock less this one's, in microseconds, by the quickest answer so far
        self.quickest = None

    # What the players did, from the devices' thread.
    def pressed(self, events: list) -> None:
        link = self.link
        if link is not None and self.playing:
            try:
                link.send({"t": "in", "e": events})
            except OSError:
                pass

    def places(self) -> list[dict]:
        """Where to try, in order: the address given, the Macs this console knows
        where they were last, then whatever answers on the network."""
        if self.args.host:
            host, _, port = self.args.host.partition(":")
            return [{"name": host, "address": host, "port": int(port or PORT)}]
        places = self.store.last()
        seen = {(place["address"], place["port"]) for place in places}
        return places + [mac for mac in find_macs() if (mac["address"], mac["port"]) not in seen]

    def run(self) -> int:
        if self.devices is not None:
            self.devices.start()
        began = time.monotonic()
        tries = 0
        why = ""
        while not self.stopping and self.screen.alive():
            if self.args.seconds and time.monotonic() - began > self.args.seconds:
                break
            self.screen.say("Looking for a Mac", *( [why] if why else [] ), "Open Console Stream on a Mac on this network.",
                            "Hold Home on a gamepad to leave.")
            for place in self.places():
                try:
                    self.link = Link(place["address"], place["port"])
                except OSError:
                    self.link = None
                    continue
                try:
                    why = self.play(place) or ""
                except Lost as lost:
                    why = str(lost)
                except (OSError, socket.timeout, ConnectionError, ValueError, KeyError) as error:
                    log("lost:", repr(error))
                    why = "The Mac stopped answering."
                finally:
                    self.playing = False
                    self.sound.stop()
                    self.screen.stop()
                    if self.link is not None:
                        self.link.close()
                    self.link = None
                break
            else:
                tries += 1
                time.sleep(min(2.0, 0.5 + tries * 0.25))
        self.screen.close()
        return 0

    def join(self, place: dict) -> dict:
        """Says hello, proves who this console is or is added by a code, and gives
        back what the Mac says of the stream."""
        link = self.link
        link.send({"t": "hello", "v": VERSION, "id": self.store.id, "name": self.name})
        welcome = link.words(5)
        if welcome.get("t") == "bye":
            raise Lost(str(welcome.get("why", "The Mac refused.")))
        if welcome.get("t") != "welcome":
            raise Lost("What answered is not Console Stream.")
        mac, mac_name = str(welcome.get("id", "")), str(welcome.get("name", "A Mac"))[:40]
        nonce = bytes.fromhex(str(welcome.get("nonce", "")))
        key = self.store.key(mac)
        if not welcome.get("open"):
            if key is not None and welcome.get("known"):
                link.send({"t": "auth", "mac": mac_of(key, nonce, self.store.id.encode())})
            else:
                self.pair(mac, mac_name)
        while True:
            said = link.words(15)
            kind = said.get("t")
            if kind == "ok":
                self.store.seen(mac, place["address"], place["port"])
                return said
            if kind == "stranger":  # the Mac has forgotten this console
                self.store.forget(mac)
                self.pair(mac, mac_name)
            elif kind == "bye":
                raise Lost(str(said.get("why", "The Mac refused.")))

    def pair(self, mac: str, mac_name: str) -> None:
        """Shows a code on the TV until somebody types it into the Mac. Each side
        proves to the other it knows the code, and then the Mac sends a key."""
        link = self.link
        code = f"{secrets.randbelow(1_000_000):06d}"
        link.send({"t": "pair"})
        wrong = False
        while True:
            self.screen.say(f"Add this console to {mac_name}",
                            "That was not this code. Type it again." if wrong else "Type this code into Console Stream on the Mac.",
                            big=f"{code[:3]} {code[3:]}")
            try:
                said = link.words(300)
            except socket.timeout:
                raise Lost("Nobody typed the code.")
            kind = said.get("t")
            if kind == "bye":
                raise Lost(str(said.get("why", "The Mac refused.")))
            if kind == "prove":
                salt = bytes.fromhex(str(said.get("salt", "")))
                theirs = str(said.get("mac", ""))
                right = mac_of(code.encode(), b"mac", salt, self.store.id.encode())
                if hmac.compare_digest(theirs, right):
                    link.send({"t": "proof", "mac": mac_of(code.encode(), b"console", salt, self.store.id.encode())})
                else:
                    # Whoever typed did not know the code: they are told nothing of it.
                    wrong = True
                    link.send({"t": "proof", "mac": ""})
            elif kind == "paired":
                self.store.add(mac, mac_name, bytes.fromhex(str(said.get("key", ""))))
                self.screen.say(f"Added to {mac_name}")
                return

    def play(self, place: dict) -> str | None:
        """Plays from one Mac until it ends. What it gives back is why, for the TV."""
        link = self.link
        stream = self.join(place)
        codec = str(stream.get("codec", "hevc"))
        log("playing from", place["address"], stream)
        self.screen.say("Starting")
        video = self.screen.play(codec)
        self.sound.start()
        self.playing = True
        if self.devices is not None:
            self.devices.announce()
        save = open(self.args.save, "wb") if self.args.save else None
        script = Script(self.args.script, link) if self.args.script else None
        began = last_ping = last_count = time.monotonic()
        frames = count = size = 0
        lateness: list[float] = []
        least = None   # the least a picture has been late: what the network and the encoder always cost
        late_run = 0
        quiet_until = 0.0
        first = True
        try:
            while not self.stopping:
                now = time.monotonic()
                if self.args.seconds and now - began > self.args.seconds:
                    self.stopping = True
                    link.send({"t": "bye"})
                    return None
                if not self.screen.alive():
                    return None
                if now - last_ping > 1.0:
                    last_ping = now
                    link.send({"t": "ping", "c": int(time.time() * 1e6)})
                if script is not None:
                    script.step()
                try:
                    kind, body = link.read(0.25)
                except socket.timeout:
                    if now - began > 8 and frames == 0:
                        raise Lost("The Mac sent no picture. Is Console Stream allowed to record its window?")
                    continue
                if kind == VIDEO and len(body) > 9:
                    taken = struct.unpack_from(">Q", body, 0)[0]
                    if first:
                        first = False
                        self.screen.clear()
                    if video is not None:
                        try:
                            video.write(body[9:])
                        except OSError:
                            raise Lost("The console's player stopped.")
                    if save is not None:
                        save.write(body[9:])
                    frames += 1
                    count += 1
                    size += len(body)
                    if self.offset is not None:
                        late = (time.time() * 1e6 + self.offset - taken) / 1000
                        lateness.append(late)
                        least = late if least is None else min(least, late)
                        # A quarter of a second behind its best, for a quarter of a
                        # second: the Mac is told, drops what waits and sends less.
                        late_run = late_run + 1 if late - least > 250 else 0
                        if late_run >= 15 and now > quiet_until:
                            link.send({"t": "late", "ms": int(late - least)})
                            log(f"late: {late - least:.0f} ms behind")
                            late_run = 0
                            quiet_until = now + 2
                elif kind == AUDIO:
                    self.sound.play(body)
                elif kind == JSON:
                    try:
                        said = json.loads(body)
                    except ValueError:
                        continue
                    what = said.get("t")
                    if what == "pong":
                        back = time.time() * 1e6
                        took = back - said.get("c", back)
                        if self.quickest is None or took <= self.quickest:
                            self.quickest = took
                            self.offset = said.get("h", back) - (said.get("c", back) + took / 2)
                    elif what == "bye":
                        return str(said.get("why", "")) or None
                if now - last_count >= 5:
                    spent = now - last_count
                    lateness.sort()
                    middle = lateness[len(lateness) // 2] if lateness else 0
                    log(f"{count / spent:.1f} pictures a second, {size * 8 / spent / 1e6:.2f} Mbit/s, "
                        f"{middle:.0f} ms from the Mac's screen to here (worst {lateness[-1] if lateness else 0:.0f})")
                    last_count, count, size, lateness = now, 0, 0, []
        finally:
            if save is not None:
                save.close()
            if self.args.seconds:
                log(f"in all: {frames} pictures in {time.monotonic() - began:.1f} s")
        return None


class Script:
    """Presses from a file, for a test: a JSON list of [seconds from the start, event],
    each event as the Mac is told it."""

    def __init__(self, path: str, link: Link) -> None:
        self.steps = sorted(json.loads(Path(path).read_text()), key=lambda step: step[0])
        self.link = link
        self.began = time.monotonic()

    def step(self) -> None:
        while self.steps and time.monotonic() - self.began >= self.steps[0][0]:
            _, event = self.steps.pop(0)
            if isinstance(event, dict):
                self.link.send(event)
            else:
                self.link.send({"t": "in", "e": [event]})


def main() -> int:
    parser = argparse.ArgumentParser(description="Plays what Console Stream on a Mac draws.")
    parser.add_argument("--host", default=os.environ.get("CONSOLE_STREAM_HOST", ""), help="the Mac's address, and port after a colon")
    parser.add_argument("--no-screen", action="store_true", help="show nothing: count what comes")
    parser.add_argument("--no-sound", action="store_true")
    parser.add_argument("--no-input", action="store_true", help="read no keyboard, mouse or gamepad")
    parser.add_argument("--seconds", type=float, default=0, help="stop after this long (a test)")
    parser.add_argument("--save", default="", help="write the picture's stream to this file")
    parser.add_argument("--script", default="", help="presses to send, from a JSON file (a test)")
    args = parser.parse_args()
    client = Client(args)

    def stop(*_):
        client.stopping = True
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        return client.run()
    finally:
        client.sound.stop()
        client.screen.close()


if __name__ == "__main__":
    sys.exit(main())
