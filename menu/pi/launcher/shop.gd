extends Node3D
## The games list as a game shop: the other look of the list, beside the row of
## cartridges (shelf.gd), chosen on the Screen screen.
##
## As the list first shows, the eye stands in the street before the shop, its doors
## slide open, and it walks in and across to the shelf of games along the shop's left
## wall, stopping before the chosen game. Each game is a box on that shelf, standing
## face out with its cover on the front. Moving along the list slides the eye along
## the shelf, and the chosen box comes off it towards the eye. A game that starts has
## its box brought up to the eye and opened like a book, and the eye goes into the disc
## inside. Any press while the eye walks in brings it straight to the shelf.
##
## launcher.gd tells this the same things in the same words as the row of cartridges:
## which games, their order, which is chosen, each one's cover and design. A design
## (cartridges.gd's) is a kind of box here (NAMES), and Up and Down step through them as
## they step through the cartridges. This holds nothing a player set.
##
## Everything is built from flat pieces, as the cartridges are (sculpt.gd): no light is
## computed for a pixel, a face's tone is worked out at its corners, and so is a haze
## by distance. The shop is in the theme's colours, the boxes and the stock on the
## shelves in their own. On this Pi a pixel costs about the same whatever is drawn in
## it, and here the whole screen is drawn: so what is in front is drawn first (the
## covers, then the boxes, then the shelves, then the room), and a pixel hidden by it
## costs next to nothing.

const Cartridges := preload("res://cartridges.gd")
const Sculpt := preload("res://sculpt.gd")

## What Up and Down change, in the footer and on the phones, and each design's name as
## a box.
const WORD := "Box"
const NAMES := {"slab": "Big box", "loaf": "Keep case", "pocket": "Pocket case", "card": "Tin",
	"disc": "Jewel case", "tape": "Video box"}

## A game starting: its box comes off the shelf up to the eye, its lid swings open
## (LAUNCH_HOME, when the menu's clunk sounds), and the eye goes in to what is inside.
const LAUNCH_FOR := 1.35
const LAUNCH_UP := 0.4
const LAUNCH_HOME := 0.76

const FOV := 40.0
## The shop, in the menu's grid squares at the shelf, y up and the floor at 0. Its
## front wall is at z = 0, the street in front of it, and it runs back along -z.
const DOOR := 100.0  # half the doorway's width
const DOOR_HIGH := 240.0
const WINDOW := Vector4(200, 520, 50, 232)  # from x, to x (each side), from y, to y
const FRONT := 800.0  # half the front's width
const WALL_TOP := 560.0
const CEILING := 430.0
const LEFT_WALL := -370.0
const RIGHT_WALL := 440.0
## The games' shelf, along the left wall, in its own frame: x along the shelf from the
## first game's left edge (deeper into the shop), y up, z out of the shelf towards the
## aisle, its front edge at z = 0. AISLE_FROM is how far into the shop that edge is.
const AISLE_X := -320.0
const AISLE_FROM := 240.0
const SHELF_Y := 96.0  # where the boxes stand
const UPPER_Y := 266.0  # the shelf above them
const TOP_Y := 382.0  # the top of the shelves
const BACK_Z := -50.0
const GAP := 26.0  # between two boxes
const WIDEST := 124.0
const SIDE := 150.0  # bare shelf either side of the games, before the shop's own stock
const BAY := 520.0  # the shop's stock stands in bays this long
const PULL := 40.0  # how far the chosen box comes off the shelf
## The eye before the shelf: this far out from it, this high, looking a little down.
const VIEW := 392.0
const EYE_Y := 160.0
const PITCH := -0.063
## Walking in: from the street, through the doors, to just inside them; then on along
## a curve to the shelf. It takes WALK_FOR seconds, more for a game far down the shelf.
const STREET := Vector3(0, 165, 780)
const INSIDE := Vector3(40, 160, -110)
const WALK_FOR := 3.2
const DOORS_AT := 560.0  # the doors open as the eye comes this near them
const SKIP_FOR := 0.45  # a press while walking in: the eye goes straight to the shelf
const STIFF := 170.0  # the spring that brings the eye along the shelf
const DAMP := 22.0
const SWAP_FOR := 0.5  # seconds a box takes to turn into another kind
const HAZE := Vector2(900.0, 3600.0)  # distances the haze starts and is thickest at

## A face's own colour in one of five tones by how it faces the light (from over the
## eye's left shoulder at the shelf), a haze by distance, and a little more light on
## the chosen box. Worked out at the corners; a pixel copies it. An unshaded material in
## this renderer writes its colour as it is given, so a colour here is the colour seen.
const SOLID := """
shader_type spatial;
render_mode unshaded;
uniform vec3 light = vec3(0.64, 0.62, 0.45);
uniform float lit = 0.0;
uniform float dim = 1.0;
uniform float shadow = 0.6;
uniform vec3 haze = vec3(0.0);
uniform vec2 haze_at = vec2(900.0, 3600.0);
varying vec3 tone;
void vertex() {
	vec3 n = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	float face = floor((dot(n, normalize(light)) * 0.5 + 0.5) * 4.0 + 0.5) / 4.0;
	float away = length((MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz);
	float far = clamp((away - haze_at.x) / (haze_at.y - haze_at.x), 0.0, 1.0) * 0.8;
	vec3 colour = COLOR.rgb * mix(shadow, 1.0, face) * dim * mix(0.84, 1.08, lit);
	tone = mix(colour, haze, far);
}
void fragment() {
	ALBEDO = tone;
}
"""
## A picture: a game's cover, on a box, a disc or a poster, in fewer tones.
const PICTURE := """
shader_type spatial;
render_mode unshaded;
uniform sampler2D art : source_color, filter_linear_mipmap;
uniform vec3 light = vec3(0.64, 0.62, 0.45);
uniform float lit = 0.0;
uniform float dim = 1.0;
uniform vec3 haze = vec3(0.0);
uniform vec2 haze_at = vec2(900.0, 3600.0);
varying float tone;
varying float far;
void vertex() {
	vec3 n = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	float face = floor((dot(n, normalize(light)) * 0.5 + 0.5) * 4.0 + 0.5) / 4.0;
	float away = length((MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz);
	far = clamp((away - haze_at.x) / (haze_at.y - haze_at.x), 0.0, 1.0) * 0.8;
	tone = mix(0.8, 1.0, face) * dim * mix(0.86, 1.06, lit);
}
void fragment() {
	ALBEDO = mix(texture(art, UV).rgb * tone, haze, far);
}
"""

## Letters for the signs, five squares by seven.
const GLYPHS := {
	"G": [".###.", "#...#", "#....", "#.###", "#...#", "#...#", ".###."],
	"A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
	"M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
	"E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
	"S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
	"O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
	"P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
	"N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
	"L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
	"W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
}
## The shop's own stock, stood spine out: plain colours of no game in particular.
const SPINES := ["c0392b", "2e86c1", "27ae60", "f1c40f", "8e44ad", "e67e22", "16a085", "d35400",
	"34495e", "ecf0f1", "e84393", "6c5ce7", "00b894", "fdcb6e"]


class Box:
	var id := ""
	var node: Node3D  # in the aisle's frame: its foot's middle
	var body: MeshInstance3D
	var lid: Node3D  # the front cover, turning on its hinge at the left front edge
	var lid_mesh: MeshInstance3D
	var label: MeshInstance3D
	var star: MeshInstance3D
	var inside: Node3D  # what is under the lid, shown only while the box opens
	var inside_mesh: MeshInstance3D
	var printed: MeshInstance3D  # the cover, on what is inside
	var tag: MeshInstance3D  # its price tag, on the shelf's edge
	var solid: ShaderMaterial  # its own, so it can be lit when chosen
	var material: ShaderMaterial  # its cover's
	var design := ""
	var parts := {}
	var index := -1  # its place on the shelf, -1 while it is not on it
	var x := 0.0  # where along the shelf it is drawn, easing to its place
	var shown := 0.0  # 0 off the shelf, 1 on it
	var pull := 0.0  # 0 on the shelf, 1 held out towards the eye
	var lit := 0.0
	var favourite := false
	var star_size := 0.0
	var dim := false
	var swap := -1.0  # 0 to 1 while it turns into swap_to
	var swap_to := ""
	var phase := 0.0


## Nothing moves by itself while this is set: the system menu is over the list.
var paused := false
## Set for a shop that is a picture (the Theme screen's copy): the eye stands at the
## shelf, and nothing moves.
var still := false
## The eye is walking in: launcher.gd leaves the list's words off the screen meanwhile.
var entering := false

