extends RefCounted
## Two made-up hands that work the strings by a script, to test them with no camera and
## nobody there: `--puppet` after the ` -- ` in the game's command.
##
## They make a string, flick it both ways, make a second, run a finger down through
## both, move an end of the first, pull it slowly aside until it slips, pluck the second
## while its end is being moved, and take both away. Then they start again. A hand is
## only there while it has something to do, and is a new hand each time, as the
## tracker would have it.
##
## What they give is what the tracker sends (the comment at the top of tracker.py): 196
## bytes a hand, so that the screen reads them the way it reads real ones.

const HAND_BYTES := 196
const PICTURE := Vector2(720, 540)  # the script below is written in these pixels
const PALM := 58.0  # the hands' size: wrist to middle knuckle, in pixels
const SHAKE := 0.8  # pixels each point is off by at each look, as real ones are
const LAP := 24.5  # seconds before the script starts again

# An open hand and a pinching one, in palm lengths from the wrist, fingers up: wrist,
# then each finger from the thumb, knuckle to tip. This is the hand on the right of
# the picture; the one on the left is its mirror image.
const OPEN: Array[Vector2] = [
	Vector2(0, 0),
	Vector2(-0.32, -0.2), Vector2(-0.58, -0.42), Vector2(-0.76, -0.66), Vector2(-0.88, -0.9),
	Vector2(-0.27, -1.0), Vector2(-0.33, -1.38), Vector2(-0.36, -1.63), Vector2(-0.38, -1.85),
	Vector2(-0.02, -1.03), Vector2(-0.02, -1.48), Vector2(-0.02, -1.76), Vector2(-0.02, -2.0),
	Vector2(0.2, -0.97), Vector2(0.24, -1.38), Vector2(0.26, -1.63), Vector2(0.27, -1.83),
	Vector2(0.4, -0.85), Vector2(0.48, -1.14), Vector2(0.52, -1.33), Vector2(0.55, -1.5)]
const PINCHED: Array[Vector2] = [
	Vector2(0, 0),
	Vector2(-0.3, -0.25), Vector2(-0.5, -0.6), Vector2(-0.6, -0.95), Vector2(-0.62, -1.28),
	Vector2(-0.27, -1.0), Vector2(-0.42, -1.38), Vector2(-0.56, -1.42), Vector2(-0.64, -1.3),
	Vector2(-0.02, -1.03), Vector2(-0.02, -1.48), Vector2(-0.02, -1.76), Vector2(-0.02, -2.0),
	Vector2(0.2, -0.97), Vector2(0.24, -1.38), Vector2(0.26, -1.63), Vector2(0.27, -1.83),
	Vector2(0.4, -0.85), Vector2(0.48, -1.14), Vector2(0.52, -1.33), Vector2(0.55, -1.5)]

# Each hand's visits: [seconds, x, y, pinch] steps, the hand moving evenly from one to
# the next. x and y are where its first finger's tip is while it is open (pinch 0) and
# where the pinch is while it pinches (1).
const LEFT := [
	# Makes the first string with the right hand: (150, 330) to (570, 270).
	[[0.3, 270, 340, 0], [1.0, 335, 300, 0], [1.3, 335, 300, 1], [2.6, 150, 330, 1],
		[2.9, 150, 330, 1], [3.05, 150, 330, 0], [3.5, 150, 330, 0]],
	# The second, above it: (230, 150) to (520, 200).
	[[5.9, 300, 200, 0], [6.3, 325, 170, 0], [6.6, 325, 170, 1], [7.6, 230, 150, 1],
		[7.8, 230, 150, 1], [7.95, 230, 150, 0], [8.4, 230, 150, 0]],
	# Takes the first string's left end and moves it in: shorter, so higher.
	[[10.5, 140, 300, 0], [11.0, 140, 300, 0], [11.2, 150, 330, 1], [12.2, 300, 400, 1],
		[12.4, 300, 400, 1], [12.55, 300, 400, 0], [13.0, 300, 400, 0]],
	# Flicks the second while the right hand has its end.
	[[16.2, 330, 90, 0], [16.5, 330, 90, 0], [16.75, 330, 240, 0], [17.2, 330, 240, 0]],
	# Takes the second away: one end carried to the other.
	[[19.0, 216, 123, 0], [19.4, 216, 123, 0], [19.6, 230, 150, 1], [20.4, 405, 183, 1],
		[20.6, 405, 183, 1], [20.75, 405, 183, 0], [21.2, 405, 183, 0]],
]
const RIGHT := [
	[[0.3, 450, 340, 0], [1.0, 385, 300, 0], [1.3, 385, 300, 1], [2.6, 570, 270, 1],
		[2.9, 570, 270, 1], [3.05, 570, 270, 0], [3.5, 570, 270, 0]],
	# Flicks the first string down, then back up.
	[[3.9, 400, 230, 0], [4.3, 400, 230, 0], [4.5, 400, 360, 0], [4.9, 400, 360, 0],
		[5.1, 400, 230, 0], [5.5, 400, 230, 0]],
	[[5.9, 400, 200, 0], [6.3, 375, 170, 0], [6.6, 375, 170, 1], [7.6, 520, 200, 1],
		[7.8, 520, 200, 1], [7.95, 520, 200, 0], [8.4, 520, 200, 0]],
	# Down through both.
	[[8.8, 450, 110, 0], [9.2, 450, 110, 0], [9.7, 450, 400, 0], [10.1, 450, 400, 0]],
	# Pushes the first slowly aside until it slips off the finger.
	[[13.4, 440, 250, 0], [13.8, 440, 250, 0], [14.6, 440, 330, 0], [15.0, 440, 330, 0]],
	# Holds the second's right end while it is flicked, then shortens it as it rings.
	[[15.4, 510, 170, 0], [15.8, 510, 170, 0], [16.0, 520, 200, 1], [16.6, 520, 200, 1],
		[17.8, 420, 185, 1], [18.0, 420, 185, 1], [18.15, 420, 185, 0], [18.6, 420, 185, 0]],
	# Takes the first away.
	[[21.4, 584, 243, 0], [21.8, 584, 243, 0], [22.0, 570, 270, 1], [22.9, 320, 392, 1],
		[23.1, 320, 392, 1], [23.25, 320, 392, 0], [23.7, 320, 392, 0]],
]

