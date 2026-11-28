#!/usr/bin/env python3
"""Tests camera.py, the Camera screen's helper, and the choice session.py hands a game,
with a made-up /sys, /dev, rpicam-hello and v4l2-ctl. Runs on the Mac or the Pi:

    python3 dev/test_camera.py
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
CAMERA = HERE.parent / "camera.py"
sys.path.insert(0, str(HERE.parent))

RIBBON_AND_WEBCAM = """#!/bin/sh
echo "Available cameras"
echo "-----------------"
echo "0 : ov5647 [2592x1944 10-bit GBRG] (/base/soc/i2c0mux/i2c@1/ov5647@36)"
echo "1 : uvcvideo [640x480 8-bit] (/base/scb/pcie@7d500000/pci@0,0/usb@0,0-1:1.0-046d:085e)"
"""
NO_RIBBON = """#!/bin/sh
echo "No cameras available!"
"""
# Answers the format it was asked for, then sends three YUYV pictures and ends: each
# row's brightness runs 0, 1, 2... across, so a mirrored row runs the other way.
FAKE_V4L2 = """#!/usr/bin/env python3
import sys
args = " ".join(sys.argv[1:])
if "--get-fmt-video" in args:
    print("Format Video Capture:\\n\\tWidth/Height      : 320/240\\n\\tPixel Format      : 'YUYV' (YUYV 4:2:2)")
elif "--stream-mmap" in args:
    row = bytes(b for x in range(320) for b in (x % 256, 128))
    for _ in range(3):
        sys.stdout.buffer.write(row * 240)
        sys.stdout.buffer.flush()
