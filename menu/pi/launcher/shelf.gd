extends Node3D
## The games list's shelf: one row of cartridges in 3D, each carrying its game's cover.
##
## The chosen game stands at the front, turning to show itself. The others run back
## along a floor to either side. Moving along the row slides every cartridge one place
## and turns it once round. A game that starts tumbles up and drops into the deck for
## its kind of cartridge (cartridges.gd).
##
## launcher.gd owns the list: which games, their order, which is chosen, what each is
## shown on. This draws it, and holds nothing a player set. It draws in the menu's
## main view, under the words: at z = 0 one unit here is one of the menu's grid
## squares, with the origin at the middle of the screen and y up.
##
## What it costs the Pi is in the README (Known limits). On this Pi a pixel costs about
## the same whatever is drawn in it, so the rules are about how many are drawn: nothing
## fills the screen (the background is the colour the screen is cleared to), no piece
## is see-through, and what is in front is drawn first (_init). No light is computed
## for a pixel either: a face's tone is worked out at its corners.

const Cartridges := preload("res://cartridges.gd")
const Sculpt := preload("res://sculpt.gd")

const FOV := 40.0
## How far back the eye is: 180 / tan(FOV / 2), so the screen's height is 360 at z = 0.
const EYE := 494.55
const ROW_Y := 54.0  # the tallest cartridge's middle, over the eye's level
const TALLEST := 180.0  # every design stands on the line that one's foot is on
const FLOOR_Y := -46.0
const FRONT_Z := 50.0  # the chosen cartridge stands this far forward
const STEP_X1 := 225.0  # from the chosen one to the next
const STEP_X := 185.0  # and from each to the one after
const STEP_Z1 := 240.0
const STEP_Z := 150.0
const FACE_IN := 0.22  # the others turn this far towards the middle, in radians
const REACH := 4.7  # places either side that are drawn
## The steps are made for cartridges up to this wide. A row with a wider one in it (a
## video tape) is spread out by as much as that one is wider.
const WIDEST := 176.0
## With this many games the row is a ring: the last is to the left of the first.
const RING_FROM := 7
const STIFF := 170.0  # the spring that brings the row to the chosen game
const DAMP := 22.0
## The chosen cartridge sways slowly across its front, then turns once round, fast.
const SHOW_SWAY := 0.4
const SHOW_SLOW := 5.2
const SHOW_FAST := 1.3
const STILL_YAW := 0.42  # how it stands where nothing moves (the Theme screen's copy)
const SWAP_FOR := 0.45  # seconds a cartridge takes to become another design
const ARRIVE_FOR := 0.5  # seconds a cartridge takes to drop onto the shelf
## A game starting: the cartridge tumbles up to DECK_Y + LIFT, hangs, drops into the
## deck and is pressed home. The deck's top is at DECK_Y.
const LAUNCH_FOR := 1.05
const LAUNCH_UP := 0.38
const LAUNCH_DROP := 0.5
const LAUNCH_HOME := 0.8
const DECK_Y := -100.0
const LIFT := 48.0
const SQUARES := 34

