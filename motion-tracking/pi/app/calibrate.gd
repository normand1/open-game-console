extends Control
## Calibrate: the motion test's third mode. It measures how far a player reaches, times
## them on squares placed by what it measured, and keeps the result on the console, for
## games to place their own buttons by (the motion library's profiles.gd).
##
## A player holds both hands up to begin. Then, one step at a time:
##
##   rest      arms hanging, standing still: the width of the shoulders everything
##             else is measured in, and where they stand in the picture
##   four      arms low, out to the sides, high, and straight up, each held still for
##   poses     a moment at full stretch: where each fist is from its shoulder, as an
##             angle and so many shoulder-widths
##   twelve    squares, one at a time, at those angles, at 60%, 80% and all of the
##   squares   reach just measured, in two sizes: how long each takes to hold
##
## What is kept is what a game needs to do the same placing for this player (their
## reach, and their shape with both hands up, by which a game knows them again), and
## what somebody deciding where buttons go would want to read: where the picture cut
## an arm short, how much room the picture had each way, and every square's time.
## An arm that cannot make a pose is passed over after a few seconds, and the other
## arm's reach stands in for it.
##
## main.gd hands over each frame (feed) with the time, and calls tick() between. All
## of the time here is that clock, so dev/check_calibrate.gd can run it faster than
## life with a made-up player (stand_in.gd), who asks wanted() what to do.

const Tracker := preload("res://addons/console_motion/tracker.gd")
const Profiles := preload("res://addons/console_motion/profiles.gd")
const Hold := preload("res://addons/console_motion/hold.gd")

const SHELL := Color("222326")
const BEZEL := Color("f2796b")
const FIELD_LIGHT := Color("18807f")
const BONE := Color("f5efe2")
const MIST := Color("a9d9d3")
const ARM_SHADES: Array[Color] = [Color("f4c26b"), Color("9db8ff")]  # the right arm's, the left's

## The poses, in the order they are asked for: each a little higher than the last.
const STEPS: Array[String] = ["low", "out", "high", "up"]
## Degrees up from straight out to the side that count as each: wide, since nobody
## holds an arm at exactly 45.
const SECTORS := {"low": Vector2(-75, -20), "out": Vector2(-20, 20), "high": Vector2(20, 65), "up": Vector2(60, 125)}
const SAYS := {
	&"wait": "Stand where you play, and hold both hands up",
	&"rest": "Let your arms hang down, and stand still",
	&"low": "Arms out and down. Reach as far as you can",
	&"out": "Arms straight out to the sides, as far as you can",
	&"high": "Arms up and out, as far as you can",
	&"up": "Arms straight up, as high as you can",
	&"try": "Hold a hand on each square as it comes",
	&"done": "Kept. Hold a hand on NEXT for the next player",
	&"sorry": "Your arms were not seen well enough. Nothing was kept",
}
const OFF_THE_PICTURE := "Your hands are out of the picture. Step back if you can"

# Lengths are in shoulder-widths, times in seconds.
const BEGIN := 0.6  # both hands up this long begins it
const UP_BY := 0.6  # a wrist this far above its shoulder is up, as the tracker has it
const ELBOW_UP_BY := 0.3  # or an elbow, with the hand out of the top of the picture
const DOWN_BY := 0.7  # a wrist this far below its shoulder hangs
const LAPSE := 0.25  # a look or two astray is not a change of mind
const HOLD := 0.9  # a pose is held still this long
const STILL := 0.3  # and still is a fist no further than this from where it has been
const STAND_STILL := 0.2  # or, at rest, the shoulders
const FAR := 1.0  # a fist nearer its shoulder than this is not held out
const ALONE := 3.5  # one arm measured, the other is waited for this long
const STEP_MOST := 12.0  # and a pose nobody makes is passed over after this
const REST_MOST := 20.0
const LOST := 2.5  # nobody in sight this long, and it starts again
const SORRY := 5.0
const EDGE := 0.03  # a fist this near the picture's edge, as a share of its size, may have been cut short
const PRESS := 0.5  # a hand stays this long on a square to hold it
const TRY_MOST := 6.0  # and a square nobody holds is passed over after this
const BETWEEN := 0.5
const NEXT_AFTER := 1.0
const GUIDE := 3.2  # how far out the line showing a pose runs: further than anybody reaches

const SHARES: Array[float] = [0.6, 0.8, 1.0]  # of the reach, that the squares are put at

