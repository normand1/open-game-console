#!/usr/bin/env python3
"""Makes every sound the intro plays, and the menu's blips, as WAV files in
pi/launcher/sounds/.

    python3 art/make_sounds.py        (from the menu/ folder; needs numpy)

Nothing is recorded: footsteps, gusts, creaks and the start-up chime are all built
here from sine, square and triangle waves and filtered noise, shaped by how loud they
are over time. 22,050 samples a second, one channel. When each one plays is set in
pi/launcher/opening.gd (the run) and launcher.gd (the logo).
"""
import wave
from pathlib import Path

import numpy as np

RATE = 22050
OUT = Path(__file__).resolve().parent.parent / "pi/launcher/sounds"
rng = np.random.default_rng(11)

NOTES = {}
for octave in range(2, 9):
    for step, name in enumerate(("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")):
        NOTES[f"{name}{octave}"] = 440.0 * 2 ** ((step - 9) / 12 + octave - 4)


# ------------------------------------------------------------------------ building blocks

def length(seconds: float) -> int:
    return int(RATE * seconds)


def tone(shape: str, pitch, seconds: float, duty: float = 0.5) -> np.ndarray:
    """A wave of `shape`. `pitch` is Hz, or (from, to) for a slide between two."""
    count = length(seconds)
    hertz = np.geomspace(pitch[0], pitch[1], count) if isinstance(pitch, tuple) else np.full(count, float(pitch))
    turn = np.cumsum(hertz) / RATE % 1.0
    if shape == "square":
        return np.where(turn < duty, 1.0, -1.0) - (2 * duty - 1)
    if shape == "triangle":
        return 4 * np.abs(turn - 0.5) - 1
    return np.sin(2 * np.pi * turn)


