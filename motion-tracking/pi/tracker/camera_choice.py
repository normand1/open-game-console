"""Which camera the tracker opens: from --camera, from the camera chosen in the console's
menu (CONSOLE_CAMERA, which the console's session.py sets for a game), and otherwise the
first USB webcam, else the Pi's own camera on its ribbon connector.

CONSOLE_CAMERA is "auto", "ribbon", or a device under /dev: the menu keeps a webcam's
name in /dev/v4l/by-id, which stays the same when it is unplugged and plugged back in,
as /dev/videoN does not. A chosen camera that is not plugged in is passed over for the
first one found, and the log says so: the game still starts.

Kept apart from tracker.py, which needs numpy, so that test_camera_choice.py runs
anywhere.
"""
import os


def choose(flag: str | None, chosen: str, find_usb) -> tuple[str, str | None, str]:
    """(kind, device, why): kind is "usb" or "ribbon"; device the webcam to open, for
    "usb", or None when none was found; why says how it was chosen, for the log.

    flag: --camera, "usb", "ribbon" or None. chosen: CONSOLE_CAMERA, or "". find_usb():
    the first USB webcam's device, or None."""
    chosen = (chosen or "").strip()
    if flag == "ribbon":
        return "ribbon", None, "--camera=ribbon"
    if chosen.startswith("/dev/") and flag in (None, "usb"):
        if os.path.exists(chosen):
            return "usb", os.path.realpath(chosen), f"{chosen}, chosen in the console's menu"
        missing = f"the camera chosen in the console's menu ({chosen}) is not plugged in"
        webcam = find_usb()
        if webcam:
            return "usb", webcam, f"{missing}: the first USB webcam instead"
        if flag == "usb":
            return "usb", None, missing
        return "ribbon", None, f"{missing}, nor any USB webcam: the Pi's own camera instead"
    if chosen == "ribbon" and flag is None:
        return "ribbon", None, "the Pi's own camera, chosen in the console's menu"
    webcam = find_usb()
    if webcam:
        return "usb", webcam, "--camera=usb" if flag == "usb" else "the first USB webcam"
    if flag == "usb":
        return "usb", None, "--camera=usb"
    return "ribbon", None, "no USB webcam: the Pi's own camera"
