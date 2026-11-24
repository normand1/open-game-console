#!/usr/bin/env python3
"""Watches the camera for hands and writes what it sees to standard output.

The screen (app/main.gd) starts this and reads the other end of the pipe. Each camera
frame goes out as one message, with the hands found in that very frame, so a box drawn
from a message sits on the hand in the picture that came with it.

    tracker.py [--follow=hands|arms] [--hands=2] [--rotate=180] [--no-mirror]
               [--no-picture | --picture=240x180] [--camera=usb|ribbon]
               [--size=WIDTHxHEIGHT] [--fps=30] [--source=FILE]

--follow=hands (hands.py) finds each hand by itself, with its 21 points, and suits a
hand held up or moved gently. --follow=arms (body.py) finds the player's body and puts
a fist at the end of each arm: no fingers, but it holds through a punch, and both fists
cost one look. A fist is sent as a hand whose 21 points are the arm's wrist, elbow and
shoulder, then the fist's middle in all the rest.

The camera is the one chosen in the console's menu (Menu, then Camera, which the
console hands a game in CONSOLE_CAMERA); with none chosen, or that one not plugged in,
a USB webcam if one is plugged in, and otherwise the Pi's own camera on its ribbon
cable (camera_choice.py). --camera insists on one or the other. The picture is 640x480 from a
webcam and 704x528 from the ribbon camera unless --size says otherwise.

--picture sends the picture shrunk to that size: a game that draws it small, or in
big pixels, then has a sixth of the bytes to move. Hands are found in the full picture
either way.

--source plays a file of raw frames (YUV 4:2:0, one after another, --size each) round
and round in place of the camera, to test without one.

A message is a 32-byte header, little-endian, then two blocks:

    0   4 bytes  "MTRK"
    4   uint8    kind: 1 a frame, 2 words for the screen, 3 words, and nothing more follows
    5   uint8    hands in the frame
    6   uint16   0
    8   uint32   frame number
    12  uint16   width of the picture sent
    14  uint16   height of the picture sent
    16  float32  milliseconds spent finding the hands in this frame
    20  float32  frames a second being sent
    24  uint32   bytes in the first block: 196 for each hand, or the words in UTF-8
    28  uint32   bytes in the second block: the picture, or 0 with --no-picture

A hand is a uint32 id that it keeps while it is followed, then 48 float32: how sure
the model is that it is a hand (0 to 1), how sure that it is a right hand (0 to 1), its
box (left, top, width, height) and 21 points (x, y), wrist first then each finger from
the thumb, knuckle to tip. Positions run 0 to 1 across and down the picture and may fall
a little outside it. The picture is YUV 4:2:0, full range: width x height bytes of
brightness, then two colour planes of half the width and half the height.
"""
from __future__ import annotations

import argparse
import collections
import glob
import os
import re
import signal
import struct
import subprocess
import sys
import threading
import time

import numpy as np

from camera_choice import choose

HEADER = struct.Struct("<4sBBHIHHffII")
FRAME, WORDS, LAST_WORDS = 1, 2, 3
PIPE_BYTES = 1 << 20


def widen(pipe: int) -> None:
    """Let a pipe hold a whole frame, so that a frame is not passed in 64 KB pieces."""
    try:
        import fcntl
        fcntl.fcntl(pipe, fcntl.F_SETPIPE_SZ, PIPE_BYTES)
    except (ImportError, AttributeError, OSError):
        pass  # not Linux, or not a pipe: slower, still right


class Screen:
    """The pipe to the screen."""

    def __init__(self) -> None:
        self._out = sys.stdout.buffer.fileno()
        widen(self._out)

    def _write(self, *blocks) -> None:
        for block in blocks:
            view = memoryview(block)
            while len(view):
                view = view[os.write(self._out, view):]

    def say(self, words: str, last: bool = False) -> None:
        text = words.encode()
        self._write(HEADER.pack(b"MTRK", LAST_WORDS if last else WORDS, 0, 0, 0, 0, 0, 0, 0,
                                len(text), 0), text)

    def show(self, number: int, width: int, height: int, spent_ms: float, rate: float,
             hands: list, picture, sent_size: tuple[int, int]) -> None:
        """`width` and `height` are the frame's, which the hands were measured in."""
        records = bytearray()
        for hand in hands:
            left, top, right, bottom = hand.box
            records += struct.pack(
                "<I6f", hand.id, hand.score, hand.right,
                left / width, top / height, (right - left) / width, (bottom - top) / height)
            records += (hand.points / (width, height)).astype("<f4").tobytes()
        self._write(HEADER.pack(b"MTRK", FRAME, len(hands), 0, number & 0xFFFFFFFF, *sent_size,
                                spent_ms, rate, len(records), len(picture)), records, picture)


