#!/usr/bin/env python3
"""Pictures put on the screen each second by a console whose screen is an X server's
(an Orange Pi 4 Pro), counted from the X server's damage reports for the whole screen:
each time a program changed what the screen shows, whatever drew it. Changes nothing in
the game. frames.py counts the kernel's page flips, for a console that draws through
cage; that board's kernel has no tracing to count them with.

    python3 xframes.py SECONDS [LABEL]         DISPLAY, else :0. Needs python3-xlib.
    python3 xframes.py --raw SECONDS [LABEL]   also prints the first reports, as they came

Nothing holds these to the screen's 60 a second: a program that does not wait for the
screen is counted for every picture it sends, shown whole or not. Reports that come
within a millisecond of each other are one picture, drawn in several steps.
"""
import collections
import os
import select
import sys
import time

from Xlib import display
from Xlib.ext import damage

MORE = 0x80          # in a report's level: another rectangle of the same change follows
TOGETHER = 0.001     # seconds: reports this close are steps of one picture

args = sys.argv[1:]
raw = "--raw" in args
args = [a for a in args if a != "--raw"]
if not args:
    print(__doc__)
    sys.exit(2)
seconds = float(args[0])
label = " ".join(args[1:])

d = display.Display(os.environ.get("DISPLAY") or ":0")
if not d.has_extension("DAMAGE"):
    print("the X server has no DAMAGE extension")
    sys.exit(1)
d.damage_query_version()
screen = d.screen()
root = screen.root
root.damage_create(damage.DamageReportRawRectangles)
d.sync()
notify = d.extension_event.DamageNotify

times: list[float] = []      # when each picture began to arrive
areas: list[int] = []        # the pixels its reports named, added up
first: list[str] = []
began = time.monotonic()
end = began + seconds
while True:
    left = end - time.monotonic()
    if left <= 0:
        break
    if not d.pending_events() and not select.select([d.fileno()], [], [], left)[0]:
        continue
    now = time.monotonic()
    for _ in range(d.pending_events()):
        event = d.next_event()
        if event.type != notify:
            continue
        area = event.area.width * event.area.height
        if raw and len(first) < 40:
            first.append(f"  {now - began:8.4f} s  {event.area.width}x{event.area.height}+{event.area.x}+{event.area.y}"
                         f"{'  more' if event.level & MORE else ''}")
        if times and now - times[-1] < TOGETHER:
            areas[-1] += area
        else:
            times.append(now)
            areas.append(area)
d.close()

if raw:
    print("\n".join(first))
if len(times) < 2:
    print(f"{label}: {len(times)} pictures in {seconds:.0f} s")
    sys.exit(1)
start = times[0]
span = times[-1] - start
per = collections.Counter(int(t - start) for t in times)
whole = [per.get(s, 0) for s in range(int(span))]  # full seconds only
gaps = sorted(b - a for a, b in zip(times, times[1:]))
held = sum(1 for g in gaps if g > 1 / 40)
full = screen.width_in_pixels * screen.height_in_pixels
most = collections.Counter(areas).most_common(1)[0]
print(f"{label}: {(len(times) - 1) / span:.1f} pictures a second over {span:.1f} s "
      f"(each second: lowest {min(whole) if whole else '-'}, highest {max(whole) if whole else '-'}); "
      f"held over 25 ms: {held}; longest {gaps[-1] * 1000:.0f} ms; "
      f"{100 * most[1] // len(areas)}% of them changed {100 * most[0] // full}% of the screen")
print("  per second:", " ".join(str(n) for n in whole))
