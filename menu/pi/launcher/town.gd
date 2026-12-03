extends RefCounted
## Town: a screen saver of Willowbend, a village painted as pixel art
## (gen-images/villages/willowbend.png), with its people living their days over it.
##
## They are drawn as a 16-bit role-playing game draws a town's people, each put
## together from parts by art/town/make.py. The miller carries flour to the bakery, the
## old fisherman sits on the dock all day, children play tag and fish off the bridge, a
## guard walks his round, the elder feeds the birds, water is drawn at the well, and
## people stop each other to talk, in bubbles. Each day the meadow holds something: a
## farmers' market, a travelling merchant, a fair with rides and fireworks at night, or
## kites. Evenings the windows light up and people go in; at night a few stay out.
##
## Everything is placed in the painting's own pixels (1536 x 1024), which the screen
## shows across its width: 1.25 of them a layout pixel at 1080p, with 160 rows out of
## sight that the view drifts over. A sprite's pixel is PX layout pixels, or half that for
## the people and the dog, who are cut from painted sheets (_k()). The parts of
## the painting that stand in front of people (the well, the bakery, two trees, the
## bridge's wall, the stalls) are cut out of it, each to its own shape, and drawn again
## over anyone behind them. Its water and the mill's wheel move: frames of them
## (art/town/moving.py) are drawn over the painting, under everything else.
##
## The seasons turn: the village is painted in each (town/<season>/, all the same
## village to the pixel), a season lasts SEASON_DAYS days, and on the morning the next
## comes it spreads down over the village from the woods at the top, the two faded
## through each other in a band (_draw_turning). It is read from its files the evening
## before, on a thread. The first is the season of the year it is.
##
## savers.gd's Town scene makes one, then calls step() and draw() each frame.
## CONSOLE_TOWN=<event>@<seconds>[@<season>[@turn]] starts on that event ("market",
## "merchant", "fair", "kites" or "none") that many seconds into the day (see DAY), for
## pictures: in that season, and with "turn" the next comes that morning.

const DIR := "res://town/"
const PX := 4.0  # layout pixels to a sprite's pixel
const SP := 3.2  # the painting's pixels to a sprite's pixel, at 1080p
const DAY := 660.0  # seconds in a day, dawn to dawn
const MORNING := 45.0  # people come out from here
const SEASON_DAYS := 2  # days a season lasts
const TURN_AT := 58.0  # the next season comes from here on the morning of its first day,
const TURN := 40.0  # taking this long to spread down over the painting,
const BAND := 160.0  # faded through the last over this many of its rows,
const BAND_STEPS := 10  # in strips
const EVENING := 420.0  # and go in from here
const NIGHT := 480.0
const WALK := 40.0  # painting pixels a second
const RUN := 74.0
const SLOW := 26.0
const STRIDE := 7.0  # painting pixels walked to a frame of the walk
const EVENTS := ["market", "fair", "merchant", "kites"]

# The light the painting is seen in through the day: dawn, day, dusk and night.
const LIGHT := [
	[0.0, Color(0.34, 0.38, 0.64)], [22.0, Color(0.78, 0.64, 0.72)], [55.0, Color(1, 1, 1)],
	[400.0, Color(1, 1, 1)], [440.0, Color(1.0, 0.8, 0.62)], [470.0, Color(0.62, 0.52, 0.66)],
	[500.0, Color(0.34, 0.38, 0.64)], [660.0, Color(0.34, 0.38, 0.64)],
]
const FIREWORKS := [Color("ff6a6a"), Color("ffd24a"), Color("7ad8ff"), Color("9aff8a"), Color("e08aff"),
	Color("ffffff")]
const AUTUMN_LEAVES := ["e07a2a", "c8452a", "e8b23a", "b85a1e"]

# Where the day's things go, on the meadow and spilling into the square: their feet,
# in the painting's pixels.
const STALLS := [
	{"at": Vector2(1120, 735), "colour": "red"}, {"at": Vector2(1275, 722), "colour": "blue"},
	{"at": Vector2(1425, 748), "colour": "green"}, {"at": Vector2(985, 568), "colour": "gold"},
]
const FAIR := {
	"wheel": Vector2(1422, 702), "big_top": Vector2(1210, 860), "carousel": Vector2(1000, 592),
	"booth": Vector2(1050, 772), "sweets": Vector2(1336, 724), "fortune": Vector2(720, 505),
	"striker": Vector2(1168, 684),
}
const POLES := [Vector2(905, 700), Vector2(1105, 646), Vector2(1262, 640), Vector2(1528, 800)]
const WAGON := Vector2(1440, 780)
const RUG := Vector2(1250, 772)
const BARD := Vector2(820, 610)  # where the lute is played on fair days
const LAUNCH := Vector2(960, 700)  # where the wizard sends the fireworks up
const BEHIND := 18.0  # how far behind a counter its seller stands

const HOMES := {
	"bram": "door_mill", "hilde": "door_bakery", "tobin": "door_thatch", "pip": "door_thatch",
	"nell": "door_inn", "wren": "door_mill", "mira": "door_bakery", "garrick": "door_inn",
	"oswin": "door_thatch", "dale": "edge_south", "rosa": "edge_south", "lena": "door_mill",
	"finn": "edge_east", "ada": "door_inn", "theo": "edge_bridge", "marta": "door_inn",
	"quill": "edge_meadow", "lucius": "edge_meadow", "jinx": "edge_south", "corwin": "edge_bridge",
	"wizard": "edge_bridge",
}
const EDGES := ["edge_bridge", "edge_south", "edge_east", "edge_meadow"]
const KIDS := ["pip", "nell", "wren"]
const LOCALS := ["bram", "hilde", "tobin", "pip", "nell", "wren", "mira", "garrick", "oswin",
	"dale", "rosa", "lena", "finn", "ada", "theo", "marta"]
const TOPICS := {
	"weather": ["sun", "rain", "dots", "sun"], "fish": ["fish", "wow", "laugh", "fish"],
	"love": ["heart", "flower", "heart"], "food": ["bread", "heart", "laugh"],
	"music": ["note", "music", "laugh"], "money": ["coin", "what", "angry", "laugh"],
	"news": ["dots", "what", "wow", "laugh"], "night": ["moon", "dots", "star"],
}

var rounds := 0  # errands finished: each time someone finishes what they set out to do
var errands := {}  # each person's, by name (dev/test_savers.gd looks for anyone stuck)
var days: Array[String] = []  # each day's event as it came ("" for none)
var catches := 0  # fish, and boots, pulled out of the water

var _ok := false  # the pictures loaded
var _sheet: Texture2D
var _glow: Texture2D
var _lights: Texture2D  # the glass of the windows, lit, and of the inn's lantern
var _frames := {}  # name -> [x, y, w, h, left, top]: its rectangle, and its corner from the foot
var _tips := {}  # name -> [x, y]: where a line or a light starts, from the foot
var _front := {}  # name -> its foot: the row below which people are in front of it
var _seasons := PackedStringArray()  # in the order they come
var _front_boxes := {}  # season -> name -> {"src": Rect2 in its front.png, "at": Vector2}
var _season := 0  # the one shown, in _seasons
var _season_day := 0  # its days so far: 0 on its first
var _look := {}  # its pictures (_look_of)
var _next := {}  # the next's, once read, until it has come
var _turn := -1.0  # while the next comes: the painting's row its edge is at; else below 0
var _turning := false  # the next comes this morning
var _reading := -1  # the thread reading the next's pictures
var _read := {}  # what it read: path -> Image
var _to_make: Array[String] = []  # of those, the ones still to be made textures, one a frame
var _stuck := false  # the next's pictures could not be read: this season stays
var _spots := {}
var _windows: Array[Rect2] = []  # the box round each window's glass
var _window_src: Array[Rect2] = []  # and its lit glass in _lights
var _window_front := PackedStringArray()  # the front part it is on, or ""
var _lantern := Rect2()  # the inn's lantern's glass in _lights
var _lantern_at := Vector2.ZERO
var _lamps: Array[Vector2] = []
var _chimneys: Array[Vector2] = []
var _water: Array[PackedVector2Array] = []
var _duck_loops: Array[PackedVector2Array] = []
var _fall: Array[Vector2] = []
var _cell := 8
var _grid := AStarGrid2D.new()
var _rows := PackedStringArray()  # the walking grid as the painting has it, "#" open

var _time := 0.0  # seconds since this began
var _clock := 0.0  # seconds into the day
var _day := 0
var _event := ""  # today's: one of EVENTS, or ""
var _stage := ""  # "", "setup", "open", "closing", or "teardown" (yesterday's fair)
var _calendar: Array = []
var _folk: Array[Actor] = []
var _people := {}  # name -> Actor
var _beasts: Array[Actor] = []
var _birds: Array[Actor] = []
var _things: Array[Thing] = []
var _bits: Array[Bit] = []
var _rockets: Array[Bit] = []
var _lit := PackedFloat32Array()  # each window: when tonight it lights,
var _dark := PackedFloat32Array()  # and when it goes dark
var _lamp_on := false  # the inn's lantern
var _cam := 60.0  # painting rows above the top of the screen
var _drift := 0.0
var _show_at := 0.0  # the fair's fireworks: when the next goes up
var _bunting := false
var _sites: Array = []  # things still to put up today, for the builders
var _kites: Array = []  # [child, colour, phase, when it went up]
var _blanket: Thing
var _puck := {}  # the high striker's puck, while it flies
var _feeder: Actor  # whoever the birds come to
var _wagon: Thing
var _horse: Actor
var _wagon_go := false
var _wagon_left := true  # facing left
var _flags := {}
var _start_event := ""
var _start_clock := -1.0
var _start_season := ""

# Drawing, worked out once a frame.
var _scale := 1.25
var _origin := Vector2.ZERO
var _tint := Color.WHITE
var _night := 0.0  # 0 by day, 1 at night


class Actor:
	var who := ""  # the cast's name, or an animal's
	var kind := "person"  # or "dog", "cat", "hen", "duck", "duckling", "bird", "deer", "horse"
	var at := Vector2.ZERO  # the feet, in the painting's pixels
	var way := "d"  # facing: "d" toward the screen, "u" away, "s" sideways
	var flip := false  # sideways, and facing left
	var shown := false
	var plan: Array = []
	var step := {}
	var clock := 0.0  # seconds into the step
	var path := PackedVector2Array()
	var speed := 40.0
	var walked := 0.0
	var carry := ""  # the clip walked with, or "" to walk freely
	var clip := "stand"
	var frame := 0
	var hop := 0.0
	var bubble := ""
	var bubble_left := 0.0
	var bubble_age := 0.0
	var react := ""  # a clip played on the spot for a moment, over standing
	var react_left := 0.0
	var home := ""  # a door's spot, or an edge's
	var kid := false
	var duty := ""  # a part in today's event
	var site := Vector2.ZERO
	var cued: Actor  # set by a partner who has arrived
	var line_to := Vector2.ZERO  # where a fishing line goes in
	var line := false
	var bite := false
	var free := true  # may be stopped for a chat
	var blink := 2.0
	var started := false
	var master: Actor  # the one this animal follows
	var lamp := false  # carries a light
	var go := Vector2.ZERO  # a bird's flight


class Thing:
	var frame := ""  # a frame's name, for a plain sprite
	var kind := "sprite"  # or "wheel", "carousel", "big_top", "pennant", "wagon"
	var at := Vector2.ZERO
	var sort := 0.0
	var flip := false
	var colour := 0
	var block := Rect2()  # where nobody may walk while it stands


class Bit:
	var at := Vector2.ZERO
	var go := Vector2.ZERO
	var left := 1.0
	var life := 1.0
	var size := 1.0
	var colour := Color.WHITE
	var kind := ""
	var fall := 0.0


func begin() -> void:
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(DIR + "town.json"))
	if not data is Dictionary:
		push_warning("town: no town.json")
		return
	var start := OS.get_environment("CONSOLE_TOWN")
	if start.contains("@"):
		_start_event = start.get_slice("@", 0)
		_start_clock = float(start.get_slice("@", 1))
		_start_season = start.get_slice("@", 2)
		_turning = start.get_slice("@", 3) == "turn"
	for season: String in data.seasons:
		_seasons.append(season)
		_front_boxes[season] = {}
		for name: String in data.fronts[season]:
			var f: Dictionary = data.fronts[season][name]
			_front_boxes[season][name] = {"src": Rect2(f.src[0], f.src[1], f.src[2], f.src[3]),
				"at": Vector2(f.at[0], f.at[1])}
			_front[name] = float(f.foot)
	_season = _seasons.find(_start_season)
	if _season < 0:
		# The season of the year, as it is in the north.
		_season = _seasons.find(["winter", "spring", "summer", "autumn"][(Time.get_date_dict_from_system().month % 12) / 3])
	_season = maxi(_season, 0)
	_look = _look_of(_seasons[_season], _read_all(_paths_of(_seasons[_season])))
	_sheet = _load(DIR + "folk.png", false)
	_lights = _load(DIR + "lights.png", true)
	if _look.is_empty() or _sheet == null or _lights == null:
		return
	_ok = true
	_frames = data.frames
	_tips = data.tips
	for name: String in data.spots:
		_spots[name] = Vector2(data.spots[name][0], data.spots[name][1])
	for w: Dictionary in data.windows:
		_window_src.append(Rect2(w.src[0], w.src[1], w.src[2], w.src[3]))
		_windows.append(Rect2(Vector2(w.at[0], w.at[1]), _window_src[-1].size))
		_window_front.append(w.front)
	_lantern = Rect2(data.lantern.src[0], data.lantern.src[1], data.lantern.src[2], data.lantern.src[3])
	_lantern_at = Vector2(data.lantern.at[0], data.lantern.at[1])
	for p: Array in data.lamps:
		_lamps.append(Vector2(p[0], p[1]))
	for p: Array in data.chimneys:
		_chimneys.append(Vector2(p[0], p[1]))
	for poly: Array in data.water:
		_water.append(_points(poly))
	for loop: Array in data.ducks:
		_duck_loops.append(_points(loop))
	for p: Array in data.fall:
		_fall.append(Vector2(p[0], p[1]))
	_cell = int(data.cell)
	_make_grid(data.walk)
	_glow = _make_glow()
	_lit.resize(_windows.size())
	_dark.resize(_windows.size())

	_make_cast(data.cast)
	_make_beasts()
	_new_day(true)
	_clock = _start_clock if _start_clock >= 0.0 else randf_range(70.0, 160.0)
	_light()
	_catch_up()
	_cam = _cam_target()


func _load(path: String, smooth: bool) -> Texture2D:
	var image := Image.load_from_file(ProjectSettings.globalize_path(path))
	if image == null or image.is_empty():
		push_warning("town: cannot read " + path)
		return null
	return _texture(image, smooth)


func _texture(image: Image, smooth: bool) -> Texture2D:
	var texture := CanvasTexture.new()
	texture.diffuse_texture = ImageTexture.create_from_image(image)
	texture.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR if smooth else CanvasItem.TEXTURE_FILTER_NEAREST
	return texture


