extends Control
## The run that opens the console, from black to the logo.
##
## Eight painted worlds, seen down the barrel of a first-person game. In each the player
## runs for most of a second (ducking, vaulting, pushing through), then dives through
## the far point of the picture, where the next world is already waiting, smaller.
##
## Each painting is cut into layers by distance (art/opening/), so running into it the
## near layers rush past while the far ones hardly move, and bobbing or ducking shifts
## the near ones most. Diving, the layers nearer than the far point fly past the camera
## and the next world opens behind them. The hand and gun are cut out too and stay with
## the player. In the last world the console's box rises over the horizon and comes to
## rest exactly where launcher.gd's intro shows it, which carries on from there.
##
## launcher.gd calls show_at() every frame. Everything drawn is worked out from that
## time alone, so skipping ahead, a slow frame or a recording at a fixed rate all give
## the same pictures.

const DIR := "res://opening/"
const PICTURE := Vector2(960, 540)  # the size the pictures are stored at
const SHRINK := 2  # the worlds are drawn at 1/SHRINK of the screen's size and scaled up

# The worlds in the order they are run through: the picture, the far point the camera
# runs at (a fraction of the picture; the next world waits there), what the player does,
# what blows past (see _draw_drifting), the ground the footsteps are on, and the
# world's own sound with when it starts, in seconds after arriving (see cues()).
const SCENES := [
	{"name": "portcullis", "far": Vector2(0.624, 0.53), "move": "duck", "drift": "debris",
		"ground": "wood", "sound": "gate", "sound_at": 0.0},
	{"name": "desert", "far": Vector2(0.697, 0.483), "move": "sprint", "drift": "sand",
		"ground": "sand", "sound": "gust", "sound_at": 0.0},
	{"name": "temple", "far": Vector2(0.655, 0.404), "move": "vault", "drift": "motes",
		"ground": "stone", "sound": "vault", "sound_at": 0.15},
	{"name": "jungle", "far": Vector2(0.538, 0.45), "move": "reach", "drift": "leaves",
		"ground": "leaves", "sound": "vines", "sound_at": 0.05},
	{"name": "forest", "far": Vector2(0.574, 0.553), "move": "duck", "drift": "fall",
		"ground": "mud", "sound": "hoot", "sound_at": 0.0},
	{"name": "manor", "far": Vector2(0.688, 0.425), "move": "push", "drift": "dust",
		"ground": "floor", "sound": "creak", "sound_at": 0.05},
	{"name": "bulkhead", "far": Vector2(0.544, 0.521), "move": "squeeze", "drift": "sparks",
		"ground": "metal", "sound": "hiss", "sound_at": 0.0},
	# The last far point is on the horizon: the box rises there. Its sounds are the
	# leap's, set in cues().
	{"name": "fissure", "far": Vector2(0.559, 0.367), "move": "leap", "drift": "rocks",
		"ground": "rock", "sound": "", "sound_at": 0.0},
]

# Timing, in seconds.
const DIVE := 0.3  # the dive from one world into the next
const SCENE := 1.0  # each world, its dive out included
const RUN := SCENE - DIVE
const STEPS := 3.2  # footfalls a second

# Distance. Each layer has a nearness: 0 for the farthest thing in its painting, 1 for
# the nearest. Running a distance d into the painting, a layer of nearness n grows by
# 1 / (1 - d * (n + NEAR0)), so near layers rush out of the picture and far ones creep.
const NEAR0 := 0.06  # the farthest layer is this near still (0 would be infinitely far)
const TRAVEL := 0.28  # how far the player runs in each world: the nearest layer grows a third
const NEST := 4.0  # each world waits in the last one's far point, this many times smaller
const REST := 1.04  # every world is drawn this much over the screen, to bob in
const GONE := 3.0  # a layer this many times its size is going past: gone at twice this

# The last world, in seconds after it arrives.
const LEAP_AT := 0.25
const LEAP_FOR := 0.6
const LAND_AT := LEAP_AT + LEAP_FOR
const RISE_AT := 1.0  # the box starts to rise over the horizon
const RISE_FOR := 0.6
const FRAME_FOR := 0.85  # the camera zooming in to frame the box, from RISE_AT
const LOWER_AT := 1.05  # hand and gun drop out of sight
const DIM_AT := [1.45, 1.6]  # the world dims in two steps, the box stays bright
const DIM := [0.35, 0.6]
const LAST := RISE_AT + FRAME_FOR  # the box has settled
const END_SCALE := 1.6  # the horizon's scale then

const LAST_START := DIVE + 7 * SCENE  # when the last of the eight worlds arrives
## When the box has settled where launcher.gd draws it.
const END := LAST_START + LAST

const BONE := Color("f5efe2")
const BEZEL := Color("f2796b")