var _camera: Camera3D
var _aisle: Node3D  # the games' shelf's frame (see AISLE_X)
var _street: Node3D  # the street, the front, the doors and the windows: only drawn while walking in
var _solid: ShaderMaterial  # the shelves and what is on them
var _room: ShaderMaterial  # the street and the shop's front
var _hall: ShaderMaterial  # the shop's walls, floor and ceiling, behind everything
var _picture_shader: Shader
var _solid_shader: Shader
var _blank: ImageTexture
var _outside: MeshInstance3D
var _inside: MeshInstance3D
var _unit: MeshInstance3D
var _far_unit: MeshInstance3D
var _doors: Array[MeshInstance3D] = []
var _posters: Array[ShaderMaterial] = []
var _tag_mesh: ArrayMesh
var _tag_lit_mesh: ArrayMesh
var _star_mesh: ArrayMesh
var _made := {}  # design -> its parts (_kind)
var _boxes := {}  # id -> Box
var _order: Array[String] = []
var _covers := {}  # id -> its cover
var _colours := {}
var _count := 0  # games there are: the shelf is made long enough for them all
var _built := ""  # what the shop was last built for
var _margin := 1.0
var _target := 0  # the chosen game's place
var _view_x := 0.0  # where along the shelf the eye is, on a spring
var _view_speed := 0.0
var _time := 0.0
var _settled := 0.0  # seconds the eye has been at rest
var _arrive := -1.0  # seconds since the eye began to walk in, -1 once it is at the shelf
var _walk_for := WALK_FOR
var _door := 0.0  # 0 shut, 1 open
var _skip := -1.0  # seconds since a press sent the eye straight to the shelf
var _skip_from := Transform3D.IDENTITY
var _launch := -1.0  # seconds since a game began to start
var _launching := ""
var _launch_from := Transform3D.IDENTITY  # the box, as it stood
var _eye_from := Transform3D.IDENTITY  # the eye, as it stood


func _init() -> void:
	_camera = Camera3D.new()
	_camera.fov = FOV
	_camera.near = 8.0
	_camera.far = 6000.0
	add_child(_camera)
	_aisle = Node3D.new()
	_aisle.transform = Transform3D(Basis(Vector3.UP, PI / 2.0), Vector3(AISLE_X, 0, -AISLE_FROM))
	add_child(_aisle)

	_solid_shader = Shader.new()
	_solid_shader.code = SOLID
	_picture_shader = Shader.new()
	_picture_shader.code = PICTURE
	# What is drawn first hides what is drawn after it, and a hidden pixel costs next
	# to nothing: the covers first (they keep the 0 a material starts with), then the
	# boxes (1), the shelves (2), the street and the shop's front (3), and the room last
	# (4), seen through the doors from the street and behind the shelves inside.
	_solid = _material(_solid_shader, 2)
	_room = _material(_solid_shader, 3)
	_hall = _material(_solid_shader, 4)
	var blank := Image.create(4, 4, false, Image.FORMAT_RGBA8)
	blank.fill(Color("2c2d31"))
	_blank = ImageTexture.create_from_image(blank)
	_street = Node3D.new()
	add_child(_street)
	_outside = _piece(null, _room, _street)
	_inside = _piece(null, _hall, self)
	_unit = _piece(null, _solid, _aisle)
	_far_unit = _piece(null, _solid, self)
	for i in 2:
		_doors.append(_piece(null, _solid, _street))
	_place_eye()


func _notification(what: int) -> void:
	if what == NOTIFICATION_ENTER_TREE:
		get_viewport().size_changed.connect(_fit)
		_fit()
	elif what == NOTIFICATION_EXIT_TREE:
		get_viewport().size_changed.disconnect(_fit)


## The menu's layout is a 16:9 picture in the middle of a screen of any shape: a wider
## screen shows more to its sides, a taller one more above and below. The TV's margin
## draws everything a little smaller about the middle, as the words are.
func _fit() -> void:
	var size := get_viewport().get_visible_rect().size
	if size.y <= 0.0:
		return
	var half := tan(deg_to_rad(FOV / 2.0)) / _margin
	if size.x / size.y >= 16.0 / 9.0:
		_camera.keep_aspect = Camera3D.KEEP_HEIGHT
		_camera.fov = rad_to_deg(2.0 * atan(half))
	else:
		_camera.keep_aspect = Camera3D.KEEP_WIDTH
		_camera.fov = rad_to_deg(2.0 * atan(half * 16.0 / 9.0))


## The theme's colours (theme.gd's ten): the shop is built in them. The boxes and the
## stock keep their own.
func set_colours(colours: Dictionary) -> void:
	_colours = colours
	var haze := _rgb(colours.field)
	for material: ShaderMaterial in [_solid, _room, _hall]:
		material.set_shader_parameter("haze", haze)
	for box: Box in _boxes.values():
		box.solid.set_shader_parameter("haze", haze)
		box.material.set_shader_parameter("haze", haze)
	_star_mesh = Cartridges.star(colours.bezel)
	for box: Box in _boxes.values():
		box.star.mesh = _star_mesh
	var tag := Sculpt.new()
	tag.box(Vector3(0, 92, 8.4), Vector3(30, 9, 0.8), colours.bone)
	_tag_mesh = tag.mesh()
	tag = Sculpt.new()
	tag.box(Vector3(0, 92, 8.4), Vector3(30, 9, 0.8), colours.bezel)
	_tag_lit_mesh = tag.mesh()
	for box: Box in _boxes.values():
		box.tag.mesh = _tag_mesh
	_build()


## The TV's margin: everything is drawn a little smaller about the middle of the
## screen, as the words are.
func set_margin(by: float) -> void:
	_margin = by
	_fit()


## The games there are: [{id, design, favourite, dim}]. Boxes are made for the new
## ones and dropped for those that have gone. None is on the shelf until set_order.
func set_games(games: Array) -> void:
	var seen := {}
	for game: Dictionary in games:
		seen[game.id] = true
		if not _boxes.has(game.id):
			_add(game.id, game.design)
		var box: Box = _boxes[game.id]
		set_favourite(game.id, game.favourite)
		box.star_size = 1.0 if box.favourite else 0.0
		set_dim(game.id, game.dim)
	for id: String in _boxes.keys():
		if not seen.has(id):
			var box: Box = _boxes[id]
			box.node.queue_free()
			box.tag.queue_free()
			_boxes.erase(id)
			_covers.erase(id)
	_count = games.size()
	_build()


## A game's cover. The brightness the row of cartridges takes is not used here.
func set_cover(id: String, cover: Texture2D, _shades := PackedFloat32Array()) -> void:
	if not _boxes.has(id):
		return
	var art: Texture2D = cover if cover != null else _blank
	_boxes[id].material.set_shader_parameter("art", art)
	_covers[id] = art
	_dress_posters()


## The kind of box a game is in. `turning`: it spins once round and comes back as the
## new one.
func set_design(id: String, design: String, turning := true) -> void:
	if not _boxes.has(id):
		return
	var box: Box = _boxes[id]
	if turning and not still and box.shown > 0.5:
		_hurry()
		box.swap_to = design
		if box.swap < 0.0:
			box.swap = 0.0
	else:
		_dress(box, design)


func set_favourite(id: String, on: bool) -> void:
	if _boxes.has(id):
		_boxes[id].favourite = on


## A game that cannot be played with what is plugged in is shown dark.
func set_dim(id: String, dim: bool) -> void:
	if not _boxes.has(id):
		return
	var box: Box = _boxes[id]
	box.dim = dim
	box.solid.set_shader_parameter("dim", 0.45 if dim else 1.0)
	box.material.set_shader_parameter("dim", 0.45 if dim else 1.0)


## The games on the shelf, in order, and which is chosen. Those that stay slide to
## their new places, the others come and go, and the eye follows the chosen one.
func set_order(ids: Array[String], chosen_id: String) -> void:
	if _arrive >= 0.0 and ids != _order:
		_hurry()
	_order = ids.duplicate()
	for box: Box in _boxes.values():
		box.index = -1
	for i in ids.size():
		if _boxes.has(ids[i]):
			_boxes[ids[i]].index = i
	_target = maxi(ids.find(chosen_id), 0)
	var places := _places()
	for box: Box in _boxes.values():
		if box.index >= 0 and box.shown <= 0.01:
			box.x = places[box.index]  # it comes in where it belongs
	_dress_posters()


## Chooses the game at `index` of the order.
func choose(index: int) -> void:
	if _order.is_empty():
		return
	_hurry()
	_target = clampi(index, 0, _order.size() - 1)


## The chosen game's id, or "" with nothing on the shelf.
func chosen() -> String:
	return "" if _order.is_empty() else _order[_target]


## Everything where it is going, at once: the eye at the shelf, the chosen box held
## out.
func settle() -> void:
	_arrive = -1.0
	_skip = -1.0
	entering = false
	_door = 1.0
	var places := _places()
	_view_x = places[_target] if not places.is_empty() else 0.0
	_view_speed = 0.0
	for box: Box in _boxes.values():
		box.shown = 1.0 if box.index >= 0 else 0.0
		if box.index >= 0:
			box.x = places[box.index]
		var chosen := box.index == _target and box.index >= 0
		box.pull = 1.0 if chosen else 0.0
		box.lit = box.pull
		box.star_size = 1.0 if box.favourite else 0.0
		if not box.swap_to.is_empty():
			_dress(box, box.swap_to)
		box.swap = -1.0
		box.swap_to = ""
	_settled = 1.0
	_move(0.0)


## The eye starts in the street and walks in to the shelf.
func arrive() -> void:
	settle()
	if still:
		return
	for box: Box in _boxes.values():
		box.pull = 0.0
		box.lit = 0.0
	_door = 0.0
	_arrive = 0.0
	entering = true
	_walk_for = WALK_FOR + clampf(_view_x / 2400.0, 0.0, 1.0)
	_move(0.0)


## A game starts: its box comes up to the eye and opens, and the eye goes in. It takes
## LAUNCH_FOR seconds.
func launch(id: String) -> void:
	if not _boxes.has(id):
		return
	if _arrive >= 0.0:
		settle()
	var box: Box = _boxes[id]
	_launching = id
	_launch = 0.0
	_launch_from = box.node.transform
	_eye_from = _aisle.transform.affine_inverse() * _camera.transform
	if not box.swap_to.is_empty():
		_dress(box, box.swap_to)
	box.swap = -1.0
	box.swap_to = ""
	_step_launch()


