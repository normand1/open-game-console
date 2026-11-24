extends Control
## Motion tracking test: the camera's picture, with a box on every hand found in it, or
## in its second mode strings to stretch between the hands and play (strings.gd).
##
## tracker/tracker.py does the looking. It is started from here and writes each camera
## frame down a pipe together with the hands found in that frame, so a box is always
## drawn on the picture it was measured from. The comment at the top of tracker.py
## describes the messages.
##
## There is nothing to press: holding a hand on EXIT closes it, and on the square in
## the other corner changes the mode. Everything is drawn with rectangles, one shaded
## rectangle for the picture, and text, because the Pi's graphics driver is slow at
## anything else.
##
## Arguments after `--` go to the tracker (--rotate=180, --hands=1, --source=FILE ...),
## but for these:
##   --python=PATH     the Python to run the tracker with
##   --print-rates     write the panel's numbers to the log twice a second
##   --mode=strings    start in the strings mode
##   --puppet          hands from a script (puppet.gd) in place of the tracker's, which
##                     still runs and sends the picture; --puppet=alone starts no tracker

const Strings := preload("res://strings.gd")
const Puppet := preload("res://puppet.gd")

const SCREEN := Vector2(960, 540)
const PICTURE := Rect2(0, 0, 720, 540)
const PANEL := Rect2(720, 0, 240, 540)
const PANEL_TEXT := 736.0  # the left edge of the panel's text
const EXIT := Rect2(588, 12, 120, 120)
const EXIT_AFTER := 2.0  # seconds a hand must stay on EXIT
const MODE := Rect2(12, 12, 120, 120)  # the square that changes the mode
const MODE_AFTER := 1.5
const HINT_AFTER := 2.0  # seconds without a hand before the hint shows
const QUIET_FOR := 0.5  # seconds without a frame before the last hands are forgotten
const GIVE_UP_AFTER := 8.0  # seconds a problem stays up before going back to the menu
const DIMMED := 0.62  # how bright the picture is behind the strings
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

# The tracker's messages.
const MAGIC := "MTRK"
const HEADER_BYTES := 32
const HAND_BYTES := 196
const FRAME := 1
const LAST_WORDS := 3
const PLANES: Array[StringName] = [&"brightness", &"blue_shift", &"red_shift"]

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
var _planes: Array[ImageTexture] = []
var _plane_size := Vector2i.ZERO
var _strings: Strings
var _overlay: Control

var _pipe: FileAccess
var _errors: FileAccess
var _pid := -1
var _reader: Thread
var _logger: Thread
# Written by the reader thread, taken by _process.
var _mutex := Mutex.new()
var _newest := {}
var _said: Array[Dictionary] = []
var _ended := false

var _mode := &"boxes"
var _python := ""
var _for_tracker := PackedStringArray()
var _puppet: Puppet
var _puppet_alone := false
var _puppet_due := 0.0
var _puppet_from := -1.0  # when its script began
var _live := false  # frames have begun to arrive
var _hands: Array[Dictionary] = []  # each {id, box, points}, in screen pixels
var _boxes: Array[Rect2] = []
var _words := "Starting the camera"
var _problem := false
var _leave_in := 0.0
var _since_frame := 0.0
var _since_hand := 0.0
var _exit_held := 0.0
var _mode_held := 0.0
var _mode_waits := false  # the hand that changed the mode has not yet left its square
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
	var material := ShaderMaterial.new()
	material.shader = load("res://picture.gdshader")
	_picture.material = material
	_stage.add_child(_picture)

	_strings = Strings.new()
	_strings.position = PICTURE.position
	_strings.size = PICTURE.size
	_strings.write = _write
	_strings.visible = false
	_stage.add_child(_strings)

	_overlay = Control.new()
	_overlay.set_anchors_preset(Control.PRESET_FULL_RECT)
	_overlay.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	_overlay.draw.connect(_draw_overlay)
	_stage.add_child(_overlay)

	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--python="):
			_python = argument.trim_prefix("--python=")
		elif argument == "--print-rates":
			_log_rates = true
		elif argument == "--mode=strings":
			_set_mode(&"strings")
		elif argument == "--puppet" or argument == "--puppet=alone":
			_puppet = Puppet.new()
			_puppet_alone = argument.ends_with("alone")
		else:
			_for_tracker.append(argument)

	print("[motion] screen ready %.1f s after starting" % (Time.get_ticks_msec() / 1000.0))
	if not _puppet_alone:
		_start_tracker()


func _start_tracker() -> void:
	var home := ProjectSettings.globalize_path("res://").path_join("..").simplify_path()
	var python := home.path_join("venv/bin/python") if _python.is_empty() else _python
	var arguments := PackedStringArray([home.path_join("tracker/tracker.py")])
	arguments.append_array(_for_tracker)
	if not FileAccess.file_exists(python):
		_fail("The hand tracker is not set up.\nRun setup.sh in this game's folder.")
		return
	var started := OS.execute_with_pipe(python, arguments)
	if started.is_empty():
		_fail("The hand tracker did not start.")
		return
	_pipe = started.stdio
	_errors = started.stderr
	_pid = started.pid
	_reader = Thread.new()
	_reader.start(_read_messages)
	_logger = Thread.new()
	_logger.start(_copy_errors)