## The squares: arm, degrees, share of the reach, size. Each angle at each share once,
## each size six times, the arms by turns so that each rests while the other reaches.
const TRIALS := [
	[0, 0.0, 0.8, 0.8], [1, 45.0, 0.8, 0.5], [0, 80.0, 0.6, 0.5], [1, -45.0, 1.0, 0.8],
	[0, 45.0, 1.0, 0.5], [1, 0.0, 0.6, 0.8], [0, -45.0, 0.8, 0.5], [1, 80.0, 1.0, 0.8],
	[0, 45.0, 0.6, 0.8], [1, 0.0, 1.0, 0.5], [0, 80.0, 0.8, 0.8], [1, -45.0, 0.6, 0.5],
]


## The looks in which one arm has stayed in a pose.
class Stay:
	var since := -1.0  # when it came there, or -1
	var last := -1.0  # and when it was last seen there
	var places: Array[Vector2] = []  # the fist from its shoulder
	var acrosses: Array[float] = []  # the shoulders' width then, beside their width at rest
	var rises: Array[float] = []  # how far the shoulders have risen since then
	var edge := false  # a look had the fist at the picture's edge
	var beyond := false  # the arm points out of the picture, and no fist is seen

	func clear() -> void:
		since = -1.0
		last = -1.0
		places.clear()
		acrosses.clear()
		rises.clear()
		edge = false
		beyond = false


## main.gd's _write, to draw text with: (canvas, text, at, pixels, colour, centred).
var write: Callable
## Called to have the tracker forget its player, as the next is asked for.
var let_go: Callable
var profiles: Profiles
var area := Rect2(0, 0, 720, 540)  ## where the picture is: players come in its pixels
var state := &"wait"  ## wait, rest, pose, try, done or sorry
var kept := 0  ## players kept since the start, for the log

var _now := 0.0
var _last_look := 0.0
var _since := 0.0  # when this state, or this pose, began
var _player: Tracker.Player  # the newest look at them
var _seen := -99.0
var _picture := Vector2i.ZERO
var _mids: Array[Vector2] = []  # the middle of the shoulders at the last few looks
var _up_since := -1.0
var _up_last := -1.0
var _ups := {"head": [], "trunk": [], "arm": []}  # their shape in every look with both hands up
var _taken_for := -1  # what a game would have made of them as they began: -1 not yet settled
var _stood: Array[Dictionary] = []  # looks at them at rest
var _rest := {}  # across, middle, head, trunk
var _step := 0
var _stays: Array[Stay] = [Stay.new(), Stay.new()]
var _caught := {}  # pose -> {arm -> {degrees, widths, edge, across, rise}}
var _first_caught := -1.0
var _beyond := false  # an arm is pointing out of the picture
var _profile: Profiles.Profile
var _trial := -1
var _button: Hold
var _button_arm := 0
var _button_edge := false
var _shown := 0.0
var _touched := -1.0
var _gap_until := 0.0
var _results: Array[Dictionary] = []
var _next: Hold


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST


## Starts again from nothing: as the mode is chosen.
func begin(now: float) -> void:
	_now = now
	_player = null
	_seen = -99.0
	_to_wait()


## Whether the mode's own square may be held: not while somebody is being measured,
## whose arm may well pass over it.
func resting() -> bool:
	return state == &"wait" or state == &"done"


## The words for the foot of the picture.
func says() -> String:
	if state == &"pose":
		return OFF_THE_PICTURE if _beyond else SAYS[StringName(STEPS[_step])]
	return SAYS[state]


## What the screen is waiting for, for a made-up player to do: {state}, and with it
## the pose to make, or the place to put a hand on and which arm's it is.
func wanted() -> Dictionary:
	match state:
		&"pose":
			return {"state": state, "pose": STEPS[_step]}
		&"try":
			if _button != null:
				return {"state": state, "at": _button.rect.get_center(), "arm": _button_arm, "trial": _trial}
		&"done":
			return {"state": state, "at": _next.rect.get_center(), "arm": _button_arm}
	return {"state": state}


## Takes a frame's players, at `now` on any steady clock.
func feed(frame: Tracker.Frame, now: float) -> void:
	_now = now
	if frame.width > 0:
		_picture = Vector2i(frame.width, frame.height)
	var player: Tracker.Player = null
	for found in frame.players:
		if player == null or (found.followed() and not player.followed()):
			player = found
	if player == null:
		tick(now)
		return
	var delta := clampf(now - _last_look, 0.0, 0.2)
	_last_look = now
	_player = player
	_seen = now
	_mids.append(player.shoulders())
	if _mids.size() > 6:
		_mids.remove_at(0)
	var shape := Profiles.measure(player)
	if shape.get("up", false):
		for key: String in _ups:
			if shape.has(key):
				_ups[key].append(shape[key])
	match state:
		&"wait":
			_wait(player)
		&"rest":
			_stand(player, shape)
		&"pose":
			_pose(player)
		&"try":
			_try(player, delta)
		&"done":
			if _next.update(delta, _spots(player)):
				_to_wait()
				let_go.call()
	tick(now)
	queue_redraw()


