extends RefCounted
## What a hand's 21 points say: which point is which, and whether it is pinching.
##
## The points are the wrist, then each finger from the thumb, knuckle to tip:
##
##      8   12  16
##      |   |   |   20         0       the wrist
##      7   11  15  |          1 - 4   the thumb, 4 its tip
##  4   |   |   |   19         5 - 8   the first finger
##  |   6   10  14  |          9 - 12  the middle finger
##  3   |   |   |   18         13 - 16 the ring finger
##  |   5 - 9 - 13 - 17        17 - 20 the little finger
##  2   |          /
##   \  |        /
##    1 |      /
##      0 ----
##
##     const Fingers := preload("res://addons/console_motion/fingers.gd")
##     pinched = Fingers.pinching(hand.points, pinched)
##     if pinched:
##         ...                                   # something is held at Fingers.pinch_at(hand.points)
##
## Give these the points in screen pixels (tracker.gd's `area`), not 0 to 1. They are
## for hands followed by their fingers: a fist from `--follow=arms` has no fingers.

const WRIST := 0
const THUMB := 4  # the tips
const INDEX := 8
const MIDDLE := 12
const RING := 16
const LITTLE := 20
const TIPS: Array[int] = [8, 12, 16, 20, 4]
const KNUCKLES: Array[int] = [5, 9, 13, 17]  # where the fingers join the palm
## The lines of a hand, as pairs of its points: to draw it.
const BONES: Array[int] = [0, 1, 1, 2, 2, 3, 3, 4, 0, 5, 5, 6, 6, 7, 7, 8, 5, 9, 9, 10, 10, 11,
	11, 12, 9, 13, 13, 14, 14, 15, 15, 16, 13, 17, 17, 18, 18, 19, 19, 20, 0, 17]
## The lines of a fist's arm, the same way: shoulder, elbow, wrist, fist.
const ARM_BONES: Array[int] = [2, 1, 1, 0, 0, 3]

# Run through the tracker's own model, photos of pinching hands came out at 0.07 to
# 0.15 and of open hands at 0.77 to 1.32. Two relaxed hands with the thumb lying beside
# the finger gave 0.40 and 0.46. A fist gave 0.24: it counts as a pinch.
const PINCH_BEGINS := 0.30  ## thumb tip to fingertip, as a share of the palm's length
const PINCH_ENDS := 0.45  ## wider than PINCH_BEGINS, so that a pinch does not flutter


## The palm's length in pixels. Seen flat it is as long as from the wrist to the
## middle finger's knuckle. Turned edge-on that shortens, and its width across the
## knuckles stands in.
static func palm(points: PackedVector2Array) -> float:
	return maxf(maxf(points[0].distance_to(points[9]), 1.4 * points[5].distance_to(points[17])), 8.0)


## How far apart the tips of the thumb and first finger are, as a share of the palm's
## length: small for a pinch, about 1 for an open hand.
static func pinch_gap(points: PackedVector2Array) -> float:
	return points[THUMB].distance_to(points[INDEX]) / palm(points)


## Whether the hand is pinching. `was` is whether it was at the look before: a pinch
## begins under PINCH_BEGINS and lasts until PINCH_ENDS.
static func pinching(points: PackedVector2Array, was := false) -> bool:
	return points[THUMB].distance_to(points[INDEX]) < palm(points) * (PINCH_ENDS if was else PINCH_BEGINS)


## Where the pinch is: midway between the two tips.
static func pinch_at(points: PackedVector2Array) -> Vector2:
	return (points[THUMB] + points[INDEX]) / 2.0