## Plastic: a face's own colour, in one of five tones by how it faces the light, and
## darker down the row. Worked out at the corners; a pixel only copies it. An unshaded
## material in this renderer writes its colour as it is given (no change to or from
## linear light), so a colour here is the colour on the screen, as in the menu's 2D.
const PLASTIC := """
shader_type spatial;
render_mode unshaded;
uniform vec3 light = vec3(-0.45, 0.62, 0.64);
uniform float dim = 1.0;
uniform float far_tone = 0.6;
uniform float shadow = 0.58;
varying vec3 tone;
void vertex() {
	vec3 n = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	float lit = floor((dot(n, normalize(light)) * 0.5 + 0.5) * 4.0 + 0.5) / 4.0;
	float away = floor(clamp(-MODEL_MATRIX[3].z / 560.0, 0.0, 1.0) * 4.0 + 0.5) / 4.0;
	tone = COLOR.rgb * mix(shadow, 1.0, lit) * mix(1.0, far_tone, away) * dim;
}
void fragment() {
	ALBEDO = tone;
}
"""
## A label: the cover, in the plastic's tones but less of them, so it stays readable
## as it turns.
const LABEL := """
shader_type spatial;
render_mode unshaded;
uniform sampler2D art : source_color, filter_linear_mipmap;
uniform vec3 light = vec3(-0.45, 0.62, 0.64);
uniform float dim = 1.0;
uniform float far_tone = 0.6;
varying float tone;
void vertex() {
	vec3 n = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	float lit = floor((dot(n, normalize(light)) * 0.5 + 0.5) * 4.0 + 0.5) / 4.0;
	float away = floor(clamp(-MODEL_MATRIX[3].z / 560.0, 0.0, 1.0) * 4.0 + 0.5) / 4.0;
	tone = mix(0.74, 1.0, lit) * mix(1.0, far_tone, away) * dim;
}
void fragment() {
	ALBEDO = texture(art, UV).rgb * tone;
}
"""
## The floor, the shadows and the squares behind: a colour, as it is.
const FLAT := """
shader_type spatial;
render_mode unshaded;
varying vec3 tone;
void vertex() {
	tone = COLOR.rgb;
}
void fragment() {
	ALBEDO = tone;
}
"""


class Cart:
	var id := ""
	var node: Node3D
	var body: MeshInstance3D
	var label: MeshInstance3D
	var star: MeshInstance3D
	var shadow: MeshInstance3D
	var material: ShaderMaterial  # the label's, with this game's cover
	var design := ""
	var parts := {}
	var index := -1  # its place in the row, -1 while it is not on the shelf
	var slot := 0.0  # where it is drawn, easing to index
	var shown := 0.0  # 0 off the shelf, 1 on it
	var favourite := false
	var star_size := 0.0
	var dim := false
	var swap := -1.0  # 0 to 1 while it turns into swap_to
	var swap_to := ""
	var phase := 0.0
	var shades := PackedFloat32Array()  # its cover's brightness, 64 x 36, for the squares
	var yaw := 0.0


## Nothing moves by itself while this is set: the system menu is over the list.
var paused := false
## Set for a shelf that is a picture: the chosen cartridge stands turned, and stays.
var still := false

var _kit := Cartridges.new()
var _camera: Camera3D
var _rig: Node3D
var _floor: MeshInstance3D
var _pad: MeshInstance3D
var _squares: MultiMeshInstance3D
var _square_at: Array[Vector3] = []
var _square_size := PackedFloat32Array()
var _deck: Node3D
var _deck_body: MeshInstance3D
var _deck_lamp: MeshInstance3D
var _plastic: ShaderMaterial
var _plastic_dim: ShaderMaterial
var _flat: ShaderMaterial
var _label_shader: Shader
var _blank: ImageTexture
var _shadow_mesh: ArrayMesh
var _star_mesh: ArrayMesh
var _carts := {}  # id -> Cart
var _order: Array[String] = []
var _colours := {}
var _scroll := 0.0
var _speed := 0.0
var _spread := 1.0  # how much wider than made the row's steps are now, easing to _spread_to
var _spread_to := 1.0
var _target := 0  # the chosen game's place; in a ring it counts on past the ends
var _time := 0.0
var _settled := 0.0  # seconds the row has been at rest
var _show := 0.0  # the chosen cartridge's own turn, in radians
var _arrive := -1.0  # seconds since the cartridges began to drop in, -1 once they have
var _launch := -1.0  # seconds since a game began to start
var _launching := ""
var _launch_from := Transform3D.IDENTITY
var _tinted := ""