## Call every frame the game draws: what happens with nobody in sight.
func tick(now: float) -> void:
	_now = now
	var was := state
	if state == &"sorry":
		if now - _since > SORRY:
			_to_wait()
	elif state != &"wait" and now - _seen > LOST:
		if state == &"try":
			_keep_trials()
		print("[motion] calibrate: the player left during %s" % state)
		_to_wait()
		let_go.call()
	elif state == &"rest" and now - _since > REST_MOST:
		_to_wait()
	if state != was:
		queue_redraw()


# ---------------------------------------------------------------- the steps

func _to_wait() -> void:
	state = &"wait"
	_since = _now
	_up_since = -1.0
	_up_last = -1.0
	_taken_for = -1
	_button = null
	_next = null
	_profile = null
	for key: String in _ups:
		_ups[key].clear()
	if profiles != null:
		profiles.forget()
	queue_redraw()


func _wait(player: Tracker.Player) -> void:
	if not player.followed():
		return  # the tracker is picking them (--pick=hands-up), and shows how nearly
	# What a game would make of them, from the same looks a game would have.
	var fitted := profiles.fit(player)
	if _raised(player):
		if _up_since < 0.0:
			_up_since = _now
		_up_last = _now
		if _now - _up_since >= BEGIN:
			_taken_for = fitted.id if profiles.settled(player.side) else -1
			state = &"rest"
			_since = _now
			_stood.clear()
			print("[motion] calibrate: begun")
	elif _up_since >= 0.0 and _now - _up_last > LAPSE:
		_up_since = -1.0
		for key: String in _ups:
			_ups[key].clear()
		profiles.forget()


## Both hands up: each wrist well above its shoulder, or with the hand out of the top
## of the picture, the elbow above it.
func _raised(player: Tracker.Player) -> bool:
	var across := player.across()
	for arm in 2:
		var shoulder := player.points[Tracker.RIGHT_SHOULDER + arm]
		var wrist_up := player.has(Tracker.RIGHT_WRIST + arm) \
				and shoulder.y - player.points[Tracker.RIGHT_WRIST + arm].y >= UP_BY * across
		var elbow_up := not player.has(Tracker.RIGHT_WRIST + arm) and player.has(Tracker.RIGHT_ELBOW + arm) \
				and shoulder.y - player.points[Tracker.RIGHT_ELBOW + arm].y >= ELBOW_UP_BY * across
		if not wrist_up and not elbow_up:
			return false
	return true


## At rest: arms hanging and the shoulders still, for long enough to take their width.
func _stand(player: Tracker.Player, shape: Dictionary) -> void:
	var across := player.across()
	var hanging := not shape.is_empty()
	for arm in 2:
		if player.points[Tracker.RIGHT_WRIST + arm].y - player.points[Tracker.RIGHT_SHOULDER + arm].y < DOWN_BY * across:
			hanging = false
	if not hanging:
		_stood.clear()
		return
	if not _stood.is_empty() and player.shoulders().distance_to(_stood[0].middle) > STAND_STILL * across:
		_stood.clear()
	_stood.append({"at": _now, "middle": player.shoulders(), "across": across,
		"head": shape.get("head", 0.0), "trunk": shape.get("trunk", 0.0)})
	if _now - _stood[0].at < HOLD or _stood.size() < 5:
		return
	_rest = {"across": _middle(_stood.map(func(look: Dictionary) -> float: return look.across)),
		"middle": _middle_place(_stood.map(func(look: Dictionary) -> Vector2: return look.middle))}
	for key: String in ["head", "trunk"]:
		var seen := _stood.map(func(look: Dictionary) -> float: return look[key]).filter(
			func(value: float) -> bool: return value > 0.0)
		if not seen.is_empty():
			_rest[key] = snappedf(_middle(seen), 0.001)
	state = &"pose"
	_caught.clear()
	_start_step(0)


func _start_step(step: int) -> void:
	_step = step
	_since = _now
	_first_caught = -1.0
	_beyond = false
	_caught[STEPS[step]] = {}
	for stay in _stays:
		stay.clear()