const SHADER := """
shader_type canvas_item;

// The pictures are drawn at every odd scale as the camera moves. Sampled plainly they
// blur (linear) or crawl (nearest); this keeps each picture pixel a flat square and
// smooths only its edges, about a screen pixel wide.
//
// With `feathered` on, the draw colour is not a tint but settings. Alpha is how much of
// the layer shows. Red is how far in from the edges of the whole picture it fades in
// (in picture heights, 0 for none); green and blue say where in the picture this layer
// starts, as a share of the picture with `extend` added all round. The fades are
// dithered, as the menu's are.
uniform bool feathered = false;
uniform vec2 picture = vec2(960.0, 540.0);
uniform float extend = 48.0;
varying vec4 tint;

const float BAYER[16] = float[16](0.0, 8.0, 2.0, 10.0, 12.0, 4.0, 14.0, 6.0,
		3.0, 11.0, 1.0, 9.0, 15.0, 7.0, 13.0, 5.0);

void vertex() {
	tint = COLOR;
}

void fragment() {
	vec2 size = vec2(textureSize(TEXTURE, 0));
	vec2 texel = UV * size;
	vec2 across = max(fwidth(texel), vec2(0.0001));
	vec2 sharp = floor(texel) + 0.5 + clamp((fract(texel) - 0.5) / across, -0.5, 0.5);
	vec4 colour = textureGrad(TEXTURE, sharp / size, dFdx(UV), dFdy(UV));
	if (feathered) {
		float show = tint.a;
		if (tint.r > 0.0) {
			vec2 start = tint.gb * (picture + 2.0 * extend) - extend;
			vec2 whole = (start + texel) / picture;
			vec2 edge = min(whole, 1.0 - whole) * vec2(picture.x / picture.y, 1.0);
			show *= smoothstep(0.0, tint.r, min(edge.x, edge.y));
		}
		ivec2 cell = ivec2(mod(floor(FRAGCOORD.xy / 2.0), 4.0));
		colour.a *= step((BAYER[cell.y * 4 + cell.x] + 0.5) / 16.0, show);
	} else {
		colour *= tint;
	}
	COLOR = colour;
}
"""

## Where the box ends up, in this control's pixels. launcher.gd sets it.
var logo_rect := Rect2()

var _time := 0.0
# Per world: "layers" (each {"file", "at" (top-left in picture pixels), "near"}),
# "hand" (its top-left), "reach" (how near its far point is, plus NEAR0) and "tint".
var _worlds: Array[Dictionary] = []
var _gun_at := Vector2.ZERO
var _extend := 0.0

var _textures := {}  # file name -> Texture2D, once loaded
var _loaded := {}  # file name -> Image, handed over by the loading thread
var _mutex := Mutex.new()
var _thread := Thread.new()
var _missing := false  # a picture would not load: the run can't play
var _need := 0  # the world on screen now: the loader keeps two ahead of it
var _stop := false  # tells the loader to give up
var _released := 0  # worlds before this one have had their pictures let go

# Worked out once a frame by show_at().
var _place := {}
var _camera := {}
var _view := Transform2D.IDENTITY
var _frame := Rect2()
var _logo := Rect2()  # logo_rect, in the worlds' smaller pixels

var _viewport: SubViewport
var _back: Control  # black, before the first world
var _world: Control  # the layers
var _drift: Control  # what blows past, and the dive's streaks
var _body: Control  # hand and gun
var _shade: Control  # the dimming at the end
var _top: Control  # the box, kept bright above the dimming


## Every sound the run makes, for intro_sound.gd: [seconds, sound, loudness in dB,
## pitch]. A footstep at every footfall (where the bob is lowest) while running, on each
## world's own ground; each world's sound; a rush of air for every dive; then the leap,
## the landing, the box rising and its chime.
static func cues() -> Array:
	var out: Array = [[0.0, "open", -3.0, 1.0]]
	for i in SCENES.size():
		var scene: Dictionary = SCENES[i]
		var arrive := DIVE + i * SCENE
		var last := i == SCENES.size() - 1
		var until := arrive + (LEAP_AT - 0.05 if last else RUN)
		var step := ceili(arrive * STEPS)
		while step / STEPS < until:
			# Never quite the same step twice, and one foot a little heavier.
			var pitch := 0.92 + 0.16 * fposmod(sin(step * 12.9898) * 43758.5453, 1.0)
			out.append([step / STEPS, "step_" + scene.ground, -11.0 - 1.5 * (step % 2), pitch])
			step += 1
		if not last:
			out.append([arrive + scene.sound_at, scene.sound, -4.0, 1.0])
			out.append([arrive + RUN, "dive", -5.0, 1.0])
	out.append_array([
		[LAST_START + LEAP_AT, "leap", -6.0, 1.0],
		[LAST_START + LAND_AT, "land", -3.0, 1.0],
		[LAST_START + RISE_AT, "rumble", -3.0, 1.0],
		[LAST_START + RISE_AT + RISE_FOR - 0.1, "chime", -2.0, 1.0],  # as the ring is thrown off
	])
	return out


## False if the pictures aren't there (art/opening/make.py makes them); the menu then
## plays its plain logo intro.
static func available() -> bool:
	return FileAccess.file_exists(DIR + "cut.json")


