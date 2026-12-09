extends RefCounted
## A made-up player who does what the calibration asks, to test it with no camera and
## nobody there: `--puppet` after the ` -- ` in the game's command, in the calibrate
## mode. `--build=child` (or adult, tall, one) keeps to one build; left out, it is an
## adult, then a child, then somebody tall, then the first adult again, each walking
## off when they are done.
##
## Given to the tracker as its puppet, it is seen where the camera's player would be,
## through the same take(). At each look it asks the calibration what it is waiting
## for (calibrate.gd's wanted()) and moves its fists there, at a person's pace and
## after a person's pause. Its arms are a real length, and stop where they end: a
## square beyond its reach is a square it misses. A fist outside the picture is not
## seen, as the camera would not see it.
##
## A build is a body's size and place in the picture, 720 by 540, and its shape in
## shoulder-widths (the motion library's Player.standing has the words). The reach of
## each, from the shoulder to the fist's middle, is "upper" + 1.3 x "fore".

const Tracker := preload("res://addons/console_motion/tracker.gd")
const Profiles := preload("res://addons/console_motion/profiles.gd")

const LOOKS := 30.0  ## looks a second to ask of the tracker (`puppet_looks`)
const PICTURE := Vector2(720, 540)
const BUILDS := {
	# Reaches 2.17, and has room for it every way.
	"adult": {"stands": Vector2(360, 235), "across": 84.0, "head": 0.62, "trunk": 1.4, "upper": 1.0, "fore": 0.9},
	# Smaller and lower in the picture, a bigger head, shorter arms: reaches 1.83.
	"child": {"stands": Vector2(360, 330), "across": 50.0, "head": 0.85, "trunk": 1.5, "upper": 0.85, "fore": 0.75},
	# Near the camera: reaches 2.45, and straight up is out of the top of the picture.
	"tall": {"stands": Vector2(360, 215), "across": 104.0, "head": 0.58, "trunk": 1.45, "upper": 1.15, "fore": 1.0},
	# The adult, whose left arm goes up to begin and then stays down.
	"one": {"stands": Vector2(360, 235), "across": 84.0, "head": 0.62, "trunk": 1.4, "upper": 1.0, "fore": 0.9, "down": [1]},
}
const ORDER: Array[String] = ["adult", "child", "tall", "adult"]
const REACT := 0.25  # seconds before it does what is newly asked
const SPEED := 5.0  # shoulder-widths a second its fists move
const ADMIRE := 2.5  # seconds it looks at what was measured before holding NEXT
const AWAY := 1.0  # seconds the picture is empty between one player and the next

var ask: Callable  ## the calibration's wanted()
var only := ""  ## the one build to be, or "" to go round ORDER
var shake := 0.8  ## pixels each point is off by at each look, as real ones are
var rounds := 0  ## players who have finished and walked off

var _random := RandomNumberGenerator.new()
var _fists: Array[Vector2] = []
var _last := 0.0
var _state := &""
var _state_since := 0.0
var _doing := {}  # what it was last asked, and has got round to
var _asked := {}  # what it has just been asked
var _asked_at := 0.0
var _away_until := -1.0


func _init(wanted: Callable, build := "") -> void:
	ask = wanted
	only = build
	_random.seed = 7


## The build it has now.
func build() -> Dictionary:
	return BUILDS[only] if not only.is_empty() else BUILDS[ORDER[rounds % ORDER.size()]]


## How far this build's fist gets from its shoulder, in shoulder-widths.
static func reach(of: Dictionary) -> float:
	return of.upper + 1.3 * of.fore


## The players a frame taken `seconds` in has, as the tracker would send them:
## positions 0 to 1 across and down the picture.
func players(seconds: float) -> Array:
	var wanted: Dictionary = ask.call()
	if wanted.state != _state:
		# Done, and asked to wait again: that player walks off, and the next walks on.
		if _state == &"done" and wanted.state == &"wait":
			rounds += 1
			_away_until = seconds + AWAY
			_fists.clear()
		_state = wanted.state
		_state_since = seconds
	if seconds < _away_until:
		_last = seconds
		return []
	if wanted != _asked:
		_asked = wanted
		_asked_at = seconds
	if seconds - _asked_at >= REACT or _doing.is_empty():
		_doing = _asked

	var mine := build()
	var across: float = mine.across
	var stands: Vector2 = mine.stands
	var goals: Array[Vector2] = []
	for arm in 2:
		var side := 1.0 if arm == Profiles.RIGHT else -1.0
		var shoulder := stands + Vector2(side * 0.5 * across, 0.0)
		var hanging := shoulder + Vector2(side * 0.2, 1.5) * across
		var goal := hanging
		if _doing.state == &"wait" or arm not in mine.get("down", []):
			match _doing.state:
				&"wait":
					goal = shoulder + Vector2(side * 0.45, -1.45) * across
				&"pose":
					var turn := deg_to_rad(Profiles.DEGREES[_doing.pose])
					goal = shoulder + Vector2(side * cos(turn), -sin(turn)) * reach(mine) * across
				&"try":
					if _doing.has("at") and _doing.arm == arm:
						goal = _doing.at
				&"done":
					if _doing.arm == arm and seconds - _state_since > ADMIRE:
						goal = _doing.at
		goals.append(goal)
	if _fists.is_empty():
		_fists = goals.duplicate()
	var step := SPEED * across * clampf(seconds - _last, 0.0, 0.2)
	_last = seconds
	for arm in 2:
		_fists[arm] = _fists[arm].move_toward(goals[arm], step)

	var limited := mine.duplicate()
	limited["stretch"] = false
	var player := Tracker.Player.standing(0, stands, across, _fists[0], _fists[1], limited)
	var seen: Array[Tracker.Hand] = []
	var whole := Rect2(Vector2.ZERO, PICTURE)
	for arm in 2:
		var fist: Tracker.Hand = player.fists[arm]
		_fists[arm] = fist.middle()  # where the arm let it get to
		if whole.has_point(fist.middle()):
			seen.append(fist)
		else:
			player.sure[Tracker.RIGHT_WRIST + arm] = 0.1
		if not whole.has_point(player.points[Tracker.RIGHT_ELBOW + arm]):
			player.sure[Tracker.RIGHT_ELBOW + arm] = 0.1
	player.fists = seen
	for i in player.points.size():
		player.points[i] = (player.points[i] + _off()) / PICTURE
	for fist in seen:
		var off := _off()
		fist.box = Rect2((fist.box.position + off) / PICTURE, fist.box.size / PICTURE)
		for i in fist.points.size():
			fist.points[i] = (fist.points[i] + off) / PICTURE
	return [player]


func _off() -> Vector2:
	return Vector2(_random.randf_range(-shake, shake), _random.randf_range(-shake, shake))