class Frames(threading.Thread):
    """Reads frames as they arrive and keeps only the newest.

    Anything slower than the camera then works on a fresh frame each time, not on a
    queue of old ones.
    """

    def __init__(self, stream, frame_bytes: int, pace: float = 0.0) -> None:
        super().__init__(daemon=True, name="frames")
        self._stream = stream
        self._pace = pace  # seconds to wait between frames, for a file
        self._spare = [bytearray(frame_bytes) for _ in range(3)]
        self._newest: bytearray | None = None
        self._held: bytearray | None = None
        self._number = 0
        self._taken = 0
        self._stamp = 0.0
        self._arrived = threading.Condition()
        self.ended = False
        self.start()

    def run(self) -> None:
        due = time.monotonic()
        while True:
            with self._arrived:
                frame = next(f for f in self._spare if f is not self._newest and f is not self._held)
            view, got = memoryview(frame), 0
            while got < len(frame):
                count = self._stream.readinto(view[got:])
                if not count and self._pace and self._stream.tell():
                    self._stream.seek(0)  # a file: go round again
                    got = 0
                    continue
                if not count:
                    with self._arrived:
                        self.ended = True
                        self._arrived.notify()
                    return
                got += count
            with self._arrived:
                self._newest = frame
                self._number += 1
                self._stamp = time.monotonic()
                self._arrived.notify()
            if self._pace:
                due = max(due + self._pace, time.monotonic() - self._pace)
                time.sleep(max(due - time.monotonic(), 0))

    def next(self) -> tuple[int, float, bytearray] | None:
        """Wait for a frame newer than the last one handed out: number, time, bytes."""
        with self._arrived:
            while self._number == self._taken and not self.ended:
                self._arrived.wait()
            if self._number == self._taken:
                return None
            self._taken = self._number
            self._held = self._newest
            return self._number, self._stamp, self._held


class Camera:
    """The Pi's camera, on its ribbon cable, through rpicam-vid (part of Raspberry Pi OS)."""

    def __init__(self, width: int, height: int, fps: int, mirror: bool, rotate: int) -> None:
        self.width, self.height = width, height
        self.frame_bytes = width * height * 3 // 2
        self.narrow = False
        command = [
            "rpicam-vid", "--nopreview", "--timeout", "0", "--codec", "yuv420",
            "--width", str(width), "--height", str(height), "--framerate", str(fps),
            # Read the sensor at about twice the picture's size and shrink that. Left to
            # itself the camera reads a smaller size and enlarges it. A camera without
            # this mode uses its nearest.
            "--mode", "1296:972",
            # Short exposures: a hand that moves fast should blur as little as the light allows.
            "--exposure", "sport", "--rotation", str(rotate), "--flush", "--output", "-",
        ]
        if mirror:
            command.append("--hflip")
        self.problem = ""
        try:
            self._process = subprocess.Popen(
                command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0)
        except OSError as error:
            raise SystemExit(f"rpicam-vid did not start: {error}")
        widen(self._process.stdout.fileno())
        self.stream = self._process.stdout
        threading.Thread(target=self._copy_errors, daemon=True).start()

    def planes(self, frame):
        """The frame as YUV 4:2:0, which is how rpicam-vid sends it."""
        return frame

    def _copy_errors(self) -> None:
        """Pass on what rpicam-vid says, and remember what it says went wrong."""
        for line in self._process.stderr:
            text = line.decode(errors="replace").rstrip()
            print(text, file=sys.stderr, flush=True)
            if "ERROR" in text and self.problem != "no picture":
                self.problem = text.split("ERROR:")[-1].strip(" *")
            if "frontend has timed out" in text:
                # The camera answers but sends no picture. rpicam-vid would go on
                # trying for ever, with the screen waiting on it: stop here instead.
                self.problem = "no picture"
                self._process.terminate()

    def trouble(self) -> str:
        """Why the camera stopped, in words for the screen. The log has rpicam-vid's own."""
        if "no cameras available" in self.problem:
            return "No camera found.\nCheck the camera's ribbon cable."
        if "failed to acquire" in self.problem:
            return "Another program is using the camera."
        if self.problem == "no picture":
            return "The camera sends no picture.\nPress its ribbon cable in at both ends."
        return "The camera stopped."

    def close(self) -> None:
        self._process.terminate()