func launching() -> bool:
	return _launch >= 0.0


## Moves everything on by `delta` seconds.
func step(delta: float) -> void:
	if paused and _launch < 0.0:
		if _arrive >= 0.0:  # the system menu opened over the way in: the eye is at the shelf
			settle()
		return
	_move(delta)


func _move(delta: float) -> void:
	_time += delta
	if _launch >= 0.0:
		_launch += delta

	var places := _places()
	var goal := places[_target] if not places.is_empty() else 0.0
	# The eye follows the chosen box along the shelf on a spring, in steps a spring can
	# take.
	var left := delta
	while left > 0.0:
		var dt := minf(left, 1.0 / 90.0)
		left -= dt
		_view_speed += ((goal - _view_x) * STIFF - _view_speed * DAMP) * dt
		_view_x += _view_speed * dt
	if absf(goal - _view_x) < 0.05 and absf(_view_speed) < 1.0:
		_view_x = goal
		_view_speed = 0.0
	var resting := absf(goal - _view_x) < 2.0 and absf(_view_speed) < 20.0
	_settled = _settled + delta if resting else 0.0

	var walking := _arrive >= 0.0
	if walking:
		_arrive += delta
		if _skip >= 0.0:
			_skip += delta
			if _skip >= SKIP_FOR:
				_arrived()
		elif _arrive >= _walk_for:
			_arrived()
		walking = _arrive >= 0.0
	entering = walking
	# The boxes: those listed come in, the others go; each eases to its place; the
	# chosen one comes off the shelf once the eye is there.
	var ease := 1.0 - exp(-delta * 10.0)
	for box: Box in _boxes.values():
		var on := box.index >= 0
		box.shown = move_toward(box.shown, 1.0 if on else 0.0, delta * 5.0)
		if on:
			var at: float = places[box.index]
			box.x = at if absf(at - box.x) < 0.05 else lerpf(box.x, at, ease)
		var held := on and box.index == _target and _launching != box.id
		if walking and (_skip < 0.0 and _arrive < _walk_for - 0.45):
			held = false
		box.pull = move_toward(box.pull, 1.0 if held else 0.0, delta * 3.2)
		var lit := move_toward(box.lit, 1.0 if held or _launching == box.id else 0.0, delta * 4.0)
		if lit != box.lit or delta == 0.0:
			box.lit = lit
			box.solid.set_shader_parameter("lit", lit)
			box.material.set_shader_parameter("lit", lit)
		box.star_size = move_toward(box.star_size, 1.0 if box.favourite else 0.0, delta * 4.0)
		var tag := _tag_lit_mesh if held else _tag_mesh
		if box.tag.mesh != tag:
			box.tag.mesh = tag
		if box.swap >= 0.0:
			box.swap += delta / SWAP_FOR
			# Edge on to the eye a quarter of the way round: it changes there, unseen.
			if not box.swap_to.is_empty() and _smooth(box.swap) >= 0.25:
				_dress(box, box.swap_to)
				box.swap_to = ""
			if box.swap >= 1.0:
				box.swap = -1.0
		_place(box)

	# The doors open as the eye comes near them.
	if walking and _camera.position.z < DOORS_AT:
		_door = move_toward(_door, 1.0, delta / 0.55)
	var open := _smooth(_door)
	_doors[0].position.x = -DOOR * 0.98 * open
	_doors[1].position.x = DOOR * 0.98 * open
	_place_eye()
	# The street is drawn only while the eye can see it: once inside it is behind the
	# walls, and would only be drawn to be hidden.
	_street.visible = walking and _camera.position.z > -260.0
	if _launch >= 0.0:
		_step_launch()


## Where a box stands, and how it is turned.
func _place(box: Box) -> void:
	box.node.visible = box.shown > 0.01
	box.tag.visible = box.node.visible
	if not box.node.visible:
		return
	if _launch >= 0.0 and box.id == _launching:
		return  # _step_launch places it
	var size: Vector3 = box.parts.size
	var out := _back(box.pull)
	var lift := 7.0 * box.pull + sin(PI * box.pull) * 12.0  # over the shelf's lip, with a hop
	var yaw := 0.0
	var tip := 0.05 * box.pull  # its top towards the eye
	if not still and box.pull > 0.0:
		var calm := _smooth(clampf(_settled / 0.6, 0.0, 1.0))
		yaw += sin(_time * 0.9 + box.phase) * 0.07 * box.pull * calm
		lift += sin(_time * 1.7) * 1.4 * box.pull * calm
	if box.swap >= 0.0:
		yaw += TAU * _smooth(box.swap)
		lift += sin(PI * box.swap) * 18.0
	box.node.position = Vector3(box.x, SHELF_Y + lift, -size.z / 2.0 + out * PULL)
	box.node.rotation = Vector3(tip, yaw, 0.0)
	box.node.scale = Vector3.ONE * _smooth(box.shown)
	box.tag.position = Vector3(box.x, 0, 0)
	box.star.visible = box.star_size > 0.01
	if box.star.visible:
		box.star.position = Vector3(9.0, size.y - 9.0, 2.0)
		box.star.rotation.y = sin(_time * 2.2 + box.phase) * 0.6
		box.star.scale = Vector3.ONE * _back(box.star_size) * 0.8


## The eye: in the street and walking in, or before the shelf, or going into a box.
func _place_eye() -> void:
	var view := _view()
	if _launch >= 0.0:
		return  # _step_launch places it
	if _arrive < 0.0:
		_camera.transform = view
		return
	var walk := _walk(view)
	if _skip >= 0.0:
		var t := _smooth(_skip / SKIP_FOR)
		_camera.transform = _skip_from.interpolate_with(view, t)
	else:
		_camera.transform = walk


## The eye at the shelf, before the chosen box, leaning a little into a move.
func _view() -> Transform3D:
	var roll := clampf(-_view_speed * 0.00006, -0.035, 0.035)
	var basis := Basis.from_euler(Vector3(PITCH, 0.0, roll))
	return _aisle.transform * Transform3D(basis, Vector3(_view_x, EYE_Y, VIEW))


## The eye on its way in, `_arrive` seconds into the walk, to `view`: a straight line
## from the street to just inside the doors, then a curve that turns to face the shelf
## and comes up to it. Its speed is eased over the whole way, by distance.
func _walk(view: Transform3D) -> Transform3D:
	var to := view.origin
	var points := PackedVector3Array([STREET, INSIDE])
	var reach := maxf(absf(INSIDE.z - to.z) * 0.45, 60.0)
	var a := INSIDE
	var b := INSIDE + Vector3(0, 0, -reach)
	var c := to + Vector3(130, 0, 0)
	for i in range(1, 33):
		var t := i / 32.0
		var u := 1.0 - t
		points.append(a * u * u * u + b * 3.0 * u * u * t + c * 3.0 * u * t * t + to * t * t * t)
	var lengths := PackedFloat32Array([0.0])
	for i in range(1, points.size()):
		lengths.append(lengths[i - 1] + points[i].distance_to(points[i - 1]))
	var total := lengths[lengths.size() - 1]
	var into := _arrive / _walk_for
	var along := total * _smooth(into)
	var k := 1
	while k < points.size() - 1 and lengths[k] < along:
		k += 1
	var span := maxf(lengths[k] - lengths[k - 1], 0.001)
	var at := points[k - 1].lerp(points[k], clampf((along - lengths[k - 1]) / span, 0.0, 1.0))
	at.y += sin(along * 0.045) * 1.6 * sin(PI * clampf(into, 0.0, 1.0))  # a step's bob
	var door := lengths[1]
	var turned := _smooth(clampf((along - door) / maxf(total - door, 1.0), 0.0, 1.0))
	var pitch := lerpf(0.06, 0.0, _smooth(clampf(along / door, 0.0, 1.0)))
	pitch = lerpf(pitch, PITCH, turned)
	return Transform3D(Basis.from_euler(Vector3(pitch, PI / 2.0 * turned, 0.0)), at)


## A press while walking in: the eye goes straight to the shelf from where it is.
func _hurry() -> void:
	if _arrive < 0.0 or _skip >= 0.0:
		return
	_skip_from = _camera.transform
	_skip = 0.0


func _arrived() -> void:
	_arrive = -1.0
	_skip = -1.0
	_door = 1.0
	entering = false


