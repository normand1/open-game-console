extends SceneTree
## Dev tool: runs the menu, plays a list of steps and saves screenshots, so the menu can
## be checked on any machine with Godot (no Pi needed).
##
##   GAMES_DIR=/some/games godot --path pi/launcher -s "$PWD/pi/dev/shots.gd" \
##       --windowed --resolution 1920x1080 -- --plan=wait:0.5,shot:/tmp/menu.png,key:right,wait:0.5,shot:/tmp/next.png
##
## Steps:  wait:SECONDS   shot:FILE.png   key:left|right|up|down|enter|esc|back
##         key:fav|apps|search|store|stream (the games list's own: F, Tab, /, G and V)
##         pad:a|b|x|y|start|select|lb|rb|dleft|dright|dup|ddown (a gamepad's button)
##         type:TEXT (letters typed on a keyboard, as into the Wi-Fi password box or a search)
## Anything else after -- (such as --intro) goes to the menu as usual.

const KEYS := {
	"left": KEY_LEFT, "right": KEY_RIGHT, "up": KEY_UP, "down": KEY_DOWN,
	"enter": KEY_ENTER, "esc": KEY_ESCAPE, "back": KEY_BACKSPACE,
	"fav": KEY_F, "apps": KEY_TAB, "search": KEY_SLASH, "store": KEY_G, "stream": KEY_V,
}
const BUTTONS := {
	"a": JOY_BUTTON_A, "b": JOY_BUTTON_B, "x": JOY_BUTTON_X, "y": JOY_BUTTON_Y,
	"start": JOY_BUTTON_START, "select": JOY_BUTTON_BACK, "rb": JOY_BUTTON_RIGHT_SHOULDER,
	"lb": JOY_BUTTON_LEFT_SHOULDER,
	"dleft": JOY_BUTTON_DPAD_LEFT, "dright": JOY_BUTTON_DPAD_RIGHT,
	"dup": JOY_BUTTON_DPAD_UP, "ddown": JOY_BUTTON_DPAD_DOWN,
}


func _initialize() -> void:
	root.add_child(load("res://main.tscn").instantiate())
	_run.call_deferred()


func _run() -> void:
	var plan := ""
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--plan="):
			plan = arg.trim_prefix("--plan=")
	for step in plan.split(",", false):
		var kind := step.get_slice(":", 0)
		var value := step.substr(kind.length() + 1)
		match kind:
			"wait":
				await create_timer(float(value)).timeout
			"shot":
				await RenderingServer.frame_post_draw
				root.get_texture().get_image().save_png(value)
			"type":
				for character in value:
					for down: bool in [true, false]:
						var event := InputEventKey.new()
						event.unicode = character.unicode_at(0)
						event.pressed = down
						Input.parse_input_event(event)
			"key":
				for down: bool in [true, false]:
					var event := InputEventKey.new()
					event.keycode = KEYS[value]
					event.pressed = down
					Input.parse_input_event(event)
			"pad":
				for down: bool in [true, false]:
					var event := InputEventJoypadButton.new()
					event.button_index = BUTTONS[value]
					event.pressed = down
					Input.parse_input_event(event)
	quit()