func _init() -> void:
	_camera = Camera3D.new()
	_camera.fov = FOV
	_camera.near = 20.0
	_camera.far = 4000.0
	_camera.position = Vector3(0, 0, EYE)
	add_child(_camera)
	_rig = Node3D.new()
	add_child(_rig)

	# What is drawn first hides what is drawn after it, and a hidden pixel costs
	# nothing: so the labels first (they keep the 0 a material starts with), then the
	# plastic, most of whose front is under a label, then the floor and the squares
	# behind everything. Godot would otherwise order them by shader. Measured on the
	# Pi: 1.4 ms a frame less than the other way round.
	_plastic = _material(PLASTIC)
	_plastic.render_priority = 1
	_plastic_dim = _material(PLASTIC)
	_plastic_dim.render_priority = 1
	_plastic_dim.set_shader_parameter("dim", 0.4)
	_flat = _material(FLAT)
	_flat.render_priority = 2
	_label_shader = Shader.new()
	_label_shader.code = LABEL
	var blank := Image.create(4, 4, false, Image.FORMAT_RGBA8)
	blank.fill(Color("2c2d31"))
	_blank = ImageTexture.create_from_image(blank)

	_floor = _piece(null, _flat)
	_pad = _piece(null, _flat)
	_squares = MultiMeshInstance3D.new()
	_squares.material_override = _flat
	_squares.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_squares.multimesh = MultiMesh.new()
	_squares.multimesh.transform_format = MultiMesh.TRANSFORM_3D
	_squares.multimesh.use_colors = true
	var square := Sculpt.new()
	square.quad(Vector3(-0.5, -0.5, 0), Vector3(0.5, -0.5, 0), Vector3(0.5, 0.5, 0), Vector3(-0.5, 0.5, 0), Color.WHITE)
	_squares.multimesh.mesh = square.mesh()
	_squares.multimesh.instance_count = SQUARES
	# Where each square floats, the same every time: behind the row, most of them above
	# the floor's far edge.
	var random := RandomNumberGenerator.new()
	random.seed = 20261124
	for i in SQUARES:
		_square_at.append(Vector3(random.randf_range(-1.0, 1.0), random.randf_range(-70.0, 330.0),
			random.randf_range(-1500.0, -620.0)))
		_square_size.append(snappedf(random.randf_range(34.0, 130.0), 12.0))
	_rig.add_child(_squares)

	_deck = Node3D.new()
	_deck.visible = false
	_rig.add_child(_deck)
	_deck_body = _piece(null, _plastic, _deck)
	_deck_lamp = _piece(null, _flat, _deck)


func _notification(what: int) -> void:
	if what == NOTIFICATION_ENTER_TREE:
		get_viewport().size_changed.connect(_fit)
		_fit()
	elif what == NOTIFICATION_EXIT_TREE:
		get_viewport().size_changed.disconnect(_fit)


## The menu's layout is a 16:9 picture in the middle of a screen of any shape: a wider
## screen shows more to its sides, a taller one more above and below. The eye does the
## same, so the shelf stays under the words.
func _fit() -> void:
	var size := get_viewport().get_visible_rect().size
	if size.y <= 0.0:
		return
	if size.x / size.y >= 16.0 / 9.0:
		_camera.keep_aspect = Camera3D.KEEP_HEIGHT
		_camera.fov = FOV
	else:
		_camera.keep_aspect = Camera3D.KEEP_WIDTH
		_camera.fov = rad_to_deg(2.0 * atan(320.0 / EYE))