func _step_launch() -> void:
	var box: Box = _boxes[_launching]
	var size: Vector3 = box.parts.size
	var deep: float = box.parts.thick
	var t := _launch
	var eye := _eye_from
	# Where the box is held up: before the eye, upright, its middle a little under
	# the eye's line, and once its lid is open, moved right by half its width so the
	# two halves are in the middle together.
	var up := _smooth(clampf(t / LAUNCH_UP, 0.0, 1.0))
	var open := 0.0
	if t > LAUNCH_UP:
		open = _out(clampf((t - LAUNCH_UP) / (LAUNCH_HOME - LAUNCH_UP), 0.0, 1.0))
	var held := Vector3(eye.origin.x + size.x / 2.0 * open, eye.origin.y - size.y / 2.0 - 6.0,
		eye.origin.z - 250.0)
	var from := _launch_from
	var at := from.origin.lerp(held, up)
	at.y += sin(PI * up) * 30.0  # up over the shelf's lip
	var turn := from.basis.get_euler()
	box.node.position = at
	box.node.rotation = Vector3(lerpf(turn.x, 0.0, up), lerpf(turn.y, 0.0, up), 0.0)
	box.node.scale = Vector3.ONE
	box.lid.rotation.y = -deg_to_rad(168.0) * open
	box.inside.visible = open > 0.01
	box.star.visible = box.favourite and open < 0.5
	# The disc inside turns, faster and faster, and the eye goes in to it.
	if box.parts.inside_kind == "disc":
		box.inside.rotation.z = -_launch * _launch * 9.0
	var dive := 0.0
	if t > LAUNCH_HOME:
		dive = clampf((t - LAUNCH_HOME) / (LAUNCH_FOR - LAUNCH_HOME), 0.0, 1.0)
	var inside := box.node.transform * Vector3(0, size.y / 2.0, size.z / 2.0 - deep)
	var close := Transform3D(Basis.IDENTITY, inside + Vector3(0, 0, 54))
	var start := Transform3D(Basis.from_euler(Vector3(lerpf(PITCH, 0.0, up), 0.0, 0.0)), eye.origin)
	# Gathering speed, and well on its way before the menu's last steps to black.
	_camera.transform = _aisle.transform * start.interpolate_with(close, dive * (0.6 + 0.4 * dive))


## Where each listed box stands along the shelf, in order: side by side, GAP apart.
func _places() -> PackedFloat32Array:
	var places := PackedFloat32Array()
	var x := 0.0
	for id in _order:
		var wide: float = _boxes[id].parts.size.x if _boxes.has(id) else WIDEST
		places.append(x + wide / 2.0)
		x += wide + GAP
	return places


func _add(id: String, design: String) -> void:
	var box := Box.new()
	box.id = id
	box.phase = fposmod(id.hash() * 0.001, TAU)
	box.solid = _material(_solid_shader, 1)
	box.material = _material(_picture_shader, 0)
	box.material.set_shader_parameter("art", _blank)
	if not _colours.is_empty():
		var haze := _rgb(_colours.field)
		box.solid.set_shader_parameter("haze", haze)
		box.material.set_shader_parameter("haze", haze)
	box.node = Node3D.new()
	box.node.visible = false
	_aisle.add_child(box.node)
	box.body = _piece(null, box.solid, box.node)
	box.lid = Node3D.new()
	box.node.add_child(box.lid)
	box.lid_mesh = _piece(null, box.solid, box.lid)
	box.label = _piece(null, box.material, box.lid)
	box.star = _piece(_star_mesh, box.solid, box.lid)
	box.star.visible = false
	box.inside = Node3D.new()
	box.inside.visible = false
	box.node.add_child(box.inside)
	box.inside_mesh = _piece(null, box.solid, box.inside)
	box.printed = _piece(null, box.material, box.inside)
	box.tag = _piece(_tag_mesh, _solid, _aisle)
	box.tag.visible = false
	_boxes[id] = box
	_dress(box, design)


func _dress(box: Box, design: String) -> void:
	box.design = design
	box.parts = _kind(design)
	var size: Vector3 = box.parts.size
	var deep: float = box.parts.thick
	box.body.mesh = box.parts.body
	box.lid.position = Vector3(-size.x / 2.0, 0.0, size.z / 2.0)
	box.lid.rotation = Vector3.ZERO
	box.lid_mesh.mesh = box.parts.lid
	box.label.mesh = box.parts.label
	box.inside.position = Vector3(0.0, size.y / 2.0, size.z / 2.0 - deep + 0.4)
	box.inside.rotation = Vector3.ZERO
	box.inside_mesh.mesh = box.parts.inside
	box.printed.mesh = box.parts.print


## The posters in the shop's windows and on its walls show the games' covers, the
## first ones listed.
func _dress_posters() -> void:
	if _posters.is_empty():
		return
	var covers: Array[Texture2D] = []
	for id in _order:
		if _covers.has(id):
			covers.append(_covers[id])
	if covers.is_empty():
		for id: String in _covers:
			covers.append(_covers[id])
	for i in _posters.size():
		_posters[i].set_shader_parameter("art", covers[i % covers.size()] if not covers.is_empty() else _blank)


# ---------------------------------------------------------------- the kinds of box

## A kind of box, made once: {body, lid, label, inside, print: meshes; size: its width,
## height and depth; thick: its lid's; inside_kind: "disc", "cart" or "tape"}.
## The body stands on y = 0, its middle at x = 0 and z = 0, its front towards +z, its
## front face (the tray, under the lid) at z = depth / 2 - thick. The lid and its label
## are drawn from the lid's hinge at the body's left front edge: x from 0 to the width,
## its front at z = 0. What is inside is drawn about its own middle, facing +z.
func _kind(design: String) -> Dictionary:
	if _made.has(design):
		return _made[design]
	var made := {}
	match design:
		"slab":  # a big cardboard box, the art over a black foot with a gold stripe
			made = _case(Vector3(120, 152, 34), 3.0, Color("c8432f"), Color("1d1e24"), Color("2f2a25"),
				Color("d9d2c3"), 112.0, Vector2(60, 88), "disc")
			var s: Sculpt = made.lid_sculpt
			_band(s, Rect2(0, 144, 120, 8), Color("c8432f"))
			_band(s, Rect2(0, 22, 120, 4), Color("f0b62e"))
			_band(s, Rect2(86, 6, 26, 12), Color("c8432f"), 1)
			_band(s, Rect2(8, 8, 50, 3), Color("f0b62e"), 1)
			_band(s, Rect2(8, 13, 36, 3), Color("8a8a90"), 1)
		"pocket":  # a small white case with a red top, for a game held in the hands
			made = _case(Vector3(80, 102, 12), 2.0, Color("e9e9ec"), Color("e9e9ec"), Color("3a3c42"),
				Color("d0d3d9"), 72.0, Vector2(40, 46), "cart")
			var s: Sculpt = made.lid_sculpt
			_band(s, Rect2(0, 84, 80, 18), Color("d8402e"))
			_band(s, Rect2(26, 90, 28, 6), Color("f4f2ee"), 1)
			_band(s, Rect2(6, 3, 22, 3), Color("8a8a90"))
		"card":  # a tin, its picture in a pressed frame
			made = _case(Vector3(100, 138, 13), 2.0, Color("8e95a1"), Color("aeb4bf"), Color("3b3f47"),
				Color("c5cad3"), 88.0, Vector2(50, 70), "disc")
			var s: Sculpt = made.lid_sculpt
			_frame(s, Rect2(6, 26, 88, 88), 3.0, Color("7e8591"))
			_band(s, Rect2(30, 122, 40, 4), Color("7e8591"))
			_band(s, Rect2(20, 12, 60, 2), Color("7e8591"))
			_band(s, Rect2(30, 6, 40, 2), Color("7e8591"))
		"disc":  # a square case of clear plastic, a dark hinge down its left
			made = _case(Vector3(124, 124, 10), 1.6, Color("c9d3d8"), Color("dfe6ea"), Color("16171b"),
				Color("1e2024"), 110.0, Vector2(67, 62), "disc")
			var s: Sculpt = made.lid_sculpt
			_band(s, Rect2(0, 0, 9, 124), Color("2b2e34"))
		"tape":  # a black box for a video tape, white round the picture, a red stripe
			made = _case(Vector3(104, 150, 28), 2.5, Color("1c1d22"), Color("1c1d22"), Color("2a2b30"),
				Color("26272c"), 84.0, Vector2(52, 82), "tape")
			var s: Sculpt = made.lid_sculpt
			_frame(s, Rect2(10, 40, 84, 84), 5.0, Color("f2f0ea"))
			_band(s, Rect2(0, 134, 104, 4), Color("d63a3a"))
			for i in 3:
				_band(s, Rect2(14, 10.0 + i * 7.0, 76.0 - i * 18.0, 3), Color("f2f0ea"), 1)
		_:  # "loaf": a slim plastic case, a coloured top and a white foot
			made = _case(Vector3(100, 138, 14), 2.0, Color("2c5fb0"), Color("2c5fb0"), Color("26282d"),
				Color("cfd3da"), 92.0, Vector2(50, 66), "disc")
			var s: Sculpt = made.lid_sculpt
			_band(s, Rect2(0, 0, 100, 20), Color("eceae4"))
			_band(s, Rect2(6, 4, 10, 13), Color("1d1e24"), 1)
			_band(s, Rect2(22, 8, 40, 3), Color("8a8a90"), 1)
			_band(s, Rect2(30, 122, 40, 6), Color("f4f2ee"))
			_band(s, Rect2(10, 123, 12, 4), Color("f4f2ee"))
	made.lid = (made.lid_sculpt as Sculpt).mesh()
	made.erase("lid_sculpt")
	_made[design] = made
	return made