## One arm in this look: where its fist is from its shoulder. The shoulder is taken as
## half the resting width out from the middle of the shoulders as they now are, which
## is where a game will take it to be.
func _reading(player: Tracker.Player, arm: int) -> Dictionary:
	var unit: float = _rest.across
	var side := 1.0 if arm == Profiles.RIGHT else -1.0
	var shoulder := player.shoulders() + Vector2(side * 0.5 * unit, 0.0)
	for fist: Tracker.Hand in player.fists:
		if (fist.id - 1) % 2 == arm:
			var place := (fist.middle() - shoulder) / unit
			var margin := area.size * EDGE
			return {"seen": true, "place": place, "degrees": rad_to_deg(atan2(-place.y, side * place.x)),
				"edge": not Rect2(area.position + margin, area.size - 2.0 * margin).has_point(fist.middle())}
	# No fist. An arm that points out of the picture is one the picture cut short.
	if player.has(Tracker.RIGHT_ELBOW + arm):
		var elbow := (player.points[Tracker.RIGHT_ELBOW + arm] - shoulder) / unit
		if elbow.length() > 0.4 and not area.has_point(shoulder + elbow.normalized() * Profiles.USUAL["out"] * unit):
			return {"seen": false, "beyond": true, "degrees": rad_to_deg(atan2(-elbow.y, side * elbow.x))}
	return {"seen": false, "beyond": false}


func _pose(player: Tracker.Player) -> void:
	var pose := STEPS[_step]
	var sector: Vector2 = SECTORS[pose]
	_beyond = false
	for arm in 2:
		if _caught[pose].has(arm):
			continue
		var stay := _stays[arm]
		var reading := _reading(player, arm)
		var there: bool = (reading.seen or reading.beyond) and reading.degrees >= sector.x and reading.degrees <= sector.y
		if there and reading.seen and reading.place.length() >= FAR:
			if stay.beyond or (not stay.places.is_empty()
					and reading.place.distance_to(_middle_place(stay.places)) > STILL):
				stay.clear()
			if stay.since < 0.0:
				stay.since = _now
			stay.last = _now
			stay.places.append(reading.place)
			stay.acrosses.append(player.across() / _rest.across)
			stay.rises.append((_rest.middle.y - player.shoulders().y) / _rest.across)
			stay.edge = stay.edge or reading.edge
			if _now - stay.since >= HOLD and stay.places.size() >= 5:
				var place := _middle_place(stay.places)
				_catch(pose, arm, {"degrees": rad_to_deg(atan2(-place.y, (1.0 if arm == Profiles.RIGHT else -1.0) * place.x)),
					"widths": place.length(), "edge": stay.edge,
					"across": _middle(stay.acrosses), "rise": _middle(stay.rises)})
		elif there and reading.beyond:
			_beyond = true
			if not stay.beyond:
				stay.clear()
				stay.beyond = true
				stay.since = _now
			stay.last = _now
			if _now - stay.since >= HOLD:
				_catch(pose, arm, {"degrees": Profiles.DEGREES[pose], "widths": null, "edge": true})
		elif stay.since >= 0.0 and _now - stay.last > LAPSE:
			stay.clear()

	var have: int = _caught[pose].size()
	if have == 2 or (have == 1 and _now - _first_caught >= ALONE) or _now - _since >= STEP_MOST:
		if _step + 1 < STEPS.size():
			_start_step(_step + 1)
		else:
			_measured()


func _catch(pose: String, arm: int, found: Dictionary) -> void:
	_caught[pose][arm] = found
	if _first_caught < 0.0:
		_first_caught = _now
	print("[motion] calibrate: %s arm %s, %s" % [Profiles.ARMS[arm], pose,
		"off the picture" if found.widths == null else "%.2f at %.0f degrees%s" % [
			found.widths, found.degrees, ", at the picture's edge" if found.edge else ""]])


