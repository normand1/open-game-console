#!/usr/bin/env python3
"""Makes the notes the strings play, as WAV files in pi/app/sounds/.

    uv run --with numpy dev/make_sounds.py

Each file is one plucked string, worked out from how a real one moves. A string held
at both ends and let go from a point a fifth of the way along rings at its own pitch
and at every whole multiple of it at once, each a little quieter than the one below
and each dying away sooner. That sum is what is written here.

There is one file an octave, A2 to A6. The screen (pi/app/strings.gd) plays the one
nearest a string's pitch, faster or slower to reach it, so a file is never played more
than half an octave from its own note. 22,050 samples a second, one channel.
"""
import wave
from pathlib import Path

import numpy as np

RATE = 22050
OUT = Path(__file__).resolve().parent.parent / "pi/app/sounds"
PLUCKED_AT = 0.2  # where along the string it is let go from
STIFF = 0.00008  # a stiff string's higher tones are a little sharp: this much, times the square of each
# Each note's pitch in Hz, and the seconds its lowest tone takes to fall to half.
NOTES = {110: 0.50, 220: 0.44, 440: 0.36, 880: 0.27, 1760: 0.19}


def pluck(pitch: float, half_life: float) -> np.ndarray:
    seconds = half_life * 8.5  # down to a four-hundredth of where it began
    time = np.arange(int(RATE * seconds)) / RATE
    sound = np.zeros_like(time)
    number = 1
    while True:
        tone = number * pitch * (1 + STIFF * number * number) ** 0.5
        if tone > 0.42 * RATE or number > 48:
            break
        # How much of this tone a string let go from PLUCKED_AT has in it, as it pulls
        # on what it is tied to.
        level = np.sin(number * np.pi * PLUCKED_AT) / number ** 1.15
        # The higher tones die first: a bright start that mellows.
        lasts = half_life / (1 + 0.045 * (number - 1) ** 2)
        sound += level * 0.5 ** (time / lasts) * np.sin(2 * np.pi * tone * time)
        number += 1
    # The finger leaving the string: a few milliseconds of hiss, kept low.
    rng = np.random.default_rng(int(pitch))
    hiss = rng.uniform(-1, 1, len(time)) * 0.5 ** (time / 0.004)
    hiss = np.convolve(hiss, np.ones(6) / 6, mode="same")
    sound += 0.25 * hiss
    sound *= np.minimum(time / 0.0015, 1.0)  # no click as it starts
    tail = int(RATE * 0.04)
    sound[-tail:] *= np.linspace(1, 0, tail)  # nor as it ends
    return sound / np.abs(sound).max() * 0.7


def loudest_tone(sound: np.ndarray) -> float:
    """The pitch with the most in it, in Hz: a check on the note written."""
    piece = sound[: RATE // 2] * np.hanning(RATE // 2)
    return float(np.abs(np.fft.rfft(piece, 8 * len(piece))).argmax() * RATE / (8 * len(piece)))


OUT.mkdir(parents=True, exist_ok=True)
for pitch, half_life in NOTES.items():
    sound = pluck(pitch, half_life)
    with wave.open(str(OUT / f"pluck_{pitch}.wav"), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes((sound * 32767).astype("<i2").tobytes())
    print(f"pluck_{pitch}.wav  {len(sound) / RATE:.1f} s  loudest tone {loudest_tone(sound):.1f} Hz")
