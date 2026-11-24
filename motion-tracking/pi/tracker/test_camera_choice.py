"""Tests camera_choice.choose(): python3 test_camera_choice.py"""
import os
import tempfile
import unittest

from camera_choice import choose


class ChooseTest(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = tempfile.mkdtemp()
        self.video = os.path.join(self.dir, "video2")
        open(self.video, "w").close()
        self.by_id = os.path.join(self.dir, "usb-046d_Logitech_BRIO_1-video-index0")
        os.symlink(self.video, self.by_id)

    def test_nothing_chosen_takes_the_first_webcam_else_the_ribbon(self) -> None:
        self.assertEqual(choose(None, "", lambda: "/dev/video0")[:2], ("usb", "/dev/video0"))
        self.assertEqual(choose(None, "auto", lambda: None)[:2], ("ribbon", None))

    def test_a_chosen_webcam_is_opened_by_what_its_link_names(self) -> None:
        # A /dev path: the test's own files stand in for /dev/v4l/by-id.
        by_id = "/dev/../" + self.by_id.lstrip("/")
        kind, device, why = choose(None, by_id, lambda: "/dev/video0")
        self.assertEqual((kind, device), ("usb", os.path.realpath(self.video)))
        self.assertIn("chosen in the console's menu", why)

    def test_a_chosen_webcam_not_plugged_in_falls_back_and_says_so(self) -> None:
        kind, device, why = choose(None, "/dev/v4l/by-id/usb-gone-video-index0", lambda: "/dev/video0")
        self.assertEqual((kind, device), ("usb", "/dev/video0"))
        self.assertIn("is not plugged in", why)
        kind, device, why = choose(None, "/dev/v4l/by-id/usb-gone-video-index0", lambda: None)
        self.assertEqual((kind, device), ("ribbon", None))
        self.assertIn("is not plugged in", why)

    def test_the_ribbon_chosen(self) -> None:
        self.assertEqual(choose(None, "ribbon", lambda: "/dev/video0")[:2], ("ribbon", None))

    def test_the_flag_wins(self) -> None:
        self.assertEqual(choose("ribbon", "/dev/v4l/by-id/x", lambda: "/dev/video0")[:2], ("ribbon", None))
        self.assertEqual(choose("usb", "ribbon", lambda: "/dev/video0")[:2], ("usb", "/dev/video0"))
        self.assertEqual(choose("usb", "", lambda: None)[:2], ("usb", None))


if __name__ == "__main__":
    unittest.main(verbosity=2)
