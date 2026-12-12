#!/usr/bin/env python3
"""Frames the console put on the TV each second, counted from the kernel's page-flip
events (drm_vblank_event_delivered): what the screen showed, whatever drew it. Run as
root:  sudo python3 frames.py SECONDS [LABEL]"""
import collections
import re
import sys
import time

T = "/sys/kernel/tracing"
EVENT = f"{T}/events/drm/drm_vblank_event_delivered/enable"


def put(path: str, text: str) -> None:
    with open(path, "w") as f:
        f.write(text)


seconds = float(sys.argv[1])
label = " ".join(sys.argv[2:])
put(EVENT, "0")
put(f"{T}/trace", "")
put(EVENT, "1")
time.sleep(seconds)
put(EVENT, "0")
with open(f"{T}/trace") as f:
    text = f.read()
put(f"{T}/trace", "")
stamps = collections.defaultdict(list)
for m in re.finditer(r"\s(\d+\.\d+): drm_vblank_event_delivered: .*?crtc=(\d+)", text):
    stamps[m.group(2)].append(float(m.group(1)))
if not stamps:
    print(f"{label}: no frames in {seconds:.0f} s")
    sys.exit(1)
crtc, times = max(stamps.items(), key=lambda kv: len(kv[1]))
start = times[0]
per = collections.Counter(int(t - start) for t in times)
whole = [per.get(s, 0) for s in range(int(times[-1] - start))]  # full seconds only
gaps = sorted(b - a for a, b in zip(times, times[1:]))
long = sum(1 for g in gaps if g > 1 / 40)
print(f"{label}: {len(times) / (times[-1] - start):.1f} frames a second over {times[-1] - start:.1f} s "
      f"(each second: lowest {min(whole) if whole else '-'}, highest {max(whole) if whole else '-'}); "
      f"frames held over 25 ms: {long}; longest {gaps[-1] * 1000:.0f} ms" if gaps else f"{label}: one frame")
print("  per second:", " ".join(str(n) for n in whole))