# ---------------------------------------------------------------------- the seasons

## The pictures of a season: its painting, its front parts, and what moves in it (the
## water and the wheel).
func _paths_of(season: String) -> PackedStringArray:
	var folder := DIR + season + "/"
	var paths := PackedStringArray([folder + "painting.webp", folder + "front.png"])
	var moving := _moving_of(season)
	for name: String in moving:
		paths.append(folder + name + ".webp")
	return paths


func _moving_of(season: String) -> Dictionary:
	var path := DIR + season + "/moving.json"
	if not FileAccess.file_exists(path):
		return {}
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	return data if data is Dictionary else {}


## Reads pictures: path -> Image, or null where one cannot be read.
func _read_all(paths: PackedStringArray) -> Dictionary:
	var read := {}
	for path in paths:
		read[path] = Image.load_from_file(ProjectSettings.globalize_path(path))
	return read


## A season's pictures as textures, and where each goes: {"painting", "fronts", "front"
## (name -> {"src", "at"}), "moving" (each a picture of frames, where they go and the
## rectangles of a frame worth drawing)}. Empty without its painting or front parts.
## `textures` has those already made (path -> Texture2D); the rest are made from `read`.
func _look_of(season: String, read: Dictionary, textures := {}) -> Dictionary:
	var folder := DIR + season + "/"
	var made := func(path: String) -> Texture2D:
		if textures.has(path):
			return textures[path]
		var image: Image = read.get(path)
		if image == null or image.is_empty():
			push_warning("town: cannot read " + path)
			return null
		return _texture(image, true)
	var look := {"season": season, "painting": made.call(folder + "painting.webp"),
		"fronts": made.call(folder + "front.png"), "front": _front_boxes.get(season, {}), "moving": []}
	if look.painting == null or look.fronts == null:
		return {}
	var moving := _moving_of(season)
	for name: String in moving:
		var m: Dictionary = moving[name]
		var sheet: Texture2D = made.call(folder + name + ".webp")
		if sheet == null:
			continue
		var parts: Array[Rect2] = []
		for r: Array in m.parts:
			parts.append(Rect2(r[0], r[1], r[2], r[3]))
		look.moving.append({"sheet": sheet, "frames": int(m.frames), "across": int(m.across), "fps": float(m.fps),
			"at": Vector2(m.at[0], m.at[1]), "size": Vector2(m.size[0], m.size[1]), "parts": parts})
	return look


## The next season: read the evening before it comes, on a thread, then made into
## textures one a frame (each is a few milliseconds' work on the Pi), and on its
## morning spread down over the painting.
func _step_season(delta: float) -> void:
	var coming := _turning or (_season_day >= SEASON_DAYS - 1 and _clock >= EVENING)
	if coming and not _stuck and _next.is_empty() and _reading < 0 and _to_make.is_empty():
		# The task keeps only what it reads, not this: the menu may let the saver go
		# while it reads.
		var paths := _paths_of(_seasons[(_season + 1) % _seasons.size()])
		var read := {}
		_read = read
		_reading = WorkerThreadPool.add_task(func() -> void:
			for path in paths:
				read[path] = Image.load_from_file(ProjectSettings.globalize_path(path)))
	if _reading >= 0 and WorkerThreadPool.is_task_completed(_reading):
		WorkerThreadPool.wait_for_task_completion(_reading)
		_reading = -1
		_to_make.assign(_read.keys())
		_read["made"] = {}
	if not _to_make.is_empty():
		var path: String = _to_make.pop_back()
		var image: Image = _read[path]
		if image != null and not image.is_empty():
			_read.made[path] = _texture(image, true)
		if _to_make.is_empty():
			_next = _look_of(_seasons[(_season + 1) % _seasons.size()], {}, _read.made)
			_read = {}
			_stuck = _next.is_empty()
			_turning = _turning and not _stuck
	if _turning and not _next.is_empty() and _clock >= TURN_AT and _turn < 0.0:
		_turn = 0.0
	if _turn >= 0.0:
		_turn += (1024.0 + BAND) / TURN * delta
		if _turn >= 1024.0 + BAND:
			_look = _next
			_next = {}
			_turn = -1.0
			_turning = false
			_season = (_season + 1) % _seasons.size()


func _notification(what: int) -> void:
	if what == NOTIFICATION_PREDELETE and _reading >= 0:
		WorkerThreadPool.wait_for_task_completion(_reading)


## The season shown, or the one coming once it has begun to.
func _season_now() -> String:
	return _seasons[(_season + (1 if _turn >= 0.0 else 0)) % _seasons.size()]


func _points(list: Array) -> PackedVector2Array:
	var out := PackedVector2Array()
	for p: Array in list:
		out.append(Vector2(p[0], p[1]))
	return out


func _make_glow() -> Texture2D:
	var gradient := Gradient.new()
	gradient.set_color(0, Color(1.0, 0.85, 0.5, 0.55))
	gradient.set_color(1, Color(1.0, 0.7, 0.3, 0.0))
	var texture := GradientTexture2D.new()
	texture.gradient = gradient
	texture.fill = GradientTexture2D.FILL_RADIAL
	texture.fill_from = Vector2(0.5, 0.5)
	texture.fill_to = Vector2(1.0, 0.5)
	texture.width = 64
	texture.height = 64
	return texture


func _make_grid(rows: Array) -> void:
	for row: String in rows:
		_rows.append(row)
	var height := _rows.size()
	var width := _rows[0].length()
	_grid.region = Rect2i(0, 0, width, height)
	_grid.cell_size = Vector2(_cell, _cell)
	_grid.offset = Vector2(_cell, _cell) / 2.0
	_grid.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_ONLY_IF_NO_OBSTACLES
	_grid.default_compute_heuristic = AStarGrid2D.HEURISTIC_OCTILE
	_grid.default_estimate_heuristic = AStarGrid2D.HEURISTIC_OCTILE
	_grid.update()
	for y in height:
		var row := _rows[y]
		var x := 0
		while x < width:
			if row[x] == "#":
				x += 1
				continue
			var run := x
			while run < width and row[run] != "#":
				run += 1
			_grid.fill_solid_region(Rect2i(x, y, run - x, 1), true)
			x = run


# ---------------------------------------------------------------------- the cast

func _make_cast(cast: Dictionary) -> void:
	for who: String in cast:
		var a := Actor.new()
		a.who = who
		a.home = HOMES.get(who, EDGES[randi() % EDGES.size()])
		a.kid = bool(cast[who].get("kid", false))
		a.speed = RUN if a.kid else (SLOW if who in ["oswin", "tobin"] else WALK * randf_range(0.9, 1.1))
		a.at = _spot(a.home)
		_folk.append(a)
		_people[who] = a


func _make_beasts() -> void:
	var dog := _beast("dog", Vector2(1300, 410), 70.0)
	dog.master = _people.get("pip")
	_beast("cat", Vector2(880, 372), 30.0)
	for i in 3:
		_beast("hen", Vector2(1120 + i * 22, 392 + i * 6), 22.0)
	var mother := _beast("duck", _duck_loops[0][0], 12.0)
	var last := mother
	for i in 3:
		var chick := _beast("duckling", _duck_loops[0][0] - Vector2(12 + i * 10, 0), 14.0)
		chick.master = last
		last = chick
	_beast("duck", _duck_loops[1][0], 10.0)
	var deer := _beast("deer", _spot("edge_forest"), 24.0)
	deer.shown = false
	for i in 6:
		var bird := Actor.new()
		bird.who = "bird"
		bird.kind = "bird"
		bird.at = Vector2(-100, -100)
		bird.step = {"do": "away"}
		bird.clock = randf_range(5.0, 30.0)
		_birds.append(bird)


func _beast(kind: String, at: Vector2, speed: float) -> Actor:
	var a := Actor.new()
	a.who = kind
	a.kind = kind
	a.at = at
	a.speed = speed
	a.shown = true
	a.way = "s"
	a.flip = randf() < 0.5
	_beasts.append(a)
	return a


## Puts everyone where they might be at this time of day, as if it had been playing.
func _catch_up() -> void:
	var day := _clock >= MORNING and _clock < EVENING
	for a in _folk:
		a.plan.clear()
		a.step = {}
		a.shown = false
		if day and a.who in LOCALS:
			a.shown = true
			var near: Vector2 = _spot("post") if a.home.begins_with("edge") else _spot(a.home)
			a.at = _open_near(near + Vector2(randf_range(-120, 120), randf_range(20, 90)))
	if _event != "":
		_event_catch_up()


# ---------------------------------------------------------------------- each frame

func step(delta: float) -> void:
	if not _ok:
		return
	_time += delta
	_clock += delta
	if _clock >= DAY:
		_clock -= DAY
		_new_day(false)
	_light()
	_step_season(delta)
	_run_event()
	for a in _folk:
		_tick(a, delta)
	for a in _beasts:
		_tick(a, delta)
	_follow_ducklings(delta)
	_step_birds(delta)
	_move_wagon(delta)
	_ambient(delta)
	_step_bits(delta)
	_step_camera(delta)


func _light() -> void:
	var i := 0
	while i < LIGHT.size() - 2 and _clock >= float(LIGHT[i + 1][0]):
		i += 1
	var a: Array = LIGHT[i]
	var b: Array = LIGHT[i + 1]
	var t := clampf((_clock - float(a[0])) / maxf(1.0, float(b[0]) - float(a[0])), 0.0, 1.0)
	_tint = (a[1] as Color).lerp(b[1], t)
	_night = clampf((1.0 - _tint.g) / 0.58, 0.0, 1.0)


func _new_day(first: bool) -> void:
	_day += 1
	if not first:
		_season_day += 1
		if _season_day >= SEASON_DAYS:
			_season_day = 0
			_turning = true
	if _calendar.is_empty():
		_calendar = EVENTS.duplicate()
		_calendar.shuffle()
		if _calendar[0] == _event:
			_calendar.reverse()
	var last := _event
	_event = _calendar.pop_front()
	if first and _start_event != "":
		_event = "" if _start_event == "none" else _start_event
	days.append(_event)
	_stage = ""
	if last == "fair" and not first:  # a fair comes down the next morning
		_stage = "teardown"
	for i in _windows.size():
		_lit[i] = randf_range(EVENING - 10.0, NIGHT + 10.0)
		_dark[i] = randf_range(NIGHT + 60.0, DAY + 30.0) if randf() < 0.6 else DAY + 60.0
	_lamp_on = false


func _step_camera(delta: float) -> void:
	_drift += delta
	_cam = move_toward(_cam, _cam_target(), 5.0 * delta)


## How far down the view should be: down to the meadow while something is on there,
## up to the rooftops for fireworks, and otherwise drifting slowly.
func _cam_target() -> float:
	var show := _event == "fair" and _clock > NIGHT + 20.0 and _clock < NIGHT + 170.0
	if _event != "" and _stage in ["setup", "open"] and _clock < NIGHT + 120.0 and not show:
		return 150.0 + 10.0 * sin(_drift * 0.05)
	return 30.0 + 30.0 * sin(_drift * 0.04)


# ---------------------------------------------------------------------- people

func _tick(a: Actor, delta: float) -> void:
	if a.bubble_left > 0.0:
		a.bubble_left -= delta
		a.bubble_age += delta
		if a.bubble_left <= 0.0:
			a.bubble = ""
	if a.react_left > 0.0:
		a.react_left -= delta
	if a.step.is_empty():
		if a.plan.is_empty():
			if a.started and a.kind == "person":
				rounds += 1
				errands[a.who] = errands.get(a.who, 0) + 1
			a.started = true
			a.plan = _plan(a)
			if a.plan.is_empty():
				a.plan = [_wait(1.0)]
		a.step = a.plan.pop_front()
		a.clock = 0.0
		_start(a)
	a.clock += delta
	if _run(a, delta):
		a.step = {}


func _start(a: Actor) -> void:
	var s := a.step
	match String(s.do):
		"go":
			a.path = _route(a.at, s.to)
		"face":
			a.way = s.way
			a.flip = s.get("flip", false)
		"facewho":
			var other: Actor = s.who
			_face_to(a, other.at)
		"say":
			a.bubble = s.icon
			a.bubble_left = s.get("for", 2.2)
			a.bubble_age = 0.0
		"carry":
			a.carry = s.clip
		"hide":
			a.shown = false
			a.line = false
			a.lamp = false
		"show":
			a.shown = true
			if s.has("at"):
				a.at = s.at
			if a.kind == "person":
				a.way = "d"
		"call":
			(s.fn as Callable).call()
		"cue":
			var other: Actor = s.who
			other.cued = a
		"play":
			if s.has("way"):
				a.way = s.way
			if s.has("flip"):
				a.flip = s.flip
		"free":
			a.free = s.value


## Runs the step under way; true when it is done.
func _run(a: Actor, delta: float) -> bool:
	var s := a.step
	match String(s.do):
		"go":
			return _walk(a, delta, s.get("speed", a.speed))
		"wait":
			a.clip = "stand"
			a.blink -= delta
			if a.blink < -0.14:
				a.blink = randf_range(2.0, 5.0)
			return a.clock >= float(s.for)
		"play":
			var frames: Array = s.get("frames", [0])
			a.clip = s.clip
			a.frame = frames[int(a.clock * float(s.get("fps", 3.0))) % frames.size()]
			return a.clock >= float(s.for)
		"await":  # stand till the partner has come, facing them
			var other: Actor = s.who
			a.clip = "stand"
			if other.shown:
				_face_to(a, other.at)
			if a.cued == other:
				a.cued = null
				return true
			return a.clock >= float(s.get("for", 25.0))
		"until":  # out of sight till a time of day
			return _clock >= float(s.t) and _clock < float(s.t) + 40.0
		"until_flag":
			return _flags.has(s.flag)
		"jump":
			a.clip = "cheer"
			a.frame = 0
			a.hop = absf(sin(a.clock * 7.0)) * 8.0
			if a.clock >= float(s.for):
				a.hop = 0.0
				return true
			return false
		"swim", "trot":  # straight there, off the walking grid
			var to: Vector2 = s.to
			var gap := to - a.at
			var move := gap.limit_length(a.speed * delta)
			a.at += move
			if absf(move.x) > 0.01:
				a.flip = move.x < 0.0
			a.walked += move.length()
			a.clip = "walk"
			return gap.length() <= a.speed * delta + 0.1
		"follow":
			return a.clock >= float(s.for)
	return true


func _walk(a: Actor, delta: float, speed: float) -> bool:
	if a.path.is_empty():
		return true
	var left := speed * delta
	var moved := Vector2.ZERO
	while left > 0.0 and not a.path.is_empty():
		var to := a.path[0]
		var gap := to - a.at
		var far := gap.length()
		if far <= left:
			a.at = to
			moved += gap
			left -= far
			a.path.remove_at(0)
		else:
			a.at += gap / far * left
			moved += gap / far * left
			left = 0.0
	if moved.length_squared() > 0.0001:
		_face_by(a, moved)
		a.walked += moved.length()
	a.clip = "walk"
	return a.path.is_empty()