## A box's body, lid and label, and what is inside it. `case` is its sides', `front` its
## lid's face, `tray` the face under the lid, `cover` the inside of the lid. The cover's
## picture is a square of `art` about `middle`, on the lid. Bands go on the lid's
## sculpt, which comes back unbuilt.
func _case(size: Vector3, thick: float, case: Color, front: Color, tray: Color, cover: Color,
		art: float, middle: Vector2, inside: String) -> Dictionary:
	var body := Sculpt.new()
	var back := size.z - thick
	body.box(Vector3(0, size.y / 2.0, -thick / 2.0), Vector3(size.x, size.y, back), case)
	body.quad(Vector3(-size.x / 2.0 + 2.0, 2.0, back / 2.0 - thick / 2.0 + 0.1),
		Vector3(size.x / 2.0 - 2.0, 2.0, back / 2.0 - thick / 2.0 + 0.1),
		Vector3(size.x / 2.0 - 2.0, size.y - 2.0, back / 2.0 - thick / 2.0 + 0.1),
		Vector3(-size.x / 2.0 + 2.0, size.y - 2.0, back / 2.0 - thick / 2.0 + 0.1), tray)
	# The spine: a lighter band down the left side, where its title would be.
	body.quad(Vector3(-size.x / 2.0 - 0.1, size.y * 0.3, -thick / 2.0 - back * 0.3),
		Vector3(-size.x / 2.0 - 0.1, size.y * 0.3, -thick / 2.0 + back * 0.3),
		Vector3(-size.x / 2.0 - 0.1, size.y * 0.85, -thick / 2.0 + back * 0.3),
		Vector3(-size.x / 2.0 - 0.1, size.y * 0.85, -thick / 2.0 - back * 0.3), case.lightened(0.35))

	var lid := Sculpt.new()
	lid.box(Vector3(size.x / 2.0, size.y / 2.0, -thick / 2.0), Vector3(size.x, size.y, thick), front)
	# Inside the lid: its own colour, and a booklet.
	lid.quad(Vector3(size.x - 6.0, 6.0, -thick - 0.2), Vector3(6.0, 6.0, -thick - 0.2),
		Vector3(6.0, size.y - 6.0, -thick - 0.2), Vector3(size.x - 6.0, size.y - 6.0, -thick - 0.2), cover)
	lid.quad(Vector3(size.x - 14.0, 14.0, -thick - 0.4), Vector3(14.0, 14.0, -thick - 0.4),
		Vector3(14.0, size.y - 14.0, -thick - 0.4), Vector3(size.x - 14.0, size.y - 14.0, -thick - 0.4),
		Color("f1efe8"))
	var label := Sculpt.new()
	var h := art / 2.0
	label.picture(Vector3(middle.x - h, middle.y - h, 0.3), Vector3(middle.x + h, middle.y - h, 0.3),
		Vector3(middle.x + h, middle.y + h, 0.3), Vector3(middle.x - h, middle.y + h, 0.3))

	var made := {"body": body.mesh(), "lid_sculpt": lid, "label": label.mesh(), "size": size,
		"thick": thick, "inside_kind": inside}
	var room := minf(size.x, size.y) - 10.0
	match inside:
		"disc":
			var disc := _disc(room / 2.0)
			made.inside = disc[0]
			made.print = disc[1]
		"cart":
			var s := Sculpt.new()
			s.box(Vector3(0, 0, -3), Vector3(room * 0.7, room * 0.82, 6), Color("8f919c"))
			s.box(Vector3(0, room * 0.41 - 4.0, 0.2), Vector3(room * 0.5, 3, 0.6), Color("6d6f78"))
			made.inside = s.mesh()
			var p := Sculpt.new()
			var side := room * 0.56
			p.picture(Vector3(-side / 2.0, -side / 2.0 - 4.0, 0.4), Vector3(side / 2.0, -side / 2.0 - 4.0, 0.4),
				Vector3(side / 2.0, side / 2.0 - 4.0, 0.4), Vector3(-side / 2.0, side / 2.0 - 4.0, 0.4))
			made.print = p.mesh()
		"tape":
			var s := Sculpt.new()
			s.box(Vector3(0, 0, -8), Vector3(86, 52, 16), Color("15161a"))
			for side: float in [-1.0, 1.0]:
				s.at = Transform3D(Basis.IDENTITY, Vector3(side * 22.0, -4.0, 0.2))
				s.ring(4.0, 11.0, 0.0, 12, Color("ecebe6"))
				s.at = Transform3D.IDENTITY
			made.inside = s.mesh()
			var p := Sculpt.new()
			p.tri(Vector3(-30, 9, 0.3), Vector3(30, 9, 0.3), Vector3(30, 23, 0.3), Color.WHITE,
				Vector2(0, 0.62), Vector2(1, 0.62), Vector2(1, 0.38))
			p.tri(Vector3(-30, 9, 0.3), Vector3(30, 23, 0.3), Vector3(-30, 23, 0.3), Color.WHITE,
				Vector2(0, 0.62), Vector2(1, 0.38), Vector2(0, 0.38))
			made.print = p.mesh()
	return made


## A disc of `radius`: [the disc, its printed face carrying the cover]. Silver with a
## rainbow in it where the print does not reach, and a clear middle with a hole.
static func _disc(radius: float) -> Array:
	var s := Sculpt.new()
	const SIDES := 32
	s.ring(radius * 0.14, radius * 0.32, 0.4, SIDES, Color("dfe5e8"))
	s.ring(radius * 0.32, radius, 0.4, SIDES, func(angle: float) -> Color:
		return Color.from_hsv(fposmod(angle / TAU * 2.0, 1.0), 0.22, 0.95))
	s.wall(radius, 0.0, 0.4, SIDES, Color("b8bec4"))
	var p := Sculpt.new()
	var inner := radius * 0.34
	var outer := radius * 0.93
	for i in SIDES:
		var a := TAU * i / SIDES
		var b := TAU * (i + 1) / SIDES
		var points := [Vector2(cos(a), sin(a)) * inner, Vector2(cos(a), sin(a)) * outer,
			Vector2(cos(b), sin(b)) * outer, Vector2(cos(b), sin(b)) * inner]
		var uvs := []
		for point: Vector2 in points:
			uvs.append(Vector2(0.5 + point.x / (2.0 * outer), 0.5 - point.y / (2.0 * outer)))
		var c := []
		for point: Vector2 in points:
			c.append(Vector3(point.x, point.y, 0.6))
		p.tri(c[0], c[1], c[2], Color.WHITE, uvs[0], uvs[1], uvs[2])
		p.tri(c[0], c[2], c[3], Color.WHITE, uvs[0], uvs[2], uvs[3])
	return [s.mesh(), p.mesh()]


## A flat band printed on a lid's face, in the lid's frame. One printed later lies
## over one printed before it (`layer` 1 over 0), and the picture over them all.
static func _band(s: Sculpt, rect: Rect2, colour: Color, layer := 0) -> void:
	var z := 0.1 + layer * 0.08
	s.quad(Vector3(rect.position.x, rect.position.y, z), Vector3(rect.end.x, rect.position.y, z),
		Vector3(rect.end.x, rect.end.y, z), Vector3(rect.position.x, rect.end.y, z), colour)


## Four bands round a square on a lid's face, `wide` across.
static func _frame(s: Sculpt, rect: Rect2, wide: float, colour: Color) -> void:
	_band(s, Rect2(rect.position.x - wide, rect.position.y - wide, rect.size.x + wide * 2.0, wide), colour)
	_band(s, Rect2(rect.position.x - wide, rect.end.y, rect.size.x + wide * 2.0, wide), colour)
	_band(s, Rect2(rect.position.x - wide, rect.position.y, wide, rect.size.y), colour)
	_band(s, Rect2(rect.end.x, rect.position.y, wide, rect.size.y), colour)


# ------------------------------------------------------------------------ the shop

## Builds the shop for the colours and the number of games: the street and the front,
## the room, the games' shelf (long enough for every game in the widest box), and the
## shelves across from it.
func _build() -> void:
	if _colours.is_empty():
		return
	var made := "%s %d" % [str(_colours), _count]
	if made == _built:
		return
	_built = made
	var games := maxf(_count * (WIDEST + GAP) - GAP, WIDEST)
	var depth := maxf(AISLE_FROM + games + SIDE + BAY + 300.0, 1500.0)
	for parent: Node in [self, _street]:
		for child in parent.get_children():
			if child.has_meta("poster"):
				child.queue_free()
	_posters.clear()
	_outside.mesh = _street_and_front()
	_inside.mesh = _room_mesh(depth)
	_build_doors()
	var random := RandomNumberGenerator.new()
	random.seed = 20261209
	var unit := Sculpt.new()
	var from := -AISLE_FROM + 20.0
	_shelves(unit, from, depth - AISLE_FROM - 20.0, -SIDE, games + SIDE, random, "GAMES")
	_unit.mesh = unit.mesh()
	# Across the aisle: the shop's own stock, from the counter to the back wall.
	var far := Sculpt.new()
	far.at = Transform3D(Basis(Vector3.UP, -PI / 2.0), Vector3(RIGHT_WALL - 50.0, 0, -depth + 20.0))
	_shelves(far, 0.0, depth - 340.0, 0.0, 0.0, random, "SALE")
	far.at = Transform3D.IDENTITY
	_counter(far)
	_far_unit.mesh = far.mesh()
	# The posters: two in each window, two over the counter, two on the back wall.
	for x: float in [-430.0, -290.0, 290.0, 430.0]:
		_poster(Transform3D(Basis(Vector3.UP, 0.12 * signf(-x)), Vector3(x, 70, -46)), 104.0, _street)
	for z: float in [-110.0, -230.0]:
		_poster(Transform3D(Basis(Vector3.UP, -PI / 2.0), Vector3(RIGHT_WALL - 1.0, 190, z)), 96.0, self)
	for x: float in [-170.0, 10.0]:
		_poster(Transform3D(Basis.IDENTITY, Vector3(x, 200, -depth + 1.0)), 150.0, self)
	_dress_posters()