func _ready() -> void:
	assert(is_equal_approx(LAST_START, DIVE + (SCENES.size() - 1) * SCENE), "LAST_START counts the worlds")
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	var cut: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(DIR + "cut.json"))
	_extend = cut.extend
	_gun_at = Vector2(cut.gun[0], cut.gun[1])
	var gun_tint := _colour(cut.gun_tint)
	for scene: Dictionary in SCENES:
		var cut_world: Dictionary = cut.worlds[scene.name]
		var far_near := _far_nearness(scene)
		var layers: Array[Dictionary] = []
		for i in cut_world.layers.size():
			var layer: Dictionary = cut_world.layers[i]
			var near := float(layer.near)
			if i == 0:
				# The farthest layer is the backdrop, and the far point is often deeper
				# than most of it: it moves as the far point does, so it never goes past.
				near = minf(near, far_near)
			layers.append({"file": "%s-%d" % [scene.name, i], "back": i == 0,
				"at": Vector2(layer.at[0], layer.at[1]), "near": near})
		# The gun was cut from the dawn castle; it takes on each world's light, gently.
		var tint := _colour(cut_world.tint)
		_worlds.append({
			"layers": layers,
			"hand": Vector2(cut_world.hand[0], cut_world.hand[1]),
			"reach": far_near + NEAR0,
			"tint": Color(
				clampf(1.0 + 0.45 * (tint.r / gun_tint.r - 1.0), 0.6, 1.3),
				clampf(1.0 + 0.45 * (tint.g / gun_tint.g - 1.0), 0.6, 1.3),
				clampf(1.0 + 0.45 * (tint.b / gun_tint.b - 1.0), 0.6, 1.3)),
		})

	# The worlds are drawn small and scaled up: five layers a world, and two worlds at
	# once in a dive, would be a lot of pixels for the Pi at full size.
	var holder := SubViewportContainer.new()
	holder.stretch = true
	holder.stretch_shrink = SHRINK
	holder.set_anchors_preset(Control.PRESET_FULL_RECT)
	holder.mouse_filter = Control.MOUSE_FILTER_IGNORE
	holder.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	add_child(holder)
	_viewport = SubViewport.new()
	_viewport.disable_3d = true
	_viewport.gui_disable_input = true
	holder.add_child(_viewport)

	var shader := Shader.new()
	shader.code = SHADER
	_back = _layer(_viewport, _draw_back, null, false)
	_world = _layer(_viewport, _draw_world, shader, true)
	_drift = _layer(_viewport, _draw_drift, null, false)
	_body = _layer(_viewport, _draw_body, shader, false)
	_shade = _layer(self, _draw_shade, null, false)
	_top = _layer(self, _draw_top, shader, false)

	# Decoding the pictures takes the Pi a while, so it happens as the run plays, a
	# couple of worlds ahead; ready_for() holds the clock if a picture is late.
	var stages: Array = []
	for i in _worlds.size():
		var files: Array[String] = []
		if i == 0:
			files.append_array(["icon", "gun"])
		for layer: Dictionary in _worlds[i].layers:
			files.append(layer.file)
		files.append(SCENES[i].name + "-hand")
		stages.append(files)
	_thread.start(_load.bind(stages))


func _exit_tree() -> void:
	_mutex.lock()
	_stop = true
	_mutex.unlock()
	if _thread.is_started():
		_thread.wait_to_finish()


func _layer(parent: Node, draw: Callable, shader: Shader, feathered: bool) -> Control:
	var layer := Control.new()
	layer.set_anchors_preset(Control.PRESET_FULL_RECT)
	layer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	layer.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	if shader != null:
		var material := ShaderMaterial.new()
		material.shader = shader
		material.set_shader_parameter("feathered", feathered)
		material.set_shader_parameter("picture", PICTURE)
		material.set_shader_parameter("extend", _extend)
		layer.material = material
	layer.draw.connect(draw.bind(layer))
	parent.add_child(layer)
	return layer


func _colour(rgb: Array) -> Color:
	return Color(rgb[0], rgb[1], rgb[2])


## How near a world's far point is, from the small depth map make.py leaves.
func _far_nearness(scene: Dictionary) -> float:
	var depth := Image.load_from_file(ProjectSettings.globalize_path(DIR + scene.name + "-depth.png"))
	if depth == null or depth.is_empty():
		return 0.1
	var at := Vector2i((scene.far as Vector2) * Vector2(depth.get_size()))
	var total := 0.0
	var count := 0
	for y in range(at.y - 1, at.y + 2):
		for x in range(at.x - 1, at.x + 2):
			if x >= 0 and y >= 0 and x < depth.get_width() and y < depth.get_height():
				total += depth.get_pixel(x, y).r
				count += 1
	return total / maxi(count, 1)


# ---------------------------------------------------------------------------- loading

func _load(stages: Array) -> void:
	for i in stages.size():
		while true:  # stay two worlds ahead, no more: decoded pictures take memory
			_mutex.lock()
			var wait := i > _need + 2 and not _stop
			var stop := _stop
			_mutex.unlock()
			if stop:
				return
			if not wait:
				break
			OS.delay_msec(15)
		for file: String in stages[i]:
			var path := "res://art/icon.png" if file == "icon" else DIR + file + ".png"
			var image := Image.load_from_file(ProjectSettings.globalize_path(path))
			if image != null and not image.is_empty() and file != "icon":
				image.generate_mipmaps()
			_mutex.lock()
			if image == null or image.is_empty():
				_missing = true
			else:
				_loaded[file] = image
			_mutex.unlock()


