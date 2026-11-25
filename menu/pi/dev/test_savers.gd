extends SceneTree
## Dev tool: plays each screen saver (launcher/savers.gd) through half an hour of its own
## time in a few seconds, with no screen, and says how far each got: the games it
## finished, and how long they took.
##
##   godot --headless --path pi/launcher -s "$PWD/pi/dev/test_savers.gd"
##
## It ends with 1 if a saver finished fewer games than AT_LEAST, which is what a saver
## that has stuck does, or if somebody in the town hardly did anything. A script error
## shows as "SCRIPT ERROR" in what it prints, and one that stops this script (savers.gd
## not compiling) ends it with 1 after GIVE_UP seconds.
## --minutes=N plays each for N minutes instead.

const Savers := preload("res://savers.gd")
const STEP := 1.0 / 30.0  # the menu draws a saver thirty times a second
## The fewest games (walls hit, riders gone by, raiders shot down, errands run) each
## should finish in half an hour.
const AT_LEAST := {"bounce": 200, "warp": 30, "snake": 3, "bricks": 8, "maze": 15, "dogfight": 60,
	"town": 300}
const GIVE_UP := 180.0

var _canvas: Control
var _saver: RefCounted


func _initialize() -> void:
	create_timer(GIVE_UP).timeout.connect(
		func() -> void:
			print("gave up after %d s: this script was stopped by an error above" % int(GIVE_UP))
			quit(1)
	)
	_canvas = Control.new()
	_canvas.size = Vector2(1920, 1080)
	_canvas.draw.connect(
		func() -> void:
			if _saver != null:
				_saver.draw(_canvas, Rect2(0, 0, 1920, 1080))
	)
	root.add_child(_canvas)
	_run.call_deferred()


func _run() -> void:
	var minutes := 30.0
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--minutes="):
			minutes = float(arg.trim_prefix("--minutes="))
	var font := FontFile.new()
	font.load_dynamic_font("res://fonts/Jersey10-Regular.ttf")
	var failed := false
	for name: String in Savers.NAMES + ["shuffle"]:
		_saver = Savers.new(name, font, 56)
		var shown := {}  # the savers "shuffle" got through
		var lasted: Array[float] = []  # seconds each game took
		var began := 0.0
		var rounds := 0
		var longest := 0  # the snake's best length
		for i in int(minutes * 60.0 / STEP):
			_saver.step(STEP)
			shown[_saver.which] = true
			if name == "bounce" and i == 100:
				_saver._scene._corner()  # corners are rare: cheer one, to draw the cheer
			if name == "snake":
				longest = maxi(longest, _saver._scene._body.size())
			if name != "shuffle" and _saver.rounds() != rounds:
				rounds = _saver.rounds()
				lasted.append(i * STEP - began)
				began = i * STEP
			if i % 45 == 0:  # draw now and then, as drawing is code too
				_canvas.queue_redraw()
				await process_frame
		if name == "shuffle":
			print("shuffle: showed %s" % ", ".join(shown.keys()))
			# One to begin with and another each time it changes: four of the seven in
			# half an hour, as it chooses by chance.
			failed = failed or shown.size() < mini(4, 1 + int(minutes * 60.0 / Savers.SHUFFLE_EVERY))
			continue
		var line := "%s: %d in %d minutes" % [name, rounds, int(minutes)]
		if not lasted.is_empty():
			var total := 0.0
			for seconds in lasted:
				total += seconds
			line += ", each %.1f s on average (%.1f to %.1f)" % [total / lasted.size(), lasted.min(), lasted.max()]
		if name == "snake":
			line += ", longest %d squares" % longest
		if name == "dogfight":
			line = line.replace(" in ", " raiders down in ") + ", %d by the fighter" % _saver._scene._kills
		if name == "town":
			var town: RefCounted = _saver._scene._town
			var fewest := ""
			for who: String in town.LOCALS:
				if fewest == "" or town.errands.get(who, 0) < town.errands.get(fewest, 0):
					fewest = who
			line = line.replace(" in ", " errands in ") + ", %d days (%s), %d catches, fewest %d (%s)" % [
				town.days.size(), ", ".join(town.days.map(func(e: String) -> String: return e if e != "" else "quiet")),
				town.catches, town.errands.get(fewest, 0), fewest]
			if town.errands.get(fewest, 0) < 3:
				line += "  STUCK: someone in the town hardly did anything"
				failed = true
		if name == "bounce":  # less the one cheered above
			line = line.replace(" in ", " walls in ") + ", %d corners" % (_saver._scene._corners - 1)
		var enough: int = roundi(AT_LEAST[name] * minutes / 30.0)
		if rounds < enough:
			line += "  TOO FEW: at least %d expected" % enough
			failed = true
		print(line)
	_saver = null
	quit(1 if failed else 0)