## The street, the pavement, and the shop's front: a painted shopfront in the accent
## with the windows and the doors in it, awnings, the sign, and the wall above.
func _street_and_front() -> ArrayMesh:
	var c := _colours
	var s := Sculpt.new()
	var shell: Color = c.shell
	var front: Color = c.bezel
	var wall: Color = shell.lerp(c.bezel, 0.22)
	var pave: Color = shell.lerp(c["field-dark"], 0.55)
	var road: Color = shell.darkened(0.35)
	# The pavement, in flags, the kerb, and the road.
	_floor(s, Rect2(-1800, 0, 3600, 260), 0.0, 80.0, pave, pave.darkened(0.12))
	s.box(Vector3(0, -7, 263), Vector3(3600, 14, 6), c.mist.darkened(0.3))
	s.quad(Vector3(-1800, -14, 2400), Vector3(1800, -14, 2400), Vector3(1800, -14, 266), Vector3(-1800, -14, 266), road)
	for i in 12:
		s.quad(Vector3(-1500.0 + i * 280.0, -13.8, 700), Vector3(-1380.0 + i * 280.0, -13.8, 700),
			Vector3(-1380.0 + i * 280.0, -13.8, 686), Vector3(-1500.0 + i * 280.0, -13.8, 686), c.bone.darkened(0.3))

	# The front: the wall above, and the painted shopfront round the openings.
	_wall(s, Rect2(-FRONT, DOOR_HIGH + 28.0, FRONT * 2.0, WALL_TOP - DOOR_HIGH - 28.0), 0.0, wall)
	for y in range(int(DOOR_HIGH) + 46, int(WALL_TOP), 18):  # the courses of its bricks
		s.quad(Vector3(-FRONT, y, 0.2), Vector3(FRONT, y, 0.2), Vector3(FRONT, y + 2.0, 0.2),
			Vector3(-FRONT, y + 2.0, 0.2), wall.darkened(0.25))
	s.box(Vector3(0, WALL_TOP + 8.0, 8), Vector3(FRONT * 2.0 + 30.0, 16, 16), c.mist.darkened(0.2))
	_wall(s, Rect2(-FRONT, 0, FRONT - WINDOW.y, DOOR_HIGH + 28.0), 0.0, front)
	_wall(s, Rect2(WINDOW.y, 0, FRONT - WINDOW.y, DOOR_HIGH + 28.0), 0.0, front)
	_wall(s, Rect2(-WINDOW.y, DOOR_HIGH, WINDOW.y * 2.0, 28.0), 0.0, front)
	for side: float in [-1.0, 1.0]:
		var near := side * WINDOW.x
		var far := side * WINDOW.y
		_wall(s, Rect2(minf(near, far), 0, WINDOW.y - WINDOW.x, WINDOW.z), 0.0, front)
		_wall(s, Rect2(minf(side * DOOR, near), 0, WINDOW.x - DOOR, DOOR_HIGH), 0.0, front)
		_wall(s, Rect2(minf(near, far), WINDOW.w, WINDOW.y - WINDOW.x, DOOR_HIGH - WINDOW.w), 0.0, front)
		# The windows' frames, sills and the step in each where its posters stand.
		var middle := side * (WINDOW.x + WINDOW.y) / 2.0
		var wide := WINDOW.y - WINDOW.x
		s.box(Vector3(middle, WINDOW.w - 3.0, -2), Vector3(wide, 6, 8), c.bone)
		s.box(Vector3(middle, WINDOW.z + 3.0, -2), Vector3(wide, 6, 8), c.bone)
		s.box(Vector3(near + side * 3.0, (WINDOW.z + WINDOW.w) / 2.0, -2), Vector3(6, WINDOW.w - WINDOW.z, 8), c.bone)
		s.box(Vector3(far - side * 3.0, (WINDOW.z + WINDOW.w) / 2.0, -2), Vector3(6, WINDOW.w - WINDOW.z, 8), c.bone)
		s.box(Vector3(middle, (WINDOW.z + WINDOW.w) / 2.0, -2), Vector3(5, WINDOW.w - WINDOW.z, 6), c.bone)
		s.box(Vector3(middle, WINDOW.z - 4.0, 8), Vector3(wide + 20.0, 8, 18), c.bone.darkened(0.15))
		s.box(Vector3(middle, WINDOW.z - 18.0, -50), Vector3(wide, 36, 80), shell)
		# The jambs: the wall's thickness, seen through each opening.
		_reveal(s, Rect2(minf(near, far), WINDOW.z, wide, WINDOW.w - WINDOW.z), 16.0, front.darkened(0.3))
		for x: float in [-1.0, 1.0]:  # the easels the posters stand on
			s.box(Vector3(middle + x * 70.0 - side * 0.0, 40, -60), Vector3(4, 80, 4), c.mist.darkened(0.4))
		# An awning over each window, in stripes of the accent and the text's colour.
		_awning(s, side * (WINDOW.x - 10.0), side * (WINDOW.y + 10.0), WINDOW.w + 34.0, c)
		# A planter by the doors, with a bush in it.
		var pot := side * (DOOR + 40.0)
		s.box(Vector3(pot, 18, 34), Vector3(46, 36, 40), shell.lightened(0.1))
		s.box(Vector3(pot, 37, 34), Vector3(50, 4, 44), c.mist.darkened(0.3))
		for leaf in [Vector4(0, 52, 34, 40), Vector4(-12, 66, 30, 24), Vector4(10, 70, 38, 26), Vector4(0, 82, 32, 20)]:
			s.box(Vector3(pot + leaf.x, leaf.y, leaf.z), Vector3(leaf.w, leaf.w * 0.8, leaf.w * 0.8),
				Color("3e8e41") if int(leaf.y) % 4 == 0 else Color("2f6f33"))
	_reveal(s, Rect2(-DOOR, 0, DOOR * 2.0, DOOR_HIGH), 16.0, front.darkened(0.3))
	s.box(Vector3(0, DOOR_HIGH + 4.0, -3), Vector3(DOOR * 2.0, 8, 10), c.mist)  # the doors' top rail

	# The sign over the doors: the shop's name in blocks, a star each side.
	var sign := Rect2(-330, DOOR_HIGH + 30.0, 660, 86)
	s.box(Vector3(0, sign.get_center().y, 8), Vector3(sign.size.x, sign.size.y, 16), shell)
	_frame_box(s, sign, 16.0, 5.0, c.panel)
	_letters(s, "GAMES", Vector3(0, sign.get_center().y, 17), 10.0, 6.0, c.bone)
	for side: float in [-1.0, 1.0]:
		s.at = Transform3D(Basis.IDENTITY, Vector3(side * 250.0, sign.get_center().y, 19))
		for star_part in _star_boxes(4.4):
			s.box(star_part[0], star_part[1], c.bezel)
		s.at = Transform3D.IDENTITY
	# The windows upstairs: dark, but for one with its light on.
	for i in 4:
		var x := -540.0 + i * 360.0
		var lit := i == 2
		s.box(Vector3(x, 470, 0.5), Vector3(110, 120, 1), c.bone.darkened(0.55) if lit else shell.darkened(0.45))
		s.box(Vector3(x, 470, 1.5), Vector3(5, 120, 2), c.bone.darkened(0.1))
		s.box(Vector3(x, 470, 1.5), Vector3(110, 5, 2), c.bone.darkened(0.1))
		_frame_box(s, Rect2(x - 55.0, 410, 110, 120), 2.0, 6.0, c.bone.darkened(0.1))
		s.box(Vector3(x, 404, 6), Vector3(126, 6, 12), c.mist.darkened(0.2))
	return s.mesh()


