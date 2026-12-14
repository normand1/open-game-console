extends Control
## Motion tracking test: the camera's picture, with a box on every hand found in it, or
## in its second mode strings to stretch between the hands and play (strings.gd), or in
## its third a player measured, for games to place their buttons by (calibrate.gd).
##
## The console's tracker does the looking: a program of its own, from the Open Game
## Console Motion library. It is started from here through that library's Godot addon
## (addons/console_motion/, a copy), and sends each camera frame together with the
## hands found in that frame, so a box is always drawn on the picture it was measured
## from.
##
## There is nothing to press: holding a hand on a square in a corner changes the
## mode. Calibrating follows a player's arms where the other two follow hands by their
## fingers, so the tracker is started again on the way in and on the way out. Nothing
## on the screen leaves, since a hand held there by chance would end the
## test: Home held on a gamepad does, the phone's or a real one, as in any game on the
## console (Esc on a keyboard too). Everything is drawn with rectangles, one shaded
## rectangle for the picture, and text, because the Pi's graphics driver is slow at
## anything else.
##
## Arguments after `--` go to the tracker (--rotate=180, --hands=1, --source=FILE ...),
## but for these:
##   --tracker=COMMAND the tracker to start, where it is not the console's own
##   --print-rates     write the panel's numbers to the log twice a second
##   --mode=strings    start in the strings mode; --mode=calibrate in that one
##   --puppet          hands from a script (puppet.gd) in place of the tracker's, which
##                     still runs and sends the picture; --puppet=alone starts no tracker.
##                     In the calibrate mode the script is a made-up player (stand_in.gd),
##                     kept in a file of its own and not among the console's players
##   --build=child     the one build that player has: adult, child, tall or one

# Named here, not with class_name: run with `godot --path` and never opened in the
# editor, the project has no list of class names.
const Strings := preload("res://strings.gd")
const StringsScript := preload("res://puppet.gd")
const Calibrate := preload("res://calibrate.gd")
const StandIn := preload("res://stand_in.gd")
const Profiles := preload("res://addons/console_motion/profiles.gd")
const Tracker := preload("res://addons/console_motion/tracker.gd")
const Picture := preload("res://addons/console_motion/picture.gd")
const Hold := preload("res://addons/console_motion/hold.gd")

const SCREEN := Vector2(960, 540)
const PICTURE := Rect2(0, 0, 720, 540)
const PANEL := Rect2(720, 0, 240, 540)
const PANEL_TEXT := 736.0  # the left edge of the panel's text
const MODE := Rect2(12, 12, 120, 120)  # the square that changes the mode
const CALIBRATE := Rect2(588, 12, 120, 120)  # and, from the boxes, the one that calibrates
const MODE_AFTER := 1.5
const HINT_AFTER := 2.0  # seconds without a hand before the hint shows
const QUIET_FOR := 0.5  # seconds without a frame before the last hands are forgotten
const GIVE_UP_AFTER := 8.0  # seconds a problem stays up before going back to the menu
const DIMMED := 0.62  # how bright the picture is behind the strings
const SHADED := 0.8  # and behind a player being measured
const PUPPET_LOOKS := 18.0  # looks a second from the puppet when no tracker sets the pace

# The console's colours, from menu/pi/launcher/launcher.gd.
const SHELL := Color("222326")
const BEZEL := Color("f2796b")
const FIELD := Color("0e5e62")
const FIELD_LIGHT := Color("18807f")
const BONE := Color("f5efe2")
const MIST := Color("a9d9d3")

# At this size one pixel of Jersey 10 is three screen pixels. All text is drawn from it
# and scaled to a whole number of screen pixels (see _write), so this is the only size
# the font is ever rendered at.
const FONT_SIZE := 56

# What the panel says in the strings mode: a heading, then its lines.
const HOW_TO := [
	["MAKE ONE", "Pinch with both", "hands and pull", "them apart."],
	["PLAY IT", "Flick a finger", "across it."],
	["TUNE IT", "Pinch an end", "and move it.", "Short is high."],
	["REMOVE IT", "Pinch its ends", "together."],
]

var _font: FontFile
var _stage: Control
var _picture: ColorRect
var _strings: Strings
var _calibrate: Calibrate
var _overlay: Control