func _face_by(a: Actor, move: Vector2) -> void:
	if a.kind != "person" and a.kind != "dog":
		if absf(move.x) > 0.01:
			a.flip = move.x < 0.0
		return
	if absf(move.x) > absf(move.y) * (0.7 if a.way == "s" else 1.3):
		a.way = "s"
		a.flip = move.x < 0.0
	else:
		a.way = "d" if move.y > 0.0 else "u"


func _face_to(a: Actor, point: Vector2) -> void:
	var gap := point - a.at
	if gap.length_squared() < 1.0:
		return
	if a.kind != "person" or absf(gap.x) > absf(gap.y) * 0.8:
		a.way = "s"
		a.flip = gap.x < 0.0
	else:
		a.way = "d" if gap.y > 0.0 else "u"


# ---------------------------------------------------------------------- steps

func _go(to: Vector2, speed := 0.0) -> Dictionary:
	var s := {"do": "go", "to": to}
	if speed > 0.0:
		s.speed = speed
	return s


func _wait(seconds: float) -> Dictionary:
	return {"do": "wait", "for": seconds}


func _play(clip: String, seconds: float, frames: Array = [0], fps := 3.0) -> Dictionary:
	return {"do": "play", "clip": clip, "for": seconds, "frames": frames, "fps": fps}


func _pose(clip: String, way: String, seconds: float, flip := false, frames: Array = [0], fps := 3.0) -> Dictionary:
	return {"do": "play", "clip": clip, "way": way, "flip": flip, "for": seconds, "frames": frames, "fps": fps}


func _say(icon: String, seconds := 2.2) -> Dictionary:
	return {"do": "say", "icon": icon, "for": seconds}


func _face(way: String, flip := false) -> Dictionary:
	return {"do": "face", "way": way, "flip": flip}


func _carry(clip: String) -> Dictionary:
	return {"do": "carry", "clip": clip}


func _call(fn: Callable) -> Dictionary:
	return {"do": "call", "fn": fn}


func _hide() -> Dictionary:
	return {"do": "hide"}


func _show(at: Vector2) -> Dictionary:
	return {"do": "show", "at": at}


func _until(t: float) -> Dictionary:
	return {"do": "until", "t": fmod(t, DAY)}


func _free(value: bool) -> Dictionary:
	return {"do": "free", "value": value}


func _jump(seconds: float) -> Dictionary:
	return {"do": "jump", "for": seconds}


## Has this person a clip, facing this way?
func _has(a: Actor, clip: String, way := "d") -> bool:
	return _frames.has("%s/%s/%s/0" % [a.who, clip, way])


# ---------------------------------------------------------------------- plans

func _plan(a: Actor) -> Array:
	match a.kind:
		"dog":
			return _plan_dog(a)
		"cat":
			return _plan_cat(a)
		"hen":
			return _plan_hen()
		"duck":
			return _plan_duck(a)
		"duckling":
			return [{"do": "follow", "for": 2.0}]
		"deer":
			return _plan_deer(a)
	a.free = true
	a.carry = ""
	if a.duty != "":
		return _plan_duty(a)
	var fair_night := _event == "fair" and _stage == "open" and _clock < NIGHT + 160.0 and not a.kid
	var out_at_night := a.who == "garrick" or (a.who in ["ada", "theo"] and randf() < 0.5) or fair_night
	var night := _clock >= EVENING + randf_range(0.0, 30.0) or _clock < MORNING
	if night and not out_at_night:
		return _plan_home(a)
	if not a.shown:
		if a.who in LOCALS or (a.who == "corwin" and randf() < 0.3) or (a.who.begins_with("visitor") and fair_night):
			return _plan_out(a)
		return [_wait(randf_range(10.0, 30.0))]
	match a.who:
		"bram":
			return _plan_bram(a)
		"hilde":
			return _plan_hilde(a)
		"tobin":
			return _plan_tobin(a)
		"pip", "nell", "wren":
			return _plan_kid(a)
		"mira":
			return _plan_mira(a)
		"garrick":
			return _plan_guard(a)
		"oswin":
			return _plan_elder(a)
		"dale":
			return _plan_dale(a)
		"rosa":
			return _plan_rosa(a)
		"lena":
			return _plan_lena(a)
		"finn":
			return _plan_finn(a)
		"ada", "theo":
			return _plan_couple(a)
		"marta":
			return _plan_marta(a)
		"corwin":
			return _plan_busk(a)
	return _plan_visitor(a)


## Out of the house, or into town from the road.
func _plan_out(a: Actor) -> Array:
	var from: Vector2 = _spot(a.home)
	var steps: Array = [_show(from)]
	if a.home.begins_with("edge"):
		steps.append(_go(_open_near(_inside(from) + (_inside(from) - from).normalized() * 40.0)))
	else:
		steps.append(_go(from + Vector2(randf_range(-20, 20), randf_range(14, 30))))
	steps.append(_wait(randf_range(0.5, 2.0)))
	if randf() < 0.4:
		steps.append(_say(["sun", "note", "star"].pick_random()))
		steps.append(_pose("stand", "d", 1.6))
	return steps


func _plan_home(a: Actor) -> Array:
	if not a.shown:
		return [_until(MORNING + randf_range(0.0, 45.0))]
	var steps: Array = []
	if randf() < 0.3:
		steps.append(_say("moon"))
	steps.append(_go(_spot(a.home)))
	if not a.home.begins_with("edge"):
		steps.append(_face("u"))
		steps.append(_wait(0.4))
	steps.append(_hide())
	steps.append(_until(MORNING + randf_range(0.0, 45.0)))
	return steps


## Time to spare: a chat, the day's event, a seat or a stroll.
func _plan_spare(a: Actor) -> Array:
	var r := randf()
	if r < 0.32:
		var other := _partner(a)
		if other != null:
			return _plan_chat(a, other)
	if r < 0.55 and _stage == "open":
		return _plan_visit(a)
	if r < 0.68:
		var seat: String = ["ledge", "ledge2", "well_seat", "well_seat2"].pick_random()
		if _seat_free(seat):
			var steps: Array = [_go(_spot(seat)), _pose("sit", "d", randf_range(6.0, 14.0))]
			if randf() < 0.5:
				steps.insert(1, _say(["sun", "note", "dots"].pick_random()))
			return steps
	return [_go(_wander_point()), _wait(randf_range(1.0, 3.0)), _face(["d", "s", "u"].pick_random(), randf() < 0.5),
		_wait(randf_range(1.0, 3.0))]


func _wander_point() -> Vector2:
	var places := [Vector2(900, 460), Vector2(1000, 520), Vector2(700, 430), Vector2(960, 400),
		Vector2(800, 660), Vector2(640, 790), Vector2(1260, 410), Vector2(990, 600), Vector2(860, 720)]
	var p: Vector2 = places.pick_random()
	return _open_near(p + Vector2(randf_range(-40, 40), randf_range(-25, 25)))


func _seat_free(seat: String) -> bool:
	var p: Vector2 = _spot(seat)
	for a in _folk:
		if a.shown and a.at.distance_to(p) < 14.0:
			return false
	return true


func _partner(a: Actor) -> Actor:
	var best: Actor = null
	var best_far := 420.0
	for b in _folk:
		if b == a or not b.shown or not b.free or b.duty != "":
			continue
		if b.step.get("do", "") == "go" or b.at.y > 1000.0 or b.at.x > 1530.0:
			continue
		var far := a.at.distance_to(b.at)
		if far < best_far:
			best = b
			best_far = far
	return best


## Hands someone a new plan at once, dropping what they were at.
func _interrupt(b: Actor, steps: Array) -> void:
	b.plan = steps
	b.step = {}
	b.path.clear()
	b.line = false


## Two people meet and talk: one walks over, the other waits for them, then they take
## turns in bubbles. Both plans take the same time, so both finish together.
func _plan_chat(a: Actor, b: Actor, topic := "") -> Array:
	if topic == "":
		topic = _topic(a, b)
	var icons: Array = TOPICS[topic]
	var side := -1.0 if a.at.x < b.at.x else 1.0
	var meet := _open_near(b.at + Vector2(side * 26.0, randf_range(-3, 3)))
	var a_steps: Array = [_free(false), _go(meet), {"do": "cue", "who": b}, {"do": "facewho", "who": b}]
	var b_steps: Array = [_free(false), {"do": "await", "who": a, "for": 30.0}, {"do": "facewho", "who": a}]
	for i in randi_range(3, 6):
		var talker := a_steps if i % 2 == 0 else b_steps
		var hearer := b_steps if i % 2 == 0 else a_steps
		var icon: String = icons[(i + randi()) % icons.size()]
		var seconds := randf_range(1.6, 2.4)
		talker.append(_say(icon, seconds))
		talker.append(_play("talk", seconds, [0, 1], 3.0))
		if icon in ["laugh", "wow", "heart"] and randf() < 0.6:
			hearer.append(_play("laugh", seconds, [0, 1], 4.0))
		else:
			hearer.append(_play("stand", seconds))
	if randf() < 0.4:
		for steps: Array in [a_steps, b_steps]:
			steps.append(_play("wave", 1.0, [0, 1], 5.0))
	a_steps.append(_free(true))
	b_steps.append(_free(true))
	_interrupt(b, b_steps)
	return a_steps


func _topic(a: Actor, b: Actor) -> String:
	var both := [a.who, b.who]
	if "ada" in both and "theo" in both:
		return "love"
	if "tobin" in both:
		return "fish"
	if "corwin" in both:
		return "music"
	if "bram" in both or "hilde" in both:
		return ["food", "money", "news"].pick_random()
	if _clock > EVENING:
		return "night"
	return ["weather", "news", "food", "news", "money"].pick_random()


## The day's event, as someone come to see it.
func _plan_visit(a: Actor) -> Array:
	match _event:
		"market":
			var stall: Dictionary = STALLS.pick_random()
			var front: Vector2 = _open_near(stall.at + Vector2(randf_range(-10, 10), 26))
			var steps: Array = [_go(front), _face("u"), _say(["coin", "bread", "what", "heart"].pick_random(), 2.4),
				_play("talk", 2.4, [0], 3.0), _call(_vendor_answers.bind(stall.at)), _say("heart", 1.4), _wait(1.4)]
			if _has(a, "hold_basket"):
				steps.append(_carry("hold_basket"))
				steps.append(_go(_wander_point()))
			elif _has(a, "eat_apple"):
				steps.append(_go(_open_near(front + Vector2(randf_range(-60, 60), 40))))
				steps.append(_pose("eat_apple", "d", 3.0, false, [0, 1], 2.0))
			return steps
		"merchant":
			var spot := _open_near(RUG + Vector2(randf_range(-80, 80), randf_range(26, 60)))
			return [_go(spot), _face("u"), _say(["coin", "wow", "what"].pick_random()), _wait(2.0),
				_call(_vendor_answers.bind(RUG)), _wait(0.5), _say(["star", "coin", "heart"].pick_random()), _wait(2.5)]
		"fair":
			return _plan_fair_visit(a)
		"kites":
			var spot := _open_near(Vector2(randf_range(1080, 1450), randf_range(690, 800)))
			return [_go(spot), _face("u"), _wait(2.0), _say(["wow", "star", "heart"].pick_random()),
				_play("cheer", 2.0) if a.kid else _wait(3.0)]
	return [_wait(1.0)]


func _plan_fair_visit(a: Actor) -> Array:
	var choice: String = ["big_top", "carousel", "wheel", "booth", "sweets", "striker", "fortune"].pick_random()
	var at: Vector2 = FAIR[choice]
	match choice:
		"big_top", "fortune":
			var door := _open_near(at + Vector2(0, 18))
			var shout: String = ["wow", "laugh", "star", "heart", "what"].pick_random()
			return [_go(door), _face("u"), _wait(0.6), _hide(), _wait(randf_range(10.0, 20.0)), _show(door),
				_say(shout), _play("cheer", 1.5) if randf() < 0.5 else _play("laugh", 1.5, [0, 1], 4.0)]
		"sweets":
			var steps: Array = [_go(_open_near(at + Vector2(randf_range(-10, 10), 22))), _face("u"),
				_say("coin", 1.6), _wait(1.6), _call(_vendor_answers.bind(at))]
			if _has(a, "eat_sweet"):
				steps.append(_go(_open_near(at + Vector2(randf_range(-70, 70), randf_range(40, 70)))))
				steps.append(_pose("eat_sweet", "d", 4.0, false, [0, 1], 2.0))
				steps.append(_say("heart", 1.5))
			return steps
		"striker":
			if _has(a, "strike", "s"):
				return [_go(_open_near(at + Vector2(-22, 2))), _face("s", false), _pose("strike", "s", 0.8),
					_call(_strike.bind(a)), _pose("strike", "s", 0.6, false, [1]), _wait(1.6)]
			return [_go(_open_near(at + Vector2(randf_range(-40, 10), 30))), _face("u"), _wait(3.0),
				_say(["wow", "laugh"].pick_random()), _wait(1.5)]
		"booth":
			return [_go(_open_near(at + Vector2(randf_range(-12, 12), 24))), _face("u"), _say("coin", 1.4),
				_wait(1.4), _play("talk", 2.0, [0]), _say(["star", "angry", "laugh", "wow"].pick_random()),
				_wait(1.8), _call(_vendor_answers.bind(at))]
	# The rides: watch from a little way off, and cheer.
	var side := -1.0 if randf() < 0.5 else 1.0
	var spot := _open_near(at + Vector2(side * randf_range(60, 110), randf_range(20, 70)))
	return [_go(spot), _face("u"), _wait(randf_range(3.0, 6.0)), _say(["wow", "note", "heart", "star"].pick_random()),
		_play("cheer", 1.5), _wait(randf_range(1.0, 3.0))]


## Whoever stands behind a stall answers a buyer.
func _vendor_answers(at: Vector2) -> void:
	for b in _folk:
		if b.shown and b.duty in ["vend", "merchant", "fairhand"] and b.site.distance_to(at) < 40.0:
			_react(b, ["heart", "coin", "laugh", "note"].pick_random())
			return


func _react(b: Actor, icon: String) -> void:
	b.react = "talk"
	b.react_left = 1.8
	b.bubble = icon
	b.bubble_left = 1.8
	b.bubble_age = 0.0


## Someone at a door or a stall answers whoever came to it.
func _greet_at(who: String, spot: String) -> void:
	var b: Actor = _people.get(who)
	if b != null and b.shown and b.at.distance_to(_spot(spot)) < 90.0:
		_react(b, ["heart", "coin", "laugh"].pick_random())


# ---------------------------------------------------------------------- the townsfolk

func _plan_bram(a: Actor) -> Array:
	var r := randf()
	if r < 0.45:
		var steps: Array = [_go(_spot("sacks")), _face("u"), _wait(0.8), _carry("lift_sack"),
			_go(_spot("door_bakery")), _face("u"), _wait(0.6), _carry(""), _say("bread", 1.6),
			_call(_greet_at.bind("hilde", "door_bakery")), _wait(1.6)]
		if randf() < 0.5:
			steps.append_array([_go(_spot("door_mill")), _face("u"), _hide(), _wait(randf_range(8.0, 20.0)),
				_show(_spot("door_mill"))])
		return steps
	if r < 0.6:
		return [_go(_spot("sweep_mill")), _pose("sweep", "s", randf_range(6.0, 10.0), true, [0, 1], 2.5)]
	return _plan_spare(a)