## The room: the floor in squares, the walls, the ceiling and its lights, and at the
## back two arcade machines.
func _room_mesh(depth: float) -> ArrayMesh:
	var c := _colours
	var s := Sculpt.new()
	var light: Color = (c.shell as Color).lerp(c.mist, 0.35)
	var dark: Color = (c.shell as Color).lerp(c["field-dark"], 0.3)
	_floor(s, Rect2(LEFT_WALL, -depth, RIGHT_WALL - LEFT_WALL, depth - 16.0), 0.0, 80.0, light, dark)
	var wall: Color = c.field
	var back: Color = c["field-light"]
	for z in range(0, int(depth), 240):  # in pieces, so the haze is worked out along them
		var near := -float(z)
		var far := maxf(-float(z) - 240.0, -depth)
		var l := LEFT_WALL - 2.0
		var r := RIGHT_WALL + 2.0
		s.quad(Vector3(l, 0, near), Vector3(l, 0, far), Vector3(l, CEILING, far), Vector3(l, CEILING, near), wall)
		s.quad(Vector3(r, 0, far), Vector3(r, 0, near), Vector3(r, CEILING, near), Vector3(r, CEILING, far), wall)
		# A stripe in the accent along each, over the shelves.
		var y0 := TOP_Y + 12.0
		var y1 := TOP_Y + 18.0
		s.quad(Vector3(l + 0.3, y0, near), Vector3(l + 0.3, y0, far), Vector3(l + 0.3, y1, far),
			Vector3(l + 0.3, y1, near), c.bezel)
		s.quad(Vector3(r - 0.3, y0, far), Vector3(r - 0.3, y0, near), Vector3(r - 0.3, y1, near),
			Vector3(r - 0.3, y1, far), c.bezel)
		s.quad(Vector3(LEFT_WALL, CEILING, near), Vector3(LEFT_WALL, CEILING, far), Vector3(RIGHT_WALL, CEILING, far),
			Vector3(RIGHT_WALL, CEILING, near), (c.shell as Color).darkened(0.25))
	_wall(s, Rect2(LEFT_WALL, 0, RIGHT_WALL - LEFT_WALL, CEILING), -depth, back)
	s.quad(Vector3(LEFT_WALL, 300, -depth + 0.4), Vector3(RIGHT_WALL, 300, -depth + 0.4),
		Vector3(RIGHT_WALL, 306, -depth + 0.4), Vector3(LEFT_WALL, 306, -depth + 0.4), c.bezel)
	# The inside of the front, round the doors and the windows' backs.
	s.quad(Vector3(RIGHT_WALL, 0, -16), Vector3(LEFT_WALL, 0, -16), Vector3(LEFT_WALL, CEILING, -16),
		Vector3(RIGHT_WALL, CEILING, -16), wall.darkened(0.2))
	# The lights, in two rows down the shop.
	for z in range(120, int(depth) - 60, 260):
		for x: float in [-60.0, 230.0]:
			s.box(Vector3(x, CEILING - 3.0, -float(z)), Vector3(150, 6, 46), c.bone)
	# Two arcade machines against the back wall.
	for x: float in [170.0, 290.0]:
		var cab: Color = c.shell
		s.box(Vector3(x, 95, -depth + 36), Vector3(80, 190, 64), cab)
		s.box(Vector3(x, 140, -depth + 69), Vector3(62, 46, 2), c.panel)
		s.box(Vector3(x, 177, -depth + 69), Vector3(70, 16, 2), c.bezel)
		s.box(Vector3(x, 104, -depth + 78), Vector3(80, 8, 30), cab.lightened(0.15))
		s.box(Vector3(x - 14.0, 110, -depth + 82), Vector3(6, 6, 6), c.bezel)
		s.box(Vector3(x + 12.0, 110, -depth + 82), Vector3(6, 6, 6), c.bone)
	return s.mesh()


## A unit of shelves in its own frame (x along it, y up, z out towards the aisle), from
## x `from` to `to`: a closed cabinet below, the shelf the games stand on, a shelf
## above, and a sign along the top. Between `games_from` and `games_to` the lower shelf
## is left bare for the games; everywhere else stands the shop's own stock, spine out.
func _shelves(s: Sculpt, from: float, to: float, games_from: float, games_to: float,
		random: RandomNumberGenerator, word: String) -> void:
	var c := _colours
	var length := to - from
	var mid := (from + to) / 2.0
	var shell: Color = c.shell
	var back: Color = c["field-dark"]
	# Nearest first, as a pixel hidden by what is already drawn costs next to nothing:
	# the stock and the uprights, then the shelves, and the wall behind them last.
	# Uprights: at each end of the games, and every bay beyond them.
	var posts := []
	if games_to > games_from:
		posts.append(games_from)
		posts.append(games_to)
		var p := games_from - BAY
		while p > from + 40.0:
			posts.append(p)
			p -= BAY
		p = games_to + BAY
		while p < to - 40.0:
			posts.append(p)
			p += BAY
	else:
		var p := from + BAY
		while p < to - 40.0:
			posts.append(p)
			p += BAY
	posts.append(from)
	posts.append(to)
	posts.sort()
	for post: float in posts:
		s.box(Vector3(post, TOP_Y / 2.0, -23), Vector3(8, TOP_Y, 54), c.mist.darkened(0.55))
	for i in posts.size() - 1:
		var a: float = posts[i] + 8.0
		var b: float = posts[i + 1] - 8.0
		_stock(s, a, b, UPPER_Y, Vector2(64, 82), random)
		if games_to > games_from and a >= games_from - 1.0 and b <= games_to + 1.0:
			continue  # the games' own bay
		_stock(s, a, b, SHELF_Y, Vector2(96, 132), random)
	# The cabinet below the games, closed, and its kick plate.
	s.box(Vector3(mid, 42, -23), Vector3(length, 84, 54), shell)
	s.quad(Vector3(from, 0, 4.2), Vector3(to, 0, 4.2), Vector3(to, 9, 4.2), Vector3(from, 9, 4.2), shell.darkened(0.45))
	var x := from + 120.0
	while x < to:
		s.quad(Vector3(x - 0.8, 16, 4.3), Vector3(x + 0.8, 16, 4.3), Vector3(x + 0.8, 76, 4.3),
			Vector3(x - 0.8, 76, 4.3), shell.darkened(0.3))
		x += 240.0
	# The shelf the games stand on, its lip, and the shelf above.
	s.box(Vector3(mid, 90, -24), Vector3(length, 12, 52), c.mist.darkened(0.45))
	s.box(Vector3(mid, 92, 5), Vector3(length, 16, 6), c.mist.darkened(0.15))
	s.box(Vector3(mid, UPPER_Y - 4.0, -22), Vector3(length, 8, 56), c.mist.darkened(0.45))
	s.box(Vector3(mid, UPPER_Y - 5.0, 7), Vector3(length, 14, 4), c.mist.darkened(0.15))
	# The sign along the top, the word on it every so often over the games.
	s.box(Vector3(mid, TOP_Y - 16.0, -20), Vector3(length, 32, 60), shell)
	s.quad(Vector3(from, TOP_Y - 30.0, 10.1), Vector3(to, TOP_Y - 30.0, 10.1), Vector3(to, TOP_Y - 27.0, 10.1),
		Vector3(from, TOP_Y - 27.0, 10.1), c.bezel)
	s.quad(Vector3(from, TOP_Y - 5.0, 10.1), Vector3(to, TOP_Y - 5.0, 10.1), Vector3(to, TOP_Y - 2.0, 10.1),
		Vector3(from, TOP_Y - 2.0, 10.1), c.bezel)
	var at := from + 350.0
	if games_to > games_from:
		at = (games_from + minf(games_to, games_from + 600.0)) / 2.0
	while at < to - 150.0:
		_letters(s, word, Vector3(at, TOP_Y - 16.0, 10.2), 2.6, 1.2, c.bone)
		at += 700.0
	# The wall behind, its slats drawn before it.
	var y := SHELF_Y + 22.0
	while y < TOP_Y - 10.0:
		s.quad(Vector3(from, y, BACK_Z + 0.2), Vector3(to, y, BACK_Z + 0.2), Vector3(to, y + 2.5, BACK_Z + 0.2),
			Vector3(from, y + 2.5, BACK_Z + 0.2), back.darkened(0.22))
		y += 26.0
	s.quad(Vector3(from, SHELF_Y, BACK_Z), Vector3(to, SHELF_Y, BACK_Z), Vector3(to, TOP_Y, BACK_Z),
		Vector3(from, TOP_Y, BACK_Z), back)

## A row of the shop's own boxes stood spine out on a shelf at height `y`, from x
## `from` to `to`, with a gap here and there where some were sold.
static func _stock(s: Sculpt, from: float, to: float, y: float, tall: Vector2, random: RandomNumberGenerator) -> void:
	var x := from
	while x < to:
		if random.randf() < 0.06:
			x += random.randf_range(18.0, 60.0)
			continue
		var wide := random.randf_range(9.0, 24.0)
		if x + wide > to:
			break
		var high := random.randf_range(tall.x, tall.y)
		var colour := Color(SPINES[random.randi() % SPINES.size()]).darkened(random.randf_range(0.2, 0.4))
		var mid := x + wide / 2.0
		s.box(Vector3(mid, y + high / 2.0, -24), Vector3(wide - 0.8, high, 44), colour)
		var band := colour.lightened(0.3) if random.randf() < 0.5 else colour.darkened(0.35)
		s.quad(Vector3(x + 0.4, y + high - 16.0, -1.9), Vector3(x + wide - 1.2, y + high - 16.0, -1.9),
			Vector3(x + wide - 1.2, y + high - 6.0, -1.9), Vector3(x + 0.4, y + high - 6.0, -1.9), band)
		var words := high * random.randf_range(0.3, 0.5)
		s.quad(Vector3(mid - 1.5, y + 18.0, -1.9), Vector3(mid + 1.5, y + 18.0, -1.9),
			Vector3(mid + 1.5, y + 18.0 + words, -1.9), Vector3(mid - 1.5, y + 18.0 + words, -1.9),
			colour.lightened(0.55))
		x += wide + random.randf_range(0.0, 1.2)


## The counter by the door, with its till, in the frame `s` is in.
func _counter(s: Sculpt) -> void:
	var c := _colours
	s.box(Vector3(325, 48, -165), Vector3(150, 96, 220), c.panel.darkened(0.25))
	s.box(Vector3(318, 98, -165), Vector3(170, 6, 232), c.bone.darkened(0.1))
	s.box(Vector3(330, 120, -150), Vector3(50, 40, 60), c.shell)
	s.box(Vector3(304, 130, -150), Vector3(2, 26, 44), c.panel)
	s.box(Vector3(249.6, 48, -165), Vector3(1, 70, 200), c.bezel)