func _texture(file: String) -> Texture2D:
	if not _textures.has(file):
		_mutex.lock()
		var image: Image = _loaded.get(file)
		_loaded.erase(file)
		_mutex.unlock()
		if image == null:
			return null
		_textures[file] = ImageTexture.create_from_image(image)
	return _textures[file]


## True if a picture failed to load. launcher.gd then drops the run for its plain intro,
## rather than wait on black for it.
func broken() -> bool:
	_mutex.lock()
	var missing := _missing
	_mutex.unlock()
	return missing


## True once every picture needed at time `t` has loaded: the world on screen and the
## one it dives into.
func ready_for(t: float) -> bool:
	var index := _index_at(t)
	_mutex.lock()
	_need = maxi(index, 0)
	_mutex.unlock()
	var files: Array[String] = ["icon", "gun"]
	for i in [index, index + 1]:
		if i >= 0 and i < _worlds.size():
			for layer: Dictionary in _worlds[i].layers:
				files.append(layer.file)
			files.append(SCENES[i].name + "-hand")
	for file in files:
		if _texture(file) == null:
			return false
	return true


func show_at(t: float, logo: Rect2) -> void:
	_time = t
	logo_rect = logo
	_logo = Rect2(logo.position / SHRINK, logo.size / SHRINK)
	_frame = _frame_rect()
	_place = _place_at(t)
	_camera = _camera_at(_place)
	_view = _view_for(_place, _camera)
	# Worlds already run through won't be seen again: let their pictures go.
	while _released < _place.index:
		for layer: Dictionary in _worlds[_released].layers:
			_textures.erase(layer.file)
		_textures.erase(SCENES[_released].name + "-hand")
		_released += 1
	queue_redraw()
	for layer in [_back, _world, _drift, _body, _shade, _top]:
		layer.queue_redraw()


func _draw() -> void:
	# Behind the worlds' view too, which has nothing in it for its first frame.
	if _place.is_empty() or _place.index < 0:
		draw_rect(Rect2(Vector2.ZERO, size), Color.BLACK)


# --------------------------------------------------------------------------- the run

func _index_at(t: float) -> int:
	return -1 if t < DIVE else mini(floori((t - DIVE) / SCENE), SCENES.size() - 1)


## Where the run is at time `t`:
##   index   the world on screen (-1 for the black before the first)
##   since   seconds since it arrived
##   dive    how far through the dive into the next world, -1 while running
##   travel  how far into the world the player has gone (see TRAVEL)
##   inset   how big the next world is, waiting in the far point (1 when it has arrived)
##   lens    a zoom on top of all that, for the last world
##   focus   where on screen the far point is: everything grows away from it
func _place_at(t: float) -> Dictionary:
	var index := _index_at(t)
	if index < 0:  # the first world opening out of the black
		var x := t / DIVE
		return {"index": -1, "since": 0.0, "dive": x, "travel": 0.0, "lens": 1.0,
			"inset": _far_scale(x, -1) / NEST, "focus": _rest_focus(0)}
	var since := t - DIVE - index * SCENE
	var place := {"index": index, "since": since, "dive": -1.0, "lens": 1.0, "inset": 0.0,
		"travel": TRAVEL * since / RUN, "focus": _rest_focus(index)}
	if index == SCENES.size() - 1:
		_frame_the_box(place)
	elif since >= RUN:
		var x := (since - RUN) / DIVE
		var far := _far_scale(x, index)
		place.dive = x
		place.travel = (1.0 - 1.0 / far) / _worlds[index].reach
		place.inset = far / NEST
		place.focus = _rest_focus(index).lerp(_rest_focus(index + 1), smoothstep(0.0, 1.0, x))
	return place


## How much world `index`'s far point has grown, `x` of the way through the dive out of
## it: from where running left it to NEST, when the world waiting there has arrived. It
## starts at the pace running had it growing and ends at the pace running will have the
## next one's growing, so the run and the dive are one movement.
func _far_scale(x: float, index: int) -> float:
	var pace := TRAVEL / RUN * DIVE  # distance run in a dive's time
	var end_pace: float = _worlds[index + 1].reach * pace
	var from := log(1.25)
	var start_pace := end_pace
	if index >= 0:
		var reach: float = _worlds[index].reach
		from = -log(1.0 - TRAVEL * reach)
		start_pace = reach * exp(from) * pace
	var span := log(NEST) - from
	var a := start_pace / span
	var b := end_pace / span
	var curve := (x * x * x - 2.0 * x * x + x) * a + (3.0 * x * x - 2.0 * x * x * x) + (x * x * x - x * x) * b
	return exp(from + span * curve)


## The last world: run, leap the fissure, land, then zoom in on the box as it rises,
## ending with it exactly on logo_rect.
func _frame_the_box(place: Dictionary) -> void:
	var since: float = place.since
	var leap := smoothstep(LEAP_AT, LAND_AT, since)
	# Through the air the player carries on a little further than running would.
	place.travel = TRAVEL * (minf(since, LAND_AT) + 0.4 * LEAP_FOR * leap) / RUN
	var turn := smoothstep(RISE_AT, RISE_AT + FRAME_FOR, since)
	if turn > 0.0 and _logo.size.x > 0.0:
		var far := _grows(_worlds[place.index].reach, place.travel)
		place.lens = lerpf(1.0, END_SCALE / (REST * far), turn)
		var foot := Vector2(_logo.get_center().x, _logo.end.y)
		place.focus = (place.focus as Vector2).lerp(foot, turn)