## The poses are done: makes the profile and keeps it, then goes on to the squares.
func _measured() -> void:
	var profile := Profiles.Profile.new()
	var poses := []
	var measured := 0
	for pose in STEPS:
		for arm: int in _caught[pose]:
			var found: Dictionary = _caught[pose][arm]
			var record := {"pose": pose, "arm": Profiles.ARMS[arm], "edge": found.edge}
			if found.widths != null:
				profile.set_reach(arm, pose, found.degrees, found.widths)
				measured += 1
				record["degrees"] = snappedf(found.degrees, 0.1)
				record["widths"] = snappedf(found.widths, 0.001)
				record["across"] = snappedf(found.across, 0.001)
				record["rise"] = snappedf(found.rise, 0.001)
			poses.append(record)
	if measured < 2:
		state = &"sorry"
		_since = _now
		print("[motion] calibrate: too little seen, nothing kept")
		return

	profile.made = Time.get_datetime_string_from_system(false, true).left(16)
	profile.build = Profiles.middling(_ups)
	var middle: Vector2 = _rest.middle
	var unit: float = _rest.across
	var room := {}
	for arm in 2:
		room[Profiles.ARMS[arm]] = {}
		for pose in STEPS:
			room[Profiles.ARMS[arm]][pose] = snappedf(_room(middle, unit, arm, Profiles.DEGREES[pose]), 0.01)
	profile.notes = {
		"picture": [_picture.x, _picture.y],
		"stance": {"x": snappedf((middle.x - area.position.x) / area.size.x, 0.001),
			"y": snappedf((middle.y - area.position.y) / area.size.y, 0.001),
			"across": snappedf(unit / area.size.x, 0.0001)},
		"rest": {"head": _rest.get("head", 0.0), "trunk": _rest.get("trunk", 0.0)},
		"room": room,
		"poses": poses,
		"taken_for": _taken_for,
	}
	var near := profiles.nearest(profile.build)
	if near.profile != null:
		profile.notes["like"] = {"id": near.profile.id, "off": snappedf(near.off, 0.001)}
	profiles.add(profile)
	_profile = profile
	kept += 1
	print("[motion] profile %d kept: %s" % [profile.id, _line(profile)])
	if not profiles.trouble.is_empty():
		print("[motion] calibrate: ", profiles.trouble)

	state = &"try"
	_since = _now
	_trial = -1
	_button = null
	_results.clear()
	_gap_until = _now + BETWEEN


## How far the picture goes from a shoulder, the way an arm points, in shoulder-widths.
func _room(middle: Vector2, unit: float, arm: int, degrees: float) -> float:
	var side := 1.0 if arm == Profiles.RIGHT else -1.0
	var shoulder := middle + Vector2(side * 0.5 * unit, 0.0)
	var way := Vector2(side * cos(deg_to_rad(degrees)), -sin(deg_to_rad(degrees)))
	var most := INF
	for axis in 2:
		if way[axis] > 0.001:
			most = minf(most, (area.end[axis] - shoulder[axis]) / way[axis])
		elif way[axis] < -0.001:
			most = minf(most, (area.position[axis] - shoulder[axis]) / way[axis])
	return maxf(most, 0.0) / unit


func _try(player: Tracker.Player, delta: float) -> void:
	if _button == null:
		if _now >= _gap_until:
			_next_square()
		return
	var on := -1
	for fist: Tracker.Hand in player.fists:
		if _button.rect.has_point(fist.middle()):
			on = (fist.id - 1) % 2
	if on >= 0 and _touched < 0.0:
		_touched = _now - _shown
	if _button.press(delta, on >= 0):
		_tried(_now - _shown, on)
	elif _now - _shown >= TRY_MOST:
		_tried(-1.0, -1)


func _next_square() -> void:
	_trial += 1
	while _trial < TRIALS.size() and not _profile.measured(TRIALS[_trial][0]):
		_trial += 1
	if _trial >= TRIALS.size():
		_keep_trials()
		state = &"done"
		_since = _now
		_button_arm = Profiles.RIGHT if _profile.measured(Profiles.RIGHT) else Profiles.LEFT
		_next = Hold.new(_square_at(_button_arm, 20.0, 0.75, 0.9), NEXT_AFTER)
		return
	var trial: Array = TRIALS[_trial]
	_button_arm = trial[0]
	var unit: float = _rest.across
	var free := _profile.place(_middle_place(_mids), unit, trial[0], trial[1], trial[2])
	_button = Hold.new(_square_at(trial[0], trial[1], trial[2], trial[3]), PRESS)
	_button_edge = free.distance_to(_button.rect.get_center()) > 0.1 * unit
	_shown = _now
	_touched = -1.0


## A square of a size, where this player's profile puts it, kept inside the picture.
func _square_at(arm: int, degrees: float, share: float, size: float) -> Rect2:
	var unit: float = _rest.across
	var half := size * unit / 2.0
	var at := _profile.place(_middle_place(_mids), unit, arm, degrees, share, area.grow(-half - 2.0))
	return Rect2(at - Vector2(half, half), Vector2(2.0 * half, 2.0 * half))


func _tried(took: float, by: int) -> void:
	var trial: Array = TRIALS[_trial]
	var result := {"arm": Profiles.ARMS[trial[0]], "degrees": trial[1], "share": trial[2], "size": trial[3],
		"took": null, "edge": _button_edge}
	if took >= 0.0:
		result["took"] = snappedf(took, 0.01)
		result["touched"] = snappedf(_touched, 0.01)
		result["by"] = Profiles.ARMS[by]
	_results.append(result)
	_button = null
	_gap_until = _now + BETWEEN