## The theme's colours (theme.gd's ten): the floor, the squares, the stars and the deck
## are made in them. The cartridges keep their own.
func set_colours(colours: Dictionary) -> void:
	_colours = colours
	var shell: Color = colours.shell
	var bezel: Color = colours.bezel
	var far: Color = colours["field-dark"]

	# The floor: bands that step towards the background's dark as they run back, an
	# accent line along its front and its far edge, and a face under the front.
	var ground := Sculpt.new()
	var edges := [120.0, -60.0, -260.0, -500.0, -780.0, -1100.0]
	const HALF := 2400.0
	for i in edges.size() - 1:
		var near_z: float = edges[i]
		var far_z: float = edges[i + 1]
		ground.quad(Vector3(-HALF, FLOOR_Y, near_z), Vector3(HALF, FLOOR_Y, near_z),
			Vector3(HALF, FLOOR_Y, far_z), Vector3(-HALF, FLOOR_Y, far_z), shell.lerp(far, i * 0.14))
	var front: float = edges[0]
	var back: float = edges[edges.size() - 1]
	ground.quad(Vector3(-HALF, FLOOR_Y - 3.0, front), Vector3(HALF, FLOOR_Y - 3.0, front),
		Vector3(HALF, FLOOR_Y, front), Vector3(-HALF, FLOOR_Y, front), bezel)
	ground.quad(Vector3(-HALF, FLOOR_Y - 9.0, front), Vector3(HALF, FLOOR_Y - 9.0, front),
		Vector3(HALF, FLOOR_Y - 3.0, front), Vector3(-HALF, FLOOR_Y - 3.0, front), shell.darkened(0.35))
	ground.quad(Vector3(-HALF, FLOOR_Y, back), Vector3(HALF, FLOOR_Y, back),
		Vector3(HALF, FLOOR_Y + 5.0, back), Vector3(-HALF, FLOOR_Y + 5.0, back), bezel)
	_floor.mesh = ground.mesh()

	# Under the chosen cartridge: a frame on the floor, in the accent.
	var pad := Sculpt.new()
	const PAD := Vector2(190.0, 50.0)
	const LINE := 3.0
	for side: float in [-1.0, 1.0]:
		pad.box(Vector3(0, 0, side * (PAD.y - LINE) / 2.0), Vector3(PAD.x, 0.4, LINE), bezel)
		pad.box(Vector3(side * (PAD.x - LINE) / 2.0, 0, 0), Vector3(LINE, 0.4, PAD.y - LINE * 2.0), bezel)
	_pad.mesh = pad.mesh()
	_pad.position = Vector3(0, FLOOR_Y + 0.3, FRONT_Z)

	var shadow := Sculpt.new()
	shadow.quad(Vector3(-0.5, 0, 0.5), Vector3(0.5, 0, 0.5), Vector3(0.5, 0, -0.5), Vector3(-0.5, 0, -0.5),
		shell.darkened(0.55))
	_shadow_mesh = shadow.mesh()
	_star_mesh = Cartridges.star(bezel)
	for cart: Cart in _carts.values():
		cart.shadow.mesh = _shadow_mesh
		cart.star.mesh = _star_mesh
	_tinted = ""
	_tint_squares()
	if _deck.visible:
		_build_deck(_carts[_launching].design)


## The TV's margin: everything shrinks about the middle of the screen, as the words do.
func set_margin(by: float) -> void:
	_rig.scale = Vector3.ONE * by


## The games there are: [{id, design, favourite, dim}]. Cartridges are made for the
## new ones and dropped for those that have gone. None is on the shelf until set_order.
func set_games(games: Array) -> void:
	var seen := {}
	for game: Dictionary in games:
		seen[game.id] = true
		if not _carts.has(game.id):
			_add(game.id, game.design)
		var cart: Cart = _carts[game.id]
		set_favourite(game.id, game.favourite)
		cart.star_size = 1.0 if cart.favourite else 0.0
		set_dim(game.id, game.dim)
	for id: String in _carts.keys():
		if not seen.has(id):
			var cart: Cart = _carts[id]
			cart.node.queue_free()
			cart.shadow.queue_free()
			_carts.erase(id)


## A game's cover, and its brightness (64 x 36, for the squares behind the row).
func set_cover(id: String, cover: Texture2D, shades := PackedFloat32Array()) -> void:
	if not _carts.has(id):
		return
	var cart: Cart = _carts[id]
	cart.material.set_shader_parameter("art", cover if cover != null else _blank)
	cart.shades = shades
	if id == chosen():
		_tinted = ""
		_tint_squares()


## The design a game is shown on. `turning`: it turns once round and comes back as the
## new one.
func set_design(id: String, design: String, turning := true) -> void:
	if not _carts.has(id):
		return
	var cart: Cart = _carts[id]
	if turning and not still and cart.shown > 0.5:
		cart.swap_to = design
		if cart.swap < 0.0:
			cart.swap = 0.0
	else:
		_dress(cart, design)


func set_favourite(id: String, on: bool) -> void:
	if _carts.has(id):
		_carts[id].favourite = on


## A game that cannot be played with what is plugged in is shown dark.
func set_dim(id: String, dim: bool) -> void:
	if not _carts.has(id):
		return
	var cart: Cart = _carts[id]
	cart.dim = dim
	cart.body.material_override = _plastic_dim if dim else _plastic
	cart.material.set_shader_parameter("dim", 0.4 if dim else 1.0)