## How much a layer of `reach` (nearness + NEAR0) has grown with the player `travel`
## into its world. Past the camera it is huge.
func _grows(reach: float, travel: float) -> float:
	var left := 1.0 - travel * reach
	return 1.0 / left if left > 1.0 / (4.0 * GONE) else 4.0 * GONE


## Where a world's far point sits on screen when the world is at rest.
func _rest_focus(index: int) -> Vector2:
	return _frame.position + (SCENES[index].far as Vector2) * _frame.size


## Where a picture sits at scale 1: covering the screen, centred.
func _frame_rect() -> Rect2:
	var space := Vector2(_viewport.size)
	var cover := Vector2(space.x, space.x * 9.0 / 16.0)
	if cover.y < space.y:
		cover = Vector2(space.y * 16.0 / 9.0, space.y)
	return Rect2((space - cover) / 2.0, cover)


## How the player moves the camera: "move" is where it goes (the nearest layers shift by
## all of it, far ones hardly at all), "shake" and "tilt" turn it (everything shifts
## alike). Running bobs it at every footfall; each world adds its own move.
func _camera_at(place: Dictionary) -> Dictionary:
	var px := _frame.size.y / 1080.0
	var step := PI * STEPS * _time
	var bob := 1.0
	var move := Vector2.ZERO
	var shake := Vector2.ZERO
	var tilt := 0.0
	var index: int = place.index
	if index < 0:
		bob = place.dive
	elif place.dive < 0.0:
		var since: float = place.since
		var bump := sin(PI * clampf(since / RUN, 0.0, 1.0))
		match SCENES[index].move:
			"duck":  # down: near things rise past
				move.y -= 120.0 * px * bump
			"sprint":
				bob = 1.4
			"vault":  # up and over: near things drop away below
				move.y += 120.0 * px * bump
				tilt -= 0.03 * bump
			"push":
				move.x += 40.0 * px * bump
				tilt += 0.035 * bump
			"squeeze":
				move.x += 100.0 * px * bump
				tilt -= 0.06 * bump
			"leap":
				var leap := clampf((since - LEAP_AT) / LEAP_FOR, 0.0, 1.0)
				move.y += 170.0 * px * sin(PI * leap)
				bob = 1.0 - smoothstep(LEAP_AT - 0.1, LEAP_AT, since)
				var landed := since - LAND_AT
				if landed > 0.0:  # the landing: down hard, then back up
					var k := landed / 0.06
					move.y -= 60.0 * px * k * exp(1.0 - k)
				var rising := clampf((since - RISE_AT) / RISE_FOR, 0.0, 1.0)
				if rising > 0.0 and rising < 1.0:  # the ground shakes as the box comes up
					shake += Vector2(sin(_time * 71.0), sin(_time * 93.0)) * 5.0 * px * (1.0 - rising)
	move += Vector2(12.0 * sin(step), 34.0 * (absf(sin(step)) - 0.5)) * px * bob
	shake += Vector2(3.0 * sin(step), 8.0 * (absf(sin(step)) - 0.5)) * px * bob
	tilt += 0.008 * sin(step) * bob
	return {"move": move, "shake": shake, "tilt": tilt}


## Layer `layer` of world `world`: [its rect on screen before the camera turns, how much
## it has grown]. The world on screen grows layer by layer; the one waiting in its far
## point grows as one. A layer with no file stands for the whole picture at that
## distance.
func _layer_rect(world: int, layer: Dictionary) -> Array:
	var reach: float = layer.near + NEAR0
	var grown: float = _place.inset
	if world == _place.index:
		grown = _grows(reach, _place.travel)
	var lens: float = _place.lens
	var scale := REST * lens * grown
	var shift: Vector2 = _camera.move * reach / (1.0 + NEAR0) * grown * lens
	var far: Vector2 = SCENES[world].far
	var texture: Texture2D = null if layer.file.is_empty() else _texture(layer.file)
	var size_in_picture := texture.get_size() if texture != null else PICTURE
	var at: Vector2 = layer.at
	var position: Vector2 = _place.focus + scale * (at / PICTURE - far) * _frame.size + shift
	return [Rect2(position, scale * size_in_picture / PICTURE * _frame.size), grown]


## The zoom about the middle of the screen that keeps picture `rect` covering it once
## the camera shakes and tilts.
func _cover(rect: Rect2, shake: Vector2, tilt: float) -> float:
	var space := Vector2(_viewport.size)
	var centre := space / 2.0
	var zoom := 1.0
	for corner: Vector2 in [Vector2.ZERO, Vector2(space.x, 0.0), Vector2(0.0, space.y), space]:
		var u := (corner - centre - shake).rotated(-tilt)
		var room := Vector2(
			centre.x - rect.position.x if u.x < 0.0 else rect.end.x - centre.x,
			centre.y - rect.position.y if u.y < 0.0 else rect.end.y - centre.y)
		zoom = maxf(zoom, maxf(absf(u.x) / maxf(room.x, 1.0), absf(u.y) / maxf(room.y, 1.0)))
	return zoom


