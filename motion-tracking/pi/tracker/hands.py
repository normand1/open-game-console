"""Finds hands in a camera picture and follows them from one frame to the next.

Two of MediaPipe's models do the looking (models/, Apache 2.0):

    palm_detection_lite   searches a square of the picture for palms. Slow (50 to
                          60 ms on a Pi 4), so it runs on its own thread, and only
                          while there is room for another hand. It sees its square at
                          192 pixels, where a hand across the room is too small to
                          find, so searches of the whole picture take turns with
                          searches of each part of it at twice the size.
    hand_landmark_lite    given a square around one hand, places 21 points on it and
                          says how sure it is that a hand is there. 25 ms on a Pi 4.

A hand found by the first is then followed by the second alone: the points from one
frame give the square to look in on the next. This is how MediaPipe's own hand tracking
works, and the numbers below that shape the squares are the ones its graphs use.

MediaPipe looks next where the hand just was, which loses a hand that is thrown out in
a punch: between two looks it has left its square. So here the square is moved on by
the hand's speed, a wider one is tried if that misses, and a hand that still cannot be
seen is looked for again for a moment before it is given up (HandTracker._find_again).

Positions are in pixels of the picture, x to the right and y down.
"""
from __future__ import annotations

import math
import os
import threading
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from ai_edge_litert.interpreter import Interpreter
from PIL import Image

MODELS = Path(__file__).resolve().parent / "models"

PALM_INPUT = 192  # the palm model's square picture, in pixels
HAND_INPUT = 224  # the hand model's
PALM_SCORE = 0.5  # how sure the palm model must be
HAND_SCORE = 0.5  # how sure the hand model must be to take up a hand, and to keep it
SAME_PALM = 0.3  # palms that overlap this much are one palm
SAME_HAND = 0.5  # squares that overlap this much are around one hand
SAME_MIDDLE = 0.3  # and so are squares whose middles are this near, as a share of the larger
SEARCH_EVERY = 0.5  # seconds between palm searches while a hand is being followed
ADRIFT = 0.45  # seconds a hand that has slipped out of sight is still looked for
TOP_SPEED = 4000.0  # pixels a second: no hand is taken to move faster
ZOOM = 2  # the closer searches look at squares this many times smaller than the picture
BOX_MARGIN = 0.1  # the box stands this far off the outermost points, as a share of its size

WRIST, INDEX, MIDDLE, RING = 0, 5, 9, 13
# The wrist and the two lowest joints of each finger: they move less than fingertips,
# so the square built on them is steadier.
STEADY_POINTS = [0, 1, 2, 3, 5, 6, 9, 10, 13, 14, 17, 18]


# A webcam's picture is in the narrow range television uses: brightness from 16 to 235,
# colour from 16 to 240. These stretch each to the full 0 to 255 the models were taught on.
_STEPS = np.arange(256, dtype=np.float32)
FULL_BRIGHT = np.clip((_STEPS - 16) * 255 / 219, 0, 255).round().astype(np.uint8).tolist()
FULL_COLOUR = np.clip((_STEPS - 128) * 255 / 224 + 128, 0, 255).round().astype(np.uint8).tolist()