## The games on the shelf, in order, and which is chosen. The chosen one stays where it
## is on the screen if it was there: the others come in, go, or slide to their new
## places round it.
func set_order(ids: Array[String], chosen_id: String) -> void:
	var count_was := _order.size()
	var scroll_was := _scroll
	var held := 0.0
	var keep := false
	if _carts.has(chosen_id):
		var was: Cart = _carts[chosen_id]
		if was.index >= 0 and was.shown > 0.5:
			keep = true
			held = _ring(was.slot - scroll_was, count_was)
	_order = ids.duplicate()
	for cart: Cart in _carts.values():
		# Where it is on the screen now, to carry over to the new count from the chosen one.
		cart.slot = _ring(cart.slot - scroll_was, count_was)
		cart.index = -1
	for i in ids.size():
		if _carts.has(ids[i]):
			_carts[ids[i]].index = i
	_target = maxi(ids.find(chosen_id), 0)
	_scroll = _target - held if keep else float(_target)
	if not keep:
		_speed = 0.0
	for cart: Cart in _carts.values():
		if cart.index >= 0 and cart.shown <= 0.01:
			cart.slot = cart.index  # it comes in where it belongs
		else:
			cart.slot += _scroll
	_spread_to = 1.0
	for cart: Cart in _carts.values():
		if cart.index >= 0:
			_spread_to = maxf(_spread_to, cart.parts.size.x / WIDEST)
	_tint_squares()


## Chooses the game at `index` of the order. In a ring the row turns the short way.
func choose(index: int) -> void:
	var count := _order.size()
	if count == 0:
		return
	if count >= RING_FROM:
		_target += wrapi(index - posmod(_target, count), -(count / 2), count - count / 2)
	else:
		_target = clampi(index, 0, count - 1)
	_tint_squares()


## The chosen game's id, or "" with nothing on the shelf.
func chosen() -> String:
	return "" if _order.is_empty() else _order[posmod(_target, _order.size())]


## Everything where it is going, at once: no slide, no drop.
func settle() -> void:
	_scroll = _target
	_speed = 0.0
	_spread = _spread_to
	_arrive = -1.0
	_show = 0.0
	for cart: Cart in _carts.values():
		cart.shown = 1.0 if cart.index >= 0 else 0.0
		if cart.index >= 0:
			cart.slot = _nearest(cart)
		cart.star_size = 1.0 if cart.favourite else 0.0
		if not cart.swap_to.is_empty():
			_dress(cart, cart.swap_to)
		cart.swap = -1.0
		cart.swap_to = ""
	step(0.0)


## The cartridges drop onto the shelf, the chosen one first.
func arrive() -> void:
	settle()
	_arrive = 0.0
	step(0.0)


## A game starts: its cartridge tumbles up and drops into its deck, and the rest
## clear the way. It takes LAUNCH_FOR seconds.
func launch(id: String) -> void:
	if not _carts.has(id):
		return
	var cart: Cart = _carts[id]
	_launching = id
	_launch = 0.0
	_launch_from = cart.node.transform
	if not cart.swap_to.is_empty():
		_dress(cart, cart.swap_to)
		cart.swap = -1.0
		cart.swap_to = ""
	_build_deck(cart.design)
	_deck.visible = true
	_deck_lamp.visible = false
	_step_launch()


func launching() -> bool:
	return _launch >= 0.0