var _tracker := Tracker.new()
var _camera := Picture.new()  # the camera's picture, for _picture to draw
# The square that changes the mode. The hand that changed it must leave the square
# before it counts again.
var _mode_square := Hold.new(MODE, MODE_AFTER)
var _calibrate_square := Hold.new(CALIBRATE, MODE_AFTER)

var _mode := &"boxes"
# How the tracker is started, each time it is: its command, what it is told, whether
# its hands are a script's, and whether it is left out altogether.
var _command := ""
var _for_tracker := PackedStringArray()
var _scripted := false
var _alone := false
var _build := ""
var _restart_in := 0  # frames until the tracker is started again, for the new mode
var _live := false  # frames have begun to arrive
var _hands: Array = []  # the newest frame's, each a Tracker.Hand in screen pixels
var _boxes: Array[Rect2] = []
var _words := "Starting the camera"
var _heard := ""  # the tracker's words last put on the screen
var _problem := false
var _leave_in := 0.0
var _since_frame := 0.0
var _since_hand := 0.0
var _frames := 0
var _spent := 0.0
var _shown_hands := 0
var _shown_rate := 0
var _shown_spent := 0
var _readout_wait := 0.0
var _log_rates := false
var _drawn := 0
var _drawn_at := 0


func _ready() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_HIDDEN

	_font = FontFile.new()
	_font.load_dynamic_font("res://fonts/Jersey10-Regular.ttf")
	_font.antialiasing = TextServer.FONT_ANTIALIASING_NONE
	_font.hinting = TextServer.HINTING_NONE
	_font.subpixel_positioning = TextServer.SUBPIXEL_POSITIONING_DISABLED
	# Render every letter now. Left until a letter is first drawn, each new one sends
	# the whole sheet of letters to the graphics card again. On the Pi's Vulkan driver
	# that runs a game out of graphics memory; on OpenGL, used here, it only costs time.
	for rid in _font.get_rids():
		TextServerManager.get_primary_interface().font_render_range(
			rid, Vector2i(FONT_SIZE, 0), 32, 126)

	# Some TVs cut the edges off the picture. The console says how much of each side
	# to keep clear (Menu, then Screen), and everything is drawn that much smaller.
	var margin := clampf(int(OS.get_environment("CONSOLE_SAFE_AREA")) / 100.0, 0.0, 0.1)
	_stage = Control.new()
	_stage.size = SCREEN
	_stage.position = SCREEN * margin
	_stage.scale = Vector2.ONE * (1.0 - 2.0 * margin)
	add_child(_stage)

	_picture = ColorRect.new()
	_picture.position = PICTURE.position
	_picture.size = PICTURE.size
	_picture.visible = false
	_picture.material = _camera.material
	_stage.add_child(_picture)

	_strings = Strings.new()
	_strings.position = PICTURE.position
	_strings.size = PICTURE.size
	_strings.write = _write
	_strings.visible = false
	_stage.add_child(_strings)

	_calibrate = Calibrate.new()
	_calibrate.set_anchors_preset(Control.PRESET_FULL_RECT)
	_calibrate.area = PICTURE
	_calibrate.write = _write
	_calibrate.let_go = func() -> void: _tracker.let_go()
	_calibrate.visible = false
	_stage.add_child(_calibrate)

	_overlay = Control.new()
	_overlay.set_anchors_preset(Control.PRESET_FULL_RECT)
	_overlay.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	_overlay.draw.connect(_draw_overlay)
	_stage.add_child(_overlay)

	var mode := &"boxes"
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--tracker="):
			_command = argument.trim_prefix("--tracker=")
		elif argument == "--print-rates":
			_log_rates = true
		elif argument == "--mode=strings" or argument == "--mode=calibrate":
			mode = StringName(argument.trim_prefix("--mode="))
		elif argument == "--puppet" or argument == "--puppet=alone":
			# With the tracker running, its picture and its pace and the script's hands.
			_scripted = true
			_alone = argument.ends_with("alone")
		elif argument.begins_with("--build="):
			_build = argument.trim_prefix("--build=")
			if not StandIn.BUILDS.has(_build):
				print("[motion] no build called %s: %s" % [_build, ", ".join(StandIn.BUILDS.keys())])
				_build = ""
		else:
			_for_tracker.append(argument)

	# The players measured are kept with the console's settings, for its games. A
	# script's made-up players are kept apart from them, and afresh each time.
	var made_up := OS.get_cache_dir().path_join("motion-profiles-made-up.json")
	if _scripted and FileAccess.file_exists(made_up):
		DirAccess.remove_absolute(made_up)
	_calibrate.profiles = Profiles.new(made_up if _scripted else "")
	if not _calibrate.profiles.trouble.is_empty():
		print("[motion] ", _calibrate.profiles.trouble)

	print("[motion] screen ready %.1f s after starting" % (Time.get_ticks_msec() / 1000.0))
	_set_mode(mode)
	_restart_in = 0
	_start_tracker()