class Picture:
    """One camera frame in YUV 4:2:0: brightness at full size, two colour planes at half.

    `narrow` says the frame is in television's range. It is stretched only where a
    piece of it is used (a square for a model, the small picture a game asks for):
    stretching every whole frame took 3 ms on the Pi, which the tracker cannot spare.
    """

    def __init__(self, data, width: int, height: int, narrow: bool = False) -> None:
        self.width = width
        self.height = height
        self.narrow = narrow
        self._data = data
        view = memoryview(data)
        n = width * height
        half = (width // 2, height // 2)
        self.y = Image.frombuffer("L", (width, height), view[:n], "raw", "L", 0, 1)
        self.u = Image.frombuffer("L", half, view[n:n + n // 4], "raw", "L", 0, 1)
        self.v = Image.frombuffer("L", half, view[n + n // 4:n + n // 2], "raw", "L", 0, 1)

    def copy(self) -> Picture:
        """This picture in memory of its own, for when the camera reuses the frame's."""
        return Picture(bytes(self._data), self.width, self.height, self.narrow)

    def full(self, bright: Image.Image, blue: Image.Image, red: Image.Image) -> tuple:
        """Planes cut from this picture, in the full range."""
        if not self.narrow:
            return bright, blue, red
        return bright.point(FULL_BRIGHT), blue.point(FULL_COLOUR), red.point(FULL_COLOUR)

    def whole(self) -> bytes:
        """This picture's bytes, in the full range."""
        if not self.narrow:
            return self._data
        return b"".join(plane.tobytes() for plane in self.full(self.y, self.u, self.v))

    def shrunk(self, width: int, height: int) -> bytes:
        """This picture at a smaller size and in the full range, as bytes laid out like a frame."""
        half = (width // 2, height // 2)
        small = (plane.resize(size, Image.BILINEAR)
                 for plane, size in ((self.y, (width, height)), (self.u, half), (self.v, half)))
        return b"".join(plane.tobytes() for plane in self.full(*small))


def _for_model(y: Image.Image, u: Image.Image, v: Image.Image) -> np.ndarray:
    """Three planes of one size, as the 0-to-1 RGB picture both models take."""
    rgb = Image.merge("YCbCr", (y, u, v)).convert("RGB")
    return np.multiply(np.asarray(rgb)[None], np.float32(1 / 255), dtype=np.float32)


@dataclass
class Square:
    """Where to look for one hand: a square, turned so the fingers point up in it."""

    x: float  # centre
    y: float
    size: float
    turn: float  # radians, clockwise on screen

    def same_hand(self, other: Square) -> bool:
        """Whether both squares are around one hand.

        They are if they mostly overlap (shared area over total area, taking both as
        upright). A search that saw only part of a hand gives a much smaller square on
        the same spot, which overlaps little, so nearly shared middles count too.
        """
        if math.hypot(self.x - other.x, self.y - other.y) < SAME_MIDDLE * max(self.size, other.size):
            return True
        a, b = self.size / 2, other.size / 2
        w = min(self.x + a, other.x + b) - max(self.x - a, other.x - b)
        h = min(self.y + a, other.y + b) - max(self.y - a, other.y - b)
        return w > 0 and h > 0 and w * h / (self.size ** 2 + other.size ** 2 - w * h) > SAME_HAND


def _turn_of(wrist_x: float, wrist_y: float, knuckle_x: float, knuckle_y: float) -> float:
    """How far a hand is turned from fingers-up, between -pi and pi."""
    turn = math.pi / 2 - math.atan2(-(knuckle_y - wrist_y), knuckle_x - wrist_x)
    return turn - 2 * math.pi * math.floor((turn + math.pi) / (2 * math.pi))


def _square(x: float, y: float, w: float, h: float, turn: float,
            grow: float, toward_fingers: float) -> Square:
    """The square to look in, from a tight box: moved toward the fingers, then grown."""
    x += h * toward_fingers * math.sin(turn)
    y -= h * toward_fingers * math.cos(turn)
    return Square(x, y, max(w, h) * grow, turn)


def _square_from_palm(palm: np.ndarray) -> Square:
    """`palm` is a box (centre x, centre y, w, h) followed by seven points."""
    x, y, w, h = palm[:4]
    points = palm[4:].reshape(7, 2)
    turn = _turn_of(*points[0], *points[2])  # wrist, middle knuckle
    return _square(x, y, w, h, turn, grow=2.6, toward_fingers=0.5)


def _square_from_points(points: np.ndarray) -> Square:
    """The square for the next frame, from the 21 points found on this one."""
    knuckle = ((points[INDEX] + points[RING]) / 2 + points[MIDDLE]) / 2
    turn = _turn_of(*points[WRIST], *knuckle)
    cos, sin = math.cos(turn), math.sin(turn)
    steady = points[STEADY_POINTS]
    middle = (steady.min(axis=0) + steady.max(axis=0)) / 2
    # Measure the hand along its own axes, not the picture's.
    offset = steady - middle
    along = np.stack([offset[:, 0] * cos + offset[:, 1] * sin,
                      -offset[:, 0] * sin + offset[:, 1] * cos], axis=1)
    low, high = along.min(axis=0), along.max(axis=0)
    cx, cy = (low + high) / 2
    w, h = high - low
    x = cx * cos - cy * sin + middle[0]
    y = cx * sin + cy * cos + middle[1]
    return _square(x, y, w, h, turn, grow=2.0, toward_fingers=0.1)


def _palm_anchors() -> np.ndarray:
    """The 2016 places the palm model measures from, as centres in 0 to 1."""
    rows = []
    for cells, per_cell in ((24, 2), (12, 6)):
        centres = (np.arange(cells) + 0.5) / cells
        xs, ys = np.meshgrid(centres, centres)
        rows.append(np.repeat(np.stack([xs.ravel(), ys.ravel()], axis=1), per_cell, axis=0))
    return np.concatenate(rows).astype(np.float32)


def _merge_overlapping(palms: np.ndarray, scores: np.ndarray) -> np.ndarray:
    """One palm for each group of overlapping guesses: their average, weighted by score."""
    corners = np.concatenate([palms[:, :2] - palms[:, 2:4] / 2,
                              palms[:, :2] + palms[:, 2:4] / 2], axis=1)
    area = palms[:, 2] * palms[:, 3]
    left = np.argsort(-scores)
    merged = []
    while left.size:
        best = left[0]
        w = np.minimum(corners[best, 2], corners[left, 2]) - np.maximum(corners[best, 0], corners[left, 0])
        h = np.minimum(corners[best, 3], corners[left, 3]) - np.maximum(corners[best, 1], corners[left, 1])
        shared = np.clip(w, 0, None) * np.clip(h, 0, None)
        same = shared / (area[best] + area[left] - shared) > SAME_PALM
        same[0] = True
        group = left[same]
        merged.append(np.average(palms[group], axis=0, weights=scores[group]))
        left = left[~same]
    return np.array(merged)


class PalmFinder(threading.Thread):
    """Searches pictures for palms, off the main thread."""

    def __init__(self, threads: int) -> None:
        super().__init__(daemon=True, name="palm-finder")
        self._threads = threads
        self._anchors = _palm_anchors()
        self._wake = threading.Condition()
        self._asked: tuple | None = None
        self._found: list[Square] = []
        self.busy = False
        self.start()

    def ask(self, picture: Picture, left: float, top: float, size: float) -> None:
        """Start a search of one square of the picture, which may hang over its edges.

        Does nothing while a search is under way.
        """
        if self.busy:
            return
        with self._wake:
            self.busy = True
            # A copy, since the search goes on after the camera has reused the frame.
            self._asked = (picture.copy(), left, top, size)
            self._wake.notify()

    def take(self) -> list[Square]:
        """The squares around palms found since the last call."""
        with self._wake:
            found, self._found = self._found, []
        return found

    def run(self) -> None:
        # Searching gives way to following: a hand already found must not stutter while
        # another is looked for. On Linux this lowers the priority of this thread alone,
        # and the model's own threads, started from here, take after it.
        try:
            os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 10)
        except (AttributeError, OSError):
            pass
        self._model = Interpreter(
            model_path=str(MODELS / "palm_detection_lite.tflite"), num_threads=self._threads)
        self._model.allocate_tensors()
        self._input = self._model.get_input_details()[0]["index"]
        outputs = self._model.get_output_details()
        self._boxes = next(o["index"] for o in outputs if o["shape"][-1] == 18)
        self._scores = next(o["index"] for o in outputs if o["shape"][-1] == 1)
        while True:
            with self._wake:
                while self._asked is None:
                    self._wake.wait()
                asked, self._asked = self._asked, None
            found = self._search(*asked)
            with self._wake:
                self._found = found
                self.busy = False

    def _search(self, picture: Picture, left: float, top: float, size: float) -> list[Square]:
        scale = PALM_INPUT / size
        # The part of the square that is inside the picture, in whole colour pixels.
        x0, y0 = max(2 * math.floor(left / 2), 0), max(2 * math.floor(top / 2), 0)
        x1 = min(2 * math.ceil((left + size) / 2), picture.width)
        y1 = min(2 * math.ceil((top + size) / 2), picture.height)
        shrunk = (round((x1 - x0) * scale), round((y1 - y0) * scale))
        at = (round((x0 - left) * scale), round((y0 - top) * scale))
        planes = []
        for plane, blank, step in ((picture.y, 0, 1), (picture.u, 128, 2), (picture.v, 128, 2)):
            part = (x0 // step, y0 // step, x1 // step, y1 // step)
            padded = Image.new("L", (PALM_INPUT, PALM_INPUT), blank)  # black where there is no picture
            padded.paste(plane.resize(shrunk, Image.BILINEAR, box=part), at)
            planes.append(padded)

        self._model.set_tensor(self._input, _for_model(*picture.full(*planes)))
        self._model.invoke()
        raw = self._model.get_tensor(self._boxes)[0]
        scores = 1 / (1 + np.exp(-np.clip(self._model.get_tensor(self._scores)[0, :, 0], -100, 100)))
        sure = scores > PALM_SCORE
        if not sure.any():
            return []
        # Each guess is a box (centre x, centre y, width, height) then seven points
        # (x, y), in model pixels, the places measured from the guess's own anchor.
        # Put them in pixels of the camera picture.
        places = np.ones(18, dtype=bool)
        places[2:4] = False  # width and height are sizes
        palms = raw[sure].copy()
        palms[:, places] += np.tile(self._anchors[sure] * PALM_INPUT, 9)[:, places]
        palms /= scale
        palms[:, places] += np.tile([left, top], 9)[places]
        return [_square_from_palm(palm) for palm in _merge_overlapping(palms, scores[sure])]


class Steadier:
    """Holds values still while they barely change and lets them go when they move.

    A one-euro filter (Casiez, Roussel and Vogel, 2012): the faster a value changes,
    the less it is smoothed, so a box neither shivers on a still hand nor trails a
    quick one.
    """

    def __init__(self, slowest: float = 1.5, quicken: float = 0.02) -> None:
        self._slowest = slowest  # cutoff in Hz for a value at rest
        self._quicken = quicken  # Hz of cutoff added per pixel a second of speed
        self._value: np.ndarray | None = None
        self._speed: np.ndarray | None = None
        self._time = 0.0

    @staticmethod
    def _share(cutoff, step: float):
        """How much of the new value to take, for a cutoff in Hz."""
        return 1 / (1 + 1 / (2 * math.pi * cutoff * step))

    def __call__(self, value: np.ndarray, time: float) -> np.ndarray:
        if self._value is None:
            self._value, self._speed, self._time = value, np.zeros_like(value), time
            return value
        step = max(time - self._time, 1e-3)
        self._time = time
        share = self._share(1.0, step)
        self._speed = share * (value - self._value) / step + (1 - share) * self._speed
        share = self._share(self._slowest + self._quicken * np.abs(self._speed), step)
        self._value = share * value + (1 - share) * self._value
        return self._value


@dataclass
class Hand:
    """One hand being followed."""

    id: int  # stays the same for as long as the hand is followed
    square: Square  # where to look for it next
    points: np.ndarray  # 21 points, (x, y) in picture pixels
    score: float  # 0 to 1, how sure the model is that this is a hand
    right: float  # 0 to 1, how sure that it is a right hand, in a mirrored picture
    box: np.ndarray = field(default_factory=lambda: np.zeros(4))  # left, top, right, bottom
    speed: np.ndarray = field(default_factory=lambda: np.zeros(2))  # pixels a second
    seen: float = -math.inf  # when it was last found
    _steady: Steadier = field(default_factory=Steadier, repr=False)

    def place(self, points: np.ndarray, score: float, right: float, time: float) -> None:
        """Take these points, found at `time`, as where the hand now is."""
        square = _square_from_points(points)
        gap = time - self.seen
        if 0 < gap < ADRIFT:
            moved = np.array([square.x - self.square.x, square.y - self.square.y]) / gap
            speed = 0.7 * moved + 0.3 * self.speed
            fast = float(np.hypot(*speed))
            self.speed = speed * min(1.0, TOP_SPEED / max(fast, 1e-6))
        else:
            self.speed = np.zeros(2)
        if gap > 0.15:
            self._steady = Steadier()  # found again after a gap: the box goes straight there
        self.seen = time
        self.points, self.score, self.right = points, score, right
        self.square = square
        low, high = points.min(axis=0), points.max(axis=0)
        margin = BOX_MARGIN * (high - low).max()
        self.box = self._steady(np.concatenate([low - margin, high + margin]), time)


class HandTracker:
    """Call update() with each camera frame; it returns the hands in it."""

    def __init__(self, max_hands: int = 2, threads: int = 3, palm_threads: int = 2) -> None:
        self.max_hands = max_hands
        self.hands: list[Hand] = []
        # Two hands are looked at one after the other. Looking at both at once, each
        # with a copy of the model on two cores, was tried and was no quicker on the
        # Pi 4: its memory is the limit, not its cores.
        self._model = Interpreter(
            model_path=str(MODELS / "hand_landmark_lite.tflite"), num_threads=threads)
        self._model.allocate_tensors()
        self._input = self._model.get_input_details()[0]["index"]
        # In the model's own order: 21 points, hand or not, right or left, points in metres.
        outputs = sorted(self._model.get_output_details(), key=lambda o: o["name"])
        self._points, self._score, self._right = (o["index"] for o in outputs[:3])
        self._palms = PalmFinder(palm_threads)
        self._adrift: list[Hand] = []  # hands that slipped out of sight a moment ago
        self._searched = -math.inf
        self._searches = 0
        self._lost_at: np.ndarray | None = None
        self._next_id = 1

    def update(self, picture: Picture, time: float) -> list[Hand]:
        """`time` is when the picture was taken, in seconds on any steady clock."""
        hands: list[Hand] = []
        adrift: list[Hand] = []
        for hand in self.hands + self._adrift:
            found = self._find_again(picture, hand, time - hand.seen)
            # Two squares that have slid onto one hand: keep the one found first.
            if found and not self._taken(_square_from_points(found[0]), hands):
                hand.place(*found, time)
                hands.append(hand)
            elif time - hand.seen < ADRIFT:
                adrift.append(hand)
            else:
                self._lost_at = np.array([hand.square.x, hand.square.y])

        for square in self._palms.take():
            if len(hands) >= self.max_hands:
                break
            if self._taken(square, hands):
                continue
            points, score, right = self._look(picture, square)
            if score < HAND_SCORE or self._taken(_square_from_points(points), hands):
                continue
            # Found by the search just after one slipped away nearby: the same hand.
            near = [old for old in adrift
                    if math.dist((old.square.x, old.square.y), (square.x, square.y)) < 4 * old.square.size]
            if near:
                hand = near[0]
                adrift.remove(hand)
            else:
                hand = Hand(self._next_id, square, points, score, right)
                self._next_id += 1
            hand.place(points, score, right, time)
            hands.append(hand)

        # Search all the time for a first hand or one just lost; for another, twice a second.
        if len(hands) < self.max_hands and not self._palms.busy and (
                not hands or adrift or time - self._searched >= SEARCH_EVERY):
            self._searched = time
            self._palms.ask(picture, *self._where_next(picture, adrift))

        self.hands = hands
        self._adrift = adrift
        return hands

    def _find_again(self, picture: Picture, hand: Hand, since: float):
        """Look for a hand last found `since` seconds ago: its points and scores, or None.

        First where its speed should have carried it, in a square a little wider for
        the doubt. If it is not there it may have stopped short, as a punch does at
        full stretch, or turned back: then in a wide square over the whole way from
        where it was to where it would have got to.
        """
        square = hand.square
        # A hand out of sight for a while has likely stopped: carry it on 0.12 s at most.
        move = hand.speed * min(since, 0.12)
        far = float(np.hypot(*move))
        wide = min(square.size * (1.6 + 2.0 * since) + 1.3 * far, square.size * 3.0)
        tries = [Square(square.x + move[0], square.y + move[1],
                        square.size * (1 + 0.5 * min(far / square.size, 1.0)), square.turn),
                 Square(square.x + move[0] / 2, square.y + move[1] / 2, wide, square.turn)]
        for where in tries:
            points, score, right = self._look(picture, where)
            if score >= HAND_SCORE:
                return points, score, right
        return None

    def _where_next(self, picture: Picture, adrift: list[Hand]) -> tuple[float, float, float]:
        """The square to search next, as left, top and size.

        Every other search takes in the whole picture, which finds a near hand at once.
        Those between go round the picture in squares that overlap by half, starting
        where a hand was last lost; or, while one has only just slipped out of sight,
        look at the square round where it should be.
        """
        whole = max(picture.width, picture.height)
        self._searches += 1
        if self._searches % 2:
            return (picture.width - whole) / 2, (picture.height - whole) / 2, whole
        size = whole / ZOOM
        if adrift:
            hand = adrift[0]
            return (min(max(hand.square.x + hand.speed[0] * 0.1 - size / 2, 0.0), picture.width - size),
                    min(max(hand.square.y + hand.speed[1] * 0.1 - size / 2, 0.0), picture.height - size), size)
        across = math.ceil(2 * (picture.width - size) / size) + 1
        down = math.ceil(2 * (picture.height - size) / size) + 1
        corners = [(x * (picture.width - size) / max(across - 1, 1),
                    y * (picture.height - size) / max(down - 1, 1))
                   for y in range(down) for x in range(across)]
        turn = self._searches // 2
        if self._lost_at is not None:
            centre = self._lost_at - size / 2
            nearest = min(range(len(corners)), key=lambda i: math.dist(corners[i], centre))
            # Carry on round from there.
            self._searches += 2 * ((nearest - turn) % len(corners))
            turn = nearest
            self._lost_at = None
        return (*corners[turn % len(corners)], size)

    @staticmethod
    def _taken(square: Square, hands: list[Hand]) -> bool:
        return any(square.same_hand(hand.square) for hand in hands)

    def _look(self, picture: Picture, square: Square) -> tuple[np.ndarray, float, float]:
        """Run the hand model on one square: the 21 points, hand-or-not, right-or-left."""
        cos, sin = math.cos(square.turn), math.sin(square.turn)
        step = square.size / HAND_INPUT
        # Where each pixel of the model's picture comes from in the camera's:
        # (a*x + b*y + c, d*x + e*y + f).
        a, b, c = step * cos, -step * sin, square.x - square.size * (cos - sin) / 2
        d, e, f = step * sin, step * cos, square.y - square.size * (sin + cos) / 2
        size = (HAND_INPUT, HAND_INPUT)
        full, half = (a, b, c, d, e, f), (a / 2, b / 2, c / 2, d / 2, e / 2, f / 2)
        cut = (
            picture.y.transform(size, Image.AFFINE, full, Image.BILINEAR),
            # Colour is taken from the nearest pixel: eight times quicker than blending
            # four, and the test photos came out the same. 128 is "no colour", so what
            # falls outside the picture comes out black.
            picture.u.transform(size, Image.AFFINE, half, Image.NEAREST, fillcolor=128),
            picture.v.transform(size, Image.AFFINE, half, Image.NEAREST, fillcolor=128),
        )
        self._model.set_tensor(self._input, _for_model(*picture.full(*cut)))
        self._model.invoke()
        score = float(self._model.get_tensor(self._score)[0, 0])
        right = float(self._model.get_tensor(self._right)[0, 0])
        # Points come back in model pixels; put them back where the square was cut from.
        at = self._model.get_tensor(self._points)[0].reshape(21, 3)[:, :2] / HAND_INPUT - 0.5
        points = np.stack([square.x + square.size * (at[:, 0] * cos - at[:, 1] * sin),
                           square.y + square.size * (at[:, 0] * sin + at[:, 1] * cos)], axis=1)
        return points, score, right