func _plan_hilde(a: Actor) -> Array:
	var r := randf()
	if _clock < MORNING + 60.0 and r < 0.6:
		return [_go(_spot("sweep_bakery")), _pose("sweep", "s", randf_range(6.0, 10.0), false, [0, 1], 2.5)]
	if r < 0.35:
		var to_grocer := randf() < 0.6
		var clip := "hold_loaves" if randf() < 0.6 else "hold_pie"
		return [_go(_spot("door_bakery")), _face("u"), _hide(), _wait(2.0), _show(_spot("door_bakery")), _carry(clip),
			_go(_spot("grocer_buy") if to_grocer else _spot("door_inn")), _face("u"),
			_say(["bread", "heart"].pick_random(), 1.8), _wait(1.8), _carry(""),
			_call(_greet_at.bind("rosa" if to_grocer else "marta", "grocer_buy" if to_grocer else "door_inn")),
			_say("coin", 1.4), _wait(1.4)]
	if r < 0.45 and _seat_free("well_seat2"):
		return [_go(_spot("well_seat2")), _pose("eat_bread", "d", 4.0, false, [0, 1], 2.0), _say("heart", 1.5),
			_wait(1.5)]
	return _plan_spare(a)


func _plan_tobin(a: Actor) -> Array:
	if randf() < 0.2:
		return [_carry("hold_bucket"), _go(_spot("door_inn")), _face("u"), _say("fish", 1.8), _wait(1.8),
			_call(_greet_at.bind("marta", "door_inn")), _carry(""), _say("coin", 1.4), _wait(1.4)]
	if randf() < 0.12:
		return _plan_spare(a)
	var steps: Array = [_go(_spot("fish_dock")), _free(false), _face("s", false), _pose("sit", "s", 1.0)]
	for i in randi_range(2, 4):
		steps.append_array(_cast(a, "fish", _spot("fish_dock_line"), true, false))
	return steps


## Casting a line: wind up, cast, wait for a bite, and whatever comes of it.
func _cast(a: Actor, clip: String, line_to: Vector2, sideways: bool, flip: bool) -> Array:
	var way := "s" if sideways else "d"
	var steps: Array = []
	if sideways:
		steps.append(_pose(clip, way, 0.5, flip, [0]))
		steps.append(_pose(clip, way, 0.3, flip, [1]))
	steps.append(_call(_line_out.bind(a, line_to)))
	steps.append(_pose(clip, way, randf_range(5.0, 14.0), flip, [2] if sideways else [0]))
	steps.append(_call(_line_bite.bind(a, true)))
	steps.append(_pose(clip, way, 1.4, flip, [3] if sideways else [1, 0], 4.0))
	var r := randf()
	var caught := "fish" if r < 0.55 else ("bigfish" if r < 0.65 else ("boot" if r < 0.8 else ""))
	if caught != "" and _has(a, "lift_" + caught):
		steps.append(_call(_line_in.bind(a, true)))
		steps.append(_say("sweat" if caught == "boot" else "wow", 2.0))
		steps.append(_pose("lift_" + caught, "d", 2.2))
		if caught == "bigfish":
			steps.append(_say("star", 1.5))
			steps.append(_pose("cheer", "d", 1.5))
	else:
		steps.append(_call(_line_in.bind(a, false)))
		steps.append(_say("dots", 1.6))
		steps.append(_pose(clip, way, 1.6, flip, [2] if sideways else [0]))
	return steps


func _line_out(a: Actor, to: Vector2) -> void:
	a.line = true
	a.bite = false
	a.line_to = to + Vector2(randf_range(-8, 8), randf_range(-4, 4))
	_splash(a.line_to, 4)


func _line_bite(a: Actor, on: bool) -> void:
	a.bite = on
	if on:
		_ripple(a.line_to)


func _line_in(a: Actor, caught: bool) -> void:
	catches += 1 if caught else 0
	a.line = false
	a.bite = false
	_splash(a.line_to, 8 if caught else 3)
	if caught:
		_sparkle(a.at + Vector2(0, -70), 10)


func _plan_kid(a: Actor) -> Array:
	var r := randf()
	if _event == "kites" and _stage == "open" and r < 0.6:
		return _plan_kite(a)
	if r < 0.3:
		for name: String in KIDS:
			var b: Actor = _people[name]
			if b != a and b.shown and b.free and b.duty == "" and b.at.distance_to(a.at) < 500.0:
				return _plan_tag(a, b)
	if r < 0.45 and a.who == "pip":
		var steps: Array = [_go(_spot("fish_bridge")), _free(false), _face("d")]
		steps.append_array(_cast(a, "fishd", _spot("fish_bridge_line"), false, false))
		return steps
	if r < 0.55 and _stage == "open":
		return _plan_visit(a)
	if r < 0.65 and _has(a, "hold_flowers"):
		var spot := _open_near(Vector2(randf_range(1100, 1450), randf_range(640, 800)))
		return [_go(spot), _pose("kneel", "s", 2.5, randf() < 0.5), _carry("hold_flowers"), _say("flower", 1.6),
			_go(_wander_point())]
	if r < 0.75 and _has(a, "hold_ball"):
		var steps: Array = [_carry("hold_ball")]
		for i in 3:
			steps.append(_go(_open_near(a.at + Vector2(randf_range(-160, 160), randf_range(-80, 80)))))
		return steps
	if r < 0.85:
		return [_go(_open_near(Vector2(1000, 470) + Vector2(randf_range(-150, 150), randf_range(-60, 60)))),
			_jump(1.2), _say(["laugh", "note", "star"].pick_random()), _wait(1.0)]
	return _plan_spare(a)


## Tag: one runs and the other chases, round the same points, then both laugh.
func _plan_tag(a: Actor, b: Actor) -> Array:
	var points: Array = []
	var at := a.at
	for i in randi_range(3, 5):
		at = _open_near(at + Vector2(randf_range(-170, 170), randf_range(-90, 90)))
		points.append(at)
	var a_steps: Array = [_free(false), _say("laugh", 1.2)]
	var b_steps: Array = [_free(false), _say("wow", 1.0), _wait(0.9)]
	for p: Vector2 in points:
		a_steps.append(_go(p, RUN))
		b_steps.append(_go(_open_near(p + Vector2(randf_range(-6, 6), randf_range(-4, 4))), RUN * 0.96))
	a_steps.append_array([_play("laugh", 1.5, [0, 1], 4.0), _free(true)])
	b_steps.append_array([_jump(1.0), _say("laugh", 1.2), _play("laugh", 1.0, [0, 1], 4.0), _free(true)])
	_interrupt(b, b_steps)
	return a_steps


func _plan_kite(a: Actor) -> Array:
	var spot := _open_near(Vector2(randf_range(1060, 1480), randf_range(700, 830)))
	return [_go(spot), _face("u"), _call(_kite_up.bind(a, randi() % 5)), _pose("talk", "u", randf_range(20.0, 40.0)),
		_call(_kite_down.bind(a)), _say(["heart", "laugh", "star"].pick_random()), _wait(1.0)]


func _kite_up(a: Actor, colour: int) -> void:
	_kite_down(a)
	_kites.append([a, colour, randf() * TAU, _time])


func _kite_down(a: Actor) -> void:
	for i in range(_kites.size() - 1, -1, -1):
		if _kites[i][0] == a:
			_kites.remove_at(i)


func _plan_mira(a: Actor) -> Array:
	if randf() < 0.55:
		var boxes := [Vector2(655, 792), Vector2(995, 376), Vector2(1440, 406), Vector2(720, 376), Vector2(1250, 402)]
		var box: Vector2 = boxes.pick_random()
		var left := box.x > 1200.0
		return [_go(box), _face("s", left), _pose("water", "s", 1.0, left), _call(_drips.bind(a)),
			_pose("water", "s", randf_range(3.0, 5.0), left), _say("flower", 1.5), _wait(1.0)]
	if randf() < 0.3:
		var other := _partner(a)
		if other != null:
			var steps := _plan_chat(a, other, "love")
			steps.insert(0, _carry("hold_flowers"))
			return steps
	return _plan_spare(a)


func _drips(a: Actor) -> void:
	var spout := a.at + Vector2(-34 if a.flip else 34, -22)
	for i in 8:
		_bit("drip", spout + Vector2(randf_range(-3, 3), 0), Vector2(randf_range(-6, 6), randf_range(10, 30)),
			Color("9ad0f0"), randf_range(0.4, 0.9), 1.0, 120.0)


func _plan_guard(a: Actor) -> Array:
	var night := _clock >= EVENING or _clock < MORNING
	if night and _clock >= NIGHT + 120.0:
		return [_carry("hold_lantern"), _go(_spot(a.home)), _face("u"), _hide(), _until(MORNING + randf_range(0.0, 30.0))]
	var beat := [_spot("post"), Vector2(700, 420), Vector2(1000, 420), Vector2(1300, 410),
		Vector2(1180, 640), Vector2(820, 700), Vector2(560, 800)]
	var steps: Array = [_carry("hold_lantern" if night else "side_spear"),
		_call(func() -> void: a.lamp = night)]
	var start := randi() % beat.size()
	for i in 4:
		steps.append(_go(_open_near(beat[(start + i) % beat.size()]), WALK * 0.8))
		steps.append(_face("d"))
		steps.append(_wait(randf_range(2.0, 4.0)))
		if randf() < 0.25:
			steps.append(_say(["dots", "star", "moon" if night else "sun"].pick_random(), 1.6))
	if not night and randf() < 0.35:
		var other := _partner(a)
		if other != null:
			return _plan_chat(a, other, "news")
	return steps


func _plan_elder(a: Actor) -> Array:
	var r := randf()
	if r < 0.4 and _seat_free("well_seat"):
		return [_go(_spot("well_seat")), _pose("sit", "d", 1.0), _call(_feed_birds.bind(a, true)),
			_pose("sit", "d", randf_range(25.0, 45.0)), _call(_feed_birds.bind(a, false))]
	if r < 0.6 and _seat_free("ledge"):
		var steps: Array = [_go(_spot("ledge")), _pose("sit", "d", randf_range(5.0, 10.0))]
		if _clock > 200.0 and _clock < 380.0:
			steps.append(_say("z", 8.0))
			steps.append(_pose("sleep", "d", 8.0))
		return steps
	return _plan_spare(a)


func _feed_birds(a: Actor, on: bool) -> void:
	_feeder = a if on else null


func _plan_dale(a: Actor) -> Array:
	if randf() < 0.4:
		return [_carry("lift_greens"), _go(_spot("grocer_buy2")), _face("u"), _say("star", 1.4), _wait(1.4),
			_call(_greet_at.bind("rosa", "grocer_buy")), _carry(""), _say("coin", 1.4), _wait(1.4)]
	return _plan_spare(a)


func _plan_rosa(a: Actor) -> Array:
	if _clock < EVENING - 20.0 and randf() < 0.85:
		return [_go(_spot("grocer")), _face("d"), _free(false), _wait(randf_range(12.0, 25.0)),
			_say(["coin", "heart", "sun", "bread"].pick_random(), 1.8), _play("wave", 1.8, [0, 1], 5.0)]
	return [_go(_spot("ledge2")), _pose("eat_apple", "d", 4.0, false, [0, 1], 2.0)]


func _plan_lena(a: Actor) -> Array:
	if randf() < 0.55:
		return [_go(_spot("well_crank")), _face("u"), _pose("crank", "u", 3.5, false, [0, 1], 3.0),
			_call(_splash.bind(Vector2(828, 476), 3)), _carry("hold_bucket"), _go(_spot("door_mill")), _face("u"),
			_hide(), _wait(randf_range(8.0, 16.0)), _show(_spot("door_mill"))]
	return _plan_spare(a)


func _plan_finn(a: Actor) -> Array:
	var doors := ["door_mill", "door_thatch", "door_inn", "door_bakery"]
	var steps: Array = [_carry("hold_letter")]
	for i in randi_range(1, 3):
		var door: String = doors.pick_random()
		steps.append_array([_go(_spot(door), RUN * 0.8), _face("u"), _say("dots", 1.2), _wait(1.2),
			_call(_answer_door.bind(door)), _say(["heart", "wow", "star"].pick_random(), 1.5), _wait(1.5)])
	steps.append_array([_carry(""), _go(_spot(a.home), RUN * 0.8), _hide(), _wait(randf_range(60.0, 140.0))])
	return steps


## Someone inside comes out to see who knocked.
func _answer_door(door: String) -> void:
	for b in _folk:
		if b.home == door and not b.shown and b.duty == "" and b.step.get("do", "") == "wait" and _clock < EVENING:
			_interrupt(b, [_show(_spot(door)), _go(_spot(door) + Vector2(0, 14)), _say(["heart", "wow"].pick_random(), 1.6),
				_play("talk", 1.6, [0, 1], 3.0), _play("wave", 1.0, [0, 1], 5.0)])
			return


func _plan_couple(a: Actor) -> Array:
	var ada: Actor = _people["ada"]
	var theo: Actor = _people["theo"]
	if a == theo and ada.shown and ada.free and ada.duty == "":
		var r := randf()
		if r < 0.4:
			return _plan_chat(theo, ada, "love")
		if r < 0.75:
			return _plan_stroll(theo, ada)
	return _plan_spare(a)


## A walk together, side by side.
func _plan_stroll(a: Actor, b: Actor) -> Array:
	var points: Array = []
	for i in randi_range(2, 3):
		points.append(_wander_point())
	var a_steps: Array = [_free(false), _go(_open_near(b.at + Vector2(-24, 2))), {"do": "cue", "who": b}]
	var b_steps: Array = [_free(false), {"do": "await", "who": a, "for": 30.0}]
	for p: Vector2 in points:
		a_steps.append(_go(p, WALK * 0.85))
		b_steps.append(_go(_open_near(p + Vector2(22, 3)), WALK * 0.85))
	for steps: Array in [a_steps, b_steps]:
		steps.append_array([_face("d"), _say("heart", 1.8), _wait(1.8), _free(true)])
	_interrupt(b, b_steps)
	return a_steps


func _plan_marta(a: Actor) -> Array:
	if _clock >= EVENING - 10.0 and not _lamp_on:
		return [_go(Vector2(1334, 404)), _face("u"), _pose("cheer", "u", 1.2), _call(_light_lamp),
			_say("star", 1.4), _wait(1.4)]
	var r := randf()
	if r < 0.35:
		return [_go(_spot("sweep_inn")), _pose("sweep", "s", randf_range(6.0, 10.0), true, [0, 1], 2.5)]
	if r < 0.5:
		return [_carry("hold_pie"), _go(_spot("door_bakery")), _face("u"), _say("heart", 1.6), _wait(1.6),
			_call(_greet_at.bind("hilde", "door_bakery"))]
	return _plan_spare(a)


func _light_lamp() -> void:
	_lamp_on = true