"""
# Sends three YUV 4:2:0 pictures, 320 x 240, in rows of ROW bytes, and ends. Each row's
# brightness runs 0, 1, 2... across; what follows a row's 320 pixels is 255, as padding.
FAKE_RPICAM_VID = """#!/usr/bin/env python3
import sys
ROW = %d
bright = bytes(x %% 256 for x in range(320)) + bytes([255]) * (ROW - 320)
for _ in range(3):
    sys.stdout.buffer.write(bright * 240 + bytes([128]) * (ROW // 2 * 120 * 2))
    sys.stdout.buffer.flush()
"""


def script(path: Path, text: str) -> str:
    path.write_text(text)
    path.chmod(0o755)
    return str(path)


class CameraTest(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp())
        sys_dir, dev = self.dir / "sys", self.dir / "dev"
        videos = sys_dir / "class" / "video4linux"
        usb_one = sys_dir / "devices" / "platform" / "scb" / "usb1" / "1-1" / "1-1:1.0"
        usb_two = sys_dir / "devices" / "platform" / "scb" / "usb1" / "1-2" / "1-2:1.0"
        codec = sys_dir / "devices" / "platform" / "soc" / "feb00000.codec"
        for folder in (usb_one, usb_two, codec, dev / "v4l" / "by-id", dev / "v4l" / "by-path"):
            folder.mkdir(parents=True)
        # video0 and video1: one webcam (its picture, then its metadata); video2: the Pi's
        # own codec; video4: a second webcam of the same make, with no serial (no by-id).
        for name, index, device, words in (("video0", 0, usb_one, "Logitech BRIO"),
                                           ("video1", 1, usb_one, "Logitech BRIO"),
                                           ("video2", 0, codec, "bcm2835-codec-decode"),
                                           ("video4", 0, usb_two, "Logitech BRIO")):
            node = videos / name
            node.mkdir(parents=True)
            (node / "index").write_text(f"{index}\n")
            (node / "name").write_text(words + "\n")
            (node / "device").symlink_to(device)
            (dev / name).write_text("")
        self.brio = dev / "v4l" / "by-id" / "usb-046d_Logitech_BRIO_00000000-video-index0"
        self.brio.symlink_to("../../video0")
        self.second = dev / "v4l" / "by-path" / "platform-fd500000.pcie-pci-0000:01:00.0-usb-0:2:1.0-video-index0"
        self.second.symlink_to("../../video4")
        self.env = dict(os.environ, CAMERA_SYS=str(sys_dir), CAMERA_DEV=str(dev),
                        RPICAM_HELLO=script(self.dir / "rpicam-hello", RIBBON_AND_WEBCAM),
                        V4L2_CTL=script(self.dir / "v4l2-ctl", FAKE_V4L2))
        self.env.pop("CONSOLE_CAMERA_FAKE", None)

    def run_camera(self, *args: str, extra: dict | None = None) -> dict:
        out = self.dir / "answer.json"
        subprocess.run([sys.executable, str(CAMERA), *args, f"--out={out}"], env=dict(self.env, **(extra or {})),
                       check=True, timeout=60)
        return json.loads(out.read_text())

    def test_each_webcam_once_by_a_name_that_survives_unplugging_then_the_ribbon(self) -> None:
        answer = self.run_camera("list")
        self.assertTrue(answer["ok"])
        self.assertEqual([(c["id"], c["name"], c["kind"]) for c in answer["cameras"]], [
            (str(self.brio), "Logitech BRIO", "usb"),
            (str(self.second), "Logitech BRIO 2", "usb"),  # numbered, to tell them apart
            ("ribbon", "Pi camera (ov5647)", "ribbon"),  # libcamera's webcam left out
        ])
        self.assertEqual(answer["auto"], str(self.brio))

    def test_no_ribbon_camera_and_no_rpicam(self) -> None:
        for extra in ({"RPICAM_HELLO": script(self.dir / "none", NO_RIBBON)},
                      {"RPICAM_HELLO": str(self.dir / "not-installed")}):
            answer = self.run_camera("list", extra=extra)
            self.assertEqual([c["kind"] for c in answer["cameras"]], ["usb", "usb"])

    def test_no_camera_at_all(self) -> None:
        empty = self.dir / "empty-sys"
        empty.mkdir()
        answer = self.run_camera("list", extra={"CAMERA_SYS": str(empty),
                                                "RPICAM_HELLO": script(self.dir / "none", NO_RIBBON)})
        self.assertEqual((answer["cameras"], answer["auto"]), ([], ""))

    def test_a_preview_is_grey_mirrored_and_numbered(self) -> None:
        out = self.dir / "picture.raw"
        # The fake camera sends three pictures and stops: the helper says so and ends.
        done = subprocess.run([sys.executable, str(CAMERA), "preview", str(self.brio), f"--out={out}"],
                              env=self.env, capture_output=True, text=True, timeout=60)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("stopped sending pictures", done.stderr)
        data = out.read_bytes()
        head, grey = data.split(b"\n", 1)
        self.assertEqual(head, b"320 240 3")
        self.assertEqual(len(grey), 320 * 240)
        self.assertEqual(list(grey[:3]), [319 % 256, 318 % 256, 317 % 256])  # mirrored
        self.assertFalse(Path(str(out) + ".part").exists())

    def ribbon_preview(self, row: int) -> bytes:
        out = self.dir / "ribbon.raw"
        done = subprocess.run([sys.executable, str(CAMERA), "preview", "ribbon", f"--out={out}"],
                              env=dict(self.env, RPICAM_VID=script(self.dir / "rpicam-vid", FAKE_RPICAM_VID % row)),
                              capture_output=True, text=True, timeout=60)
        self.assertIn("stopped sending pictures", done.stderr)
        return out.read_bytes()

    def test_a_preview_from_the_ribbon_camera(self) -> None:
        head, grey = self.ribbon_preview(row=320).split(b"\n", 1)
        self.assertEqual(head, b"320 240 3")
        self.assertEqual(grey, bytes(x % 256 for x in range(319, -1, -1)) * 240)

    def test_a_pi_5_s_padding_is_left_out_of_the_ribbon_camera_s_preview(self) -> None:
        # A Pi 5 has this image processor, and its rpicam-vid writes rows of 384 for 320.
        (Path(self.env["CAMERA_SYS"]) / "bus" / "platform" / "devices" / "1000880000.pisp_be").mkdir(parents=True)
        head, grey = self.ribbon_preview(row=384).split(b"\n", 1)
        self.assertEqual(head, b"320 240 3")
        self.assertEqual(grey, bytes(x % 256 for x in range(319, -1, -1)) * 240)

    def test_a_preview_of_a_camera_not_plugged_in(self) -> None:
        done = subprocess.run([sys.executable, str(CAMERA), "preview", "/dev/v4l/by-id/usb-gone-video-index0",
                               f"--out={self.dir / 'p.raw'}"], env=self.env, capture_output=True, text=True,
                              timeout=60)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("no camera", done.stderr)

    def test_a_preview_stops_when_its_menu_has_gone(self) -> None:
        # The stand-in cameras send pictures for ever; the menu (here a shell) goes, and
        # the helper must follow it, or it would hold the camera a game wants.
        fake = self.dir / "fake.json"
        fake.write_text(json.dumps({"cameras": [{"id": "/dev/v4l/by-id/a", "name": "A", "kind": "usb"}]}))
        out = self.dir / "fake.raw"
        pid_file = self.dir / "pid"
        subprocess.run(["sh", "-c", f'"{sys.executable}" "{CAMERA}" preview auto --out="{out}" & '
                        f'echo $! > "{pid_file}"; sleep 1.5'],
                       env=dict(self.env, CONSOLE_CAMERA_FAKE=str(fake)), check=True, timeout=30)
        pid = int(pid_file.read_text())
        until = time.monotonic() + 10
        while time.monotonic() < until:
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                break
            time.sleep(0.2)
        else:
            os.kill(pid, 9)
            self.fail("the preview went on after the program that started it had gone")
        self.assertTrue(out.read_bytes().startswith(b"320 240 "))

    def test_the_made_up_cameras(self) -> None:
        fake = self.dir / "fake.json"
        fake.write_text(json.dumps({"cameras": [{"id": "/dev/v4l/by-id/a", "name": "Desk camera", "kind": "usb"},
                                                {"id": "ribbon", "name": "Pi camera (imx708)", "kind": "ribbon"}]}))
        answer = self.run_camera("list", extra={"CONSOLE_CAMERA_FAKE": str(fake)})
        self.assertEqual([c["name"] for c in answer["cameras"]], ["Desk camera", "Pi camera (imx708)"])
        self.assertEqual(answer["auto"], "/dev/v4l/by-id/a")

    def test_session_hands_a_game_the_choice(self) -> None:
        state = self.dir / "state"
        state.mkdir()
        os.environ["CONSOLE_STATE_DIR"] = str(state)
        import importlib

        import session
        importlib.reload(session)  # its STATE_DIR is read when it loads
        self.assertEqual(session.read_camera(), "auto")  # nothing chosen
        brio = "/dev/v4l/by-id/usb-046d_Logitech_BRIO_00000000-video-index0"
        for kept, given in (({"camera": brio, "name": "Logitech BRIO"}, brio),
                            ({"camera": "ribbon"}, "ribbon"),
                            ({"camera": "/dev/../etc/passwd"}, "auto"),  # not a camera's name
                            ({"camera": "rm -rf"}, "auto"),
                            (["not", "a", "choice"], "auto")):
            (state / "camera.json").write_text(json.dumps(kept))
            self.assertEqual(session.read_camera(), given, kept)
        (state / "camera.json").write_text("{half a fil")
        self.assertEqual(session.read_camera(), "auto")


if __name__ == "__main__":
    unittest.main(verbosity=2)