## Moves everything on by `delta` seconds.
func step(delta: float) -> void:
	if paused and _launch < 0.0:
		return
	_time += delta
	if _launch >= 0.0:
		_launch += delta
	if _arrive >= 0.0:
		_arrive += delta
		if _arrive > ARRIVE_FOR + REACH * 0.07 + 0.05:
			_arrive = -1.0

	# The row follows the chosen game on a spring, in steps a spring can take.
	var left := delta
	while left > 0.0:
		var dt := minf(left, 1.0 / 90.0)
		left -= dt
		_speed += ((_target - _scroll) * STIFF - _speed * DAMP) * dt
		_scroll += _speed * dt
	if absf(_target - _scroll) < 0.002 and absf(_speed) < 0.02:
		_scroll = _target
		_speed = 0.0
	var resting := absf(_target - _scroll) < 0.02 and absf(_speed) < 0.3
	_settled = _settled + delta if resting else 0.0
	if still:
		_show = STILL_YAW
	elif resting and _launch < 0.0:
		_show = _show_angle(_settled) * _smooth(clampf(_settled / 0.5, 0.0, 1.0))
	else:  # back to its front, the short way, while the row moves
		_show = lerpf(_show, TAU * roundf(_show / TAU), 1.0 - exp(-delta * 14.0))

	var count := _order.size()
	var ease := 1.0 - exp(-delta * 10.0)
	_spread = _spread_to if absf(_spread_to - _spread) < 0.002 else lerpf(_spread, _spread_to, ease)
	for cart: Cart in _carts.values():
		var on := cart.index >= 0
		cart.shown = move_toward(cart.shown, 1.0 if on else 0.0, delta * 5.0)
		if on:
			var goal := _nearest(cart)
			cart.slot = goal if absf(goal - cart.slot) < 0.002 else lerpf(cart.slot, goal, ease)
		cart.star_size = move_toward(cart.star_size, 1.0 if cart.favourite else 0.0, delta * 4.0)
		if cart.swap >= 0.0:
			cart.swap += delta / SWAP_FOR
			# Edge on to the eye a quarter of the way round: it changes there, unseen.
			if not cart.swap_to.is_empty() and _smooth(cart.swap) >= 0.25:
				_dress(cart, cart.swap_to)
				cart.swap_to = ""
			if cart.swap >= 1.0:
				cart.swap = -1.0
		_place(cart, _ring(cart.slot - _scroll, count))

	_pad.visible = count > 0 and _launch < 0.0
	if _pad.visible:
		var breath := 1.04 if int(_time / 0.45) % 2 == 0 else 1.0
		# As wide as what stands on it: a video tape is wider than any cartridge.
		var front := chosen()
		var wide := maxf(1.0, _carts[front].parts.size.x / WIDEST) if _carts.has(front) else 1.0
		_pad.scale = Vector3(breath * wide, 1.0, breath)
	for i in SQUARES:
		var at := _square_at[i]
		const SPAN := 1500.0
		var x := wrapf(at.x * SPAN - _scroll * 70.0 + _time * 5.0, -SPAN, SPAN)
		var side := _square_size[i]
		_squares.multimesh.set_instance_transform(i,
			Transform3D(Basis.from_scale(Vector3(side, side, 1.0)), Vector3(x, at.y, at.z)))
	if _launch >= 0.0:
		_step_launch()