func _plan_busk(a: Actor) -> Array:
	return [_go(_open_near(Vector2(930, 470))), _face("d"), _pose("strum", "d", randf_range(20.0, 35.0), false, [0, 1], 4.0),
		_play("wave", 1.2, [0, 1], 5.0)]


func _plan_visitor(a: Actor) -> Array:
	if _stage == "open" and randf() < 0.75:
		return _plan_visit(a)
	if randf() < 0.3:
		var other := _partner(a)
		if other != null:
			return _plan_chat(a, other)
	if _stage in ["", "closing"] and randf() < 0.3:
		return [_go(_spot(a.home)), _hide(), _wait(30.0)]
	return _plan_spare(a)


# ---------------------------------------------------------------------- animals

func _plan_dog(a: Actor) -> Array:
	var master := a.master
	if master != null and master.shown and randf() < 0.75:
		var near := master.at + Vector2(-22 if master.flip else 22, 6)
		if a.at.distance_to(near) > 30.0:
			return [_go(_open_near(near), 80.0 if master.kid else 50.0)]
		return [_play("sit", randf_range(1.0, 3.0))]
	var r := randf()
	if r < 0.35:
		return [_go(_open_near(Vector2(1300, 404))), _play("lie", randf_range(15.0, 40.0))]
	if r < 0.6:
		for bird in _birds:
			if bird.shown and bird.step.get("do", "") == "ground":
				return [_go(_open_near(bird.at), 90.0), _say("wow", 1.0), _play("stand", 1.0)]
	return [_go(_wander_point(), 50.0), _play("stand", randf_range(1.0, 3.0)), _play("sit", randf_range(2.0, 6.0))]


func _plan_cat(a: Actor) -> Array:
	if randf() < 0.5:
		return [_play("sleep", randf_range(30.0, 70.0))]
	var places := [Vector2(880, 372), Vector2(1000, 366), Vector2(1440, 410), Vector2(640, 790)]
	return [_go(_open_near(places.pick_random())), _play("sit", randf_range(5.0, 15.0))]


func _plan_hen() -> Array:
	var p := _open_near(Vector2(1150, 392) + Vector2(randf_range(-60, 60), randf_range(-8, 22)))
	return [_go(p), _play("peck", randf_range(1.5, 4.0), [0, 1], 4.0)]


func _plan_duck(a: Actor) -> Array:
	var near := 0 if a.at.distance_to(_duck_loops[0][0]) < a.at.distance_to(_duck_loops[1][0]) + 60.0 else 1
	var steps: Array = []
	for p in _duck_loops[near]:
		steps.append({"do": "swim", "to": p})
	if randf() < 0.3:
		steps.append(_play("dip", 1.2))
	return steps


func _plan_deer(a: Actor) -> Array:
	var dusk := (_clock > EVENING - 30.0 and _clock < NIGHT + 40.0) or _clock > DAY - 60.0 or _clock < MORNING + 40.0
	if not a.shown and dusk and randf() < 0.3:
		return [_show(_spot("edge_forest")), {"do": "trot", "to": Vector2(390, 70)},
			{"do": "trot", "to": Vector2(362, 160)}, {"do": "trot", "to": _spot("deer_graze")},
			_play("graze", randf_range(8.0, 16.0)), _play("stand", 2.0), _play("graze", randf_range(5.0, 10.0)),
			{"do": "trot", "to": Vector2(362, 160)}, {"do": "trot", "to": Vector2(395, 40)},
			{"do": "trot", "to": _spot("edge_forest")}, _hide()]
	return [_wait(randf_range(20.0, 40.0))]


func _follow_ducklings(delta: float) -> void:
	for a in _beasts:
		if a.kind == "duckling" and a.master != null:
			var gap := a.master.at - a.at
			if gap.length() > 11.0:
				a.at += gap.normalized() * minf(gap.length() - 11.0, 20.0 * delta)
				a.flip = gap.x < 0.0


# ---------------------------------------------------------------------- birds

func _step_birds(delta: float) -> void:
	for b in _birds:
		b.clock -= delta
		match String(b.step.get("do", "away")):
			"away":
				if b.clock <= 0.0 and _clock > MORNING - 20.0 and _clock < EVENING:
					b.site = _feeder.at + Vector2(randf_range(-50, 50), randf_range(8, 30)) if _feeder != null \
						else _spot("birds") + Vector2(randf_range(-80, 80), randf_range(-30, 30))
					b.at = b.site + Vector2(randf_range(300, 500), randf_range(-500, -300))
					b.shown = true
					b.step = {"do": "in"}
			"in":
				var gap := b.site - b.at
				b.at += gap.limit_length(160.0 * delta)
				b.flip = gap.x < 0.0
				b.frame = int(_time * 12.0) % 2
				b.clip = "fly"
				if gap.length() < 2.0:
					b.step = {"do": "ground"}
					b.clock = randf_range(0.5, 2.0)
			"ground":
				if b.clock <= 0.0:
					b.clock = randf_range(0.4, 1.6)
					if randf() < 0.5:
						b.clip = "peck"
					else:
						b.clip = "stand"
						b.at += Vector2(randf_range(-6, 6), randf_range(-3, 3))
						b.flip = randf() < 0.5
				if _feeder != null and b.at.distance_to(_feeder.at) > 90.0 and randf() < 0.01:
					b.site = _feeder.at + Vector2(randf_range(-50, 50), randf_range(8, 30))
					b.step = {"do": "in"}
				if _scared(b) or _clock > EVENING:
					b.step = {"do": "off"}
					b.go = Vector2(randf_range(-1, 1) * 120.0, randf_range(-220, -160))
			"off":
				b.at += b.go * delta
				b.go.y -= 40.0 * delta
				b.flip = b.go.x < 0.0
				b.clip = "fly"
				b.frame = int(_time * 14.0) % 2
				if b.at.y < _cam - 60.0 or b.at.x < -60.0 or b.at.x > 1600.0:
					b.shown = false
					b.step = {"do": "away"}
					b.clock = randf_range(15.0, 40.0)


func _scared(b: Actor) -> bool:
	for a in _folk:
		if a.shown and a != _feeder and a.step.get("do", "") == "go" and a.at.distance_to(b.at) < 46.0:
			return true
	for a in _beasts:
		if a.kind == "dog" and a.step.get("do", "") == "go" and a.at.distance_to(b.at) < 70.0:
			return true
	return false


# ---------------------------------------------------------------------- the day's event

## When each event begins to go up, opens, and closes, in seconds into the day.
func _times() -> Array:
	match _event:
		"market":
			return [MORNING, MORNING + 60.0, 400.0]
		"merchant":
			return [MORNING + 30.0, MORNING + 70.0, 405.0]
		"fair":
			return [MORNING, MORNING + 110.0, DAY + 999.0]
		"kites":
			return [MORNING + 20.0, MORNING + 40.0, 380.0]
	return [DAY + 999.0, DAY + 999.0, DAY + 999.0]


func _run_event() -> void:
	if _stage == "teardown":
		if _clock >= MORNING - 10.0:
			_tear_down()
		return
	if _event == "":
		return
	var times := _times()
	if _stage == "" and _clock >= float(times[0]) and _clock < float(times[2]):
		_stage = "setup"
		_set_up()
	elif _stage == "setup" and _clock >= float(times[1]) and (_sites.is_empty() or _clock >= float(times[1]) + 90.0):
		while not _sites.is_empty():
			_build(_sites.pop_front())
		_stage = "open"
		_open()
	elif _stage in ["setup", "open"] and _clock >= float(times[2]):
		_stage = "closing"
		_close()
	if _event == "fair" and _stage == "open":
		_run_fair()


func _set_up() -> void:
	_sites.clear()
	match _event:
		"market":
			var vendors := ["dale", "visitor0", "visitor1", "visitor2"]
			for i in STALLS.size():
				_sites.append({"kind": "stall", "index": i})
				var v: Actor = _people.get(vendors[i])
				if v != null:
					v.home = EDGES[i]
					_give_duty(v, "vend", STALLS[i].at)
		"merchant":
			_give_duty(_people["quill"], "merchant", RUG)
		"fair":
			for name: String in FAIR:
				_sites.append({"kind": "fair", "name": name})
			for name: String in ["dale", "theo", "bram", "garrick"]:
				_give_duty(_people[name], "build", Vector2.ZERO)
			_give_duty(_people["lucius"], "ringmaster", FAIR.big_top + Vector2(0, 30))
		"kites":
			_blanket = _thing("prop/blanket", Vector2(1210, 800), 790.0)
			_give_duty(_people["ada"], "picnic", Vector2(1194, 794))
			_give_duty(_people["theo"], "picnic", Vector2(1226, 794))
	if _event in ["market", "fair", "merchant"]:  # visitors come from the roads
		for i in {"market": 8, "fair": 10, "merchant": 6}[_event]:
			var v: Actor = _people.get("visitor%d" % i)
			if v != null and v.duty == "":
				_interrupt(v, [_until(_clock + randf_range(20.0, 160.0)), _show(_spot(v.home))])


func _give_duty(a: Actor, duty: String, site: Vector2) -> void:
	a.duty = duty
	a.site = site
	a.carry = ""
	a.lamp = false
	_interrupt(a, [])


func _open() -> void:
	if _event == "fair":
		_give_duty(_people["jinx"], "juggle", FAIR.carousel + Vector2(-96, 24))
		_give_duty(_people["corwin"], "fairhand", BARD)
		var sweets_seller: Actor = _people.get("visitor4")
		if sweets_seller != null:
			_give_duty(sweets_seller, "fairhand", FAIR.sweets)
		var booth_keeper: Actor = _people.get("visitor5")
		if booth_keeper != null:
			_give_duty(booth_keeper, "fairhand", FAIR.booth)
		_give_duty(_people["wizard"], "wizard", LAUNCH)
		_show_at = NIGHT + 50.0
		_bunting = true
	for b in _folk:
		if b.duty == "build":
			b.duty = ""


func _close() -> void:
	match _event:
		"market":
			for b in _folk:
				if b.duty == "vend":
					b.duty = "pack"
		"merchant":
			_people["quill"].duty = "pack"
		"kites":
			for b in _folk:
				if b.duty == "picnic":
					b.duty = ""
			_drop(_blanket)
			_blanket = null
			_kites.clear()


func _tear_down() -> void:
	_stage = ""
	_bunting = false
	for t in _things.duplicate():
		_drop(t)
	for b in _folk:
		if b.duty in ["juggle", "fairhand", "ringmaster", "wizard"]:
			b.duty = "leave"


## Puts it all up at once, for a day that starts with its event under way.
func _event_catch_up() -> void:
	var times := _times()
	if _clock < float(times[1]) + 20.0 or _clock >= float(times[2]):
		return
	_stage = "setup"
	_set_up()
	while not _sites.is_empty():
		_build(_sites.pop_front())
	if _event == "merchant":
		_wagon_in()
		_wagon.at = WAGON
		_flags["wagon"] = true
		_build({"kind": "merchant_wares"})
	_stage = "open"
	_open()
	var night := _clock >= NIGHT - 30.0
	for b in _folk:
		match b.duty:
			"vend", "merchant", "fairhand":
				b.shown = true
				b.at = b.site + Vector2(0, -BEHIND)
			"juggle", "ringmaster", "picnic":
				b.shown = true
				b.at = _open_near(b.site)
			"wizard":
				b.shown = night
				b.at = b.site
			"":
				if b.who.begins_with("visitor") and randf() < 0.6:
					_interrupt(b, [])
					b.shown = true
					b.at = _open_near(Vector2(randf_range(1040, 1480), randf_range(680, 840)))
				elif night and b.who in LOCALS and not b.kid and randf() < 0.5:
					b.shown = true
					b.at = _open_near(Vector2(randf_range(1000, 1480), randf_range(700, 860)))
	if _event == "kites":
		for name: String in KIDS:
			var kid: Actor = _people[name]
			kid.shown = true
			kid.at = _open_near(Vector2(randf_range(1080, 1460), randf_range(700, 820)))
			_interrupt(kid, [_face("u"), _call(_kite_up.bind(kid, randi() % 5)), _pose("talk", "u", randf_range(10.0, 30.0)),
				_call(_kite_down.bind(kid))])


func _plan_duty(a: Actor) -> Array:
	var steps: Array = []
	if not a.shown and a.duty not in ["merchant", "wizard", "leave", "pack"]:
		steps.append(_show(_spot(a.home)))
	match a.duty:
		"vend":
			var behind := a.site + Vector2(0, -BEHIND)
			if not _stall_at(a.site):
				return steps + [_carry("lift_crate"), _go(_open_near(a.site + Vector2(0, 26))), _carry(""),
					_call(_build_stall.bind(a.site)), _go(behind), _face("d"), _wait(1.0)]
			return steps + [_go(behind), _face("d"), _free(false), _wait(randf_range(6.0, 14.0)),
				_play("wave", 1.6, [0, 1], 5.0) if randf() < 0.5 else _wait(1.0),
				_say(["coin", "bread", "heart", "sun"].pick_random(), 1.6) if randf() < 0.4 else _wait(0.1)]
		"pack":
			a.duty = ""
			if a.who == "quill":
				return [_call(_pack_wares), _carry("lift_crate"), _go(WAGON + Vector2(-30, 12)), _carry(""), _hide(),
					_call(_wagon_out), _until(MORNING + 300.0)]
			return [_call(_pack_stall.bind(a.site)), _carry("lift_crate"), _go(_spot(a.home)), _carry(""), _hide(),
				_until(MORNING + 300.0)]
		"merchant":
			if not a.shown:
				return [_call(_wagon_in), {"do": "until_flag", "flag": "wagon"}, _show(WAGON + Vector2(-30, 12)),
					_go(_open_near(RUG + Vector2(0, 30))), _call(_build.bind({"kind": "merchant_wares"})),
					_go(RUG + Vector2(0, -BEHIND)), _face("d"), _say("coin"), _play("wave", 1.6, [0, 1], 5.0)]
			return [_go(RUG + Vector2(0, -BEHIND)), _face("d"), _free(false), _wait(randf_range(6.0, 12.0)),
				_say(["coin", "star", "what", "heart"].pick_random(), 1.8),
				_play("wave", 1.8, [0, 1], 5.0) if randf() < 0.5 else _play("talk", 1.8, [0, 1], 3.0)]
		"build":
			if _sites.is_empty():
				a.duty = ""
				return steps + [_wait(0.5)]
			var site: Dictionary = _sites.pop_front()
			var at: Vector2 = FAIR.get(site.get("name", ""), Vector2(1250, 740))
			return steps + [_go(_open_near(Vector2(1500, 720 + randf_range(-30, 30)))), _carry("lift_plank"),
				_go(_open_near(at + Vector2(-26, 16))), _carry(""), _face("s", false),
				_pose("hammer", "s", 3.0, false, [0, 1], 3.0), _call(_build.bind(site)), _say("star", 1.4), _wait(1.0)]
		"ringmaster":
			return steps + [_go(_open_near(a.site + Vector2(randf_range(-40, 40), randf_range(-10, 20)))),
				_face("d"), _say(["star", "note", "wow"].pick_random(), 1.8), _pose("wand", "d", 1.8),
				_wait(randf_range(3.0, 6.0))]
		"juggle":
			return steps + [_go(_open_near(a.site)), _face("d"), _pose("juggle", "d", randf_range(15.0, 25.0), false, [0, 1], 3.0),
				_play("wave", 1.5, [0, 1], 5.0)]
		"fairhand":
			if a.who == "corwin":
				return steps + [_go(_open_near(a.site)), _face("d"),
					_pose("strum", "d", randf_range(15.0, 30.0), false, [0, 1], 4.0), _play("wave", 1.2, [0, 1], 5.0)]
			return steps + [_go(a.site + Vector2(0, -BEHIND)), _face("d"), _free(false), _wait(randf_range(5.0, 10.0))]
		"wizard":
			if not a.shown:
				if _clock < NIGHT - 10.0 and _clock > MORNING:
					return [_until(NIGHT - 10.0)]
				return [_show(_spot(a.home)), _go(_open_near(a.site)), _face("d"), _say("star", 2.0), _play("wave", 2.0, [0, 1], 5.0)]
			if _clock > NIGHT + 150.0 or _clock < MORNING:
				a.duty = "leave"
				return [_wait(0.5)]
			if _clock < _show_at - 5.0:
				return [_face("d"), _wait(2.0)]
			return [_face("s", false), _pose("wand", "s", 0.5, false, [0]), _call(_launch.bind(a)),
				_pose("wand", "s", 0.8, false, [1]), _wait(randf_range(0.6, 2.0))]
		"picnic":
			if _blanket == null:
				a.duty = ""
				return steps + [_wait(0.5)]
			steps.append_array([_go(a.site), _face("d"), _pose("sit", "d", randf_range(8.0, 14.0)),
				_say(["heart", "sun", "note"].pick_random(), 2.0), _pose("sittalk", "d", 2.0)])
			if randf() < 0.4 and _has(a, "eat_sweet"):
				steps.append(_pose("eat_sweet", "d", 3.0, false, [0, 1], 2.0))
			return steps
		"leave":
			a.duty = ""
			if not a.shown:
				return [_wait(1.0)]
			return [_play("wave", 1.2, [0, 1], 5.0), _go(_spot(a.home)), _hide(), _until(MORNING + 300.0)]
	a.duty = ""
	return [_wait(0.5)]