## The doors: two panes of glass in frames, side by side, that slide apart.
func _build_doors() -> void:
	var c := _colours
	for i in 2:
		var side := -1.0 if i == 0 else 1.0
		var s := Sculpt.new()
		var middle := side * DOOR / 2.0
		var glass: Color = (c.shell as Color).lerp(c.field, 0.4)
		s.box(Vector3(middle, DOOR_HIGH / 2.0, -6), Vector3(DOOR - 6.0, DOOR_HIGH - 6.0, 1), glass)
		_frame_box(s, Rect2(middle - DOOR / 2.0, 0, DOOR, DOOR_HIGH), -6.0, 7.0, c.mist)
		s.quad(Vector3(middle - 30.0, 40, -4.9), Vector3(middle - 18.0, 40, -4.9),
			Vector3(middle + 28.0, 200, -4.9), Vector3(middle + 16.0, 200, -4.9), glass.lightened(0.25))
		s.box(Vector3(side * 10.0, 110, -2), Vector3(4, 70, 4), c.mist.lightened(0.2))
		if i == 1:  # OPEN, on a card on the right-hand door
			s.box(Vector3(middle + 4.0, 168, -4.6), Vector3(62, 24, 0.8), c.bone)
			_letters(s, "OPEN", Vector3(middle + 4.0, 168, -4.0), 2.4, 0.6, c.bezel)
		_doors[i].mesh = s.mesh()


## A poster: a game's cover, `side` square, in a frame, placed by `where` (facing its +z).
func _poster(where: Transform3D, side: float, parent: Node3D) -> void:
	var frame := Sculpt.new()
	frame.at = where
	frame.box(Vector3(0, side / 2.0, -2), Vector3(side + 10.0, side + 10.0, 3), _colours.shell)
	var holder := _piece(frame.mesh(), _solid, parent)
	holder.set_meta("poster", true)
	var picture := Sculpt.new()
	picture.at = where
	var h := side / 2.0
	picture.picture(Vector3(-h, 0, 0), Vector3(h, 0, 0), Vector3(h, side, 0), Vector3(-h, side, 0))
	var material := _material(_picture_shader, 0)
	material.set_shader_parameter("haze", _rgb(_colours.field))
	material.set_shader_parameter("art", _blank)
	var shown := _piece(picture.mesh(), material, parent)
	shown.set_meta("poster", true)
	_posters.append(material)


# ------------------------------------------------------------------ building pieces

## A floor of squares in two colours, at height y, over `rect` (x along it, y as z).
static func _floor(s: Sculpt, rect: Rect2, y: float, side: float, a: Color, b: Color) -> void:
	var columns := ceili(rect.size.x / side)
	var rows := ceili(rect.size.y / side)
	for i in columns:
		for j in rows:
			var x0 := rect.position.x + i * side
			var z0 := rect.position.y + j * side
			var x1 := minf(x0 + side, rect.end.x)
			var z1 := minf(z0 + side, rect.end.y)
			s.quad(Vector3(x0, y, z1), Vector3(x1, y, z1), Vector3(x1, y, z0), Vector3(x0, y, z0),
				a if (i + j) % 2 == 0 else b)


## A flat wall facing +z at z, over `rect` (x and y).
static func _wall(s: Sculpt, rect: Rect2, z: float, colour: Color) -> void:
	s.quad(Vector3(rect.position.x, rect.position.y, z), Vector3(rect.end.x, rect.position.y, z),
		Vector3(rect.end.x, rect.end.y, z), Vector3(rect.position.x, rect.end.y, z), colour)


## The inside faces of an opening `rect` in a wall at z = 0, `deep` into it.
static func _reveal(s: Sculpt, rect: Rect2, deep: float, colour: Color) -> void:
	var l := rect.position.x
	var r := rect.end.x
	var b := rect.position.y
	var t := rect.end.y
	s.quad(Vector3(l, b, 0), Vector3(l, b, -deep), Vector3(l, t, -deep), Vector3(l, t, 0), colour)
	s.quad(Vector3(r, b, -deep), Vector3(r, b, 0), Vector3(r, t, 0), Vector3(r, t, -deep), colour)
	s.quad(Vector3(l, t, 0), Vector3(l, t, -deep), Vector3(r, t, -deep), Vector3(r, t, 0), colour.darkened(0.2))
	if b > 0.0:
		s.quad(Vector3(l, b, -deep), Vector3(l, b, 0), Vector3(r, b, 0), Vector3(r, b, -deep), colour.lightened(0.1))


## Four bars round `rect` (x and y) standing out of z, `wide` across.
static func _frame_box(s: Sculpt, rect: Rect2, z: float, wide: float, colour: Color) -> void:
	var middle := rect.get_center()
	for side: float in [-1.0, 1.0]:
		s.box(Vector3(middle.x, middle.y + side * (rect.size.y - wide) / 2.0, z + 1.5),
			Vector3(rect.size.x, wide, 3), colour)
		s.box(Vector3(middle.x + side * (rect.size.x - wide) / 2.0, middle.y, z + 1.5),
			Vector3(wide, rect.size.y - wide * 2.0, 3), colour)


## A striped awning from x `a` to `b`, from the wall at height `top` sloping out and
## down, with a hanging edge.
static func _awning(s: Sculpt, a: float, b: float, top: float, c: Dictionary) -> void:
	var from := minf(a, b)
	var to := maxf(a, b)
	const STRIPES := 9
	const OUT := 70.0
	const DROP := 36.0
	var step := (to - from) / STRIPES
	for i in STRIPES:
		var x0 := from + i * step
		var x1 := x0 + step
		var colour: Color = c.bezel if i % 2 == 0 else c.bone
		s.quad(Vector3(x0, top - DROP, OUT), Vector3(x1, top - DROP, OUT), Vector3(x1, top, 0), Vector3(x0, top, 0), colour)
		s.quad(Vector3(x1, top - DROP, OUT), Vector3(x0, top - DROP, OUT), Vector3(x0, top, 0), Vector3(x1, top, 0),
			colour.darkened(0.45))
		s.quad(Vector3(x0, top - DROP - 14.0, OUT), Vector3(x1, top - DROP - 14.0, OUT), Vector3(x1, top - DROP, OUT),
			Vector3(x0, top - DROP, OUT), colour)
		s.quad(Vector3(x1, top - DROP - 14.0, OUT - 0.2), Vector3(x0, top - DROP - 14.0, OUT - 0.2),
			Vector3(x0, top - DROP, OUT - 0.2), Vector3(x1, top - DROP, OUT - 0.2), colour.darkened(0.45))
	for x: float in [from, to]:
		s.tri(Vector3(x, top, 0), Vector3(x, top - DROP, OUT), Vector3(x, top - DROP - 14.0, OUT), c.bone.darkened(0.3))
		s.tri(Vector3(x, top, 0), Vector3(x, top - DROP - 14.0, OUT), Vector3(x, top - DROP, OUT), c.bone.darkened(0.3))


## Words in blocks, `block` a square, `deep` thick, their middle at `middle`, facing +z.
static func _letters(s: Sculpt, text: String, middle: Vector3, block: float, deep: float, colour: Color) -> void:
	var count := text.length()
	var across := (count * 5 + (count - 1)) * block
	for k in count:
		var rows: Array = GLYPHS.get(text[k], [])
		var left := middle.x - across / 2.0 + k * 6.0 * block
		for y in rows.size():
			var row: String = rows[y]
			var x := 0
			while x < row.length():
				if row[x] != "#":
					x += 1
					continue
				var run := 0
				while x + run < row.length() and row[x + run] == "#":
					run += 1
				s.box(Vector3(left + (x + run / 2.0) * block, middle.y + (3.0 - y) * block, middle.z + deep / 2.0),
					Vector3(run * block, block, deep), colour)
				x += run


## A star as blocks: [[middle, size], ...], `block` a square.
static func _star_boxes(block: float) -> Array:
	var parts := []
	var rows := Cartridges.STAR_ROWS.size()
	for y in rows:
		var row: String = Cartridges.STAR_ROWS[y]
		var x := 0
		while x < row.length():
			if row[x] != "#":
				x += 1
				continue
			var run := 0
			while x + run < row.length() and row[x + run] == "#":
				run += 1
			parts.append([Vector3((x + run / 2.0 - row.length() / 2.0) * block, (rows / 2.0 - y - 0.5) * block, 0),
				Vector3(run * block, block, block * 1.4)])
			x += run
	return parts


func _piece(mesh: Mesh, material: Material, parent: Node) -> MeshInstance3D:
	var piece := MeshInstance3D.new()
	piece.mesh = mesh
	piece.material_override = material
	piece.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(piece)
	return piece


static func _material(shader: Shader, priority: int) -> ShaderMaterial:
	var material := ShaderMaterial.new()
	material.shader = shader
	material.render_priority = priority
	material.set_shader_parameter("haze_at", HAZE)
	return material


static func _rgb(colour: Color) -> Vector3:
	return Vector3(colour.r, colour.g, colour.b)


static func _smooth(t: float) -> float:
	t = clampf(t, 0.0, 1.0)
	return t * t * (3.0 - 2.0 * t)


## Quick, then slowing to a stop: for a lid swinging open.
static func _out(t: float) -> float:
	var u := 1.0 - clampf(t, 0.0, 1.0)
	return 1.0 - u * u * u


## Past the end and back: for something that pops into place.
static func _back(t: float) -> float:
	var u := clampf(t, 0.0, 1.0) - 1.0
	return 1.0 + 2.70158 * u * u * u + 1.70158 * u * u