## Runs on its own thread: reads whole messages, keeping only the newest frame.
func _read_messages() -> void:
	while true:
		var header := _read(HEADER_BYTES)
		if header.size() < HEADER_BYTES or header.slice(0, 4).get_string_from_ascii() != MAGIC:
			break
		var first_bytes := header.decode_u32(24)
		var second_bytes := header.decode_u32(28)
		var first := _read(first_bytes)
		var second := _read(second_bytes)
		if first.size() < first_bytes or second.size() < second_bytes:
			break
		_mutex.lock()
		if header[4] == FRAME:
			_newest = {"header": header, "hands": first, "picture": second}
		else:
			_said.append({"words": first.get_string_from_utf8(), "last": header[4] == LAST_WORDS})
		_mutex.unlock()
	_mutex.lock()
	_ended = true
	_mutex.unlock()


## Waits for `count` bytes from the tracker. Fewer come back only once it has gone.
func _read(count: int) -> PackedByteArray:
	var bytes := PackedByteArray()
	while bytes.size() < count:
		var more := _pipe.get_buffer(count - bytes.size())
		if more.is_empty():
			break
		if bytes.is_empty():
			bytes = more
		else:
			bytes.append_array(more)
	return bytes


## Runs on its own thread: what the tracker and the camera print goes into the log.
func _copy_errors() -> void:
	while true:
		var line := _errors.get_line()
		if line.is_empty() and _errors.get_error() != OK:
			break
		if not line.is_empty():
			print("[tracker] ", line)


func _process(delta: float) -> void:
	_mutex.lock()
	var frame := _newest
	_newest = {}
	var said := _said
	_said = []
	var ended := _ended
	_mutex.unlock()

	for message in said:
		if message.last:
			_fail(message.words)
		elif not _problem:
			_words = message.words
			_overlay.queue_redraw()
	if ended and said.is_empty() and frame.is_empty() and not _problem and _pid > 0:
		_fail("The hand tracker stopped.")

	if _problem:
		_leave_in -= delta
		if _leave_in <= 0.0:
			get_tree().quit()
		return

	if _puppet != null:
		if _puppet_from < 0.0:
			_puppet_from = Time.get_ticks_msec() / 1000.0
		var seconds := Time.get_ticks_msec() / 1000.0 - _puppet_from
		if _puppet_alone:
			_puppet_due -= delta
			if _puppet_due <= 0.0:
				_puppet_due += 1.0 / PUPPET_LOOKS
				frame = _puppet.frame(seconds, PUPPET_LOOKS)
		elif not frame.is_empty():
			# The tracker's picture and its pace, the puppet's hands.
			var hands := _puppet.records(seconds)
			var header: PackedByteArray = frame.header
			@warning_ignore("integer_division")
			header[5] = hands.size() / HAND_BYTES
			frame.header = header
			frame.hands = hands

	var before := [_boxes.size(), _since_hand > HINT_AFTER, _exit_held, _mode_held, _strings.count()]
	_since_frame += delta
	if not frame.is_empty():
		_show(frame)
		_since_frame = 0.0
	elif _since_frame > QUIET_FOR and not _hands.is_empty():
		_hands.clear()
		_boxes.clear()
		_strings.feed(_hands)
	_since_hand = 0.0 if not _boxes.is_empty() else _since_hand + delta

	# In the strings mode a hand carrying a string's end presses nothing.
	var spots: Array[Vector2] = []
	if _mode == &"strings":
		spots = _strings.idle_spots()
	else:
		for box in _boxes:
			spots.append(box.get_center())
	var on_exit := false
	var on_mode := false
	for spot in spots:
		on_exit = on_exit or EXIT.has_point(spot)
		on_mode = on_mode or MODE.has_point(spot)
	# A hand that slips off for a moment loses some of its time, not all of it.
	_exit_held = clampf(_exit_held + (delta if on_exit else -2.0 * delta), 0.0, EXIT_AFTER)
	if _exit_held >= EXIT_AFTER:
		get_tree().quit()
	if _mode_waits:
		_mode_waits = on_mode
	else:
		_mode_held = clampf(_mode_held + (delta if on_mode else -2.0 * delta), 0.0, MODE_AFTER)
		if _mode_held >= MODE_AFTER:
			_set_mode(&"boxes" if _mode == &"strings" else &"strings")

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
	if not frame.is_empty() or before != [
			_boxes.size(), _since_hand > HINT_AFTER, _exit_held, _mode_held, _strings.count()]:
		_overlay.queue_redraw()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed(&"ui_cancel"):
		get_tree().quit()


func _exit_tree() -> void:
	if _pid <= 0:
		return
	# Ask the tracker to stop, so that it stops the camera too. Both threads end when
	# its pipes close.
	OS.execute("kill", [str(_pid)])
	var patience := 20
	while _reader.is_alive() and patience > 0:
		OS.delay_msec(50)
		patience -= 1
	if _reader.is_alive():
		OS.kill(_pid)
	_reader.wait_to_finish()
	_logger.wait_to_finish()


