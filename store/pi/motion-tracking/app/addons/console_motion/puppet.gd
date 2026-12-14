extends RefCounted
## Made-up hands that move by a script, to test a game with no camera and nobody there.
##
## Give one to the tracker and the game sees the script's hands where it would see the
## camera's, through the same take():
##
##     const Puppet := preload("res://addons/console_motion/puppet.gd")
##     tracker.puppet = Puppet.new(LEFT, RIGHT, 12.0)
##
## With the tracker started, its picture and its pace are kept and only the hands are
## the script's. Without it, frames come eighteen times a second with no picture, so
## this runs anywhere Godot does.
##
## A script is a list of visits for each hand. A visit is a list of steps,
## [seconds, x, y, pinch], the hand moving evenly from one step to the next. x and y are
## where its first finger's tip is while it is open (pinch 0), and where the pinch is
## while it pinches (pinch 1), in the pixels of `written_in`. A hand is only there
## during a visit, and is a new hand at each one, as the tracker would have it:
##
##     const RIGHT := [
##         # In from the right, pinches, carries the pinch down, lets go.
##         [[1.0, 600, 200, 0], [1.5, 400, 200, 0], [1.8, 400, 200, 1], [2.8, 400, 400, 1],
##             [3.0, 400, 400, 0], [3.4, 400, 400, 0]],
##     ]
##
## The hands have fingers. For a game that follows arms, figures.gd is the same thing
## with whole players in place of hands: their fists move by a script.

const Tracker := preload("res://addons/console_motion/tracker.gd")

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

var left: Array  ## the visits of the hand on the left of the picture
var right: Array  ## and of the one on the right
var lap: float  ## seconds before the script starts again
var written_in: Vector2  ## the size of the picture the script's x and y are pixels of
var palm := 58.0  ## the hands' size: wrist to middle knuckle, in those pixels
var shake := 0.8  ## pixels each point is off by at each look, as real ones are

var _random := RandomNumberGenerator.new()


func _init(left_visits: Array, right_visits: Array, lap_seconds: float,
		picture := Vector2(720, 540)) -> void:
	left = left_visits
	right = right_visits
	lap = lap_seconds
	written_in = picture
	_random.seed = 7


## The hands as they are `seconds` into the script, as the tracker would send them:
## positions 0 to 1 across and down the picture.
func hands(seconds: float) -> Array:
	var round_number := int(seconds / lap)
	var time := fmod(seconds, lap)
	var found := []
	for side in 2:
		var visits: Array = [left, right][side]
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
			found.append(_hand(1 + 100 * round_number + 2 * visit + side, side == 0, spot,
				lerpf(from[3], to[3], share)))
	return found


func _hand(id: int, mirrored: bool, spot: Vector2, pinch: float) -> Tracker.Hand:
	var hand := Tracker.Hand.new()
	hand.id = id
	hand.score = 0.95
	hand.right = 0.0 if mirrored else 1.0
	var least := Vector2(INF, INF)
	var most := Vector2(-INF, -INF)
	# What `spot` is the place of: the first finger's tip, or where the two tips meet.
	var held := OPEN[8].lerp((PINCHED[4] + PINCHED[8]) / 2.0, pinch)
	for i in OPEN.size():
		var point := (OPEN[i].lerp(PINCHED[i], pinch) - held) * palm
		if mirrored:
			point.x = -point.x
		point += spot + Vector2(_random.randf_range(-shake, shake), _random.randf_range(-shake, shake))
		hand.points.append(point / written_in)
		least = least.min(point)
		most = most.max(point)
	var margin := 0.1 * maxf(most.x - least.x, most.y - least.y)
	var box := Rect2(least, most - least).grow(margin)
	hand.box = Rect2(box.position / written_in, box.size / written_in)
	return hand