## The camera's turn, as a transform for everything in the world.
func _view_for(place: Dictionary, camera: Dictionary) -> Transform2D:
	var zoom := 1.0
	var index: int = place.index
	if index >= 0:  # the farthest layer is the backdrop: the picture in it must cover the screen
		var back := {"file": "", "at": Vector2.ZERO, "near": _worlds[index].layers[0].near}
		zoom = _cover(_layer_rect(index, back)[0], camera.shake, camera.tilt)
	var centre := Vector2(_viewport.size) / 2.0
	return Transform2D(camera.tilt, Vector2(zoom, zoom), 0.0, centre + camera.shake) \
		* Transform2D(0.0, -centre)


# --------------------------------------------------------------------------- drawing

func _draw_back(layer: Control) -> void:
	if _place.is_empty() or _place.index < 0:  # the black the first world opens out of
		layer.draw_rect(Rect2(Vector2.ZERO, Vector2(_viewport.size)), Color.BLACK)


## The world's layers, farthest first. In a dive the next world goes in among them: in
## front of what is beyond the far point, behind what is nearer, so it is seen through
## the doorway as the near layers fly past.
func _draw_world(layer: Control) -> void:
	if _place.is_empty():  # not shown yet
		return
	layer.draw_set_transform_matrix(_view)
	var index: int = _place.index
	var x: float = _place.dive
	var through := 2.0  # layers nearer than this are drawn over the next world
	if index >= 0:
		through = _worlds[index].reach - NEAR0 + 0.05
		for world_layer: Dictionary in _worlds[index].layers:
			if world_layer.near <= through:
				_draw_layer(layer, index, world_layer, 0.0, 1.0)
	if x >= 0.0:
		var fade := smoothstep(0.0, 0.35, x)
		var feather := 0.22 * (1.0 - smoothstep(0.55, 0.95, x))
		for world_layer: Dictionary in _worlds[index + 1].layers:
			_draw_layer(layer, index + 1, world_layer, feather, fade)
	if index >= 0:
		for world_layer: Dictionary in _worlds[index].layers:
			if world_layer.near > through:
				_draw_layer(layer, index, world_layer, 0.0, 1.0)


func _draw_layer(canvas: Control, world: int, layer: Dictionary, feather: float, show: float) -> void:
	var texture := _texture(layer.file)
	if texture == null:
		return
	var placed := _layer_rect(world, layer)
	if not layer.back:
		show *= 1.0 - smoothstep(GONE, 2.0 * GONE, placed[1])  # going past the camera
	if show <= 0.01:
		return
	var at: Vector2 = layer.at
	var start := (at + Vector2(_extend, _extend)) / (PICTURE + Vector2(2.0, 2.0) * _extend)
	canvas.draw_texture_rect(texture, placed[0], false, Color(feather, start.x, start.y, show))


func _draw_drift(layer: Control) -> void:
	if _place.is_empty():  # not shown yet
		return
	layer.draw_set_transform_matrix(_view)
	var index: int = _place.index
	var x: float = _place.dive
	if index >= 0:
		var fade := 1.0 - smoothstep(0.0, 0.5, maxf(x, 0.0))
		_draw_drifting(layer, index, _place.since, fade)
	if x > 0.0:  # streaks rushing out of the far point
		var strength := sin(PI * x)
		var focus: Vector2 = _place.focus
		var reach := _frame.size.length() * 0.6
		for i in 26:
			var dir := Vector2.from_angle(TAU * _rand(i, 1))
			var out := fposmod(_rand(i, 2) + x * 1.7, 1.0)
			var from := focus + dir * reach * (0.12 + 0.88 * out * out)
			var length := reach * (0.05 + 0.2 * strength) * (0.4 + out)
			layer.draw_line(from, from + dir * length,
				Color(BONE, 0.6 * strength * (1.0 - out)), maxf(1.5, _frame.size.y / 240.0))


