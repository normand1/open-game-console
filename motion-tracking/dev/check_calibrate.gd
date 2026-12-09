extends SceneTree
## Checks the calibrate mode with made-up players and no screen, faster than life:
##
##     godot --headless --path pi/app -s "$PWD/dev/check_calibrate.gd"
##
## Each player is pi/app/stand_in.gd's, of a build whose reach is known, so what the
## calibration measures can be held against it. It leaves with 1 if anything failed.
## It keeps its players in a file of its own, not the console's.

const Tracker := preload("res://addons/console_motion/tracker.gd")
const Profiles := preload("res://addons/console_motion/profiles.gd")
const Calibrate := preload("res://calibrate.gd")
const StandIn := preload("res://stand_in.gd")

const AREA := Rect2(0, 0, 720, 540)

var _failed := 0
var _checked := 0
var _clock := 100.0  # the made-up time, in seconds


func _initialize() -> void:
	_run.call_deferred()


func _check(what: String, ok: bool) -> void:
	_checked += 1
	if not ok:
		_failed += 1
		print("FAILED: ", what)


func _near(a: float, b: float, by: float) -> bool:
	return absf(a - b) <= by


## A calibration with nobody in front of it yet, keeping its players in `file`.
func _screen(file: String) -> Calibrate:
	var calibrate := Calibrate.new()
	calibrate.area = AREA
	calibrate.profiles = Profiles.new(file)
	calibrate.write = func(_canvas: CanvasItem, _text: String, _at: Vector2, _pixels: int, _colour: Color,
			_centred := false) -> void: pass
	calibrate.let_go = func() -> void: pass
	root.add_child(calibrate)
	calibrate.begin(_clock)
	return calibrate


## One look: the stand-in's players as the tracker would hand them over, in the
## picture's pixels.
func _look(calibrate: Calibrate, stand_in: StandIn) -> void:
	_clock += 1.0 / StandIn.LOOKS
	var frame := Tracker.Frame.new()
	frame.arms = true
	frame.width = 640
	frame.height = 480
	for player: Tracker.Player in stand_in.players(_clock):
		for i in player.points.size():
			player.points[i] = AREA.position + player.points[i] * AREA.size
		for fist in player.fists:
			fist.box = Rect2(AREA.position + fist.box.position * AREA.size, fist.box.size * AREA.size)
			for i in fist.points.size():
				fist.points[i] = AREA.position + fist.points[i] * AREA.size
		frame.players.append(player)
		frame.hands.append_array(player.fists)
	calibrate.feed(frame, _clock)


## Runs until so many players have finished and walked off, or the seconds run out.
func _play(calibrate: Calibrate, stand_in: StandIn, players: int, most := 150.0) -> void:
	var until := _clock + most * players
	while stand_in.rounds < players and _clock < until:
		_look(calibrate, stand_in)


func _pose(profile: Profiles.Profile, arm: String, pose: String) -> Dictionary:
	for record: Dictionary in profile.notes.poses:
		if record.arm == arm and record.pose == pose:
			return record
	return {}


