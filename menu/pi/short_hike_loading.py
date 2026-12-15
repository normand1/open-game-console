"""Show a brief, non-interactive loading cue while Unity initializes Vulkan."""
from pathlib import Path
import time

from PIL import Image, ImageDraw, ImageFont
from Xlib import X, display
from Xlib.ext import shape


def intro_ready(log, since):
    try:
        if log.stat().st_mtime < since:
            return False
        with log.open("rb") as stream:
            head = stream.read(65536)
        return b"Unloading 6 Unused Serialized files" in head or b"Native Crash" in head
    except OSError:
        return False


def show():
    since = time.time() - 1
    start = time.monotonic()
    home = Path.home()
    log = home / ".config/unity3d/adamgryu/A Short Hike/Player.log"
    face = home / "console/launcher/fonts/Jersey25-Regular.ttf"
    if not face.is_file():
        return
    d = display.Display()
    try:
        s = d.screen()
        if s.root_depth != 24 or not d.has_extension("SHAPE"):
            return
        unit = max(1, min(s.width_in_pixels // 640, s.height_in_pixels // 360, 4))
        w, h = 240 * unit, 52 * unit
        win = s.root.create_window((s.width_in_pixels - w) // 2, (s.height_in_pixels - h) // 2,
                                   w, h, 0, s.root_depth, X.InputOutput, X.CopyFromParent,
                                   background_pixel=0, override_redirect=True)
        win.set_wm_name("Loading A Short Hike")
        win.shape_rectangles(shape.SO.Set, shape.SK.Input, X.Unsorted, 0, 0, [])
        font = ImageFont.truetype(str(face), 24 * unit)
        panel = Image.new("RGB", (w, h), "black")
        draw = ImageDraw.Draw(panel)
        draw.text((w // 2, unit * 17), "Loading A Short Hike", font=font,
                  fill="#f5efe2", anchor="mm")
        bg = win.create_pixmap(w, h, s.root_depth)
        gc = bg.create_gc()
        raw = panel.tobytes("raw", "BGRX")
        for y in range(0, h, 48):
            height = min(48, h-y)
            bg.put_image(gc, 0, y, w, height, X.ZPixmap, s.root_depth, 0,
                         raw[y*w*4:(y+height)*w*4])
        win.change_attributes(background_pixmap=bg)
        win.map()
        step = 0
        end = start + 19
        while time.monotonic() < end:
            if intro_ready(log, since):
                end = min(end, time.monotonic() + 1)
            win.configure(stack_mode=X.Above)
            for i in range(3):
                gc.change(foreground=0xf2796b if step % 3 == i else 0x34bdb5)
                win.fill_rectangle(gc, w // 2 + (i * 11 - 14) * unit, unit * 36, unit * 6, unit * 6)
            d.flush()
            time.sleep(.25)
            step += 1
    finally:
        d.close()


if __name__ == "__main__":
    show()