var _random := RandomNumberGenerator.new()
var _number := 0


func _init() -> void:
	_random.seed = 7


## The hands as they are `seconds` into the script, as the tracker would send them.
func records(seconds: float) -> PackedByteArray:
	var lap := int(seconds / LAP)
	var time := fmod(seconds, LAP)
	var bytes := PackedByteArray()
	for side in 2:
		var visits: Array = [LEFT, RIGHT][side]
		for visit in visits.size():
			var steps: Array = visits[visit]
			if time < steps[0][0] or time > steps[-1][0]:
				continue
			var at := 0
			while at < steps.size() - 2 and time > steps[at + 1][0]:
				at += 1
			var from: Array = steps[at]
			var to: Array = steps[at + 1]
			var share := clampf((time - from[0]) / maxf(to[0] - from[0], 0.001), 0.0, 1.0)
			var spot := Vector2(from[1], from[2]).lerp(Vector2(to[1], to[2]), share)
			_add_hand(bytes, 1 + 100 * lap + 2 * visit + side, side == 0, spot, lerpf(from[3], to[3], share))
	return bytes


## A whole frame with no picture, for when no tracker is running at all.
func frame(seconds: float, rate: float) -> Dictionary:
	var hands := records(seconds)
	_number += 1
	var header := PackedByteArray()
	header.resize(32)
	header.encode_u32(0, 0x4b52544d)  # "MTRK"
	header[4] = 1
	@warning_ignore("integer_division")
	header[5] = hands.size() / HAND_BYTES
	header.encode_u32(8, _number)
	header.encode_float(20, rate)
	header.encode_u32(24, hands.size())
	return {"header": header, "hands": hands, "picture": PackedByteArray()}


func _add_hand(bytes: PackedByteArray, id: int, mirrored: bool, spot: Vector2, pinch: float) -> void:
	var points := PackedVector2Array()
	var least := Vector2(INF, INF)
	var most := Vector2(-INF, -INF)
	# What `spot` is the place of: the first finger's tip, or where the two tips meet.
	var held := OPEN[8].lerp((PINCHED[4] + PINCHED[8]) / 2.0, pinch)
	for i in OPEN.size():
		var point := (OPEN[i].lerp(PINCHED[i], pinch) - held) * PALM
		if mirrored:
			point.x = -point.x
		point += spot + Vector2(_random.randf_range(-SHAKE, SHAKE), _random.randf_range(-SHAKE, SHAKE))
		points.append(point)
		least = least.min(point)
		most = most.max(point)
	var start := bytes.size()
	bytes.resize(start + HAND_BYTES)
	bytes.encode_u32(start, id)
	bytes.encode_float(start + 4, 0.95)
	bytes.encode_float(start + 8, 0.0 if mirrored else 1.0)
	var margin := 0.1 * maxf(most.x - least.x, most.y - least.y)
	var box := Rect2(least, most - least).grow(margin)
	bytes.encode_float(start + 12, box.position.x / PICTURE.x)
	bytes.encode_float(start + 16, box.position.y / PICTURE.y)
	bytes.encode_float(start + 20, box.size.x / PICTURE.x)
	bytes.encode_float(start + 24, box.size.y / PICTURE.y)
	for i in points.size():
		bytes.encode_float(start + 28 + 8 * i, points[i].x / PICTURE.x)
		bytes.encode_float(start + 32 + 8 * i, points[i].y / PICTURE.y)