func _keep_trials() -> void:
	if _profile == null or _results.is_empty():
		return
	_profile.notes["trials"] = _results.duplicate()
	profiles.write()
	var times := _times()
	var told := PackedStringArray()
	for share: float in times:
		told.append("%d%% of the reach %s" % [roundi(share * 100.0), "missed" if times[share] < 0.0 else "%.1f s" % times[share]])
	print("[motion] profile %d squares: %d of %d held; %s" % [_profile.id,
		_results.filter(func(result: Dictionary) -> bool: return result.took != null).size(), _results.size(),
		", ".join(told)])


## How long a square took to hold at each share of the reach, on average: {share ->
## seconds}, with -1 for a share that had a square nobody held, and none for a share
## with no squares.
func _times() -> Dictionary:
	var times := {}
	for share: float in SHARES:
		var sum := 0.0
		var count := 0
		var missed := false
		for result in _results:
			if is_equal_approx(result.share, share):
				if result.took == null:
					missed = true
				else:
					sum += result.took
					count += 1
		if missed:
			times[share] = -1.0
		elif count > 0:
			times[share] = sum / count
	return times


func _spots(player: Tracker.Player) -> Array[Vector2]:
	var spots: Array[Vector2] = []
	for fist: Tracker.Hand in player.fists:
		spots.append(fist.middle())
	return spots


## A profile's reach in a line, for the log: each pose, the left arm then the right.
func _line(profile: Profiles.Profile) -> String:
	var parts := PackedStringArray()
	for pose in STEPS:
		var both := PackedStringArray()
		for arm: int in [Profiles.LEFT, Profiles.RIGHT]:
			var pair: Variant = profile.reach[Profiles.ARMS[arm]].get(pose)
			both.append("-" if pair == null else "%.2f" % pair[1])
		parts.append("%s %s" % [pose, "/".join(both)])
	return ", ".join(parts)


static func _middle(numbers: Array) -> float:
	var sorted := numbers.duplicate()
	sorted.sort()
	@warning_ignore("integer_division")
	var half := sorted.size() / 2
	return sorted[half] if sorted.size() % 2 == 1 else (sorted[half - 1] + sorted[half]) / 2.0


## The middle of some places: of their x's, and of their y's.
static func _middle_place(places: Array) -> Vector2:
	return Vector2(_middle(places.map(func(place: Vector2) -> float: return place.x)),
		_middle(places.map(func(place: Vector2) -> float: return place.y)))


# ---------------------------------------------------------------- drawing

func _draw() -> void:
	var player := _player if _now - _seen <= 0.5 else null
	if player != null:
		_draw_figure(player)
		match state:
			&"wait":
				var share := 0.0
				if not player.followed():
					share = player.picked
				elif _up_since >= 0.0:
					share = (_now - _up_since) / BEGIN
				if share > 0.0:
					_bar(player.head() - Vector2(0, 0.9 * player.across()), share)
			&"rest":
				if not _stood.is_empty():
					_bar(player.head() - Vector2(0, 0.9 * player.across()), (_now - _stood[0].at) / HOLD)
			&"pose":
				_draw_pose(player)
			&"done":
				_draw_reach(player)
	if state == &"try" and _button != null:
		_draw_square(_button, str(_trial + 1), ARM_SHADES[_button_arm])
	elif state == &"done" and _next != null:
		_draw_square(_next, "NEXT", BEZEL)

	var foot := Rect2(area.position.x, area.end.y - 56.0, area.size.x, 56.0)
	draw_rect(foot, Color(SHELL, 0.7))
	write.call(self, says(), Vector2(area.get_center().x, area.end.y - 21.0), 2, BONE, true)


## The player's figure, as the tracker has it, and a square on each fist.
func _draw_figure(player: Tracker.Player) -> void:
	for i in range(0, Tracker.BODY_BONES.size(), 2):
		var a := Tracker.BODY_BONES[i]
		var b := Tracker.BODY_BONES[i + 1]
		if player.has(a) and player.has(b):
			draw_line(player.points[a], player.points[b], Color(SHELL, 0.8), 5.0)
			draw_line(player.points[a], player.points[b], MIST, 3.0)
	var half := 0.14 * player.across()
	if player.has(Tracker.NOSE):
		draw_rect(Rect2(player.head() - Vector2(half, half), Vector2(2.0 * half, 2.0 * half)), MIST)
	for fist: Tracker.Hand in player.fists:
		_outline(fist.box, 3.0, ARM_SHADES[(fist.id - 1) % 2])