## Starts the tracker for the mode the screen is in, stopping the one that was running.
## Boxes and strings follow hands by their fingers, and calibrating a player's arms.
func _start_tracker() -> void:
	_tracker.stop()
	_tracker = Tracker.new()
	_tracker.area = PICTURE  # hands then come in the pixels they are drawn at
	var arguments := _for_tracker.duplicate()
	if _mode == &"calibrate":
		var follows := false
		for argument in arguments:
			follows = follows or argument.begins_with("--follow")
		if not follows:
			arguments.append("--follow=arms")
		if _scripted:
			_tracker.puppet = StandIn.new(_calibrate.wanted, _build)
			_tracker.puppet_looks = StandIn.LOOKS
	elif _scripted:
		_tracker.puppet = StringsScript.hands()
		_tracker.puppet_looks = PUPPET_LOOKS
	_live = false
	_heard = ""
	_words = "Starting the camera"
	_hands = []
	_boxes.clear()
	if not _alone:
		var trouble := _tracker.start(arguments, _command)
		if not trouble.is_empty():
			_fail(trouble)
	_overlay.queue_redraw()


func _process(delta: float) -> void:
	if _restart_in > 0:
		# A frame or two first, so that the words are up before the old tracker is
		# waited for.
		_restart_in -= 1
		_overlay.queue_redraw()
		if _restart_in == 0 and not _problem:
			_start_tracker()
		return
	var frame := _tracker.take()
	if not _tracker.problem.is_empty() and not _problem:
		_fail(_tracker.problem)
	elif not _problem and _tracker.words != _heard:
		_heard = _tracker.words
		_words = _heard
		_overlay.queue_redraw()

	if _problem:
		_leave_in -= delta
		if _leave_in <= 0.0:
			get_tree().quit()
		return

	var before := [_boxes.size(), _since_hand > HINT_AFTER, _mode_square.held, _strings.count(),
		_calibrate_square.held]
	_since_frame += delta
	if frame != null:
		_show(frame)
		_since_frame = 0.0
	elif _since_frame > QUIET_FOR and not _hands.is_empty():
		_hands = []
		_boxes.clear()
		_strings.feed(_hands)
	_since_hand = 0.0 if not _boxes.is_empty() else _since_hand + delta

	# In the strings mode a hand carrying a string's end presses nothing, and nor does
	# the arm of somebody in the middle of being measured.
	var spots: Array[Vector2] = []
	if _mode == &"strings":
		spots = _strings.idle_spots()
	elif _mode == &"boxes" or _calibrate.resting():
		for box in _boxes:
			spots.append(box.get_center())
	if _mode == &"calibrate":
		_calibrate.tick(Time.get_ticks_msec() / 1000.0)
	# A square fills while a hand stays on it (hold.gd): a hand that slips off for a
	# moment loses some of its time, not all of it.
	if _mode_square.update(delta, spots):
		_set_mode(&"strings" if _mode == &"boxes" else &"boxes")
	elif _mode == &"boxes" and _calibrate_square.update(delta, spots):
		_set_mode(&"calibrate")

	# Numbers that change thirty times a second cannot be read: show them twice a second.
	_readout_wait -= delta
	if _readout_wait <= 0.0 and _frames > 0:
		_shown_spent = roundi(_spent / _frames)
		_frames = 0
		_spent = 0.0
		_readout_wait = 0.5
		if _log_rates:
			# With little to draw the screen is drawn only when it changes, so this is
			# how often it did, not how often it could.
			var now := Time.get_ticks_msec()
			var drawn := Engine.get_frames_drawn()
			print("[motion] %d looks a second, %d ms each, %d hands, %d frames a second, %d strings, %d notes" % [
				_shown_rate, _shown_spent, _shown_hands,
				roundi(1000.0 * (drawn - _drawn) / maxi(now - _drawn_at, 1)), _strings.count(), _strings.twangs])
			_drawn = drawn
			_drawn_at = now

	# Draw again only when the screen has something new to show. The picture changes
	# thirty times a second at most, and each frame drawn between takes processor time
	# from the tracker. (project.godot has low_processor_mode on for the same reason.)
	if frame != null or before != [
			_boxes.size(), _since_hand > HINT_AFTER, _mode_square.held, _strings.count(),
			_calibrate_square.held]:
		_overlay.queue_redraw()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed(&"ui_cancel"):
		get_tree().quit()


