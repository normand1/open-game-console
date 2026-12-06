extends SceneTree
## Dev tool: runs the store's TV screen on any machine with Godot, presses a list of
## keys and saves pictures, against a store already running (dev/demo.py).
##
##   python3 dev/demo.py --port 18090 &          # STORE_ARCHIVE=1 before it for the Internet Archive
##   godot --path pi/screen -s "$PWD/dev/screen_keys.gd" --windowed --resolution 1920x1080 -- \
##       --port=18090 --plan=wait:3,key:right,wait:2,say:there,shot:/tmp/next.png
##
## Steps:  wait:SECONDS   key:left|right|up|down|enter|esc   shot:FILE.png
##         say:WORDS (prints the words, then the section, choice and list the screen holds)
##
## The menu's own dev/shots.gd waits for a frame before each picture, and this screen
## draws only when something changed (run/low_processor_mode): a picture here asks for
## a frame first. The store must be showing a source: POST /api/source to it first.

const KEYS := {
	"left": KEY_LEFT, "right": KEY_RIGHT, "up": KEY_UP, "down": KEY_DOWN,
	"enter": KEY_ENTER, "esc": KEY_ESCAPE,
}

var _screen: Node


func _initialize() -> void:
	_screen = load("res://main.tscn").instantiate()
	root.add_child(_screen)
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
				_screen.queue_redraw()
				await RenderingServer.frame_post_draw
				root.get_texture().get_image().save_png(value)
			"say":
				print("%s: section=%s choice=%s games=%d chosen=%d more=%s of=%d" % [value, _screen.get("_section"),
					_screen.get("_filter"), _screen.get("_rows").size(), _screen.get("_selected"),
					_screen.get("_more"), _screen.get("_total")])
			"key":
				for down: bool in [true, false]:
					var event := InputEventKey.new()
					event.keycode = KEYS[value]
					event.pressed = down
					Input.parse_input_event(event)
				await process_frame
	quit()
