extends RefCounted
## Made-up players that move by a script, to test a game that follows arms with no
## camera and nobody there.
##
## Give one to the tracker and the game sees the script's players where it would see
## the camera's, through the same take():
##
##     const Figures := preload("res://addons/console_motion/figures.gd")
##     tracker.puppet = Figures.new([ON_THE_LEFT, ON_THE_RIGHT], 12.0)
##     tracker.puppet_looks = Figures.LOOKS
##
## With the tracker started, its picture and its pace are kept and only the players
## are the script's. Without it, frames with no picture come `puppet_looks` times a
## second, so this runs anywhere Godot does. LOOKS is the camera's thirty.
##
## Two players are handed over as the tracker hands them: one in each frame, by turns,
## so each is seen fifteen times a second. A game tested with these sees what it will
## see. One player alone is in every frame.
##
## A script for a player is a dictionary. The first in the list is the player on the
## left of the picture (side 0, fists 1 and 2), the second the one on the right (side
## 1, fists 3 and 4). {} is a place with nobody in it.
##
##     const ON_THE_LEFT := {
##         "stands": [180, 230],        # the middle of their shoulders
##         "across": 80,                # from one shoulder to the other
##         # The right fist goes up and comes down again. The left stays where it is.
##         "right": [[1.0, 250, 330], [2.0, 250, 120], [3.0, 250, 330]],
##         "left": [[0.0, 110, 330]],
##         "there": [[0.0, 10.0]],      # when they are in view. Left out: always
##         "build": {"head": 0.85},     # another shape than the usual one. Left out: usual
##     }
##
## A step is [seconds, x, y], a fist moving evenly from one step to the next. Before
## its first step it waits at that step's place, and after its last it stays there.
## "stands" can be steps too, for a player who walks about. x and y are in the pixels
## of `written_in`. Right and left are the player's own, which in the mirrored picture
## are the right and left of the screen.
##
## Each player is a whole figure (tracker.gd's Player.standing): a head, hips and legs
## that follow from where they stand, and arms bent to reach their fists. "build" is
## that function's: a bigger head, a longer trunk, longer or shorter arms, and whether
## an arm stretches to a place it could not reach.

const Tracker := preload("res://addons/console_motion/tracker.gd")

## Looks a second to ask of the tracker (`puppet_looks`) for the camera's own pace.
const LOOKS := 30.0

var scripts: Array  ## a script for each player, the one on the left first
var lap: float  ## seconds before the scripts start again
var written_in: Vector2  ## the size of the picture the scripts' x and y are pixels of
var shake := 0.8  ## pixels each point is off by at each look, as real ones are
var by_turns := true  ## hand two players over one a frame, as the tracker does

var _random := RandomNumberGenerator.new()
var _turn := 1


func _init(player_scripts: Array, lap_seconds: float, picture := Vector2(720, 540)) -> void:
	scripts = player_scripts
	lap = lap_seconds
	written_in = picture
	_random.seed = 7


## The players a frame taken `seconds` into the script has, as the tracker would send
## them: positions 0 to 1 across and down the picture. With two in view that is one
## of them, the other at the next call.
func players(seconds: float) -> Array:
	var present := everyone(seconds)
	if present.size() < 2 or not by_turns:
		return present
	_turn = 1 - _turn
	return [present[_turn]]


## Every player in view `seconds` into the script, the one on the left first.
func everyone(seconds: float) -> Array:
	var time := fmod(seconds, lap)
	var present := []
	for side in mini(scripts.size(), 2):
		var script: Dictionary = scripts[side]
		if script.is_empty() or not _there(script, time):
			continue
		var stands := _at(script["stands"], time)
		var across: float = script.get("across", 80.0)
		var resting := Vector2(0.9 * across, 1.3 * across)  # a fist with no steps hangs by the hip
		var right := _at(script.get("right", [stands + resting]), time)
		var left := _at(script.get("left", [stands + resting * Vector2(-1, 1)]), time)
		var player := Tracker.Player.standing(side, stands, across, right, left, script.get("build", {}))
		for i in player.points.size():
			player.points[i] = (player.points[i] + _off()) / written_in
		for fist: Tracker.Hand in player.fists:
			var off := _off()
			fist.box = Rect2((fist.box.position + off) / written_in, fist.box.size / written_in)
			for i in fist.points.size():
				fist.points[i] = (fist.points[i] + off) / written_in
		present.append(player)
	return present


func _off() -> Vector2:
	return Vector2(_random.randf_range(-shake, shake), _random.randf_range(-shake, shake))


static func _there(script: Dictionary, time: float) -> bool:
	if not script.has("there"):
		return true
	for span: Array in script["there"]:
		if time >= span[0] and time <= span[1]:
			return true
	return false


## Where a list of [seconds, x, y] steps has got to. One place alone, as [x, y] or a
## Vector2, is that place throughout.
static func _at(steps: Variant, time: float) -> Vector2:
	if steps is Vector2:
		return steps
	var list: Array = steps
	if list.size() == 2 and not (list[0] is Array or list[0] is Vector2):
		return Vector2(list[0], list[1])
	if list[0] is Vector2:
		return list[0]
	var first: Array = list[0]
	if list.size() == 1 or time <= first[0]:
		return Vector2(first[first.size() - 2], first[first.size() - 1])
	var last: Array = list[list.size() - 1]
	if time >= last[0]:
		return Vector2(last[1], last[2])
	var at := 0
	while at < list.size() - 2 and time > list[at + 1][0]:
		at += 1
	var from: Array = list[at]
	var to: Array = list[at + 1]
	var share := clampf((time - from[0]) / maxf(to[0] - from[0], 0.001), 0.0, 1.0)
	return Vector2(from[1], from[2]).lerp(Vector2(to[1], to[2]), share)