func _exit_tree() -> void:
	_tracker.stop()  # and with it the camera


## Boxes on the hands, strings between them, or a player measured.
func _set_mode(mode: StringName) -> void:
	# Into calibrating and out of it, the tracker follows something else.
	if (mode == &"calibrate") != (_mode == &"calibrate"):
		_restart_in = 2
		_words = "Starting the camera"
		_hands = []
		_boxes.clear()
	_mode = mode
	_mode_square.wait()
	_calibrate_square.wait()
	_strings.visible = mode == &"strings" and not _problem
	_calibrate.visible = mode == &"calibrate" and not _problem
	if mode == &"strings":
		# The hands now in view, so that the one on the square is known to be there
		# still, and must leave it before the square counts again.
		_strings.feed(_hands)
	else:
		_strings.hush()
	if mode == &"calibrate":
		_calibrate.begin(Time.get_ticks_msec() / 1000.0)
	_camera.material.set_shader_parameter(&"light",
		DIMMED if mode == &"strings" else SHADED if mode == &"calibrate" else 1.0)
	print("[motion] mode: %s" % mode)
	_overlay.queue_redraw()


## Puts a problem on the screen. With nothing to press, it then goes back to the menu.
func _fail(words: String) -> void:
	_problem = true
	_words = words + "\nGoing back to the menu."
	_leave_in = GIVE_UP_AFTER
	_live = false
	_picture.visible = false
	_strings.visible = false
	_strings.hush()
	_calibrate.visible = false
	_hands = []
	_boxes.clear()
	_overlay.queue_redraw()


func _show(frame: Tracker.Frame) -> void:
	if _camera.show(frame):
		_picture.visible = true

	# A hand is its number, two scores, its box and its 21 points.
	_hands = frame.hands
	_boxes.clear()
	for hand: Tracker.Hand in frame.hands:
		_boxes.append(hand.box)
	if _mode == &"strings":
		_strings.feed(_hands)
	elif _mode == &"calibrate":
		_calibrate.feed(frame, Time.get_ticks_msec() / 1000.0)

	if not _live:
		print("[motion] first picture %.1f s after starting" % (Time.get_ticks_msec() / 1000.0))
	_live = true
	_words = ""
	_frames += 1
	_spent += frame.spent
	_shown_hands = _boxes.size()
	_shown_rate = roundi(frame.rate)