def noise(seconds: float, hold: int = 1) -> np.ndarray:
    """Hiss. A `hold` above 1 keeps each value that many samples: lower and grittier."""
    count = length(seconds)
    return np.repeat(rng.uniform(-1, 1, count // hold + 1), hold)[:count]


def lumpy(seconds: float, lump: float, hold: int = 1) -> np.ndarray:
    """Hiss that comes and goes in lumps `lump` seconds long: grit, rustling, crunch."""
    count = length(seconds)
    each = max(1, length(lump))
    level = np.repeat(rng.uniform(0.0, 1.0, count // each + 1) ** 2, each)[:count]
    return noise(seconds, hold) * level


def fade(sound: np.ndarray, attack: float = 0.002, half_life: float = 0.05) -> np.ndarray:
    """A quick rise, then dying away: halved every `half_life` seconds."""
    time = np.arange(len(sound)) / RATE
    return sound * np.minimum(time / max(attack, 1e-4), 1.0) * 0.5 ** (time / half_life)


def swell(sound: np.ndarray, peak: float, power: float = 2.0) -> np.ndarray:
    """Rising to full at `peak` seconds, then dying away to nothing at the end."""
    time = np.arange(len(sound)) / RATE
    end = len(sound) / RATE
    rise = (np.minimum(time / peak, 1.0)) ** power
    fall = np.clip((end - time) / max(end - peak, 1e-4), 0.0, 1.0) ** 1.5
    return sound * np.where(time < peak, rise, fall)


def low(sound: np.ndarray, cutoff) -> np.ndarray:
    """Low-pass. `cutoff` is Hz, or an array of Hz, one a sample, for a sweep."""
    cutoffs = np.broadcast_to(np.asarray(cutoff, dtype=float), sound.shape)
    share = 1 - np.exp(-2 * np.pi * cutoffs / RATE)
    out = np.empty_like(sound)
    level = 0.0
    for i in range(len(sound)):
        level += share[i] * (sound[i] - level)
        out[i] = level
    return out


def band(sound: np.ndarray, bottom, top) -> np.ndarray:
    return low(sound, top) - low(sound, bottom)


def high(sound: np.ndarray, cutoff: float) -> np.ndarray:
    return sound - low(sound, cutoff)


def ring(pitches: list, seconds: float, half_lives: list, levels: list) -> np.ndarray:
    """A struck piece of metal or glass: sine partials, each dying at its own rate."""
    return layer(*(fade(tone("sine", p, seconds), 0.001, h) * v for p, h, v in zip(pitches, half_lives, levels)))


def layer(*parts: np.ndarray) -> np.ndarray:
    out = np.zeros(max(len(part) for part in parts))
    for part in parts:
        out[:len(part)] += part
    return out


def at(seconds: float, sound: np.ndarray) -> np.ndarray:
    return np.concatenate([np.zeros(length(seconds)), sound])


def echo(sound: np.ndarray, delay: float, keep: float, times: int = 3) -> np.ndarray:
    """The same sound coming back off far walls, quieter each time."""
    return layer(*(at(delay * i, sound * keep ** i) for i in range(times + 1)))


def thump(top: float, bottom: float, seconds: float, half_life: float) -> np.ndarray:
    """Something heavy landing: a sine falling in pitch."""
    return fade(tone("sine", (top, bottom), seconds), 0.002, half_life)


def notes(shape: str, names: list, each: float, half_life: float, duty: float = 0.5, last: float = 0.0) -> np.ndarray:
    parts = []
    for i, name in enumerate(names):
        seconds = each + (last if i == len(names) - 1 else 0.0)
        parts.append(fade(tone(shape, NOTES[name], seconds, duty), half_life=half_life))
    return np.concatenate(parts)


def save(name: str, sound: np.ndarray, peak: float = 0.8) -> None:
    sound = sound / max(np.abs(sound).max(), 1e-9) * peak
    tail = min(len(sound), length(0.006))  # no click at the very end
    sound[-tail:] *= np.linspace(1, 0, tail)
    with wave.open(str(OUT / f"{name}.wav"), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes((sound * 32767).astype("<i2").tobytes())


# ------------------------------------------------------------------------------- sounds

def footsteps() -> None:
    """One step on each world's ground. The intro plays them at slightly different
    pitches, so a run is not one sound over and over."""
    click = fade(noise(0.012), 0.0005, 0.002)
    # The castle's drawbridge: hollow planks.
    save("step_wood", layer(thump(150, 85, 0.14, 0.025), fade(band(noise(0.1), 250, 900), 0.001, 0.02) * 0.5,
                            click * 0.4), peak=0.7)
    # Sand: a soft crunch, little weight.
    save("step_sand", layer(fade(band(lumpy(0.16, 0.004), 1500, 6000), 0.012, 0.035),
                            thump(110, 70, 0.07, 0.02) * 0.35), peak=0.6)
    # Temple stone, ringing off the walls.
    stone = layer(click, thump(260, 140, 0.07, 0.012) * 0.6, fade(low(noise(0.09, hold=2), 3000), 0.001, 0.015) * 0.5)
    save("step_stone", echo(stone, 0.075, 0.3), peak=0.65)
    # Jungle floor: leaves.
    save("step_leaves", layer(fade(band(lumpy(0.18, 0.002), 2000, 7000), 0.015, 0.05),
                              thump(120, 75, 0.07, 0.02) * 0.4), peak=0.6)
    # Night forest: wet mud.
    save("step_mud", layer(fade(low(noise(0.16, hold=2), 650), 0.004, 0.04) * 1.2, thump(100, 55, 0.12, 0.03) * 0.7,
                           at(0.05, fade(tone("sine", (280, 520), 0.05), 0.005, 0.02) * 0.15)), peak=0.65)
    # The manor's floorboards, in a long hall.
    floor = layer(thump(200, 125, 0.1, 0.02), click * 0.5, fade(band(noise(0.08), 400, 1400), 0.001, 0.015) * 0.4)
    save("step_floor", echo(floor, 0.06, 0.22, 2), peak=0.65)
    # The ship's metal grating.
    save("step_metal", layer(click, ring([480, 1250, 2050, 3100], 0.25, [0.04, 0.03, 0.02, 0.012], [0.5, 0.3, 0.2, 0.1]),
                             thump(140, 90, 0.06, 0.015) * 0.5), peak=0.6)
    # Alien rock: grit.
    save("step_rock", layer(fade(low(lumpy(0.14, 0.003, hold=2), 2500), 0.002, 0.03),
                            thump(120, 60, 0.1, 0.025) * 0.6), peak=0.65)


def dives() -> None:
    """Out of the black, and through each far point into the next world: air rushing,
    rising, then the arrival."""
    seconds = 0.5
    rise = np.minimum(np.arange(length(seconds)) / length(0.3), 1.0)
    air = low(noise(seconds), 300 + 5500 * rise ** 2)
    air = air * np.where(rise < 1.0, rise ** 2, 0.5 ** ((np.arange(length(seconds)) - length(0.3)) / length(0.04)))
    warp = low(tone("square", (140, 1300), 0.3, duty=0.25), 2500) * np.linspace(0.0, 1.0, length(0.3)) * 0.18
    save("dive", layer(air * 1.4, warp, at(0.28, thump(95, 45, 0.2, 0.05) * 0.8)), peak=0.75)
    # The first: from nothing, so a deeper arrival.
    save("open", layer(air * 1.2, warp * 0.8, at(0.28, thump(75, 32, 0.45, 0.12) * 1.2),
                       at(0.28, fade(low(noise(0.4, hold=3), 400), 0.002, 0.1) * 0.5)), peak=0.8)


def worlds() -> None:
    """What happens in each world, besides running."""
    # The castle: the portcullis chains rattle overhead, then it slams down behind.
    rattle = np.zeros(length(0.6))
    for _ in range(9):
        start = length(rng.uniform(0.0, 0.3))
        clink = ring(list(rng.uniform(1800, 4200, 3)), 0.12, [0.012, 0.01, 0.008], [0.5, 0.35, 0.25])
        rattle[start:start + len(clink)] += clink[:len(rattle) - start]
    slam = layer(fade(low(noise(0.3), 3000), 0.001, 0.03), thump(80, 38, 0.5, 0.12) * 1.3,
                 ring([310, 760, 1190], 0.6, [0.15, 0.09, 0.05], [0.4, 0.25, 0.15]))
    save("gate", layer(rattle * 0.6, at(0.36, slam)), peak=0.8)

    # The desert: a gust of the sandstorm, with a whistle in it.
    seconds = 1.0
    shape = np.sin(np.pi * np.arange(length(seconds)) / length(seconds))
    gust = low(noise(seconds), 500 + 2500 * shape) * shape ** 1.5
    whistle = tone("sine", 950, seconds) * (1 + 0.04 * np.sin(np.arange(length(seconds)) / RATE * 2 * np.pi * 5))
    save("gust", layer(gust, whistle * shape ** 3 * 0.06, band(lumpy(seconds, 0.003), 3000, 8000) * shape * 0.35), peak=0.7)

    # The temple: a hand scraping over the pillar, then the body swinging over it.
    scrape = fade(low(lumpy(0.18, 0.004, hold=2), 1600), 0.01, 0.06)
    swish = band(noise(0.25), 400, np.geomspace(4000, 900, length(0.25))) * np.sin(np.pi * np.linspace(0, 1, length(0.25))) ** 2
    save("vault", echo(layer(scrape, at(0.14, swish * 1.3)), 0.09, 0.25, 2), peak=0.7)

    # The jungle: vines dragged aside, and a bird calling.
    rustle = band(lumpy(0.5, 0.002), 1500, 7000) * np.sin(np.pi * np.linspace(0, 1, length(0.5))) ** 0.7
    chirp = fade(tone("sine", (2600, 3900), 0.06), 0.004, 0.03)
    call = layer(*(at(i * 0.09, chirp * (1.0 - 0.15 * i)) for i in range(3)))
    save("vines", layer(rustle, at(0.22, call * 0.5), at(0.6, call * 0.35)), peak=0.7)

    # The forest at night: the fallen trunk creaks overhead; an owl.
    creak = creaking(0.35, (35, 70))
    hoot = fade(tone("sine", (400, 370), 0.28), 0.06, 0.12) * (1 + 0.2 * tone("sine", 6, 0.28))
    owl = layer(hoot, at(0.38, fade(tone("sine", (370, 330), 0.4), 0.06, 0.15)))
    save("hoot", layer(creak * 0.6, at(0.15, low(owl, 1200) * 0.7)), peak=0.7)

    # The manor: the door, pushed open on old hinges.
    save("creak", layer(creaking(0.7, (40, 120, 55)), fade(low(noise(0.7, hold=3), 300), 0.1, 0.3) * 0.2), peak=0.7)

    # The ship: the bulkhead hissing shut, sparks, an alarm, then it closes.
    hiss = high(noise(0.7), 2500) * swell(np.ones(length(0.7)), 0.03, 1.0)
    sparks = np.zeros(length(0.7))
    for _ in range(14):
        start = length(rng.uniform(0.0, 0.5))
        spark = fade(high(noise(0.02), 3000), 0.0005, 0.004)
        sparks[start:start + len(spark)] += spark
    alarm = np.concatenate([fade(tone("square", 880, 0.12, 0.25), 0.002, 0.2), np.zeros(length(0.06))] * 2)
    clunk = layer(thump(110, 50, 0.25, 0.05), ring([220, 540], 0.3, [0.06, 0.04], [0.4, 0.25]))
    save("hiss", layer(hiss * 0.6, sparks * 0.8, alarm * 0.25, at(0.5, clunk)), peak=0.75)


def creaking(seconds: float, rates: tuple) -> np.ndarray:
    """Wood or a hinge creaking: catching and slipping, a little faster or slower,
    each catch a short ringing knock."""
    count = length(seconds)
    rate = np.interp(np.linspace(0, 1, count), np.linspace(0, 1, len(rates)), rates)
    rate *= 1 + 0.15 * low(rng.uniform(-1, 1, count), 8) * 20
    catches = np.diff(np.floor(np.cumsum(rate) / RATE), prepend=0.0) > 0
    out = np.zeros(count)
    knock = fade(band(noise(0.02), 500, 1800), 0.0005, 0.004)
    for start in np.nonzero(catches)[0]:
        out[start:start + len(knock)] += knock[:count - start] * rng.uniform(0.6, 1.0)
    return out * np.sin(np.pi * np.linspace(0, 1, count)) ** 0.5


def ending() -> None:
    """The leap, the landing, the box rising and its chime."""
    rise = np.linspace(0, 1, length(0.45))
    save("leap", band(noise(0.45), 300, 600 + 2500 * rise) * np.sin(np.pi * rise) ** 1.5, peak=0.55)
    pebbles = np.zeros(length(0.7))
    for _ in range(12):
        start = length(rng.uniform(0.05, 0.6))
        pebble = fade(band(noise(0.015), 1200, 4000), 0.0005, 0.005) * rng.uniform(0.3, 1.0)
        pebbles[start:start + len(pebble)] += pebble
    save("land", layer(thump(85, 38, 0.35, 0.07) * 1.3, fade(low(lumpy(0.25, 0.003, hold=2), 2200), 0.002, 0.05),
                       pebbles * 0.5), peak=0.8)

    # The ground giving as the box comes up through it.
    seconds = 0.9
    time = np.arange(length(seconds)) / RATE
    shape = np.minimum(time / 0.6, 1.0) ** 1.5 * np.clip((seconds - time) / 0.3, 0, 1)
    grind = low(lumpy(seconds, 0.01, hold=3), 900)
    save("rumble", layer(low(noise(seconds, hold=4), 220) * 1.6, tone("sine", 44, seconds) * 0.5, grind * 0.6) * shape,
         peak=0.8)

    # The console's start-up chime: a rising arpeggio, then the chord it lands on.
    arpeggio = layer(notes("square", ["G4", "C5", "E5", "G5", "C6"], 0.055, 0.07, duty=0.25, last=0.15),
                     notes("triangle", ["G4", "C5", "E5", "G5", "C6"], 0.055, 0.09, last=0.15) * 0.6)
    chord = layer(*(fade(tone("triangle", NOTES[n], 1.6), 0.01, 0.45) * v
                    for n, v in (("C4", 0.9), ("G4", 0.6), ("E5", 0.5), ("C6", 0.35))),
                  fade(tone("square", NOTES["C6"], 1.4, 0.125), 0.01, 0.3) * 0.15)
    sparkle = layer(*(at(0.05 * i, fade(tone("triangle", NOTES[n], 0.4), 0.002, 0.08) * 0.25)
                      for i, n in enumerate(["E7", "G7", "C8", "G7"])))
    save("chime", layer(arpeggio, at(0.27, chord), at(0.3, sparkle)), peak=0.7)


def logo() -> None:
    """The console's name being typed, the button, the panel flooding into the menu."""
    save("type", fade(tone("square", NOTES["C6"], 0.04, 0.125), 0.001, 0.015), peak=0.45)
    save("press", layer(fade(noise(0.006), 0.0005, 0.0015) * 0.6,
                        np.concatenate([fade(tone("square", NOTES["E5"], 0.04, 0.25), 0.001, 0.05),
                                        fade(tone("square", NOTES["B5"], 0.09, 0.25), 0.001, 0.05)])), peak=0.5)
    sweep = np.linspace(0, 1, length(0.7))
    flood = layer(low(noise(0.7), 300 + 3500 * sweep ** 2) * sweep ** 1.5,
                  low(tone("square", (180, 720), 0.7, 0.25), 2000) * sweep * 0.2)
    flood[-length(0.05):] *= np.linspace(1, 0, length(0.05))
    save("flood", flood, peak=0.55)
    save("menu", layer(*(fade(tone("triangle", NOTES[n], 0.6), 0.004, 0.15) for n in ("C5", "E5", "G5")),
                       fade(tone("square", NOTES["C6"], 0.4, 0.125), 0.004, 0.08) * 0.2), peak=0.45)


def blips() -> None:
    """The menu's own: a step when the choice moves, a rise for OK, a fall for Back.
    Short and quiet, so a held arrow does not wear on anyone (launcher.gd plays them)."""
    save("move", fade(tone("square", NOTES["A5"], 0.03, 0.25), 0.001, 0.012), peak=0.3)
    save("ok", np.concatenate([fade(tone("square", NOTES["E5"], 0.035, 0.25), 0.001, 0.02),
                               fade(tone("square", NOTES["A5"], 0.06, 0.25), 0.001, 0.03)]), peak=0.35)
    save("back", np.concatenate([fade(tone("square", NOTES["A5"], 0.035, 0.25), 0.001, 0.02),
                                 fade(tone("square", NOTES["E5"], 0.06, 0.25), 0.001, 0.03)]), peak=0.35)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.wav"):
        old.unlink()
    footsteps()
    dives()
    worlds()
    ending()
    logo()
    blips()
    print("wrote", len(list(OUT.glob("*.wav"))), "sounds")


if __name__ == "__main__":
    main()