func _stall_at(at: Vector2) -> bool:
	for t in _things:
		if t.frame.begins_with("prop/stall_") and t.at.distance_to(at) < 4.0:
			return true
	return false


func _build_stall(at: Vector2) -> void:
	for i in STALLS.size():
		if (STALLS[i].at as Vector2).distance_to(at) < 4.0 and not _stall_at(at):
			_build({"kind": "stall", "index": i})
	_sites = _sites.filter(func(s: Dictionary) -> bool:
		return not (s.kind == "stall" and (STALLS[s.index].at as Vector2).distance_to(at) < 4.0))


func _pack_stall(at: Vector2) -> void:
	for t in _things.duplicate():
		if t.frame.begins_with("prop/stall_") and t.at.distance_to(at) < 4.0:
			_drop(t)


func _pack_wares() -> void:
	for t in _things.duplicate():
		if t.frame in ["prop/rug", "prop/canopy"]:
			_drop(t)


## Puts up one of the day's things, with a puff of dust. Only the counter of a stall
## is in the way; its seller stands behind it.
func _build(site: Dictionary) -> void:
	match String(site.kind):
		"stall":
			var stall: Dictionary = STALLS[site.index]
			var at: Vector2 = stall.at
			_thing("prop/stall_%s_back" % stall.colour, at, at.y - 30.0).block = Rect2(at.x - 46, at.y - 34, 92, 8)
			_thing("prop/stall_%s_front" % stall.colour, at, at.y).block = Rect2(at.x - 46, at.y - 10, 92, 14)
			_puff(at, 14)
		"merchant_wares":
			_thing("prop/canopy", RUG + Vector2(0, -8), RUG.y - 34.0).block = Rect2(RUG.x - 52, RUG.y - 40, 104, 6)
			_thing("prop/rug", RUG, RUG.y + 4.0).block = Rect2(RUG.x - 50, RUG.y - 12, 100, 16)
			_puff(RUG, 12)
		"fair":
			var name: String = site.name
			var at: Vector2 = FAIR[name]
			match name:
				"wheel", "big_top", "carousel":
					var t := _thing("", at, at.y)
					t.kind = name
					t.block = {"wheel": Rect2(at.x - 56, at.y - 12, 112, 16), "big_top": Rect2(at.x - 78, at.y - 40, 156, 44),
						"carousel": Rect2(at.x - 66, at.y - 30, 132, 34)}[name]
				"booth", "sweets":
					_thing("prop/%s_back" % name, at, at.y - 30.0).block = Rect2(at.x - 46, at.y - 34, 92, 8)
					_thing("prop/%s_front" % name, at, at.y).block = Rect2(at.x - 46, at.y - 10, 92, 14)
				"fortune":
					_thing("prop/fortune", at, at.y).block = Rect2(at.x - 40, at.y - 20, 80, 24)
				"striker":
					_thing("prop/striker", at, at.y).block = Rect2(at.x - 10, at.y - 10, 20, 14)
			_puff(at, 20)
			if name == "wheel" or _sites.is_empty():
				for i in POLES.size():
					if not _things.any(func(x: Thing) -> bool: return x.kind == "pennant" and x.at == POLES[i]):
						var pole := _thing("", POLES[i], POLES[i].y)
						pole.kind = "pennant"
						pole.colour = i % 5
	for t in _things:
		if t.block.size != Vector2.ZERO:
			_block(t.block, true)


func _thing(frame: String, at: Vector2, sort: float) -> Thing:
	var t := Thing.new()
	t.frame = frame
	t.at = at
	t.sort = sort
	_things.append(t)
	return t


func _drop(t: Thing) -> void:
	if t == null or not t in _things:
		return
	_things.erase(t)
	if t.block.size != Vector2.ZERO:
		_block(t.block, false)
	if t.kind != "wagon":
		_puff(t.at, 8)


func _block(rect: Rect2, solid: bool) -> void:
	var from := Vector2i((rect.position / _cell).floor())
	var to := Vector2i((rect.end / _cell).ceil())
	var region := Rect2i(from, to - from).intersection(_grid.region)
	for y in range(region.position.y, region.end.y):
		for x in range(region.position.x, region.end.x):
			_grid.set_point_solid(Vector2i(x, y), solid or _rows[y][x] != "#")


# The merchant's wagon rolls in along the meadow and stops; the merchant climbs down.
func _wagon_in() -> void:
	if _wagon != null:
		return
	_wagon = _thing("", _spot("edge_meadow") + Vector2(60, 70), 0.0)
	_wagon.kind = "wagon"
	_wagon_go = false
	_wagon_left = true
	_horse = Actor.new()
	_horse.who = "horse"
	_horse.kind = "horse"
	_horse.shown = true
	_horse.way = "s"
	_flags.erase("wagon")


func _wagon_out() -> void:
	_wagon_go = true


func _move_wagon(delta: float) -> void:
	if _wagon == null:
		return
	var target := _spot("edge_meadow") + Vector2(120, 70) if _wagon_go else WAGON
	var gap := target - _wagon.at
	var moving := gap.length() > 1.0
	if moving:
		_wagon_left = gap.x < 0.0
	_wagon.at += gap.limit_length(22.0 * delta)
	_wagon.sort = _wagon.at.y
	_wagon.colour = int(_wagon.at.x / 6.0) % 2
	_wagon.flip = not _wagon_left
	_horse.at = _wagon.at + Vector2(-110 if _wagon_left else 110, -2)
	_horse.flip = _wagon_left
	_horse.clip = "walk" if moving else "stand"
	_horse.frame = int(_wagon.at.x / 10.0) % 2
	if not moving:
		_flags["wagon"] = true
		if _wagon_go:
			_things.erase(_wagon)
			_wagon = null
			_horse = null


## The fireworks: a rocket every second or two from the meadow's edge (the wizard
## sends more up from his wand), and a last volley of six.
func _run_fair() -> void:
	if _clock >= _show_at and _clock < NIGHT + 150.0 and _rockets.size() < 4:
		_launch(null)
		_show_at = _clock + randf_range(0.8, 2.4)
		if _clock >= NIGHT + 140.0:
			for i in 5:
				_launch(null)
			_show_at = NIGHT + 999.0
	if _clock > NIGHT + 180.0 and _clock < NIGHT + 182.0:
		for b in _folk:
			if b.duty in ["juggle", "fairhand", "ringmaster", "wizard"]:
				b.duty = "leave"


func _launch(by: Actor) -> void:
	var from := LAUNCH + Vector2(randf_range(-60, 60), 0)
	if by != null:
		var tip: Array = _tips.get("wizard/wand/s/1", [10, -26])
		from = by.at + Vector2(-float(tip[0]) if by.flip else float(tip[0]), float(tip[1])) * SP * _k("wizard/wand/s/1")
		_sparkle(from, 6)
	# It bursts somewhere in the top half of what the screen shows: how long it flies
	# comes from where that is (it slows as it climbs).
	var r := Bit.new()
	r.at = from
	r.go = Vector2(randf_range(-80, 80), randf_range(-320, -270))
	var climb := from.y - (_cam + randf_range(15.0, 170.0))
	var room := r.go.y * r.go.y - 120.0 * climb
	r.left = (-r.go.y - sqrt(room)) / 60.0 if room > 0.0 else -r.go.y / 60.0
	r.colour = FIREWORKS[randi() % FIREWORKS.size()]
	r.kind = "rocket"
	_rockets.append(r)


func _strike(a: Actor) -> void:
	_puck = {"t": 0.0, "top": randf_range(0.3, 1.0), "who": a, "rang": false}


# ---------------------------------------------------------------------- the world

func _ambient(delta: float) -> void:
	var season := _season_now()
	# Smoke from the chimneys: the bakery's most of all, in the morning, and all of them
	# in winter.
	for i in _chimneys.size():
		var rate := 0.7 if i == 3 and _clock < 220.0 else 0.35
		if _clock >= EVENING and _clock < NIGHT + 60.0:
			rate = 0.5
		if season == "winter":
			rate *= 1.6
		if randf() < rate * delta:
			_bit("smoke", _chimneys[i] + Vector2(randf_range(-3, 3), 0), Vector2(randf_range(4, 10), randf_range(-16, -10)),
				Color(0.92, 0.92, 0.94, 0.55), randf_range(3.0, 4.5), 1.6)
	# Petals off the blossom trees in spring and summer, leaves off every tree in autumn,
	# and snow in winter.
	if season in ["spring", "summer"] and randf() < 1.6 * delta:
		var top := randf() < 0.5
		var from := Vector2(randf_range(1340, 1536), randf_range(0, 110)) if top \
			else Vector2(randf_range(1300, 1530), randf_range(780, 880))
		var colour := Color("f8c0d8") if top or season == "summer" else Color("f4f0ec")
		_bit("petal", from, Vector2(randf_range(-20, -6), randf_range(10, 20)), colour, randf_range(4.0, 7.0), 1.0)
	elif season == "autumn" and randf() < 2.4 * delta:
		var from: Vector2 = [Vector2(randf_range(0, 1536), randf_range(0, 120)), Vector2(randf_range(600, 860), randf_range(790, 880)),
			Vector2(randf_range(1300, 1530), randf_range(780, 880)), Vector2(randf_range(0, 300), randf_range(180, 300))].pick_random()
		_bit("petal", from, Vector2(randf_range(-18, 4), randf_range(12, 22)), Color(AUTUMN_LEAVES.pick_random()),
			randf_range(4.0, 7.0), 1.0)
	elif season == "winter" and randf() < 9.0 * delta:
		var rows := 1024.0 - 160.0
		_bit("snow", Vector2(randf_range(0, 1536), _cam + randf_range(-20.0, rows)),
			Vector2(0, randf_range(14, 26)), Color(1, 1, 1, 0.9), randf_range(7.0, 13.0), 1.0 if randf() < 0.7 else 1.5)
	# Glints on the water, and spray where the fall off the water wheel lands.
	if randf() < 6.0 * delta:
		var p := _inside_poly(_water[randi() % _water.size()])
		if p != Vector2.INF:
			_bit("glint", p, Vector2(randf_range(-6, 6), 0), Color(1, 1, 1, 0.8), randf_range(0.5, 1.1), 1.0)
	if randf() < 3.0 * delta:
		_bit("splash", _fall[1] + Vector2(randf_range(-10, 10), 0), Vector2(randf_range(-20, 20), randf_range(-26, -10)),
			Color(1, 1, 1, 0.9), 0.4, 1.0, 120.0)
	# Now and then a fish jumps.
	if randf() < 0.15 * delta:
		var p := _inside_poly(_water[0] if randf() < 0.6 else _water[1])
		if p != Vector2.INF:
			_bit("jumper", p, Vector2(randf_range(-14, 14), -46), Color.WHITE, 0.9, 1.0, 100.0)
			_ripple(p)
	# Butterflies by day, fireflies by night.
	var flies := 0
	for b in _bits:
		if b.kind == "fly":
			flies += 1
	if season in ["spring", "summer"] and _night < 0.3 and flies < 4 and randf() < 0.2 * delta:
		var home: Vector2 = [Vector2(700, 760), Vector2(1450, 360), Vector2(1200, 660), Vector2(150, 620)].pick_random()
		_bit("fly", home, Vector2.ZERO, Color.WHITE, randf_range(25.0, 50.0), float(randi() % 3))
	if season == "summer" and _night > 0.5 and randf() < 3.0 * delta:
		var p := Vector2(randf_range(1000, 1500), randf_range(620, 880)) if randf() < 0.6 \
			else Vector2(randf_range(80, 480), randf_range(380, 900))
		_bit("firefly", p, Vector2(randf_range(-8, 8), randf_range(-8, 8)), Color(0.85, 1.0, 0.45), randf_range(2.0, 4.0), 1.0)
	# Music from the roundabout.
	for t in _things:
		if t.kind == "carousel" and randf() < 1.5 * delta:
			_bit("note", t.at + Vector2(randf_range(-50, 50), -110), Vector2(randf_range(-8, 8), -20), Color("fff0a0"), 1.5, 1.0)
	for a in _folk:
		if a.shown and a.clip == "strum" and randf() < 1.2 * delta:
			_bit("note", a.at + Vector2(randf_range(-10, 20), -70), Vector2(randf_range(-6, 10), -22), Color("fff0a0"), 1.6, 1.0)
	# The high striker's puck.
	if not _puck.is_empty():
		_puck.t += delta
		if _puck.top > 0.92 and _puck.t > 0.55 and not _puck.rang:
			_puck.rang = true
			_sparkle(FAIR.striker - Vector2(0, 46.0 * SP), 10)
			var who: Actor = _puck.who
			who.bubble = "star"
			who.bubble_left = 1.6
			who.bubble_age = 0.0
		if _puck.t > 1.6:
			_puck = {}


