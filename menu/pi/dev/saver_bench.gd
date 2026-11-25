extends SceneTree
## Dev tool: draws one screen saver (launcher/savers.gd) as the resting menu does, on a
## canvas the size of the screen, and every ten seconds prints the frames drawn and how
## long its script took a frame (stepping it and laying out its drawing; the drawing
## itself shows in the frames). It opens no port and writes no file, so it can run on
## a Pi beside the menu, as on a screen that exists only in memory:
##
##   WLR_BACKENDS=headless WLR_LIBINPUT_NO_DEVICES=1 WAYLAND_DISPLAY= cage -d -- sh -c \
##     "wlr-randr --output HEADLESS-1 --custom-mode 1920x1080@60; exec ~/godot/godot \
##      --display-driver wayland --path launcher -s \$PWD/dev/saver_bench.gd -- --saver=town"
##
## --saver=NAME (one of savers.gd's NAMES), --seconds=N (30), --fps=N (by default the
## saver's own frame_rate(), as the menu sets it: 60, or 30 for the town).

const Savers := preload("res://savers.gd")
const GIVE_UP := 30.0  # seconds past the run's end before it is taken to have stuck

var _canvas: Control
var _saver: RefCounted
var _stepping := 0  # microseconds of script since the last line, stepping
var _drawing := 0  # and laying out the drawing
var _frames := 0
var _since := 0


func _initialize() -> void:
	var name := "town"
	var seconds := 30.0
	var fps := 0.0
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--saver="):
			name = arg.trim_prefix("--saver=")
		elif arg.begins_with("--seconds="):
			seconds = float(arg.trim_prefix("--seconds="))
		elif arg.begins_with("--fps="):
			fps = float(arg.trim_prefix("--fps="))
	create_timer(seconds + GIVE_UP).timeout.connect(func() -> void: quit(1))
	create_timer(seconds).timeout.connect(func() -> void: quit(0))
	RenderingServer.set_default_clear_color(Color.BLACK)
	_canvas = Control.new()
	_canvas.set_anchors_preset(Control.PRESET_FULL_RECT)
	_canvas.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS  # as launcher.gd's
	_canvas.draw.connect(_draw)
	root.add_child(_canvas)
	var font := FontFile.new()
	font.load_dynamic_font("res://fonts/Jersey10-Regular.ttf")
	var began := Time.get_ticks_usec()
	_saver = Savers.new(name, font, 56)
	if fps <= 0.0:
		fps = _saver.frame_rate()
	OS.low_processor_usage_mode = true
	OS.low_processor_usage_mode_sleep_usec = int(1000000.0 / fps)
	print("[bench] %s: made in %.0f ms, %d frames a second asked for" % [name, (Time.get_ticks_usec() - began) / 1000.0, int(fps)])
	_since = Time.get_ticks_msec()
	process_frame.connect(_step)


func _step() -> void:
	var began := Time.get_ticks_usec()
	_saver.step(_delta())
	_stepping += Time.get_ticks_usec() - began
	_canvas.queue_redraw()
	var now := Time.get_ticks_msec()
	if now - _since >= 10000:
		var frames := maxi(1, _frames)
		print("[bench] %d frames in %.1f s, script %.2f ms a frame (stepping %.2f, drawing %.2f)" % [_frames,
			(now - _since) / 1000.0, (_stepping + _drawing) / 1000.0 / frames, _stepping / 1000.0 / frames,
			_drawing / 1000.0 / frames])
		_since = now
		_frames = 0
		_stepping = 0
		_drawing = 0


var _last := 0


func _delta() -> float:
	var now := Time.get_ticks_usec()
	var gap := (now - _last) / 1000000.0 if _last > 0 else 1.0 / 60.0
	_last = now
	return gap


func _draw() -> void:
	var began := Time.get_ticks_usec()
	_frames += 1
	_saver.draw(_canvas, Rect2(Vector2.ZERO, _canvas.size))
	_drawing += Time.get_ticks_usec() - began
