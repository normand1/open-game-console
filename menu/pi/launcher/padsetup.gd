extends RefCounted
## Sets up the buttons of a controller Godot has no layout for (TASK-25), as RetroPie
## does on first start: it asks for each button and direction in turn and writes an SDL
## layout line for the pad's id. launcher.gd keeps the lines in
## ~/.config/console/pads.txt and adds them with Input.add_joy_mapping(); session.py
## hands the file to every game in SDL_GAMECONTROLLERCONFIG, which Godot and SDL read.
##
## It reads the pad's raw numbers: Godot numbers an unknown pad's buttons and axes as
## SDL's layout lines do (b0, a1), and gives its hat as D-pad buttons 11 to 14 (h0.1 and
## so on). A pad with more than eleven buttons of its own could be read wrongly there.

## SDL's name for each, and what the screen asks for.
const STEPS := [
	["a", "Press the bottom button: A, or cross"],
	["b", "Press the right button: B, or circle"],
	["x", "Press the left button: X, or square"],
	["y", "Press the top button: Y, or triangle"],
	["dpup", "Press up on the D-pad"],
	["dpdown", "Press down on the D-pad"],
	["dpleft", "Press left on the D-pad"],
	["dpright", "Press right on the D-pad"],
	["leftshoulder", "Press the left shoulder button"],
	["rightshoulder", "Press the right shoulder button"],
	["back", "Press Select, or Back, or Share"],
	["start", "Press Start, or Options"],
	["guide", "Press Home, the middle button"],
	["leftx", "Push the left stick right"],
	["lefty", "Push the left stick down"],
]
const SKIP_HOLD := 2.0  # seconds a button is held to skip a step
const HAT := {11: "h0.1", 12: "h0.4", 13: "h0.8", 14: "h0.2"}  # Godot's D-pad, from a hat

var device := -1
var step := 0
var got := {}  # SDL name -> "b2", "h0.1", "a0" or "a1~"
var note := ""  # a word on the last press, such as "That one is already set"

var _down := ""  # what is held, as SDL names it
var _down_at := 0.0
var _centre := -1  # an axis just used, waiting to come back to the middle


func _init(pad: int) -> void:
	device = pad


func done() -> bool:
	return step >= STEPS.size()


func ask() -> String:
	return "" if done() else STEPS[step][1]


## Takes an event. True when what shows changed.
func take(event: InputEvent) -> bool:
	if done() or not (event is InputEventJoypadButton or event is InputEventJoypadMotion) \
			or event.device != device:
		return false
	var now := Time.get_ticks_msec() / 1000.0
	if event is InputEventJoypadButton:
		var what: String = HAT.get(event.button_index, "b%d" % event.button_index)
		if event.pressed:
			_down = what
			_down_at = now
			return false
		if what != _down:
			return false
		_down = ""
		if now - _down_at >= SKIP_HOLD:
			note = "Skipped."
			step += 1
			return true
		if STEPS[step][0] in ["leftx", "lefty"]:
			return false  # a stick step waits for the stick
		return _assign(what)
	# A stick, or a trigger: only on a stick step, and once it is pushed well over.
	var motion := event as InputEventJoypadMotion
	if _centre == motion.axis:
		if absf(motion.axis_value) < 0.3:
			_centre = -1
		return false
	if not STEPS[step][0] in ["leftx", "lefty"] or absf(motion.axis_value) < 0.6:
		return false
	_centre = motion.axis
	return _assign("a%d%s" % [motion.axis, "" if motion.axis_value > 0.0 else "~"])


func _assign(what: String) -> bool:
	for name: String in got:
		if got[name].trim_suffix("~") == what.trim_suffix("~"):
			note = "That one is already set. Press another, or hold one to skip."
			return true
	got[STEPS[step][0]] = what
	note = ""
	step += 1
	return true


## The layout line for this pad, in SDL's form.
func line() -> String:
	var name := Input.get_joy_name(device).replace(",", " ")
	var parts := PackedStringArray([Input.get_joy_guid(device), name])
	for step_name: Array in STEPS:
		if got.has(step_name[0]):
			parts.append("%s:%s" % [step_name[0], got[step_name[0]]])
	parts.append("platform:Linux")
	return ",".join(parts) + ","
