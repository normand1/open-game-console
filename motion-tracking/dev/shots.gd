extends SceneTree
## Dev tool: runs the app, follows a list of steps and saves screenshots, to check the
## screen on any machine with Godot.
##
##   PLAN=wait:4,shot:/tmp/a.png,wait:1,shot:/tmp/b.png godot --path pi/app \
##       -s "$PWD/dev/shots.gd" --windowed --resolution 960x540 -- \
##       --python=/path/to/python --source=/path/to/clip.yuv
##
## Steps:  wait:SECONDS   shot:FILE.png
## The steps come from the environment because everything after -- goes to the tracker.


func _initialize() -> void:
	root.add_child(load("res://main.tscn").instantiate())
	_run.call_deferred()


func _run() -> void:
	for step in OS.get_environment("PLAN").split(",", false):
		var kind := step.get_slice(":", 0)
		var value := step.substr(kind.length() + 1)
		match kind:
			"wait":
				await create_timer(float(value)).timeout
			"shot":
				await RenderingServer.frame_post_draw
				root.get_texture().get_image().save_png(value)
	quit()
