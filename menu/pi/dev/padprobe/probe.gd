extends Control
## Dev tool: shows what every controller sends, and logs each press with the time.
##
## It stands in for a game that reads a pad, to check the console's gamepad for phones
## (pad_host.py) on the TV. Each controller is a row of squares, one a button, lit while
## it is held. Each press and release is printed with the clock's time to a millionth
## of a second, to set beside the time pad_host.py logged the phone's message
## (CONSOLE_PAD_TRACE=1): the difference is what the console adds to a press.
##
## To put it in the menu on the Pi:  cp -r ~/console/dev/padprobe ~/games/padprobe
## It has no way out of its own. Leave it as any game: Home on a phone's gamepad page,
## Home or Start and Select on a controller, Esc held on a keyboard.

const BUTTONS := [
	[JOY_BUTTON_DPAD_UP, "dup", "Up"], [JOY_BUTTON_DPAD_DOWN, "ddown", "Dn"],
	[JOY_BUTTON_DPAD_LEFT, "dleft", "Lt"], [JOY_BUTTON_DPAD_RIGHT, "dright", "Rt"],
	[JOY_BUTTON_A, "a", "A"], [JOY_BUTTON_B, "b", "B"], [JOY_BUTTON_X, "x", "X"],
	[JOY_BUTTON_Y, "y", "Y"], [JOY_BUTTON_BACK, "select", "Sel"],
	[JOY_BUTTON_START, "start", "Sta"], [JOY_BUTTON_LEFT_SHOULDER, "lb", "LB"],
	[JOY_BUTTON_RIGHT_SHOULDER, "rb", "RB"], [JOY_BUTTON_GUIDE, "home", "Hm"],
]
const SHELL := Color("222326")
const BEZEL := Color("f2796b")
const FIELD := Color("0e5e62")
const BONE := Color("f5efe2")
const MIST := Color("a9d9d3")

var _font: Font
var _presses := 0


func _ready() -> void:
	_font = ThemeDB.fallback_font
	RenderingServer.set_default_clear_color(FIELD)
	Input.joy_connection_changed.connect(
		func(device: int, connected: bool) -> void:
			print("[probe] %.6f pad %d %s %s" % [
				Time.get_unix_time_from_system(), device,
				"connected" if connected else "gone", Input.get_joy_name(device)])
	)
	print("[probe] %.6f started" % Time.get_unix_time_from_system())


func _input(event: InputEvent) -> void:
	# Keys too, for a game that reads only a keyboard, whose phones' buttons press keys
	# (a game.json with "keys": TASK-8).
	if event is InputEventKey and not event.echo:
		print("[probe] %.6f key %s %s" % [Time.get_unix_time_from_system(),
			OS.get_keycode_string(event.keycode), "down" if event.pressed else "up"])
		return
	if event is InputEventJoypadButton:
		var name := "button%d" % event.button_index
		for button: Array in BUTTONS:
			if button[0] == event.button_index:
				name = button[1]
		_presses += 1
		print("[probe] %.6f pad %d %s %s" % [
			Time.get_unix_time_from_system(), event.device, name,
			"down" if event.pressed else "up"])


func _process(_delta: float) -> void:
	queue_redraw()


func _draw() -> void:
	var pads := Input.get_connected_joypads()
	draw_string(_font, Vector2(40, 50), "Pad Probe", HORIZONTAL_ALIGNMENT_LEFT, -1, 28, BONE)
	draw_string(_font, Vector2(40, 78),
		"%d controllers, %d presses seen, %d frames a second" % [
			pads.size(), _presses, Engine.get_frames_per_second()],
		HORIZONTAL_ALIGNMENT_LEFT, -1, 16, MIST)
	if pads.is_empty():
		draw_string(_font, Vector2(40, 140), "Open the gamepad on a phone, or plug a controller in.",
			HORIZONTAL_ALIGNMENT_LEFT, -1, 20, BONE)
	for row in pads.size():
		var pad: int = pads[row]
		var top := 110.0 + row * 100.0
		draw_rect(Rect2(30, top, 900, 88), SHELL)
		draw_rect(Rect2(30, top, 900, 3), BEZEL)
		draw_string(_font, Vector2(44, top + 26), "%d  %s" % [pad, Input.get_joy_name(pad)],
			HORIZONTAL_ALIGNMENT_LEFT, -1, 16, MIST)
		for i in BUTTONS.size():
			var held := Input.is_joy_button_pressed(pad, BUTTONS[i][0])
			var box := Rect2(44 + i * 66, top + 38, 58, 38)
			draw_rect(box, BEZEL if held else Color(BONE, 0.18))
			draw_string(_font, box.position + Vector2(0, 26), BUTTONS[i][2],
				HORIZONTAL_ALIGNMENT_CENTER, box.size.x, 16, SHELL if held else BONE)
