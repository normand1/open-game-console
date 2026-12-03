extends SceneTree
## Dev tool: draws the Town screen saver with people stood where you say, and saves
## pictures of it. It is how to see that the parts of the painting cut out to stand in
## front of people (art/town/cut.py) hide them as they should, and how the water and
## the wheel look from one frame to the next.
##
##   CONSOLE_TOWN=none@200 godot --path pi/launcher -s "$PWD/pi/dev/town_shot.gd" -- \
##       --put=bram@830@528,hilde@640@560 --cam=60 --shot=/tmp/town.png
##
## --put=WHO@X@Y,...  stands people of the cast (art/town/make.py's CAST) at points of
##                    the painting, in its own pixels, and keeps them there
## --cam=ROWS         the painting's rows above the top of the screen (0 to 160 at 16:9)
## --shot=FILE.png    the picture, taken --after seconds in (1); with --count=N, N of
##                    them --every seconds (0.25) apart, as FILE-0.png, FILE-1.png ...
## It opens a window, as a picture is only drawn in one. CONSOLE_TOWN=none@200@winter
## shows winter; none@50@summer@turn has autumn come from 58 seconds into the day, once
## its pictures are read, over TURN (40) seconds: --count and --every catch it on its way.

const Savers := preload("res://savers.gd")
const STEP := 1.0 / 30.0
const GIVE_UP := 120.0

var _canvas: Control
var _saver: RefCounted
var _town: RefCounted
var _put := {}
var _cam := -1.0


func _initialize() -> void:
	var shot := "/tmp/town.png"
	var after := 1.0
	var count := 1
	var every := 0.25
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--put="):
			for item in arg.trim_prefix("--put=").split(",", false):
				var bits := item.split("@")
				if bits.size() == 3:
					_put[bits[0]] = Vector2(float(bits[1]), float(bits[2]))
		elif arg.begins_with("--cam="):
			_cam = float(arg.trim_prefix("--cam="))
		elif arg.begins_with("--shot="):
			shot = arg.trim_prefix("--shot=")
		elif arg.begins_with("--after="):
			after = float(arg.trim_prefix("--after="))
		elif arg.begins_with("--count="):
			count = int(arg.trim_prefix("--count="))
		elif arg.begins_with("--every="):
			every = float(arg.trim_prefix("--every="))
	create_timer(GIVE_UP).timeout.connect(func() -> void: quit(1))
	RenderingServer.set_default_clear_color(Color.BLACK)
	_canvas = Control.new()
	_canvas.set_anchors_preset(Control.PRESET_FULL_RECT)
	_canvas.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS  # as launcher.gd's
	_canvas.draw.connect(func() -> void: _saver.draw(_canvas, Rect2(Vector2.ZERO, _canvas.size)))
	root.add_child(_canvas)
	var font := FontFile.new()
	font.load_dynamic_font("res://fonts/Jersey10-Regular.ttf")
	_saver = Savers.new("town", font, 56)
	_town = _saver._scene._town
	_run.call_deferred(shot, after, count, every)


func _run(shot: String, after: float, count: int, every: float) -> void:
	var t := 0.0
	for n in count:
		while t < after + n * every:
			_saver.step(STEP)
			_hold()
			t += STEP
		_canvas.queue_redraw()
		await process_frame
		RenderingServer.force_draw(false)  # a window that is covered draws nothing by itself
		root.get_texture().get_image().save_png(shot if count == 1 else shot.replace(".png", "-%d.png" % n))
	quit(0)


## Keeps the people asked for where they were put, standing, and the view where asked.
func _hold() -> void:
	for who: String in _put:
		var a: RefCounted = _town._people.get(who)
		if a == null:
			continue
		a.at = _put[who]
		a.shown = true
		a.plan = []
		a.step = _town._wait(9999.0)
		a.clock = 0.0
		a.path = PackedVector2Array()
		a.clip = "stand"
		a.way = "d"
		a.bubble = ""
	if _cam >= 0.0:
		_town._cam = _cam
		_town._drift = 0.0