## Where a cartridge `k` places from the chosen one stands, and how it is turned.
func _place(cart: Cart, k: float) -> void:
	var a := absf(k)
	var seen := a < REACH and cart.shown > 0.01
	if _launch >= 0.0 and cart.id == _launching:
		cart.shadow.visible = false
		cart.star.visible = false
		return  # _step_launch places it
	cart.node.visible = seen
	cart.shadow.visible = seen
	if not seen:
		return
	var size: Vector3 = cart.parts.size
	var near := _smooth(minf(a, 1.0))
	var front := clampf(1.0 - a * 2.0, 0.0, 1.0)  # 1 for the chosen one, at rest
	var x := signf(k) * (STEP_X1 * minf(a, 1.0) + STEP_X * maxf(a - 1.0, 0.0)) * _spread
	var z := FRONT_Z - STEP_Z1 * near - STEP_Z * maxf(a - 1.0, 0.0)
	var y := ROW_Y + (size.y - TALLEST) / 2.0  # every design stands on the same line
	var lift := 0.0
	var yaw := -signf(k) * FACE_IN * near + TAU * k + _show * front
	var pitch := -0.05 * front
	var roll := clampf(_speed * 0.02, -0.25, 0.25) * (1.0 - near * 0.5)  # leaning into the move
	if not still:
		lift += sin(_time * 1.4 + cart.phase) * 1.6 + front * sin(_time * 1.9) * 1.4
	if cart.swap >= 0.0:
		yaw += TAU * _smooth(cart.swap)
		lift += sin(PI * cart.swap) * 16.0
	if _arrive >= 0.0:
		var t := clampf((_arrive - a * 0.07) / ARRIVE_FOR, 0.0, 1.0)
		lift += (1.0 - _bounce(t)) * 360.0
		yaw += (1.0 - t) * (1.0 - t) * TAU
	if _launch >= 0.0:  # the others clear the way
		var go := _launch / LAUNCH_UP
		x += (signf(k) if a > 0.01 else 1.0) * go * go * 900.0
		yaw += go * TAU
	cart.yaw = yaw
	cart.node.position = Vector3(x, y + lift, z)
	cart.node.rotation = Vector3(pitch, yaw, roll)
	cart.node.scale = Vector3.ONE * _smooth(cart.shown)

	# Its shadow on the floor: as wide as it looks from above, smaller the higher it is.
	var across := (size.x * absf(cos(yaw)) + size.z * absf(sin(yaw))) * 0.95
	var height := clampf(1.0 - lift / 300.0, 0.0, 1.0) * _smooth(cart.shown)
	if _launch >= 0.0:
		height = 0.0
	cart.shadow.position = Vector3(x, FLOOR_Y + 0.6, z)
	cart.shadow.scale = Vector3(maxf(across * height, 0.01), 1.0, 36.0 * height)
	cart.shadow.visible = height > 0.02

	# A favourite's star: pinned to its top left corner, in front, turning by itself.
	# (The right corner of the chosen one comes too near the words in the screen's.)
	cart.star.visible = cart.star_size > 0.01
	if cart.star.visible:
		cart.star.position = Vector3(5.0 - size.x / 2.0, size.y / 2.0 - 3.0, size.z / 2.0 + 7.0)
		cart.star.rotation.y = sin(_time * 2.2 + cart.phase) * 0.9
		cart.star.scale = Vector3.ONE * _back(cart.star_size)


func _step_launch() -> void:
	var cart: Cart = _carts[_launching]
	var size: Vector3 = cart.parts.size
	var sink: float = cart.parts.sink
	var apex := Vector3(0, DECK_Y + LIFT + size.y / 2.0, 0)
	var home := Vector3(0, DECK_Y - sink + size.y / 2.0, 0)
	var t := _launch
	var from := _launch_from
	var at := apex
	var turn := Vector3.ZERO
	if t < LAUNCH_UP:
		var u := t / LAUNCH_UP
		at = from.origin.lerp(apex, _smooth(u))
		at.y += sin(PI * u) * 26.0
		var yaw := wrapf(from.basis.get_euler().y, -PI, PI)
		turn = Vector3(-TAU * _smooth(u), yaw * (1.0 - _smooth(u)), 0.0)  # head over heels
	elif t < LAUNCH_DROP:
		at.y += sin(PI * (t - LAUNCH_UP) / (LAUNCH_DROP - LAUNCH_UP)) * 5.0
	elif t < LAUNCH_HOME:
		var u := (t - LAUNCH_DROP) / (LAUNCH_HOME - LAUNCH_DROP)
		at = apex.lerp(home, u * u)
	else:
		at = home
	# Pressed home: the deck gives a little, and its lamp lights.
	var press := 0.0
	if t >= LAUNCH_HOME:
		press = sin(PI * clampf((t - LAUNCH_HOME) / 0.14, 0.0, 1.0)) * 5.0
		_deck_lamp.visible = true
	cart.node.visible = true
	cart.node.position = at - Vector3(0, press, 0)
	cart.node.rotation = turn
	cart.node.scale = Vector3.ONE

	var rise := _back(clampf(t / 0.34, 0.0, 1.0))
	_deck.position = Vector3(0, DECK_Y - (1.0 - rise) * 300.0 - press, 0)
	_floor.position.y = -_smooth(clampf(t / 0.3, 0.0, 1.0)) * 260.0
	_floor.visible = t < 0.3
	_camera.position = Vector3(0, 0, EYE - 46.0 * _smooth(clampf(t / LAUNCH_HOME, 0.0, 1.0)))


func _build_deck(design: String) -> void:
	if _colours.is_empty():
		return
	var made := _kit.deck(design, _colours)
	_deck_body.mesh = made.body
	_deck_lamp.mesh = made.lamp