func _run() -> void:
	var folder := OS.get_cache_dir().path_join("motion-calibrate-check-%d" % Time.get_ticks_usec())
	var file := folder.path_join("motion-profiles.json")

	# An adult, a child, somebody tall, and the adult again.
	var calibrate := _screen(file)
	var stand_in := StandIn.new(calibrate.wanted)
	_play(calibrate, stand_in, 4)
	var kept := Profiles.new(file).kept
	_check("four players are kept (%d)" % kept.size(), kept.size() == 4 and stand_in.rounds == 4)
	if kept.size() == 4:
		var adult: Profiles.Profile = kept[0]
		var child: Profiles.Profile = kept[1]
		var tall: Profiles.Profile = kept[2]
		var again: Profiles.Profile = kept[3]
		var builds := StandIn.BUILDS

		# What was measured is what the build reaches.
		for case: Array in [[adult, "adult"], [child, "child"], [again, "adult"]]:
			var profile: Profiles.Profile = case[0]
			var true_reach := StandIn.reach(builds[case[1]])
			for arm in 2:
				for pose in Profiles.POSES:
					var far := profile.widths(arm, Profiles.DEGREES[pose])
					_check("the %s's %s arm reaches %.2f %s (%.2f)" % [case[1], Profiles.ARMS[arm], true_reach, pose, far],
						_near(far, true_reach, 0.06))
			_check("the %s's poses are where they were asked" % case[1],
				_near(_pose(profile, "right", "out").degrees, 0.0, 3.0) and _near(_pose(profile, "left", "up").degrees, 90.0, 3.0)
				and _near(_pose(profile, "right", "low").degrees, -45.0, 3.0) and _near(_pose(profile, "left", "high").degrees, 45.0, 3.0))
			_check("none of the %s's was cut short by the picture" % case[1],
				profile.notes.poses.all(func(record: Dictionary) -> bool: return not record.edge))
			_check("the %s held every square (%d)" % [case[1], profile.notes.trials.size()], profile.notes.trials.size() == 12
				and profile.notes.trials.all(func(trial: Dictionary) -> bool: return trial.took != null and trial.took < 4.0))
			_check("each with the arm it was for", profile.notes.trials.all(
				func(trial: Dictionary) -> bool: return trial.by == trial.arm and not trial.edge))
		_check("their shapes are their builds", _near(adult.build.head, 0.62, 0.03) and _near(adult.build.trunk, 1.4, 0.04)
			and _near(adult.build.arm, 1.9, 0.05) and _near(child.build.head, 0.85, 0.04) and _near(child.build.arm, 1.6, 0.05))
		_check("and so are their shapes at rest", _near(adult.notes.rest.head, 0.62, 0.03) and _near(child.notes.rest.trunk, 1.5, 0.05))
		_check("where each stood, and how big", _near(adult.notes.stance.x, 0.5, 0.01) and _near(adult.notes.stance.y, 235.0 / 540.0, 0.01)
			and _near(adult.notes.stance.across, 84.0 / 720.0, 0.004) and _near(child.notes.stance.y, 330.0 / 540.0, 0.01)
			and _near(child.notes.stance.across, 50.0 / 720.0, 0.004))
		_check("how much room the picture had", _near(adult.notes.room.right.out, (720.0 - 402.0) / 84.0, 0.1)
			and _near(adult.notes.room.left.up, 235.0 / 84.0, 0.1) and _near(tall.notes.room.right.up, 215.0 / 104.0, 0.1))
		_check("the picture's size is noted", adult.notes.picture == [640.0, 480.0])

		# Somebody tall, near the camera: straight up is out of the top of the picture.
		var true_tall := StandIn.reach(builds["tall"])
		_check("the tall one's reach out and high is measured", _near(tall.widths(0, 0.0), true_tall, 0.06)
			and _near(tall.widths(1, 45.0), true_tall, 0.06))
		_check("straight up is noted as off the picture, and not measured",
			_pose(tall, "right", "up").get("edge", false) and not _pose(tall, "right", "up").has("widths")
			and _pose(tall, "left", "up").get("edge", false) and not tall.reach.right.has("up"))
		_check("up there, their reach is taken as what it is high", _near(tall.widths(0, 90.0), tall.widths(0, 45.0), 0.001))
		var up_squares: Array = tall.notes.trials.filter(func(trial: Dictionary) -> bool: return trial.degrees == 80.0)
		_check("squares the picture had no room for were pulled in, and marked",
			up_squares.size() == 3 and up_squares.any(func(trial: Dictionary) -> bool: return trial.edge)
			and tall.notes.trials.all(func(trial: Dictionary) -> bool: return trial.took != null))

		# Known again, or not.
		_check("the first player is like nobody", adult.notes.taken_for == 0 and not adult.notes.has("like"))
		_check("the child is not taken for the adult", child.notes.taken_for == 0 and child.notes.like.id == 1
			and child.notes.like.off > Profiles.SAME)
		_check("nor the tall one for either", tall.notes.taken_for == 0 and tall.notes.like.off > Profiles.SAME)
		_check("the adult, back again, is known as they begin (taken for %d, %.3f off)" % [again.notes.taken_for, again.notes.like.off],
			again.notes.taken_for == 1 and again.notes.like.id == 1 and again.notes.like.off < 0.04)

		# What a game makes of it: its own reader, the child holding both hands up.
		var games := Profiles.new(file)
		var small: Dictionary = builds["child"]
		var at: Vector2 = small.stands
		var across: float = small.across
		var limited := small.duplicate()
		limited["stretch"] = false
		var player := Tracker.Player.standing(0, at, across, at + Vector2(0.95, -1.45) * across,
			at + Vector2(-0.95, -1.45) * across, limited)
		var fitted: Profiles.Profile
		for i in 20:
			fitted = games.fit(player)
		_check("a game fits the child with the child's profile", fitted.id == child.id)
		var reach_pixels := StandIn.reach(small) * across
		var shoulder := at + Vector2(0.5 * across, 0)
		_check("a square at all of their reach is one they can just reach",
			_near(fitted.spot(player, Profiles.RIGHT, 0.0, 1.0).distance_to(shoulder), reach_pixels, 0.06 * across))
		_check("where the usual reach would have put it beyond them",
			games.usual().spot(player, Profiles.RIGHT, 0.0, 1.0).distance_to(shoulder) > reach_pixels + 0.3 * across)

	# One arm that stays down: the other is measured alone.
	calibrate.queue_free()
	var one_file := folder.path_join("one.json")
	calibrate = _screen(one_file)
	stand_in = StandIn.new(calibrate.wanted, "one")
	_play(calibrate, stand_in, 1, 220.0)
	kept = Profiles.new(one_file).kept
	_check("a player with one arm to raise is kept", kept.size() == 1)
	if kept.size() == 1:
		var one: Profiles.Profile = kept[0]
		_check("their right arm is measured and their left is not", one.measured(Profiles.RIGHT) and not one.measured(Profiles.LEFT)
			and one.reach.right.size() == 4 and one.reach.left.is_empty())
		_check("the left borrows the right's reach", _near(one.widths(Profiles.LEFT, 0.0), one.widths(Profiles.RIGHT, 0.0), 0.001))
		_check("and only the right arm's squares were asked for", one.notes.trials.size() == 6
			and one.notes.trials.all(func(trial: Dictionary) -> bool: return trial.arm == "right" and trial.took != null))

	# Somebody who walks off part way through: nothing is kept, and it asks again.
	calibrate.queue_free()
	var left_file := folder.path_join("left.json")
	calibrate = _screen(left_file)
	stand_in = StandIn.new(calibrate.wanted, "adult")
	while calibrate.state != &"pose" and _clock < 1000.0:
		_look(calibrate, stand_in)
	_check("measuring begins when both hands go up, and the arms come down", calibrate.state == &"pose")
	_check("the mode's square cannot be held meanwhile", not calibrate.resting())
	var nobody := Tracker.Frame.new()
	for i in 100:
		_clock += 1.0 / StandIn.LOOKS
		calibrate.feed(nobody, _clock)
	_check("with nobody there, it waits for the next player", calibrate.state == &"wait" and calibrate.resting())
	_check("and has kept nothing", Profiles.new(left_file).kept.is_empty())

	# Somebody whose fists the camera never finds.
	calibrate.queue_free()
	calibrate = _screen(left_file)
	stand_in = StandIn.new(calibrate.wanted, "adult")
	var began := _clock
	while calibrate.state != &"sorry" and _clock < began + 120.0:
		_clock += 1.0 / StandIn.LOOKS
		var frame := Tracker.Frame.new()
		for player: Tracker.Player in stand_in.players(_clock):
			for i in player.points.size():
				player.points[i] = AREA.position + player.points[i] * AREA.size
			if calibrate.state == &"pose":
				player.fists.clear()
				player.sure[Tracker.RIGHT_WRIST] = 0.1
				player.sure[Tracker.LEFT_WRIST] = 0.1
			frame.players.append(player)
		calibrate.feed(frame, _clock)
	_check("arms that are never seen are said to be so", calibrate.state == &"sorry")
	_check("and nothing is kept of them", Profiles.new(left_file).kept.is_empty())

	for name: String in ["motion-profiles.json", "one.json", "left.json"]:
		DirAccess.remove_absolute(folder.path_join(name))
	DirAccess.remove_absolute(folder)
	print("%d checks, %d failed" % [_checked, _failed])
	quit(1 if _failed > 0 else 0)