func _step_bits(delta: float) -> void:
	# The live ones are copied over, not the dead ones taken out one at a time: there can
	# be a few hundred, and taking one out of the middle moves all those after it.
	var kept: Array[Bit] = []
	var landed: Array[Vector2] = []
	for b in _bits:
		b.left -= delta
		if b.left <= 0.0:
			if b.kind == "jumper":
				landed.append(b.at)
			continue
		match b.kind:
			"fly":
				b.go = Vector2(cos(_time * 2.3 + b.life), sin(_time * 3.1 + b.life * 2.0)) * 14.0
			"firefly":
				b.go = b.go.rotated(randf_range(-2.0, 2.0) * delta)
			"snow":
				b.go.x = sin(_time * 1.4 + b.life * 5.0) * 9.0
			"smoke":
				b.go.x += 3.0 * delta
			"firework":
				b.go -= b.go * 1.4 * delta
		b.go.y += b.fall * delta
		b.at += b.go * delta
		kept.append(b)
	_bits = kept
	for at in landed:
		_splash(at + Vector2(0, 4), 4)
	for i in range(_rockets.size() - 1, -1, -1):
		var r := _rockets[i]
		r.left -= delta
		r.go.y += 60.0 * delta
		r.at += r.go * delta
		if randf() < 0.6:
			_bit("trail", r.at, Vector2(randf_range(-6, 6), randf_range(4, 14)), Color(1.0, 0.85, 0.6), 0.4, 1.0)
		if r.left <= 0.0:
			_rockets.remove_at(i)
			var count := randi_range(36, 48)
			var speed := randf_range(210.0, 280.0)
			var second: Color = FIREWORKS[randi() % FIREWORKS.size()]
			for k in count:
				var angle := TAU * k / count + randf_range(-0.05, 0.05)
				_bit("firework", r.at, Vector2(cos(angle), sin(angle)) * speed * randf_range(0.8, 1.05),
					r.colour if k % 3 else second, randf_range(1.6, 2.3), 1.0, 26.0)
			_bit("flash", r.at, Vector2.ZERO, r.colour, 0.5, 1.0)


func _bit(kind: String, at: Vector2, go: Vector2, colour: Color, life: float, size: float, fall := 0.0) -> void:
	if _bits.size() >= 360:
		return
	var b := Bit.new()
	b.kind = kind
	b.at = at
	b.go = go
	b.colour = colour
	b.left = life
	b.life = life
	b.size = size
	b.fall = fall
	_bits.append(b)


func _splash(at: Vector2, count: int) -> void:
	for i in count:
		_bit("splash", at, Vector2(randf_range(-30, 30), randf_range(-50, -20)), Color(1, 1, 1, 0.9), 0.5, 1.0, 140.0)
	_ripple(at)


func _ripple(at: Vector2) -> void:
	_bit("ripple", at, Vector2.ZERO, Color.WHITE, 1.2, 1.0)


func _puff(at: Vector2, count: int) -> void:
	for i in count:
		_bit("puff", at + Vector2(randf_range(-40, 40), randf_range(-10, 4)), Vector2(randf_range(-16, 16), randf_range(-24, -8)),
			Color(0.95, 0.9, 0.8, 0.8), randf_range(0.6, 1.1), 2.0)


func _sparkle(at: Vector2, count: int) -> void:
	for i in count:
		_bit("spark", at, Vector2(randf_range(-40, 40), randf_range(-60, -10)), Color(1.0, 0.95, 0.6), 0.8, 1.0, 60.0)


# ---------------------------------------------------------------------- the map

func _spot(name: String) -> Vector2:
	return _spots.get(name, Vector2(900, 500))


## The point of the painting nearest one that may be beyond its edge.
func _inside(p: Vector2) -> Vector2:
	return Vector2(clampf(p.x, 4.0, 1532.0), clampf(p.y, 4.0, 1020.0))


func _cell_of(p: Vector2) -> Vector2i:
	var c := Vector2i(int(p.x / _cell), int(p.y / _cell))
	return c.clamp(Vector2i.ZERO, _grid.region.size - Vector2i.ONE)


func _open_cell_near(c: Vector2i) -> Vector2i:
	if not _grid.is_point_solid(c):
		return c
	for r in range(1, 16):
		for dy in range(-r, r + 1):
			for dx in range(-r, r + 1):
				if absi(dx) != r and absi(dy) != r:
					continue
				var n := c + Vector2i(dx, dy)
				if _grid.is_in_boundsv(n) and not _grid.is_point_solid(n):
					return n
	return c


## A point near this one that someone may stand on.
func _open_near(p: Vector2) -> Vector2:
	var c := _cell_of(_inside(p))
	if not _grid.is_point_solid(c) and _inside(p) == p:
		return p
	return _grid.get_point_position(_open_cell_near(c))


## The way from one point to another over open ground: the grid's steps cut to their
## corners, then straightened wherever nothing is in the way. Points off the painting
## (the roads in and out) are walked to straight from its edge.
func _route(from: Vector2, to: Vector2) -> PackedVector2Array:
	var start := _open_cell_near(_cell_of(_inside(from)))
	var end := _open_cell_near(_cell_of(_inside(to)))
	var cells := _grid.get_id_path(start, end, true)
	var points := PackedVector2Array()
	if from != _inside(from):
		points.append(_inside(from))
	for i in cells.size():
		if i > 0 and i < cells.size() - 1 and cells[i] - cells[i - 1] == cells[i + 1] - cells[i]:
			continue
		points.append(_grid.get_point_position(cells[i]))
	if to == _inside(to) and not _grid.is_point_solid(_cell_of(to)):
		if points.is_empty():
			points.append(to)
		else:
			points[points.size() - 1] = to
	elif to != _inside(to):
		points.append(to)
	var out := PackedVector2Array()
	var at := from
	var i := 0
	while i < points.size():
		if i + 1 < points.size() and _clear(at, points[i + 1]):
			i += 1
			continue
		out.append(points[i])
		at = points[i]
		i += 1
	return out


func _clear(a: Vector2, b: Vector2) -> bool:
	var n := int(a.distance_to(b) / (_cell * 0.5)) + 1
	for k in range(1, n):
		var p := a.lerp(b, float(k) / n)
		if p == _inside(p) and _grid.is_point_solid(_cell_of(p)):
			return false
	return true


func _inside_poly(poly: PackedVector2Array) -> Vector2:
	var box := Rect2(poly[0], Vector2.ZERO)
	for p in poly:
		box = box.expand(p)
	for tries in 6:
		var p := Vector2(randf_range(box.position.x, box.end.x), randf_range(box.position.y, box.end.y))
		if Geometry2D.is_point_in_polygon(p, poly):
			return p
	return Vector2.INF


# ---------------------------------------------------------------------- drawing

func draw(canvas: CanvasItem, bleed: Rect2) -> void:
	if not _ok:
		return
	_scale = bleed.size.x / 1536.0
	var rows := bleed.size.y / _scale
	_cam = clampf(_cam, 0.0, maxf(0.0, 1024.0 - rows))
	_origin = bleed.position - Vector2(0, _cam) * _scale
	_draw_look(canvas, _look, rows, 0 if _turn < 0.0 else 1)
	if _turn >= 0.0:
		_draw_look(canvas, _next, rows, 2)

	# Everything that stands on the ground, far to near, with the painting's own front
	# parts put in where someone is behind them.
	var order: Array = []
	for a in _folk:
		if a.shown:
			order.append([a.at.y, a])
	for a in _beasts:
		if a.shown:
			order.append([a.at.y, a])
	if _horse != null:
		order.append([_horse.at.y + 0.5, _horse])
	for b in _birds:
		if b.shown and b.step.get("do", "") == "ground":
			order.append([b.at.y, b])
	for t in _things:
		order.append([t.sort, t])
	var shown := {}
	for name: String in _front:
		if _hides_someone(name, order):
			order.append([_front[name], name])
			shown[name] = true
	order.sort_custom(func(x: Array, y: Array) -> bool: return x[0] < y[0])
	# The lit windows behind them all, but those on a front part that is drawn: they
	# go on it.
	_draw_windows(canvas, "", shown)
	for item: Array in order:
		var what: Variant = item[1]
		if what is Actor:
			_draw_actor(canvas, what)
		elif what is Thing:
			_draw_thing(canvas, what)
		else:
			_draw_front(canvas, _look, what, 0 if _turn < 0.0 else 1)
			if _turn >= 0.0:
				_draw_front(canvas, _next, what, 2)
			_draw_windows(canvas, what, shown)

	_draw_overhead(canvas)
	_draw_lights(canvas)
	_draw_bits(canvas)
	for a in _folk:
		if a.shown and a.bubble != "":
			_draw_bubble(canvas, a)
	for a in _beasts:
		if a.shown and a.bubble != "":
			_draw_bubble(canvas, a)


func _screen(p: Vector2) -> Vector2:
	return _origin + p * _scale


## A season's painting and what moves in it: `part` 0 all of it, 1 what is still the
## last season's while the next comes, 2 the next's (_draw_turning).
func _draw_look(canvas: CanvasItem, look: Dictionary, rows: float, part: int) -> void:
	_draw_turning(canvas, look.painting, Vector2(0, _cam), Vector2(0, _cam), Vector2(1536, rows), part)
	for m: Dictionary in look.moving:
		var frame := int(_time * float(m.fps)) % int(m.frames)
		var across: int = m.across
		# The frame's corner in its picture, less its place on the painting.
		var from: Vector2 = Vector2(frame % across, frame / across) * (m.size as Vector2) - (m.at as Vector2)
		for r: Rect2 in m.parts:
			_draw_turning(canvas, m.sheet, r.position + from, r.position, r.size, part)


func _draw_front(canvas: CanvasItem, look: Dictionary, name: String, part: int) -> void:
	var f: Dictionary = look.front[name]
	var src: Rect2 = f.src
	_draw_turning(canvas, look.fronts, src.position, f.at, src.size, part)


## Draws the rectangle of the painting at `at`, `size` big (in its pixels), from a
## texture where `from` is its corner. `part` 0 draws all of it. While the next season
## comes, its edge at row _turn, 1 draws the last season's below the band over which
## the two are faded, and 2 the next's above it, faded across the band in strips. The
## last's is drawn first, so the band shows both: no more is drawn than a fifth of
## the screen over again.
func _draw_turning(canvas: CanvasItem, texture: Texture2D, from: Vector2, at: Vector2, size: Vector2, part: int) -> void:
	var top := at.y
	var bottom := at.y + size.y
	var solid := Vector2(top, bottom)  # the rows drawn whole
	if part == 1:
		solid.x = maxf(top, _turn - BAND)
	elif part == 2:
		solid.y = minf(bottom, _turn - BAND)
	if solid.y > solid.x:
		var y := solid.x - top
		canvas.draw_texture_rect_region(texture, Rect2(_screen(Vector2(at.x, solid.x)), Vector2(size.x, solid.y - solid.x) * _scale),
			Rect2(from + Vector2(0, y), Vector2(size.x, solid.y - solid.x)), _tint)
	if part != 2:
		return
	var tall := BAND / BAND_STEPS
	for k in BAND_STEPS:
		var a := maxf(top, _turn - BAND + k * tall)
		var b := minf(bottom, _turn - BAND + (k + 1) * tall)
		if b > a:
			canvas.draw_texture_rect_region(texture, Rect2(_screen(Vector2(at.x, a)), Vector2(size.x, b - a) * _scale),
				Rect2(from + Vector2(0, a - top), Vector2(size.x, b - a)), Color(_tint, 1.0 - (k + 0.5) / BAND_STEPS))


func _hides_someone(name: String, order: Array) -> bool:
	var f: Dictionary = _look.front[name]
	var box := Rect2(f.at, (f.src as Rect2).size)
	if _turn >= 0.0:
		var g: Dictionary = _next.front[name]
		box = box.merge(Rect2(g.at, (g.src as Rect2).size))
	var foot: float = _front[name]
	for item: Array in order:
		if float(item[0]) >= foot:
			continue
		var what: Variant = item[1]
		var at: Vector2
		var reach := Vector2(18, 70)
		if what is Actor:
			at = (what as Actor).at
			if (what as Actor).kind != "person":
				reach = Vector2(24, 30)
		elif what is Thing:
			at = (what as Thing).at
			reach = Vector2(80, 150)
		else:
			continue
		if box.intersects(Rect2(at.x - reach.x, at.y - reach.y, reach.x * 2.0, reach.y)):
			return true
	return false


## A frame by name, its foot at a point of the painting. `lift` raises it, in the
## painting's pixels; `tint` is the light it is seen in (by default the day's).
func _sprite(canvas: CanvasItem, name: String, at: Vector2, flip := false, lift := 0.0, tint: Variant = null) -> void:
	var f: Array = _frames.get(name, [])
	if f.is_empty():
		return
	var px := PX * (float(f[6]) if f.size() > 6 else 1.0)
	var size := Vector2(f[2], f[3]) * px
	var corner := Vector2(f[4], f[5]) * px
	if flip:
		corner.x = -corner.x - size.x
	var pos := (_screen(at - Vector2(0, lift)) + corner).round()
	var dest := Rect2(pos, size)
	if flip:
		dest.size.x = -size.x
	canvas.draw_texture_rect_region(_sheet, dest, Rect2(f[0], f[1], f[2], f[3]), _tint if tint == null else tint)


## How big a frame's pixels are against the old ones: 0.5 for the people and the dog,
## who are cut from painted sheets twice as fine (art/town/folk.py).
func _k(name: String) -> float:
	var f: Array = _frames.get(name, [])
	return float(f[6]) if f.size() > 6 else 1.0


func _frame_name(a: Actor) -> String:
	if a.kind != "person":
		return _beast_frame(a)
	var clip := a.clip
	var n := a.frame
	var way := a.way
	if clip == "walk":
		var beat := int(a.walked / STRIDE) % 4
		if a.carry != "":
			clip = a.carry
			n = [1, 0, 2, 0][beat]
		else:
			n = [0, -1, 1, -1][beat]
			if n < 0:
				clip = "stand"
				n = 0
	elif clip == "stand":
		if a.react_left > 0.0 and a.react != "":
			clip = a.react
			n = int(a.react_left * 3.0) % 2
		elif a.carry != "":
			clip = a.carry
			n = 0
		elif a.blink < 0.0 and way != "u":
			clip = "blink"
	var name := "%s/%s/%s/%d" % [a.who, clip, way, n]
	if _frames.has(name):
		return name
	name = "%s/%s/%s/0" % [a.who, clip, way]
	if _frames.has(name):
		return name
	return "%s/stand/%s/0" % [a.who, way]