## The way each arm should point, and a square on each fist that fills while it holds.
func _draw_pose(player: Tracker.Player) -> void:
	var pose := STEPS[_step]
	var unit: float = _rest.across
	for arm in 2:
		var side := 1.0 if arm == Profiles.RIGHT else -1.0
		var shoulder := player.shoulders() + Vector2(side * 0.5 * unit, 0.0)
		var turn := deg_to_rad(Profiles.DEGREES[pose])
		var caught: bool = _caught[pose].has(arm)
		draw_line(shoulder, shoulder + Vector2(side * cos(turn), -sin(turn)) * GUIDE * unit,
			Color(ARM_SHADES[arm], 0.35 if caught else 0.8), 2.0)
		for fist: Tracker.Hand in player.fists:
			if (fist.id - 1) % 2 != arm:
				continue
			var square := Rect2(fist.middle() - Vector2(0.3, 0.3) * unit, Vector2(0.6, 0.6) * unit)
			var share := 1.0 if caught else 0.0
			if not caught and _stays[arm].since >= 0.0:
				share = clampf((_now - _stays[arm].since) / HOLD, 0.0, 1.0)
			draw_rect(Rect2(square.position.x, square.end.y - square.size.y * share, square.size.x, square.size.y * share),
				Color(ARM_SHADES[arm], 0.9 if caught else 0.6))
			_outline(square, 2.0, BONE)


## What was measured, round the player as they now stand: full stretch, and four
## fifths of it, where a game would put a square.
func _draw_reach(player: Tracker.Player) -> void:
	var middle := player.shoulders()
	var unit: float = _rest.across
	for arm in 2:
		for share: float in [0.8, 1.0]:
			var before := Vector2.INF
			for pose in STEPS:
				var pair: Variant = _profile.reach[Profiles.ARMS[arm]].get(pose)
				if pair == null:
					continue
				var at := middle + _profile.offset(arm, pair[0], share) * unit
				if before != Vector2.INF:
					draw_line(before, at, Color(ARM_SHADES[arm], 0.9 if share == 1.0 else 0.45), 2.0)
				before = at
				if share == 1.0:
					draw_rect(Rect2(at - Vector2(5, 5), Vector2(10, 10)), ARM_SHADES[arm])


func _draw_square(button: Hold, label: String, shade: Color) -> void:
	var rect := button.rect
	draw_rect(rect, Color(SHELL, 0.55))
	var filled := rect.size.y * clampf(button.share(), 0.0, 1.0)
	draw_rect(Rect2(rect.position.x, rect.end.y - filled, rect.size.x, filled), shade)
	_outline(rect, 2.0, BONE)
	if rect.size.x >= 40.0:
		write.call(self, label, rect.get_center() + Vector2(0, 7), 2, BONE, true)


## A bar that fills, with its middle at `at`.
func _bar(at: Vector2, share: float) -> void:
	var rect := Rect2(at - Vector2(50, 7), Vector2(100, 14))
	draw_rect(rect, Color(SHELL, 0.7))
	draw_rect(Rect2(rect.position, Vector2(rect.size.x * clampf(share, 0.0, 1.0), rect.size.y)), BEZEL)
	_outline(rect, 2.0, BONE)


func _outline(rect: Rect2, thick: float, colour: Color) -> void:
	draw_rect(Rect2(rect.position, Vector2(rect.size.x, thick)), colour)
	draw_rect(Rect2(rect.position.x, rect.end.y - thick, rect.size.x, thick), colour)
	draw_rect(Rect2(rect.position.x, rect.position.y + thick, thick, rect.size.y - 2.0 * thick), colour)
	draw_rect(Rect2(rect.end.x - thick, rect.position.y + thick, thick, rect.size.y - 2.0 * thick), colour)