func _draw_overlay() -> void:
	var lines := _words.split("\n", false)
	for i in lines.size():
		var y := PICTURE.get_center().y + (i - (lines.size() - 1) / 2.0) * 36.0 + 8.0
		_write(_overlay, lines[i], Vector2(PICTURE.get_center().x, y), 2 if _problem else 3, BONE, true)

	if _mode == &"boxes":
		for box in _boxes:
			var seen := box.intersection(PICTURE)
			if seen.size.x > 8.0 and seen.size.y > 8.0:
				_outline(seen.grow(1.0), 5.0, SHELL)
				_outline(seen, 3.0, BEZEL)

	if _live:
		# While somebody is being measured there is no square: an arm would find it.
		if _mode != &"calibrate" or _calibrate.resting():
			_square(MODE, "STRINGS" if _mode == &"boxes" else "BOXES", _mode_square.share())
		if _mode == &"boxes":
			_square(CALIBRATE, "CALIBRATE", _calibrate_square.share())
		var hint := ""
		if _mode == &"calibrate":
			pass  # it says what it wants itself, at the foot of the picture
		elif _since_hand > HINT_AFTER:
			hint = "Hold a hand up to the camera"
		elif _mode == &"strings" and _strings.count() == 0:
			hint = "Pinch with both hands, then pull them apart"
		if not hint.is_empty():
			_overlay.draw_rect(Rect2(PICTURE.position.x, PICTURE.end.y - 56.0, PICTURE.size.x, 56.0),
				Color(SHELL, 0.7))
			_write(_overlay, hint, Vector2(PICTURE.get_center().x, PICTURE.end.y - 21.0), 2, BONE, true)

	_overlay.draw_rect(PANEL, FIELD)
	_write(_overlay, {&"strings": "STRINGS", &"calibrate": "CALIBRATE"}.get(_mode, "MOTION TEST"),
		Vector2(PANEL_TEXT, 40), 2, BONE)
	_overlay.draw_rect(Rect2(PANEL_TEXT, 54, PANEL.end.x - 16.0 - PANEL_TEXT, 2), FIELD_LIGHT)
	if _mode == &"strings":
		var y := 88.0
		for block: Array in HOW_TO:
			for i in block.size():
				_write(_overlay, block[i], Vector2(PANEL_TEXT, y), 2, BONE if i == 0 else MIST)
				y += 26.0
			y += 8.0
	elif _mode == &"calibrate":
		if _live:
			_calibrate.draw_panel(_overlay, PANEL_TEXT)
	else:
		_readout("HANDS IN VIEW", str(_shown_hands), 100)
		_readout("LOOKS A SECOND", str(_shown_rate), 212)
		# With no hand to follow, the searching is all on the tracker's other thread.
		_readout("TIME PER LOOK", "%d ms" % _shown_spent if _shown_hands > 0 else "-", 324)
	if _live:
		# Not a square to hold: leaving is a gamepad's, the phone's or a real one.
		_write(_overlay, "To leave, hold", Vector2(PANEL_TEXT, 484), 2, MIST)
		_write(_overlay, "Home on a pad.", Vector2(PANEL_TEXT, 510), 2, MIST)


## A square to hold a hand on, filling from the bottom as it is held.
func _square(rect: Rect2, label: String, share: float) -> void:
	_overlay.draw_rect(rect, Color(SHELL, 0.5))
	var filled := rect.size.y * clampf(share, 0.0, 1.0)
	_overlay.draw_rect(Rect2(rect.position.x, rect.end.y - filled, rect.size.x, filled), BEZEL)
	_outline(rect, 2.0, BONE)
	_write(_overlay, label, rect.get_center() + Vector2(0, 7), 2, BONE, true)


## A label with its number under it, the label's baseline at `y`.
func _readout(label: String, value: String, y: float) -> void:
	_write(_overlay, label, Vector2(PANEL_TEXT, y), 2, MIST)
	_write(_overlay, value if _live else "-", Vector2(PANEL_TEXT, y + 56.0), 5, BONE)


## A rectangle's edge, drawn inward, as four filled rectangles.
func _outline(rect: Rect2, thick: float, colour: Color) -> void:
	_overlay.draw_rect(Rect2(rect.position, Vector2(rect.size.x, thick)), colour)
	_overlay.draw_rect(Rect2(rect.position.x, rect.end.y - thick, rect.size.x, thick), colour)
	_overlay.draw_rect(Rect2(rect.position.x, rect.position.y + thick, thick, rect.size.y - 2 * thick), colour)
	_overlay.draw_rect(
		Rect2(rect.end.x - thick, rect.position.y + thick, thick, rect.size.y - 2 * thick), colour)


## Writes text on `canvas` with the left end of its baseline at `at`, or its middle if
## `centred`. Each pixel of the font comes out `pixels` screen pixels wide.
func _write(canvas: CanvasItem, text: String, at: Vector2, pixels: int, colour: Color, centred := false) -> void:
	var scale := pixels / 3.0
	if centred:
		at.x -= _font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, FONT_SIZE).x * scale / 2.0
	canvas.draw_set_transform(at.round(), 0.0, Vector2(scale, scale))
	canvas.draw_string(_font, Vector2.ZERO, text, HORIZONTAL_ALIGNMENT_LEFT, -1, FONT_SIZE, colour)
	canvas.draw_set_transform(Vector2.ZERO)