class UsbCamera:
    """A USB webcam, through v4l2-ctl (part of v4l-utils).

    A webcam sends YUYV: every pixel's brightness, and colour for every second pixel
    along each row. planes() turns that into what the ribbon camera sends, colour for
    every second pixel of every second row, and mirrors it. Most webcams also keep to
    the narrow range television uses (16 to 235): `narrow` says so, and hands.Picture
    stretches what is used of each frame.
    """

    @staticmethod
    def find() -> str | None:
        """The device of the first USB camera plugged in, such as /dev/video0."""
        nodes = glob.glob("/sys/class/video4linux/video*")
        for node in sorted(nodes, key=lambda path: int(path.rsplit("video", 1)[1])):
            try:
                on_usb = "/usb" in os.path.realpath(node + "/device")
                # A webcam has several devices; the first is its picture.
                if on_usb and open(node + "/index").read().strip() == "0":
                    return "/dev/" + os.path.basename(node)
            except (OSError, ValueError):
                pass
        return None

    def __init__(self, device: str, size: tuple[int, int] | None, fps: int, mirror: bool, rotate: int,
                 shutter: float) -> None:
        self._device = device
        self._mirror, self._rotate = mirror, rotate
        self.problem = ""
        self._frames = 0
        self._gain = self._most_gain = 0
        self._dark = 0
        self._short = False  # the exposure is held short, and the gain is ours to set
        width, height = size or (640, 480)
        try:
            # Hold the frame rate in poor light, where a webcam would otherwise halve it.
            # Not every webcam has the setting, so its failing is no matter.
            subprocess.run(["v4l2-ctl", "--device", device, "--set-ctrl", "exposure_dynamic_framerate=0"],
                           capture_output=True)
            self._shorten(shutter)
            asked = subprocess.run(
                ["v4l2-ctl", "--device", device, f"--set-fmt-video=width={width},height={height},pixelformat=YUYV",
                 f"--set-parm={fps}", "--get-fmt-video"], capture_output=True, text=True).stdout
        except OSError as error:
            raise SystemExit(f"v4l2-ctl did not start: {error}")
        # The camera may have given a different size from the one asked for.
        given = re.search(r"Width/Height\s*:\s*(\d+)/(\d+)", asked)
        if not given or "'YUYV'" not in asked:
            raise SystemExit(f"{device} does not send YUYV pictures:\n{asked}")
        self.width, self.height = int(given[1]), int(given[2])
        self.frame_bytes = self.width * self.height * 2
        self.narrow = "Full Range" not in asked
        self._process = subprocess.Popen(
            ["v4l2-ctl", "--device", device, "--stream-mmap", "--stream-to=-"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
        widen(self._process.stdout.fileno())
        self.stream = self._process.stdout

    def _shorten(self, shutter: float) -> None:
        """Hold the exposure to `shutter` milliseconds, if the webcam allows it.

        Left to itself indoors a webcam exposes each frame for as long as it lasts,
        a thirtieth of a second, and a punch is a smear across it. A short exposure
        keeps the arm sharp; the gain is then turned up to make the picture bright
        enough (_meter), and if no gain will do, the webcam is given its way again.
        """
        listed = subprocess.run(["v4l2-ctl", "--device", self._device, "--list-ctrls"],
                                capture_output=True, text=True).stdout
        most = re.search(r"^\s*gain\s.*max=(\d+)", listed, re.MULTILINE)
        if shutter <= 0 or not most or "auto_exposure" not in listed or "exposure_time_absolute" not in listed:
            return
        if shutter == 8.3 and re.search(r"power_line_frequency.*value=1\b", listed):
            shutter = 10.0  # where the mains is 50 Hz, lamps flicker in step with this, not 8.3
        self._most_gain = int(most[1])
        self._gain = self._most_gain // 4
        self._short = True
        # The setting is in tenths of a millisecond; 1 is "by hand" where 3 is automatic.
        self._set(auto_exposure=1, exposure_time_absolute=round(shutter * 10), gain=self._gain)

    def _set(self, **settings: int) -> None:
        wanted = ",".join(f"{name}={value}" for name, value in settings.items())
        threading.Thread(target=subprocess.run, daemon=True, kwargs={"capture_output": True}, args=(
            ["v4l2-ctl", "--device", self._device, "--set-ctrl", wanted],)).start()

    def _meter(self, bright: float) -> None:
        """Turn the gain up or down to keep the picture's brightness about the middle."""
        step = max(self._most_gain // (8 if abs(bright - 110) > 40 else 16), 1)
        if bright < 90 and self._gain < self._most_gain:
            self._gain = min(self._gain + step, self._most_gain)
        elif bright > 135 and self._gain > 0:
            self._gain = max(self._gain - step, 0)
        elif bright < 55:  # all the gain there is, and still dark
            self._dark += 1
            if self._dark >= 4:
                self._short = False
                self._set(auto_exposure=3)
            return
        else:
            self._dark = 0
            return
        self._dark = 0
        self._set(gain=self._gain)

    def planes(self, frame) -> bytes:
        """One frame from the webcam, as the YUV 4:2:0 the tracker takes."""
        pairs = np.frombuffer(frame, dtype=np.uint8).reshape(self.height, self.width, 2)
        self._frames += 1
        if self._short and self._frames % 15 == 0:
            self._meter(float(pairs[::12, ::12, 0].mean()))
        across = slice(None, None, -1) if self._mirror != (self._rotate == 180) else slice(None)
        down = slice(None, None, -1) if self._rotate == 180 else slice(None)
        # With a mirrored row read backwards, the colours swap places in each pair.
        blue, red = (1, 0) if across.step else (0, 1)
        turned = pairs[down, across]
        return (turned[:, :, 0].tobytes() + turned[0::2, blue::2, 1].tobytes()
                + turned[0::2, red::2, 1].tobytes())

    def trouble(self) -> str:
        return "The USB camera stopped.\nIs it still plugged in?"

    def close(self) -> None:
        self._process.terminate()
        if self._short:  # leave the webcam as it was found, for whatever uses it next
            subprocess.run(["v4l2-ctl", "--device", self._device, "--set-ctrl", "auto_exposure=3"],
                           capture_output=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--follow", choices=("hands", "arms"), default="hands",
                        help="hands, each with its fingers, or fists from the pose of the arms")
    parser.add_argument("--hands", type=int, default=2, help="how many hands to follow at once")
    parser.add_argument("--camera", choices=("usb", "ribbon"),
                        help="which camera to use; when not said, the one chosen in the console's menu "
                             "(CONSOLE_CAMERA), else a USB one if there is one")
    parser.add_argument("--size", help="picture size, such as 704x528; from the ribbon camera, "
                        "a width that is a multiple of 64 has no padding")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--rotate", type=int, default=0, choices=(0, 180),
                        help="180 for a camera mounted upside down")
    parser.add_argument("--no-mirror", action="store_true",
                        help="show the picture as the camera sees it, not as a mirror would")
    parser.add_argument("--shutter", type=float, default=8.3,
                        help="a webcam's exposure in milliseconds, kept short so that a fast arm "
                        "stays sharp; 0 leaves it to the webcam")
    parser.add_argument("--no-picture", action="store_true", help="send the hands only")
    parser.add_argument("--picture", help="send the picture shrunk to this size, such as 240x180")
    parser.add_argument("--source", help="a file of raw frames to play in place of the camera")
    args = parser.parse_args()
    size = tuple(int(n) for n in args.size.split("x")) if args.size else None

    # Killed from outside: leave through the `finally` below, to stop the camera too.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    screen = Screen()
    camera = None
    try:
        kind, webcam, why = ("", None, "") if args.source else \
            choose(args.camera, os.environ.get("CONSOLE_CAMERA", ""), UsbCamera.find)
        if args.source:
            width, height = size or (704, 528)
            frames = Frames(open(args.source, "rb"), width * height * 3 // 2, pace=1 / args.fps)
        elif kind == "usb" and webcam is None:
            print(f"no USB camera found ({why})", file=sys.stderr, flush=True)
            screen.say("No USB camera found.", last=True)
            return
        else:
            print(f"camera: {webcam or 'the ribbon camera'} ({why})", file=sys.stderr, flush=True)
            if kind == "usb":
                camera = UsbCamera(webcam, size, args.fps, not args.no_mirror, args.rotate, args.shutter)
            else:
                camera = Camera(*(size or (704, 528)), args.fps, not args.no_mirror, args.rotate)
            width, height = camera.width, camera.height
            frames = Frames(camera.stream, camera.frame_bytes)
        sent_size = tuple(int(n) for n in args.picture.split("x")) if args.picture else (width, height)

        # Loading the models takes a second or two; the camera starts meanwhile.
        from hands import HandTracker, Picture
        if args.follow == "arms":
            from body import ArmTracker
            tracker = ArmTracker()
        else:
            tracker = HandTracker(max_hands=args.hands)

        sent = collections.deque(maxlen=args.fps)  # when each of the last second's frames went
        while True:
            frame = frames.next()
            if frame is None:
                break
            number, stamp, data = frame
            started = time.perf_counter()
            if camera:
                data = camera.planes(data)
            picture = Picture(data, width, height, narrow=bool(camera and camera.narrow))
            hands = tracker.update(picture, stamp)
            spent = (time.perf_counter() - started) * 1000
            sent.append(time.monotonic())
            rate = (len(sent) - 1) / max(sent[-1] - sent[0], 1e-3)
            if args.no_picture:
                data = b""
            elif args.picture:
                data = picture.shrunk(*sent_size)
            else:
                data = picture.whole()
            screen.show(number, width, height, spent, rate, hands, data, sent_size)

        time.sleep(0.2)  # for the camera's last words to arrive
        screen.say(camera.trouble() if camera else "The clip ended.", last=True)
    except BrokenPipeError:
        pass  # the screen has gone
    finally:
        if camera:
            camera.close()


if __name__ == "__main__":
    main()