## The panel's part: a little figure in the pose asked for, and the numbers. `left` is
## the left edge of the panel's text, and `canvas` what main.gd draws the panel on.
func draw_panel(canvas: CanvasItem, left: float) -> void:
	var degrees := -72.0
	if state == &"wait":
		degrees = 72.0
	elif state == &"pose":
		degrees = Profiles.DEGREES[STEPS[_step]]
	_draw_guide(canvas, Vector2(left + 104.0, 138.0), 28.0, degrees)

	match state:
		&"wait":
			write.call(canvas, "PLAYERS KEPT", Vector2(left, 262), 2, MIST)
			write.call(canvas, str(profiles.kept.size()), Vector2(left, 318), 5, BONE)
			if _player != null and _now - _seen <= 0.5 and profiles.settled(_player.side):
				var fitted := profiles.fit(_player)
				write.call(canvas, "YOU LOOK LIKE", Vector2(left, 368), 2, MIST)
				write.call(canvas, "PLAYER %d" % fitted.id if fitted.id > 0 else "NOBODY KEPT", Vector2(left, 396), 2, BONE)
		&"rest", &"pose":
			var step := 1 if state == &"rest" else _step + 2
			write.call(canvas, "STEP %d OF %d" % [step, STEPS.size() + 1], Vector2(left, 262), 2, BONE)
			if state == &"pose":
				for arm: int in [Profiles.LEFT, Profiles.RIGHT]:
					var y := 300.0 if arm == Profiles.LEFT else 348.0
					var caught: Variant = _caught[STEPS[_step]].get(arm)
					var share := 0.0
					if caught != null:
						share = 1.0
					elif _stays[arm].since >= 0.0:
						share = clampf((_now - _stays[arm].since) / HOLD, 0.0, 1.0)
					write.call(canvas, "LEFT" if arm == Profiles.LEFT else "RIGHT", Vector2(left, y), 2, MIST)
					var bar := Rect2(left + 76.0, y - 16.0, 124.0, 18.0)
					canvas.draw_rect(bar, FIELD_LIGHT)
					canvas.draw_rect(Rect2(bar.position, Vector2(bar.size.x * share, bar.size.y)), ARM_SHADES[arm])
					if caught != null:
						write.call(canvas, "OFF" if caught.widths == null else "%.2f" % caught.widths,
							bar.position + Vector2(8, 15), 2, SHELL)
		&"try":
			write.call(canvas, "SQUARE %d OF %d" % [mini(_trial + 1, TRIALS.size()), TRIALS.size()], Vector2(left, 262), 2, BONE)
			if not _results.is_empty():
				var took: Variant = _results[-1].took
				write.call(canvas, "LAST ONE", Vector2(left, 306), 2, MIST)
				write.call(canvas, "MISSED" if took == null else "%.1f s" % took, Vector2(left, 334), 2, BONE)
		&"done":
			write.call(canvas, "PLAYER %d KEPT" % _profile.id, Vector2(left, 250), 2, BONE)
			write.call(canvas, "REACH", Vector2(left, 276), 2, MIST)
			write.call(canvas, "L", Vector2(left + 98.0, 276), 2, ARM_SHADES[Profiles.LEFT])
			write.call(canvas, "R", Vector2(left + 166.0, 276), 2, ARM_SHADES[Profiles.RIGHT])
			var y := 298.0
			for i in range(STEPS.size() - 1, -1, -1):
				write.call(canvas, STEPS[i].to_upper(), Vector2(left, y), 2, MIST)
				for arm: int in [Profiles.LEFT, Profiles.RIGHT]:
					var caught: Variant = _caught[STEPS[i]].get(arm)
					var words := "-"
					if caught != null:
						words = "OFF" if caught.widths == null else "%.2f" % caught.widths
					write.call(canvas, words, Vector2(left + (78.0 if arm == Profiles.LEFT else 146.0), y), 2, BONE)
				y += 22.0
			# How long a square took to hold, by how far out it was.
			var times := _times()
			if not times.is_empty():
				write.call(canvas, "TIME TO HOLD", Vector2(left, 394), 2, MIST)
				var x := left
				for share: float in SHARES:
					write.call(canvas, "%d%%" % roundi(share * 100.0), Vector2(x, 416), 2, MIST)
					var took: float = times.get(share, 0.0)
					write.call(canvas, "-" if took == 0.0 else "MISS" if took < 0.0 else "%.1f" % took, Vector2(x, 438), 2, BONE)
					x += 70.0
		&"sorry":
			write.call(canvas, "NOTHING KEPT", Vector2(left, 262), 2, BONE)


## A stick figure with both arms at an angle, its shoulders' middle at `at`.
func _draw_guide(canvas: CanvasItem, at: Vector2, unit: float, degrees: float) -> void:
	var turn := deg_to_rad(degrees)
	canvas.draw_rect(Rect2(at + Vector2(-0.3, -1.05) * unit, Vector2(0.6, 0.6) * unit), BONE)
	canvas.draw_line(at + Vector2(-0.5, 0) * unit, at + Vector2(0.5, 0) * unit, BONE, 3.0)
	canvas.draw_line(at, at + Vector2(0, 1.4) * unit, BONE, 3.0)
	for side: float in [-1.0, 1.0]:
		canvas.draw_line(at + Vector2(0, 1.4) * unit, at + Vector2(side * 0.4, 2.9) * unit, BONE, 3.0)
		var shoulder := at + Vector2(side * 0.5, 0) * unit
		canvas.draw_line(shoulder, shoulder + Vector2(side * cos(turn), -sin(turn)) * 1.7 * unit,
			ARM_SHADES[Profiles.RIGHT if side > 0.0 else Profiles.LEFT], 3.0)