## Boxes on the hands, or strings between them.
func _set_mode(mode: StringName) -> void:
	_mode = mode
	_mode_held = 0.0
	_mode_waits = true
	_strings.visible = mode == &"strings" and not _problem
	if mode == &"strings":
		# The hands now in view, so that the one on the square is known to be there
		# still, and must leave it before the square counts again.
		_strings.feed(_hands)
	else:
		_strings.hush()
	(_picture.material as ShaderMaterial).set_shader_parameter(
		&"light", DIMMED if mode == &"strings" else 1.0)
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
	_hands.clear()
	_boxes.clear()
	_overlay.queue_redraw()


func _show(frame: Dictionary) -> void:
	var header: PackedByteArray = frame.header
	var width := header.decode_u16(12)
	var height := header.decode_u16(14)
	var picture: PackedByteArray = frame.picture
	var pixels := width * height
	@warning_ignore("integer_division")
	if pixels > 0 and picture.size() == pixels * 3 / 2:
		var images: Array[Image] = [
			Image.create_from_data(width, height, false, Image.FORMAT_R8, picture.slice(0, pixels)),
			Image.create_from_data(width / 2, height / 2, false, Image.FORMAT_R8,
				picture.slice(pixels, pixels + pixels / 4)),
			Image.create_from_data(width / 2, height / 2, false, Image.FORMAT_R8,
				picture.slice(pixels + pixels / 4)),
		]
		if _plane_size == Vector2i(width, height):
			for i in 3:
				_planes[i].update(images[i])
		else:
			_plane_size = Vector2i(width, height)
			_planes.clear()
			for i in 3:
				_planes.append(ImageTexture.create_from_image(images[i]))
				(_picture.material as ShaderMaterial).set_shader_parameter(PLANES[i], _planes[i])
			_picture.visible = true

	# A hand is its number, two scores, its box and its 21 points (tracker.py).
	_hands.clear()
	_boxes.clear()
	var records: PackedByteArray = frame.hands
	for i in header[5]:
		var at := i * HAND_BYTES
		var box := Rect2(records.decode_float(at + 12), records.decode_float(at + 16),
			records.decode_float(at + 20), records.decode_float(at + 24))
		box = Rect2(PICTURE.position + box.position * PICTURE.size, box.size * PICTURE.size)
		var points := PackedVector2Array()
		for j in 21:
			points.append(PICTURE.position + PICTURE.size * Vector2(
				records.decode_float(at + 28 + 8 * j), records.decode_float(at + 32 + 8 * j)))
		_hands.append({"id": records.decode_u32(at), "box": box, "points": points})
		_boxes.append(box)
	if _mode == &"strings":
		_strings.feed(_hands)

	if not _live:
		print("[motion] first picture %.1f s after starting" % (Time.get_ticks_msec() / 1000.0))
	_live = true
	_words = ""
	_frames += 1
	_spent += header.decode_float(16)
	_shown_hands = _boxes.size()
	_shown_rate = roundi(header.decode_float(20))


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
		_square(EXIT, "EXIT", _exit_held / EXIT_AFTER)
		_square(MODE, "BOXES" if _mode == &"strings" else "STRINGS", _mode_held / MODE_AFTER)
		var hint := ""
		if _since_hand > HINT_AFTER:
			hint = "Hold a hand up to the camera"
		elif _mode == &"strings" and _strings.count() == 0:
			hint = "Pinch with both hands, then pull them apart"
		if not hint.is_empty():
			_overlay.draw_rect(Rect2(PICTURE.position.x, PICTURE.end.y - 56.0, PICTURE.size.x, 56.0),
				Color(SHELL, 0.7))
			_write(_overlay, hint, Vector2(PICTURE.get_center().x, PICTURE.end.y - 21.0), 2, BONE, true)

	_overlay.draw_rect(PANEL, FIELD)
	_write(_overlay, "STRINGS" if _mode == &"strings" else "MOTION TEST", Vector2(PANEL_TEXT, 40), 2, BONE)
	_overlay.draw_rect(Rect2(PANEL_TEXT, 54, PANEL.end.x - 16.0 - PANEL_TEXT, 2), FIELD_LIGHT)
	if _mode == &"strings":
		var y := 88.0
		for block: Array in HOW_TO:
			for i in block.size():
				_write(_overlay, block[i], Vector2(PANEL_TEXT, y), 2, BONE if i == 0 else MIST)
				y += 26.0
			y += 8.0
	else:
		_readout("HANDS IN VIEW", str(_shown_hands), 100)
		_readout("LOOKS A SECOND", str(_shown_rate), 212)
		# With no hand to follow, the searching is all on the tracker's other thread.
		_readout("TIME PER LOOK", "%d ms" % _shown_spent if _shown_hands > 0 else "-", 324)
	if _live:
		_write(_overlay, "To leave, hold a", Vector2(PANEL_TEXT, 484), 2, MIST)
		_write(_overlay, "hand on EXIT.", Vector2(PANEL_TEXT, 510), 2, MIST)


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