func _add(id: String, design: String) -> void:
	var cart := Cart.new()
	cart.id = id
	cart.phase = fposmod(id.hash() * 0.001, TAU)
	cart.node = Node3D.new()
	cart.node.visible = false
	_rig.add_child(cart.node)
	cart.material = ShaderMaterial.new()
	cart.material.shader = _label_shader
	cart.material.set_shader_parameter("art", _blank)
	cart.body = _piece(null, _plastic, cart.node)
	cart.label = _piece(null, cart.material, cart.node)
	cart.star = _piece(_star_mesh, _plastic, cart.node)
	cart.star.visible = false
	cart.shadow = _piece(_shadow_mesh, _flat)
	cart.shadow.visible = false
	_carts[id] = cart
	_dress(cart, design)


func _dress(cart: Cart, design: String) -> void:
	cart.design = design
	cart.parts = _kit.design(design)
	cart.body.mesh = cart.parts.body
	cart.label.mesh = cart.parts.label


## The squares take the chosen cover's light and dark, in the background's two shades.
func _tint_squares() -> void:
	if _colours.is_empty():
		return
	var id := chosen()
	var made := "%s %d" % [id, _carts[id].shades.size() if _carts.has(id) else 0]
	if made == _tinted:
		return
	_tinted = made
	var shades: PackedFloat32Array = _carts[id].shades if _carts.has(id) else PackedFloat32Array()
	var dark: Color = _colours["field-dark"]
	var light: Color = _colours["field-light"]
	for i in SQUARES:
		var shade := 0.25 + 0.5 * fposmod(i * 0.618, 1.0)
		if shades.size() == 64 * 36:
			shade = shades[(i * 67) % shades.size()]
		# Two shades and no more: light where the cover is, dark where it is not.
		_squares.multimesh.set_instance_color(i, light if shade > 0.42 else dark)


## A cartridge's place in the row, the nearest way round a ring from where it is drawn.
func _nearest(cart: Cart) -> float:
	var count := _order.size()
	var goal := float(cart.index)
	if count >= RING_FROM:
		goal += count * roundf((cart.slot - goal) / count)
	return goal


## Places from the chosen game: in a ring, the short way round.
static func _ring(k: float, count: int) -> float:
	return wrapf(k, -count / 2.0, count / 2.0) if count >= RING_FROM else k


func _show_angle(t: float) -> float:
	var p := fposmod(t + SHOW_SLOW / 2.0, SHOW_SLOW + SHOW_FAST)
	if p < SHOW_SLOW:
		return -SHOW_SWAY * cos(PI * p / SHOW_SLOW)
	return SHOW_SWAY + (TAU - 2.0 * SHOW_SWAY) * _smooth((p - SHOW_SLOW) / SHOW_FAST)


func _piece(mesh: Mesh, material: Material, parent: Node = null) -> MeshInstance3D:
	var piece := MeshInstance3D.new()
	piece.mesh = mesh
	piece.material_override = material
	piece.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	(parent if parent != null else _rig).add_child(piece)
	return piece


static func _material(code: String) -> ShaderMaterial:
	var shader := Shader.new()
	shader.code = code
	var material := ShaderMaterial.new()
	material.shader = shader
	return material


static func _smooth(t: float) -> float:
	t = clampf(t, 0.0, 1.0)
	return t * t * (3.0 - 2.0 * t)


## Past the end and back: for something that pops into place.
static func _back(t: float) -> float:
	var u := clampf(t, 0.0, 1.0) - 1.0
	return 1.0 + 2.70158 * u * u * u + 1.70158 * u * u


## Down, and two small bounces: for something that lands.
static func _bounce(t: float) -> float:
	if t < 1.0 / 2.75:
		return 7.5625 * t * t
	if t < 2.0 / 2.75:
		t -= 1.5 / 2.75
		return 7.5625 * t * t + 0.75
	if t < 2.5 / 2.75:
		t -= 2.25 / 2.75
		return 7.5625 * t * t + 0.9375
	t -= 2.625 / 2.75
	return 7.5625 * t * t + 0.984375