## What blows past in world `index`, drawn at its own distance so it moves with it.
func _draw_drifting(layer: Control, index: int, since: float, fade: float) -> void:
	if fade <= 0.0:
		return
	# colour, how many, the area they stay in (fraction of the picture), how they move
	# (pictures a second), size (picture pixels), long side (for streaks), nearness
	var spec: Array = {
		"debris": [Color("3a2c26"), 14, Rect2(0.12, 0.0, 0.7, 0.5), Vector2(0.02, 0.55), 4.0, 4.0, 0.75],
		"sand": [Color(0.95, 0.82, 0.55, 0.75), 46, Rect2(0.0, 0.05, 1.0, 0.85), Vector2(-1.5, 0.08), 3.0, 34.0, 0.6],
		"motes": [Color(1.0, 0.92, 0.62, 0.85), 26, Rect2(0.42, 0.12, 0.45, 0.55), Vector2(0.02, -0.05), 2.0, 2.0, 0.35],
		"leaves": [Color("a6d94a"), 9, Rect2(0.0, 0.0, 1.0, 0.85), Vector2(-0.12, 0.4), 9.0, 9.0, 0.8],
		"fall": [Color("c9773a"), 9, Rect2(0.0, 0.0, 1.0, 0.9), Vector2(0.14, 0.32), 9.0, 9.0, 0.7],
		"dust": [Color(0.82, 0.76, 1.0, 0.7), 22, Rect2(0.55, 0.22, 0.3, 0.55), Vector2(0.015, 0.03), 2.0, 2.0, 0.35],
		"sparks": [Color("ffb347"), 18, Rect2(0.34, 0.0, 0.14, 0.4), Vector2(0.12, 0.95), 3.0, 9.0, 0.9],
		"rocks": [Color("4c3d63"), 10, Rect2(0.22, 0.66, 0.5, 0.34), Vector2(0.0, 0.6), 6.0, 6.0, 0.7],
	}[SCENES[index].drift]
	var rect: Rect2 = _layer_rect(index, {"file": "", "at": Vector2.ZERO, "near": spec[6]})[0]
	var px := rect.size.x / PICTURE.x  # screen pixels per picture pixel at that distance
	var colour: Color = spec[0]
	var area: Rect2 = spec[2]
	var move: Vector2 = spec[3]
	var long: float = spec[5]
	colour.a *= fade
	var leaf: bool = SCENES[index].drift in ["leaves", "fall"]
	for i in spec[1]:
		var p := Vector2(_rand(i, 3), _rand(i, 4)) + move * (since + _rand(i, 5)) / area.size
		if leaf:  # leaves see-saw as they fall
			p.x += 0.04 * sin(since * 7.0 + TAU * _rand(i, 6)) / area.size.x
		p = area.position + Vector2(fposmod(p.x, 1.0), fposmod(p.y, 1.0)) * area.size
		var at := rect.position + p * rect.size
		var dot := Vector2(long, spec[4]) if absf(move.x) > absf(move.y) else Vector2(spec[4], long)
		dot *= px * (0.6 + 0.8 * _rand(i, 6))
		if leaf:  # a dark-edged leaf, wider than tall, turning as it falls
			var turn := absf(sin(since * 7.0 + TAU * _rand(i, 6)))
			dot = Vector2(dot.x * 1.6 * (0.4 + 0.6 * turn), dot.y)
			layer.draw_rect(Rect2(at - dot / 2.0 - Vector2(px, px), dot + Vector2(2.0, 2.0) * px),
				Color(colour.darkened(0.6), colour.a))
		layer.draw_rect(Rect2(at - dot / 2.0, dot), colour)


## Hand and gun stay with the player while the world goes past behind them.
func _draw_body(layer: Control) -> void:
	if _place.is_empty():  # not shown yet
		return
	var px := _frame.size.y / 1080.0
	var step := PI * STEPS * _time
	var index: int = _place.index
	var x: float = _place.dive
	var since: float = _place.since
	var bob := Vector2(-12.0 * sin(step), 16.0 * (absf(sin(step)) - 0.5)) * px
	var hand_bob := Vector2(-10.0 * sin(step + 0.5), 14.0 * (absf(sin(step + 0.5)) - 0.5)) * px

	# The old hand drops away as the dive starts, the new one comes up as it ends.
	if index >= 0:
		var drop := Vector2(-0.12 * _frame.size.x, 0.8 * _frame.size.y) * _ease_in(clampf(x / 0.5, 0.0, 1.0))
		if index == SCENES.size() - 1:
			drop = Vector2(0.0, 0.8 * _frame.size.y) * _ease_in(clampf((since - LOWER_AT) / 0.3, 0.0, 1.0))
		_draw_hand(layer, index, hand_bob + _hand_move(index) + drop)
	if x >= 0.0:
		var rise := 1.0 - _ease_out(clampf((x - 0.4) / 0.6, 0.0, 1.0))
		_draw_hand(layer, index + 1, hand_bob + Vector2(-0.08 * _frame.size.x, 0.8 * _frame.size.y) * rise)

	# The gun: the same in every world, lit by it.
	var gun := _texture("gun")
	if gun == null:
		return
	var tint: Color = _worlds[maxi(index, 0)].tint
	if x >= 0.0:
		tint = tint.lerp(_worlds[index + 1].tint, x) if index >= 0 else _worlds[0].tint
	var shift := bob
	if index < 0:  # raised as the first world opens
		shift.y += 0.5 * _frame.size.y * (1.0 - _ease_out(x))
	elif x >= 0.0:  # dips through the dive
		shift.y += 30.0 * px * sin(PI * x)
	if index == SCENES.size() - 1:
		var landed := since - LAND_AT
		if landed > 0.0:
			var k := landed / 0.07
			shift.y += 30.0 * px * k * exp(1.0 - k)
		shift.y += 0.6 * _frame.size.y * _ease_in(clampf((since - LOWER_AT - 0.05) / 0.3, 0.0, 1.0))
	var scale := _frame.size.x / PICTURE.x
	layer.draw_texture_rect(gun, Rect2(_frame.position + _gun_at * scale + shift, gun.get_size() * scale),
		false, tint)


func _draw_hand(layer: Control, index: int, shift: Vector2) -> void:
	var hand := _texture(SCENES[index].name + "-hand")
	if hand != null:
		var scale := _frame.size.x / PICTURE.x
		var at: Vector2 = _worlds[index].hand
		layer.draw_texture_rect(hand, Rect2(_frame.position + at * scale + shift, hand.get_size() * scale), false)