func _beast_frame(a: Actor) -> String:
	match a.kind:
		"horse":
			return "horse/" + ("stand" if a.clip == "stand" else ("walk" if a.frame == 0 else "walk2"))
		"duck", "duckling":
			if a.clip == "dip" and a.kind == "duck":
				return "duck/dip"
			return "%s/%s" % [a.who, "swim" if int(_time * 2.0 + a.at.x * 0.1) % 2 == 0 else "swim2"]
		"bird":
			if a.clip == "fly":
				return "bird/" + ("fly" if a.frame == 0 else "fly2")
			return "bird/" + a.clip
		"hen":
			if a.clip == "peck":
				return "hen/" + ("peck" if a.frame == 0 else "stand")
	if a.kind == "dog" and (a.clip == "walk" or a.clip == "stand"):
		if a.clip == "walk":
			var beat := int(a.walked / 5.0) % 4
			if beat % 2 == 1:
				return "dog/walk/%s/%d" % [a.way, beat / 2]
		return "dog/stand/" + a.way
	if a.clip == "walk":
		return "%s/%s" % [a.who, "walk" if int(a.walked / 6.0) % 2 == 0 else "stand"]
	if _frames.has(a.who + "/" + a.clip):  # sitting, lying, grazing: side on
		return a.who + "/" + a.clip
	return a.who + "/stand"


func _draw_actor(canvas: CanvasItem, a: Actor) -> void:
	var name := _frame_name(a)
	if a.kind in ["person", "dog", "cat", "deer", "horse"]:
		var shadow := "prop/shadow_big" if a.kind in ["horse", "deer"] else "prop/shadow"
		_sprite(canvas, shadow, a.at + Vector2(0, -1), false, 0.0, Color(_tint, 0.9))
	var lift := a.hop
	if a.kind in ["duck", "duckling"]:
		lift = -1.5
	_sprite(canvas, name, a.at, a.flip, lift)
	if a.line and _tips.has(name):
		var tip: Array = _tips[name]
		var from := _screen(a.at) + Vector2(-float(tip[0]) if a.flip else float(tip[0]), float(tip[1])) * PX * _k(name)
		var bob := a.line_to + Vector2(0, 2.0 if a.bite and int(_time * 6.0) % 2 == 0 else 0.0)
		canvas.draw_line(from, _screen(bob), Color(_tint.r, _tint.g, _tint.b, 0.6), 2.0)
		var at := _screen(bob).round()
		canvas.draw_rect(Rect2(at + Vector2(-3, -6), Vector2(6, 3)), Color("e04040") * _tint)
		canvas.draw_rect(Rect2(at + Vector2(-3, -3), Vector2(6, 3)), Color("f4f0e8") * _tint)
	if a.who == "jinx" and a.clip == "juggle":
		_draw_juggling(canvas, a)
	if a.lamp and _night > 0.2:
		var light := _screen(a.at + Vector2(-14 if a.flip else 14, -30))
		if _tips.has(name):  # the lantern itself, where it hangs in this frame
			var tip: Array = _tips[name]
			light = _screen(a.at) + Vector2(-float(tip[0]) if a.flip else float(tip[0]), float(tip[1])) * PX * _k(name)
		var size := 90.0 * _scale
		canvas.draw_texture_rect(_glow, Rect2(light - Vector2(size, size) / 2.0, Vector2(size, size)), false,
			Color(1, 1, 1, _night))


func _draw_juggling(canvas: CanvasItem, a: Actor) -> void:
	var hands := _screen(a.at + Vector2(0, -34))
	var colours := [Color("ff5a5a"), Color("ffd24a"), Color("5ab0ff")]
	for i in 3:
		var t := fmod(_time * 1.3 + i / 3.0, 1.0)
		var x := lerpf(-1.0, 1.0, t) if i % 2 == 0 else lerpf(1.0, -1.0, t)
		var p := (hands + Vector2(x * 14.0, -sin(t * PI) * 30.0) * _scale).round()
		canvas.draw_rect(Rect2(p - Vector2(PX, PX), Vector2(PX * 2.0, PX * 2.0)), colours[i] * _tint)


func _draw_thing(canvas: CanvasItem, t: Thing) -> void:
	match t.kind:
		"sprite":
			_sprite(canvas, t.frame, t.at, t.flip)
		"big_top":
			_sprite(canvas, "prop/big_top/%d" % (int(_time * 2.0) % 2), t.at)
		"carousel":
			_sprite(canvas, "prop/carousel/%d" % (int(_time * 6.0) % 8), t.at)
		"pennant":
			_sprite(canvas, "prop/pennant/%d/%d" % [t.colour, int(_time * 2.0 + t.at.x) % 2], t.at)
		"wheel":
			_draw_wheel(canvas, t)
		"wagon":
			_sprite(canvas, "prop/wagon", t.at, t.flip)
			for dx: float in [-12.0, 12.0]:
				_sprite(canvas, "prop/cartwheel/%d" % t.colour, t.at + Vector2(dx * SP, 0), t.flip)


func _draw_wheel(canvas: CanvasItem, t: Thing) -> void:
	_sprite(canvas, "prop/wheel_stand", t.at)
	var hub := t.at - Vector2(0, 34.0 * SP)
	var turn := int(_time * 4.0) % 8
	_sprite(canvas, "prop/wheel/%d" % turn, hub)
	for i in 8:
		var angle := (i + turn / 8.0) * TAU / 8.0
		var p := hub + Vector2(cos(angle), sin(angle)) * 27.0 * SP
		_sprite(canvas, "prop/gondola/%d" % (i % 5), p)
		if _night > 0.3:
			var light := _screen(p).round()
			canvas.draw_rect(Rect2(light - Vector2(2, 2), Vector2(4, 4)), Color(FIREWORKS[i % 5], _night))


## Over everything on the ground: bunting, kites, birds in the air, the striker's
## puck, rockets.
func _draw_overhead(canvas: CanvasItem) -> void:
	if _bunting:
		for i in POLES.size() - 1:
			var a: Vector2 = POLES[i] - Vector2(0, 33.0 * SP)
			var b: Vector2 = POLES[i + 1] - Vector2(0, 33.0 * SP)
			var last := _screen(a)
			for k in range(1, 13):
				var t := k / 12.0
				var p := a.lerp(b, t) + Vector2(0, 104.0 * t * (1.0 - t))
				var here := _screen(p)
				canvas.draw_line(last, here, Color(0.9, 0.85, 0.75) * _tint, 2.0)
				if k < 12:
					_sprite(canvas, "prop/flag/%d" % ((k + i) % 5), p, false, -float(int(_time * 3.0 + k) % 2))
					if _night > 0.3 and k % 2 == 0:
						canvas.draw_rect(Rect2(here.round() - Vector2(3, 0), Vector2(6, 6)), Color(1.0, 0.9, 0.55, _night))
				last = here
	for kite: Array in _kites:
		var child: Actor = kite[0]
		if not child.shown:
			continue
		var rise := clampf((_time - float(kite[3])) / 6.0, 0.0, 1.0)
		var phase: float = kite[2]
		var hand := child.at + Vector2(0, -34)
		var sky := child.at + Vector2(-60.0 + 50.0 * sin(_time * 0.5 + phase), -lerpf(40.0, 360.0, rise) + 14.0 * sin(_time * 1.3 + phase))
		canvas.draw_line(_screen(hand), _screen(sky), Color(_tint.r, _tint.g, _tint.b, 0.6), 1.5)
		for k in 4:
			var tail := sky + Vector2(-4.0 * sin(_time * 3.0 + k + phase), 10.0 + k * 9.0)
			canvas.draw_rect(Rect2(_screen(tail).round() - Vector2(2, 2), Vector2(PX * 1.5, PX * 1.5)),
				FIREWORKS[(k + int(kite[1])) % 5] * _tint)
		_sprite(canvas, "prop/kite/%d" % int(kite[1]), sky + Vector2(0, 10))
	for b in _birds:
		if b.shown and b.step.get("do", "") != "ground":
			_sprite(canvas, _beast_frame(b), b.at, b.flip)
	if not _puck.is_empty():
		var t: float = _puck.t
		var up: float = _puck.top * sin(clampf(t / 1.2, 0.0, 1.0) * PI)
		var p: Vector2 = FAIR.striker - Vector2(0, 8.0 * SP + up * 36.0 * SP)
		canvas.draw_rect(Rect2(_screen(p).round() - Vector2(4, 3), Vector2(8, 6)), Color("f4f0e8") * _tint)
	for r in _rockets:
		canvas.draw_rect(Rect2(_screen(r.at).round() - Vector2(2, 2), Vector2(4, 6)), Color(1.0, 0.95, 0.8))


## The windows lit tonight that are on `front` (a front part's name), or with "", those
## on no front part and on any not in `shown`, the front parts drawn this frame. Each is
## its glass, lit (lights.png), and a glow round it, drawn over the painting and under
## whoever passes; for "" the inn's lantern's glass too.
func _draw_windows(canvas: CanvasItem, front: String, shown: Dictionary) -> void:
	if _night <= 0.02:
		return
	for i in _windows.size():
		var on := _window_front[i]
		var here := on == front if front != "" else not shown.has(on)
		if not here or not _window_lit(i):
			continue
		var w := _windows[i]
		var flicker := 0.9 + 0.1 * sin(_time * 3.0 + i)
		var size := maxf(w.size.x, w.size.y) * 3.2 * _scale
		canvas.draw_texture_rect(_glow, Rect2(_screen(w.get_center()) - Vector2(size, size) / 2.0, Vector2(size, size)),
			false, Color(1, 1, 1, 0.5 * _night))
		canvas.draw_texture_rect_region(_lights, Rect2(_screen(w.position), w.size * _scale), _window_src[i],
			Color(1, 1, 1, 0.95 * _night * flicker))
	if front == "" and _lamp_lit(0):
		canvas.draw_texture_rect_region(_lights, Rect2(_screen(_lantern_at), _lantern.size * _scale), _lantern,
			Color(1, 1, 1, _night))


func _window_lit(i: int) -> bool:
	var on := _lit[i]
	var off := _dark[i]
	if _clock < MORNING - 25.0 and off > DAY:
		return true
	return (_clock >= on and _clock < off) if off <= DAY else (_clock >= on or _clock < off - DAY)


func _lamp_lit(i: int) -> bool:
	return i != 0 or _lamp_on or _clock >= NIGHT + 20.0 or _clock <= MORNING


func _draw_lights(canvas: CanvasItem) -> void:
	if _night <= 0.02:
		return
	for i in _lamps.size():
		if not _lamp_lit(i):
			continue
		var size := (120.0 if i == 0 else 90.0) * _scale
		var at := _screen(_lamps[i])
		canvas.draw_texture_rect(_glow, Rect2(at - Vector2(size, size) / 2.0, Vector2(size, size)), false,
			Color(1, 1, 1, _night * (0.9 + 0.1 * sin(_time * 5.0))))
	for t in _things:
		if t.kind == "big_top" and _night > 0.3:
			var at := _screen(t.at - Vector2(0, 30))
			var size := 160.0 * _scale
			canvas.draw_texture_rect(_glow, Rect2(at - Vector2(size, size) / 2.0, Vector2(size, size)), false,
				Color(1, 1, 1, 0.8 * _night))


func _draw_bits(canvas: CanvasItem) -> void:
	for b in _bits:
		var fade := clampf(b.left / b.life, 0.0, 1.0)
		var p := _screen(b.at).round()
		match b.kind:
			"smoke":
				var s := PX * 2.0 * ((1.0 - fade) * 2.0 + 1.0)
				canvas.draw_rect(Rect2(p - Vector2(s, s) / 2.0, Vector2(s, s)), Color(b.colour * _tint, b.colour.a * fade))
			"petal":
				var tall := PX if int(_time * 4.0 + b.life * 10.0) % 2 else PX * 0.67
				canvas.draw_rect(Rect2(p, Vector2(PX, tall)), b.colour * _tint)
			"snow":  # faded in and out, as it is put in the air anywhere in view
				var s := PX * 0.5 * b.size
				canvas.draw_rect(Rect2(p, Vector2(s, s)), Color(b.colour * _tint, b.colour.a * minf(1.0, minf(b.left, b.life - b.left))))
			"glint":
				canvas.draw_rect(Rect2(p, Vector2(PX * 2.0, PX * 0.67)),
					Color(1, 1, 1, 0.75 * sin(fade * PI) * (0.5 + 0.5 * _tint.g)))
			"splash", "drip":
				canvas.draw_rect(Rect2(p, Vector2(PX * 0.67, PX * 0.67)), Color(b.colour * _tint, fade))
			"ripple":
				_sprite(canvas, "prop/ripple/%d" % mini(2, int((1.0 - fade) * 3.0)), b.at, false, 0.0, Color(_tint, fade))
			"puff":
				var s := PX * (2.0 + (1.0 - fade) * 2.0)
				canvas.draw_rect(Rect2(p - Vector2(s, s) / 2.0, Vector2(s, s)), Color(b.colour * _tint, fade * 0.8))
			"spark", "trail":
				canvas.draw_rect(Rect2(p, Vector2(PX, PX)), Color(b.colour, fade))
			"firework":
				var big := PX * (1.0 + fade)
				var twinkle := 1.0 if fade > 0.35 or int(_time * 20.0 + b.life * 30.0) % 2 == 0 else 0.3
				canvas.draw_rect(Rect2(_screen(b.at - b.go * 0.06).round(), Vector2(PX, PX)), Color(b.colour, fade * 0.45 * twinkle))
				canvas.draw_rect(Rect2(p - Vector2(big, big) / 2.0, Vector2(big, big)),
					Color(b.colour.lerp(Color.WHITE, fade * 0.5), fade * twinkle))
			"flash":
				var size := 360.0 * _scale
				canvas.draw_texture_rect(_glow, Rect2(p - Vector2(size, size) / 2.0, Vector2(size, size)), false,
					Color(b.colour, fade * 0.7))
			"firefly":
				var on := 0.5 + 0.5 * sin(_time * 4.0 + b.life * 7.0)
				canvas.draw_rect(Rect2(p, Vector2(PX * 0.67, PX * 0.67)), Color(b.colour, on * fade * _night))
			"fly":
				_sprite(canvas, "fly%d/%s" % [int(b.size), "open" if int(_time * 8.0 + b.life) % 2 == 0 else "shut"], b.at)
			"jumper":
				var t := 1.0 - fade
				_sprite(canvas, "jumper/" + ("up" if t < 0.35 else ("over" if t < 0.6 else "down")), b.at, b.go.x < 0.0)
			"note":
				canvas.draw_rect(Rect2(p, Vector2(PX, PX * 3.0)), Color(b.colour * _tint, fade))
				canvas.draw_rect(Rect2(p + Vector2(-PX, PX * 2.0), Vector2(PX * 2.0, PX)), Color(b.colour * _tint, fade))


func _draw_bubble(canvas: CanvasItem, a: Actor) -> void:
	var name := _frame_name(a)
	var f: Array = _frames.get(name, [])
	var top := float(f[5]) * _k(name) if not f.is_empty() else -30.0
	var at := a.at + Vector2(6.0, (top - 1.0) * SP - a.hop)
	var pop := clampf(a.bubble_age * 8.0, 0.0, 1.0)
	_sprite(canvas, "bubble/" + a.bubble, at, false, (1.0 - pop) * -4.0, Color(1, 1, 1, pop).lerp(Color(_tint, pop), 0.3))
