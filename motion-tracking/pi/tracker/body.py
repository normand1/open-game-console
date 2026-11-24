"""Finds a player's fists from the pose of their whole body.

hands.py follows each hand as a small patch, from where it last was. That gives every
finger, but a punch breaks it: between two looks the hand has left its patch, or is a
blur. A game that only needs to know where the fists are does better to ask where the
arms are. MoveNet (models/movenet_lightning_int8.tflite, Apache 2.0, from Google)
looks at the whole figure and places seventeen points on it, shoulders, elbows and
wrists among them. It takes 25 ms on a Pi 4, the same as one look at one hand, finds
both arms in that one look, and needs nothing from the frame before: an arm that moved
fast is simply found where it now is.

A fist is put a little beyond the wrist, along the forearm. Positions are in pixels of
the picture, x to the right and y down.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from ai_edge_litert.interpreter import Interpreter
from PIL import Image

from hands import MODELS, Picture, Steadier

INPUT = 192  # the model's square picture, in pixels
SHOULDERS, ELBOWS, WRISTS = (5, 6), (7, 8), (9, 10)  # among the model's seventeen points
UPPER_BODY = [0, 5, 6, 7, 8, 9, 10]  # nose, shoulders, elbows, wrists
# In a dark or empty room the model still offers a faint figure, every joint about 0.2
# to 0.35 sure. A real player's clearest joints are well above that.
PLAYER_SURE = 0.4  # how sure it must be of the player's four clearest upper joints, on average
WRIST_SURE = 0.3  # and then of a wrist, for a fist to be reported
JOINT_SURE = 0.2  # and of a shoulder or an elbow for it to be used
PAST_WRIST = 0.3  # a fist's middle is this share of the forearm's length beyond the wrist
ARMS_ROOM = 6.5  # the model is shown a square this many shoulder-widths across: room for both arms at full stretch
FORGET = 0.6  # seconds without sight of the shoulders before the whole picture is searched again


@dataclass
class Fist:
    """One fist, in the form tracker.py sends a hand."""

    id: int  # 1 or 2: the same arm for as long as the player is in view
    score: float = 0.0  # 0 to 1, how sure the model is of the wrist
    right: float = 0.0  # 1 for the player's right arm, in a mirrored picture
    box: np.ndarray = field(default_factory=lambda: np.zeros(4))  # left, top, right, bottom
    # Where a hand has 21 points, a fist has its arm: wrist, elbow, shoulder, then the
    # fist's middle in all the rest.
    points: np.ndarray = field(default_factory=lambda: np.zeros((21, 2)))
    at: np.ndarray = field(default_factory=lambda: np.zeros(2))
    seen: float = -math.inf
    _steady: Steadier = field(default_factory=lambda: Steadier(slowest=2.0, quicken=0.03), repr=False)


class ArmTracker:
    """Call update() with each camera frame; it returns the fists in it, two at most."""

    def __init__(self, threads: int = 3) -> None:
        self._model = Interpreter(
            model_path=str(MODELS / "movenet_lightning_int8.tflite"), num_threads=threads)
        self._model.allocate_tensors()
        self._input = self._model.get_input_details()[0]["index"]
        self._output = self._model.get_output_details()[0]["index"]
        self._fists = [Fist(1, right=1.0), Fist(2)]  # the model's left wrist is the right arm in a mirror
        self._view: tuple[float, float, float] | None = None  # left, top, size of the square looked at
        self._shoulders_seen = -math.inf
        self._fist_size = 60.0  # pixels: about half the shoulders' width, once they have been seen

    def update(self, picture: Picture, time: float) -> list[Fist]:
        """`time` is when the picture was taken, in seconds on any steady clock."""
        if time - self._shoulders_seen > FORGET:
            self._view = None
        whole = float(max(picture.width, picture.height))
        left, top, size = self._view or ((picture.width - whole) / 2, (picture.height - whole) / 2, whole)
        joints = self._look(picture, left, top, size)  # 17 rows of x, y, how sure
        player = float(np.sort(joints[UPPER_BODY, 2])[-4:].mean())
        if player >= 0.75 * PLAYER_SURE:  # enough to look closer, if not yet to believe
            self._aim(joints, picture, time)
        if player < PLAYER_SURE:
            return []

        # Which wrist is which arm: the model sometimes swaps them between two looks. If
        # swapping its answer back would move both fists much less, it has.
        wrists = [joints[WRISTS[0]], joints[WRISTS[1]]]
        order = [0, 1]
        recent = [time - fist.seen < 0.3 for fist in self._fists]
        if all(recent) and wrists[0][2] >= WRIST_SURE and wrists[1][2] >= WRIST_SURE:
            straight = sum(math.dist(self._fists[i].points[0], wrists[i][:2]) for i in (0, 1))
            crossed = sum(math.dist(self._fists[i].points[0], wrists[1 - i][:2]) for i in (0, 1))
            if crossed + 0.15 * size < straight:
                order = [1, 0]

        found = []
        for fist, side in zip(self._fists, order):
            wrist, elbow, shoulder = joints[WRISTS[side]], joints[ELBOWS[side]], joints[SHOULDERS[side]]
            if wrist[2] < WRIST_SURE:
                continue
            middle = wrist[:2].copy()
            if elbow[2] >= JOINT_SURE:
                middle += PAST_WRIST * (wrist[:2] - elbow[:2])
            if time - fist.seen > 0.3:
                fist._steady = Steadier(slowest=2.0, quicken=0.03)  # back after a gap: no easing in
            fist.at = fist._steady(middle, time)
            fist.seen = time
            fist.score = float(wrist[2])
            half = self._fist_size / 2
            fist.box = np.array([fist.at[0] - half, fist.at[1] - half, fist.at[0] + half, fist.at[1] + half])
            fist.points = np.tile(fist.at, (21, 1))
            fist.points[0], fist.points[1], fist.points[2] = wrist[:2], elbow[:2], shoulder[:2]
            found.append(fist)
        return found

    def _look(self, picture: Picture, left: float, top: float, size: float) -> np.ndarray:
        """Run the model on one square of the picture, which may hang over its edges."""
        scale = INPUT / size
        # The part of the square that is inside the picture, in whole colour pixels.
        x0, y0 = max(2 * math.floor(left / 2), 0), max(2 * math.floor(top / 2), 0)
        x1 = min(2 * math.ceil((left + size) / 2), picture.width)
        y1 = min(2 * math.ceil((top + size) / 2), picture.height)
        shrunk = (max(round((x1 - x0) * scale), 1), max(round((y1 - y0) * scale), 1))
        at = (round((x0 - left) * scale), round((y0 - top) * scale))
        planes = []
        for plane, blank, step in ((picture.y, 0, 1), (picture.u, 128, 2), (picture.v, 128, 2)):
            part = (x0 // step, y0 // step, x1 // step, y1 // step)
            padded = Image.new("L", (INPUT, INPUT), blank)  # black where there is no picture
            padded.paste(plane.resize(shrunk, Image.BILINEAR, box=part), at)
            planes.append(padded)
        colour = Image.merge("YCbCr", picture.full(*planes)).convert("RGB")
        self._model.set_tensor(self._input, np.asarray(colour, dtype=np.uint8)[None])
        self._model.invoke()
        answer = self._model.get_tensor(self._output)[0, 0]  # 17 rows of y, x, how sure, 0 to 1 of the square
        return np.stack([left + answer[:, 1] * size, top + answer[:, 0] * size, answer[:, 2]], axis=1)

    def _aim(self, joints: np.ndarray, picture: Picture, time: float) -> None:
        """Choose the square to look at next: round the shoulders, wide enough for the arms.

        Shown the whole picture, a player across the room is small and their wrists are
        a few pixels of guesswork. Shown only the square their arms can reach, the same
        192 pixels go much further.
        """
        a, b = joints[SHOULDERS[0]], joints[SHOULDERS[1]]
        if a[2] < JOINT_SURE or b[2] < JOINT_SURE:
            return
        self._shoulders_seen = time
        across = math.dist(a[:2], b[:2])
        # A player turned side-on has narrow shoulders but arms as long as ever: let the
        # arm joints that were found hold the square open.
        middle = (a[:2] + b[:2]) / 2
        reach = max((math.dist(middle, joint[:2]) for joint in joints[[*ELBOWS, *WRISTS]]
                     if joint[2] >= JOINT_SURE), default=0.0)
        whole = float(max(picture.width, picture.height))
        wanted = min(max(ARMS_ROOM * across, 3.0 * reach, 0.35 * whole), whole)
        if self._view is None:
            size, x, y = wanted, middle[0], middle[1]
        else:
            left, top, was = self._view
            # Quick to open, slow to close, and its middle follows the shoulders gently:
            # a square that jumps about makes the points in it jump too.
            size = max(wanted, was * 0.97)
            x = left + was / 2 + 0.3 * (middle[0] - left - was / 2)
            y = top + was / 2 + 0.3 * (middle[1] - top - was / 2)
        self._view = (x - size / 2, y - size / 2, size)
        self._fist_size = min(max(0.45 * across, 36.0), 140.0)