## How the hand moves for what the player does in world `index`.
func _hand_move(index: int) -> Vector2:
	if _place.dive >= 0.0:
		return Vector2.ZERO
	var px := _frame.size.y / 1080.0
	var since: float = _place.since
	var bump := sin(PI * clampf(since / RUN, 0.0, 1.0))
	match SCENES[index].move:
		"duck":
			return Vector2(10.0, -30.0) * px * bump
		"sprint":  # shielding the face from the sand
			return Vector2(sin(_time * 31.0), cos(_time * 27.0)) * 4.0 * px
		"vault":  # pressing down on what is being vaulted
			return Vector2(20.0, 50.0) * px * bump
		"reach":
			return Vector2(60.0, -40.0) * px * bump
		"push":
			return Vector2(70.0, -16.0) * px * bump
		"squeeze":
			return Vector2(30.0, 0.0) * px * bump
		"leap":
			var leap := clampf((since - LEAP_AT) / LEAP_FOR, 0.0, 1.0)
			return Vector2(60.0, -50.0) * px * sin(PI * leap)
	return Vector2.ZERO


func _draw_shade(layer: Control) -> void:
	if _place.is_empty():  # not shown yet
		return
	var since := _time - LAST_START
	var dark := 0.0
	for i in DIM_AT.size():
		if since >= DIM_AT[i]:
			dark = DIM[i]
	if dark > 0.0:
		layer.draw_rect(Rect2(Vector2.ZERO, size), Color(0, 0, 0, dark))


## The box rising over the last world's horizon, which stays bright as the world dims.
## Drawn at the screen's full size, so it lands on exactly the pixels the intro uses.
func _draw_top(layer: Control) -> void:
	if _place.is_empty():  # not shown yet
		return
	var since := _time - LAST_START
	var icon := _texture("icon")
	if since < RISE_AT or _time >= END or icon == null or _logo.size.x <= 0.0:
		return
	layer.draw_set_transform_matrix(_view.scaled(Vector2(SHRINK, SHRINK)))
	var index: int = _place.index
	# It stands on the horizon, so it grows and shifts as the horizon does, and is
	# whatever size makes it exactly logo_rect when the camera stops.
	var horizon := {"file": "", "at": Vector2.ZERO, "near": _worlds[index].reach - NEAR0}
	var placed := _layer_rect(index, horizon)
	var far: Vector2 = SCENES[index].far
	var foot: Vector2 = (placed[0] as Rect2).position + far * (placed[0] as Rect2).size
	var box := _logo.size * (REST * (_place.lens as float) * (placed[1] as float)) / END_SCALE
	var px := _frame.size.y / 1080.0
	var up := _ease_out(clampf((since - RISE_AT) / RISE_FOR, 0.0, 1.0))
	if up > 0.0:  # only what is above the horizon
		var shown := Rect2(foot.x - box.x / 2.0, foot.y - box.y * up, box.x, box.y * up)
		var texture_size := icon.get_size()
		layer.draw_texture_rect_region(icon, shown,
			Rect2(0.0, 0.0, texture_size.x, texture_size.y * up))

	# Dust thrown up along the horizon while it rises.
	var rising := clampf((since - RISE_AT) / (RISE_FOR + 0.2), 0.0, 1.0)
	if rising < 1.0:
		for i in 14:
			var side := -1.0 if i % 2 == 0 else 1.0
			var out := rising * (0.4 + 0.6 * _rand(i, 7))
			var at := foot + Vector2(side * (box.x * 0.35 + out * box.x * 0.9),
				-out * box.y * 0.25 * _rand(i, 8))
			var puff := (8.0 + 10.0 * _rand(i, 9)) * px * (1.0 + out)
			layer.draw_rect(Rect2(at - Vector2(puff, puff) / 2.0, Vector2(puff, puff)),
				Color(0.78, 0.7, 0.9, 0.7 * (1.0 - rising)))

	# A ring thrown off as it settles, in three hard steps.
	var ring := (since - RISE_AT - RISE_FOR + 0.1) / 0.3
	if ring >= 0.0 and ring < 1.0:
		var grow := (12.0 + 60.0 * ring) * px
		var edge := Rect2(foot - Vector2(box.x / 2.0, box.y), box).grow(grow)
		var thick := maxf(1.5, 6.0 * px)
		var colour := Color(BEZEL, 1.0 - floorf(ring * 3.0) / 3.0)
		layer.draw_rect(Rect2(edge.position, Vector2(edge.size.x, thick)), colour)
		layer.draw_rect(Rect2(edge.position.x, edge.end.y - thick, edge.size.x, thick), colour)
		layer.draw_rect(Rect2(edge.position, Vector2(thick, edge.size.y)), colour)
		layer.draw_rect(Rect2(edge.end.x - thick, edge.position.y, thick, edge.size.y), colour)


# --------------------------------------------------------------------------- helpers

func _rand(i: int, salt: int) -> float:
	return fposmod(sin(float(i) * 12.9898 + float(salt) * 78.233) * 43758.5453, 1.0)


func _ease_in(x: float) -> float:
	return x * x


func _ease_out(x: float) -> float:
	return 1.0 - (1.0 - x) * (1.0 - x) * (1.0 - x)
