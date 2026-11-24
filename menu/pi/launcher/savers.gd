extends RefCounted
## The screen savers: what the menu shows while it rests, in place of the dim logo
## (launcher.gd's _rest(); the Screen screen chooses one). Five small scenes that play
## themselves:
##
##   bounce   the console's logo off the walls, a new colour each time, a cheer for a corner
##   warp     a flight through the stars, with a wizard on a broom now and then
##   snake    a snake that finds its own food and grows until it shuts itself in
##   bricks   a bat and ball that knock down a wall of bricks
##   maze     a maze dug out of the dark, and a wizard who searches it for a gem
##
## Each is mostly black and never still, so nothing stays lit in one place on the TV, and
## each is drawn with small rectangles and small textures only: on this Pi a draw that
## covers the screen costs about 9 ms. They play on launcher.gd's 640 x 360 grid, inside
## the margin a TV cuts off. The launcher makes one, then calls step() and draw() each
## frame. CONSOLE_SAVER_TRACE=1 prints the frames drawn every ten seconds.

const U := 3.0  # screen pixels to a grid square, as in launcher.gd
const GRID := Vector2(640, 360)

const NAMES := ["bounce", "warp", "snake", "bricks", "maze"]
## With any other choice ("shuffle"), a different one of NAMES takes over this often.
const SHUFFLE_EVERY := 180.0

# The case's colours (launcher.gd), and a few more for the games.
const SHELL := Color("222326")
const BEZEL := Color("f2796b")
const PANEL := Color("34bdb5")
const PANEL_DARK := Color("1f8f8a")
const BONE := Color("f5efe2")
const MIST := Color("a9d9d3")
const AMBER := Color("f2c14e")
const PLUM := Color("9a78d0")
const PLUM_DARK := Color("6f52a6")
const LEAF := Color("7bc86c")
const SKIN := Color("f1c9a5")
const STRAW := Color("d9a441")
const WOOD := Color("a8713a")

var which := ""  # the one playing now: one of NAMES
var _choice := ""  # what was asked for: one of NAMES, or "shuffle"
var _scene: Scene
var _font: Font
var _font_size := 0
var _age := 0.0  # seconds this one has played
var _trace := false
var _frames := 0  # drawn since the trace's last line
var _traced := 0  # when that was, in milliseconds


func _init(choice: String, font: Font, font_size: int) -> void:
	_choice = choice
	_font = font
	_font_size = font_size
	_trace = OS.has_environment("CONSOLE_SAVER_TRACE")
	_traced = Time.get_ticks_msec()
	_begin()


func _begin() -> void:
	var next := _choice
	if not next in NAMES:  # a different one each time
		next = String(NAMES.filter(func(name: String) -> bool: return name != which).pick_random())
	which = next
	_age = 0.0
	match which:
		"bounce":
			_scene = Bounce.new()
		"warp":
			_scene = Warp.new()
		"snake":
			_scene = Snake.new()
		"bricks":
			_scene = Bricks.new()
		_:
			_scene = Maze.new()
	_scene.font = _font
	_scene.font_size = _font_size
	_scene.begin()


## How many games the scene has finished (walls hit, for bounce; riders, for warp).
func rounds() -> int:
	return _scene.rounds


func step(delta: float) -> void:
	delta = minf(delta, 0.1)  # a long frame is not a long jump
	_age += delta
	if not _choice in NAMES and _age >= SHUFFLE_EVERY:
		_begin()
	_scene.step(delta)
	if _trace:
		var now := Time.get_ticks_msec()
		if now - _traced >= 10000:
			print("[saver] %s: %d frames in %.1f s" % [which, _frames, (now - _traced) / 1000.0])
			_traced = now
			_frames = 0


## Draws it on the launcher's canvas. `bleed` is the whole screen, in layout pixels.
func draw(canvas: CanvasItem, bleed: Rect2) -> void:
	_frames += 1
	_scene.draw(canvas, Rect2(bleed.position / U, bleed.size / U))


## What the five have in common: the helpers they draw with, in grid squares.
class Scene:
	var font: Font
	var font_size := 0
	var rounds := 0

	func begin() -> void:
		pass

	func step(_delta: float) -> void:
		pass

	func draw(_canvas: CanvasItem, _bleed: Rect2) -> void:
		pass

	## A rectangle. Its corner is rounded to a screen pixel, not a grid square, so slow
	## things move smoothly.
	func box(canvas: CanvasItem, x: float, y: float, w: float, h: float, colour: Color) -> void:
		canvas.draw_rect(Rect2((Vector2(x, y) * U).round(), Vector2(w, h) * U), colour)

	func stamp(canvas: CanvasItem, texture: Texture2D, x: float, y: float, tint := Color.WHITE) -> void:
		canvas.draw_texture(texture, (Vector2(x, y) * U).round(), tint)

	## Pixel art from rows of letters, each pixel `grow` grid squares across.
	func art(rows: Array, colours: Dictionary, grow: int, flip := false) -> ImageTexture:
		var image := Image.create(String(rows[0]).length(), rows.size(), false, Image.FORMAT_RGBA8)
		for y in rows.size():
			var row: String = rows[y]
			for x in row.length():
				if colours.has(row[x]):
					image.set_pixel(x, y, colours[row[x]])
		if flip:
			image.flip_x()
		var scale := grow * int(U)
		image.resize(image.get_width() * scale, image.get_height() * scale, Image.INTERPOLATE_NEAREST)
		return ImageTexture.create_from_image(image)

	## Small squares thrown out from a point, which fall and go out: `bits` is theirs.
	func burst(bits: Array[Dictionary], at: Vector2, count: int, speed: float, colours: Array, life: float) -> void:
		for i in count:
			var way := randf() * TAU
			bits.append({
				"at": at, "going": Vector2(cos(way), sin(way)) * speed * randf_range(0.4, 1.0),
				"colour": colours[i % colours.size()], "left": life * randf_range(0.6, 1.0),
			})

	func step_bits(bits: Array[Dictionary], delta: float, fall: float) -> void:
		for i in range(bits.size() - 1, -1, -1):
			var bit := bits[i]
			bit.left -= delta
			if bit.left <= 0.0:
				bits.remove_at(i)
				continue
			bit.going.y += fall * delta
			bit.at += bit.going * delta

	func draw_bits(canvas: CanvasItem, bits: Array[Dictionary], size: Vector2) -> void:
		for bit in bits:
			box(canvas, bit.at.x - size.x / 2.0, bit.at.y - size.y / 2.0, size.x, size.y, bit.colour)


# --------------------------------------------------------------------------- bounce

## The console's logo crosses the screen and comes back off every wall in a new colour.
## Both walls at once is a corner: it cheers, and counts them.
class Bounce extends Scene:
	const PIXEL := 2  # grid squares to a pixel of art/icon.png (34 x 28)
	const SPEED := Vector2(64, 46)  # grid squares a second
	const TINTS := 6
	const GHOSTS := 4  # the faint logos that follow it
	const CORNER_WITHIN := 0.07  # seconds between the two walls of a corner: about a logo pixel off
	const CHEER_FOR := 3.0

	var _logos: Array[ImageTexture] = []  # the logo, its colours turned round the wheel
	var _size := Vector2(34, 28) * PIXEL
	var _at := Vector2.ZERO
	var _going := Vector2.ZERO
	var _tint := 0
	var _since := Vector2(9, 9)  # seconds since it hit a side wall, and the top or bottom
	var _corners := 0
	var _cheer := 0.0  # seconds of cheering left
	var _ghosts: Array[Vector2] = []  # where it was, newest first
	var _ghosted := 0.0
	var _bits: Array[Dictionary] = []

	func begin() -> void:
		var icon := Image.load_from_file(ProjectSettings.globalize_path("res://art/icon.png"))
		if icon == null:  # a plain block, then
			icon = Image.create(34, 28, false, Image.FORMAT_RGBA8)
			icon.fill(PANEL)
		icon.convert(Image.FORMAT_RGBA8)
		_size = Vector2(icon.get_size()) * PIXEL
		for i in TINTS:
			var image := Image.new()
			image.copy_from(icon)
			for y in image.get_height():
				for x in image.get_width():
					var colour := image.get_pixel(x, y)
					if colour.a > 0.0 and i > 0:
						colour.h = fposmod(colour.h + float(i) / TINTS, 1.0)
						image.set_pixel(x, y, colour)
			image.resize(image.get_width() * PIXEL * int(U), image.get_height() * PIXEL * int(U), Image.INTERPOLATE_NEAREST)
			_logos.append(ImageTexture.create_from_image(image))
		var room := GRID - _size
		_at = Vector2(randf() * room.x, randf() * room.y)
		_going = SPEED * Vector2([-1.0, 1.0].pick_random(), [-1.0, 1.0].pick_random())

	func step(delta: float) -> void:
		_since += Vector2(delta, delta)
		_cheer = maxf(_cheer - delta, 0.0)
		step_bits(_bits, delta, 260.0)
		_ghosted += delta
		if _ghosted >= 0.07:
			_ghosted = 0.0
			_ghosts.push_front(_at)
			if _ghosts.size() > GHOSTS:
				_ghosts.pop_back()
		_at += _going * delta
		var room := GRID - _size
		if _at.x <= 0.0 or _at.x >= room.x:
			_at.x = clampf(_at.x, 0.0, room.x)
			# A little faster or slower off each wall, so it never settles into one path.
			_going.x = (SPEED.x if _at.x <= 0.0 else -SPEED.x) * randf_range(0.92, 1.08)
			_wall(0)
		if _at.y <= 0.0 or _at.y >= room.y:
			_at.y = clampf(_at.y, 0.0, room.y)
			_going.y = (SPEED.y if _at.y <= 0.0 else -SPEED.y) * randf_range(0.92, 1.08)
			_wall(1)

	## It has hit a wall: 0 a side, 1 the top or bottom.
	func _wall(axis: int) -> void:
		rounds += 1
		_tint = (_tint + 1) % TINTS
		if _since[1 - axis] < CORNER_WITHIN:
			_corner()
		else:
			_since[axis] = 0.0

	func _corner() -> void:
		_corners += 1
		_cheer = CHEER_FOR
		_since = Vector2(9, 9)
		burst(_bits, _at + _size / 2.0, 36, 190.0, [AMBER, BEZEL, PANEL, BONE, PLUM, LEAF], 1.6)

	func draw(canvas: CanvasItem, _bleed: Rect2) -> void:
		var tint := _tint if _cheer <= 0.0 else int(_cheer * 10.0) % TINTS
		for i in range(_ghosts.size() - 1, -1, -1):
			stamp(canvas, _logos[tint], _ghosts[i].x, _ghosts[i].y, Color(1, 1, 1, 0.06 * (GHOSTS - i)))
		stamp(canvas, _logos[tint], _at.x, _at.y)
		draw_bits(canvas, _bits, Vector2(4, 4))
		if _cheer > 0.0 and font != null:
			var words := "CORNER!" if _corners < 2 else "CORNER!  x%d" % _corners
			var width := font.get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x / U
			var x := clampf(_at.x + (_size.x - width) / 2.0, 4.0, GRID.x - width - 4.0)
			var baseline := _at.y - 6.0 if _at.y > 28.0 else _at.y + _size.y + 18.0
			canvas.draw_string(font, (Vector2(x, baseline) * U).round(), words, HORIZONTAL_ALIGNMENT_LEFT, -1,
				font_size, AMBER if int(_cheer * 6.0) % 2 == 0 else BONE)


# ----------------------------------------------------------------------------- warp

## Stars come out of the middle of the screen and past its edges, as from the window of
## a ship that slowly turns. Now and then a wizard crosses on a broom.
class Warp extends Scene:
	const STARS := 170
	const REACH := 120.0  # how far from the middle, in grid squares, the farthest stars start
	const NEAR := 0.6  # nearer than this a star has a tail
	const COLOURS := [BONE, BONE, BONE, MIST, MIST, AMBER, BEZEL, PANEL]
	const RIDER_SPEED := 88.0
	const RIDER_ROWS := [
		".........P..............",
		"........PPP.............",
		".......PPPP.............",
		"......PPPPPP............",
		".....PAAAAAAP...........",
		"...PPPPPPPPPPPP.........",
		".......FFFFF............",
		".......FFkFF............",
		"......CWWWWF............",
		".S...CCRWWWRR...........",
		"SSS.CCRRRWRRRFF.........",
		"SSSHHHHHHHHHHHHHHHHHHHH.",
		"SSS...RRRRRRR...........",
		".S.....RRRRR............",
		"........B.B.............",
	]

	var _stars: Array[Vector3] = []  # across and down from the middle, and how far (1 far, 0 here)
	var _tints: Array[Color] = []
	var _clock := 0.0
	var _speed := 0.26  # how fast the stars come, in distances a second
	var _screen := Rect2(Vector2.ZERO, GRID)  # the whole screen, as it was last drawn
	var _rider: Array[ImageTexture] = []  # flying right, flying left
	var _rider_way := 0  # 1 to the right, -1 to the left, 0 while there is none
	var _rider_x := 0.0
	var _rider_height := 0.0
	var _rider_in := 6.0  # seconds until the next one
	var _dust: Array[Dictionary] = []
	var _dusted := 0.0

	func begin() -> void:
		for i in STARS:
			_stars.append(Vector3(randf_range(-1, 1), randf_range(-1, 1), randf_range(0.08, 1.0)))
			_tints.append(COLOURS.pick_random())
		var colours := {"P": PLUM, "A": AMBER, "F": SKIN, "k": SHELL, "W": BONE, "R": PLUM_DARK, "C": BEZEL,
			"S": STRAW, "H": WOOD, "B": BEZEL}
		_rider = [art(RIDER_ROWS, colours, 2), art(RIDER_ROWS, colours, 2, true)]

	func step(delta: float) -> void:
		_clock += delta
		_speed = 0.24 + 0.13 * sin(_clock * 0.31)  # it surges and eases
		var middle := _middle()
		var seen := _screen.grow(8.0)
		for i in _stars.size():
			var star := _stars[i]
			star.z -= _speed * delta
			# Past the edge of the screen, or here: another, far off.
			if star.z <= 0.06 or not seen.has_point(middle + Vector2(star.x, star.y) * REACH / star.z):
				star = Vector3(randf_range(-1, 1), randf_range(-1, 1), 1.0)
				_tints[i] = COLOURS.pick_random()
			_stars[i] = star
		step_bits(_dust, delta, 30.0)
		if _rider_way == 0:
			_rider_in -= delta
			if _rider_in <= 0.0:
				_rider_way = [-1, 1].pick_random()
				_rider_x = -60.0 if _rider_way > 0 else GRID.x + 12.0
				_rider_height = randf_range(70.0, 270.0)
			return
		_rider_x += _rider_way * RIDER_SPEED * delta
		_dusted += delta
		if _dusted >= 0.05:  # sparks off the broom's tail
			_dusted = 0.0
			var tail := _rider_at() + Vector2(2.0 if _rider_way > 0 else 46.0, 23.0)
			burst(_dust, tail, 1, 26.0, [[AMBER, BONE, BEZEL][randi() % 3]], 0.9)
		if _rider_x < -70.0 or _rider_x > GRID.x + 20.0:
			_rider_way = 0
			_rider_in = randf_range(16.0, 30.0)
			rounds += 1

	func _rider_at() -> Vector2:
		return Vector2(_rider_x, _rider_height + sin(_rider_x * 0.022) * 16.0)

	## Where the stars come from: it wanders, as the ship turns.
	func _middle() -> Vector2:
		return GRID / 2.0 + Vector2(sin(_clock * 0.11) * 110.0, sin(_clock * 0.17 + 1.3) * 45.0)

	func draw(canvas: CanvasItem, bleed: Rect2) -> void:
		_screen = bleed
		var middle := _middle()
		for i in _stars.size():
			var star := _stars[i]
			var across := Vector2(star.x, star.y) * REACH
			var at := middle + across / star.z
			var size := 1.0 if star.z > 0.7 else (2.0 if star.z > 0.45 else (3.0 if star.z > 0.25 else 4.0))
			var colour := _tints[i]
			colour.a = clampf(1.45 - star.z, 0.45, 1.0)
			if star.z < NEAR:  # its tail: where it was, fainter and smaller, longer in a surge
				for back: int in [2, 1]:
					var was := middle + across / (star.z + back * _speed * 0.045)
					var less := maxf(size - back, 1.0)
					box(canvas, was.x - less / 2.0, was.y - less / 2.0, less, less,
						Color(colour, colour.a * (0.5 if back == 1 else 0.25)))
			box(canvas, at.x - size / 2.0, at.y - size / 2.0, size, size, colour)
		draw_bits(canvas, _dust, Vector2(2, 2))
		if _rider_way != 0:
			var at := _rider_at()
			stamp(canvas, _rider[0 if _rider_way > 0 else 1], at.x, at.y)


# ---------------------------------------------------------------------------- snake

## A snake on a board of big squares. It takes the shortest way to its food and grows by
## three each time, until it has shut itself in: then it blinks, goes, and starts again.
class Snake extends Scene:
	const CELL := 20.0
	const ACROSS := 32
	const DOWN := 18
	const SLOW := 0.12  # seconds a move, for a short snake
	const FAST := 0.07  # and for a long one
	const GROWS := 3
	const BLINK_FOR := 1.1
	const DX := [1, 0, -1, 0]
	const DY := [0, 1, 0, -1]

	var _body: Array[int] = []  # its squares, head first
	var _taken := PackedByteArray()  # 1 where the snake is
	var _food := 0
	var _owed := 0  # squares still to grow by
	var _wait := 0.0  # seconds until the next move
	var _over := -1.0  # seconds since it was shut in, or -1
	var _clock := 0.0

	func begin() -> void:
		_body.clear()
		_taken.resize(ACROSS * DOWN)
		_taken.fill(0)
		var head := (DOWN / 2) * ACROSS + ACROSS / 2
		for i in 4:
			_body.append(head - i)
			_taken[head - i] = 1
		_owed = 0
		_over = -1.0
		_wait = 0.5
		_place_food()

	func _place_food() -> void:
		var free := PackedInt32Array()
		for cell in _taken.size():
			if _taken[cell] == 0:
				free.append(cell)
		_food = free[randi() % free.size()]

	func step(delta: float) -> void:
		_clock += delta
		if _over >= 0.0:
			_over += delta
			if _over >= BLINK_FOR:  # it goes, tail first
				for i in 3:
					if not _body.is_empty():
						_body.pop_back()
				if _body.is_empty():
					rounds += 1
					begin()
			return
		_wait -= delta
		while _wait <= 0.0 and _over < 0.0:
			_wait += lerpf(SLOW, FAST, minf(_body.size() / 120.0, 1.0))
			_move()

	func _move() -> void:
		var next := _next()
		if next < 0 or _body.size() > _taken.size() / 2:
			_over = 0.0
			return
		_body.push_front(next)
		_taken[next] = 1
		if next == _food:
			_owed += GROWS
			_place_food()
		if _owed > 0:
			_owed -= 1
		else:
			var tail: int = _body.pop_back()
			_taken[tail] = 0

	## The squares beside one that the snake is not in.
	func _free_beside(cell: int) -> PackedInt32Array:
		var free := PackedInt32Array()
		var x := cell % ACROSS
		var y := cell / ACROSS
		for way in 4:
			var nx: int = x + DX[way]
			var ny: int = y + DY[way]
			if nx >= 0 and ny >= 0 and nx < ACROSS and ny < DOWN and _taken[ny * ACROSS + nx] == 0:
				free.append(ny * ACROSS + nx)
		return free

	## Every free square's distance from `start` (-1 where the snake's body shuts it off),
	## and how many it reached.
	func _flood(start: int) -> Array:
		var far := PackedInt32Array()
		far.resize(ACROSS * DOWN)
		far.fill(-1)
		far[start] = 0
		var queue := PackedInt32Array([start])
		var at := 0
		while at < queue.size():
			var cell := queue[at]
			at += 1
			for next in _free_beside(cell):
				if far[next] < 0:
					far[next] = far[cell] + 1
					queue.append(next)
		return [far, queue.size()]

	## The square to move to: the one nearest the food, or with no way to the food the
	## one with most room behind it. -1 when the head is shut in.
	func _next() -> int:
		var far: PackedInt32Array = _flood(_food)[0]
		var beside := _free_beside(_body[0])
		var best := -1
		for next in beside:
			if far[next] >= 0 and (best < 0 or far[next] < far[best]):
				best = next
		if best >= 0:
			return best
		var most := 0
		for next in beside:
			var room: int = _flood(next)[1]
			if room > most:
				most = room
				best = next
		return best

	func draw(canvas: CanvasItem, _bleed: Rect2) -> void:
		var blink := _over >= 0.0 and int(_over * 8.0) % 2 == 0
		for i in range(_body.size() - 1, -1, -1):
			var cell := _body[i]
			var colour := BONE if i == 0 else (PANEL if i % 4 < 2 else PANEL_DARK)
			if blink:
				colour = BEZEL
			box(canvas, (cell % ACROSS) * CELL + 1.0, (cell / ACROSS) * CELL + 1.0, CELL - 2.0, CELL - 2.0, colour)
		if _body.size() > 1:  # its eyes, on the side it is going
			var head := Vector2(_body[0] % ACROSS, _body[0] / ACROSS)
			var way := head - Vector2(_body[1] % ACROSS, _body[1] / ACROSS)
			var middle := (head + Vector2(0.5, 0.5)) * CELL + way * 4.0
			var apart := Vector2(way.y, way.x) * 4.0
			for side: float in [-1.0, 1.0]:
				box(canvas, middle.x + apart.x * side - 1.5, middle.y + apart.y * side - 1.5, 3.0, 3.0, SHELL)
		if _over < 0.0:  # the food: an apple, which beats
			var size := 12.0 if int(_clock / 0.35) % 2 == 0 else 10.0
			var middle := Vector2(_food % ACROSS + 0.5, _food / ACROSS + 0.5) * CELL
			box(canvas, middle.x - size / 2.0, middle.y - size / 2.0 + 1.0, size, size, BEZEL)
			box(canvas, middle.x, middle.y - size / 2.0 - 3.0, 4.0, 4.0, LEAF)


# --------------------------------------------------------------------------- bricks

## A bat keeps a ball in the air until it has knocked down a wall of bricks, then a new
## wall goes up, in another shape and a little to one side of the last. The bat aims
## each ball at a brick, and now and then misses one.
class Bricks extends Scene:
	const COLUMNS := 10
	const ROWS := 5
	const PITCH := Vector2(62, 20)  # from one brick to the next
	const BRICK := Vector2(58, 16)
	const BALL := 6.0
	const BAT := Vector2(58, 6)
	const BAT_Y := 336.0
	const BALL_SLOW := 200.0  # grid squares a second, at a whole wall
	const BALL_FAST := 270.0  # and at its last brick
	const BAT_SPEED := 340.0
	const STEEPEST := 0.96  # radians from straight up, for a ball off the bat's end
	const MISSES := 0.05  # of the balls that come down
	const WALL_FOR := 150.0  # seconds a wall may stand before it is brought down
	const ROW_COLOURS := [BEZEL, AMBER, BONE, LEAF, PANEL, PLUM]

	var _wall := PackedByteArray()  # 1 where a brick stands
	var _standing := 0
	var _built := 1  # the bricks the wall began with
	var _origin := Vector2.ZERO
	var _clock := 0.0
	var _ball := Vector2.ZERO  # its top left corner
	var _going := Vector2.UP  # its direction, one long
	var _bat := 320.0  # its middle
	var _aim := 0.0  # where along the bat the ball should land: -1 to 1, past that a miss
	var _aimed := false  # whether this ball's way down has been aimed
	var _serve := 1.2  # seconds until the ball leaves the bat
	var _done := -1.0  # seconds since the wall went, or -1
	var _bits: Array[Dictionary] = []

	func begin() -> void:
		_origin = Vector2(4 + randi() % 17, 34 + randi() % 17)
		var shape := randi() % 5
		_wall.resize(COLUMNS * ROWS)
		_standing = 0
		for row in ROWS:
			for column in COLUMNS:
				var there := true
				match shape:
					1:  # a chequerboard
						there = (column + row) % 2 == 0
					2:  # a wedge, point down
						there = column >= row and column < COLUMNS - row
					3:  # pillars
						there = column % 3 != 2
					4:  # rows with gaps between
						there = row % 2 == 0 or column % 4 == 0
				_wall[row * COLUMNS + column] = 1 if there else 0
				_standing += 1 if there else 0
		_built = _standing
		_clock = 0.0
		_done = -1.0
		_serve = 1.2
		_aimed = false

	## The ball quickens as the wall comes down.
	func _speed() -> float:
		return lerpf(BALL_FAST, BALL_SLOW, float(_standing) / _built)

	func step(delta: float) -> void:
		_clock += delta
		step_bits(_bits, delta, 420.0)
		if _done >= 0.0:
			_done += delta
			if _done >= 1.6:
				rounds += 1
				begin()
			return
		if _standing == 0:
			_done = 0.0
			return
		if _clock >= WALL_FOR:  # it has stood long enough: down it comes
			for cell in _wall.size():
				if _wall[cell] == 1:
					_break(cell % COLUMNS, cell / COLUMNS)
			_done = 0.0
			return
		if _serve > 0.0:
			_serve -= delta
			_ball = Vector2(_bat - BALL / 2.0, BAT_Y - BALL)
			if _serve <= 0.0:
				var angle := randf_range(-0.5, 0.5)
				_going = Vector2(sin(angle), -cos(angle))
				_aimed = false
			return
		_move_bat(delta)
		var left := _speed() * delta
		while left > 0.0 and _serve <= 0.0:  # a little at a time, so it passes through nothing
			var by := minf(left, 2.0)
			left -= by
			_move_ball(by)

	func _move_bat(delta: float) -> void:
		var target := _ball.x + BALL / 2.0  # under the ball while it climbs
		if _going.y > 0.0:
			# Where it comes down, off the side walls on its way.
			var across := _going.x / _going.y * (BAT_Y - BALL - _ball.y)
			var lands := pingpong(_ball.x + across, GRID.x - BALL) + BALL / 2.0
			if not _aimed:
				_aimed = true
				_aim = _aim_from(lands)
			target = lands - _aim * BAT.x / 2.0
		_bat = move_toward(_bat, clampf(target, BAT.x / 2.0, GRID.x - BAT.x / 2.0), BAT_SPEED * delta)

	## Where along the bat a ball landing at `x` should strike to go for a brick.
	func _aim_from(x: float) -> float:
		if randf() < MISSES:
			return [-1.8, 1.8].pick_random()
		var standing := PackedInt32Array()
		for cell in _wall.size():
			if _wall[cell] == 1:
				standing.append(cell)
		if standing.is_empty():
			return 0.0
		var cell := standing[randi() % standing.size()]
		var brick := _origin + Vector2(cell % COLUMNS, cell / COLUMNS) * PITCH + BRICK / 2.0
		var angle := atan2(brick.x - x, BAT_Y - brick.y)
		return clampf(angle / STEEPEST + randf_range(-0.12, 0.12), -1.0, 1.0)

	func _move_ball(by: float) -> void:
		_ball.x += _going.x * by
		if _ball.x < 0.0:
			_ball.x = 0.0
			_going.x = absf(_going.x)
		elif _ball.x > GRID.x - BALL:
			_ball.x = GRID.x - BALL
			_going.x = -absf(_going.x)
		elif _hit_brick():
			_ball.x -= _going.x * by
			_going.x = -_going.x
		_ball.y += _going.y * by
		if _ball.y < 0.0:
			_ball.y = 0.0
			_going.y = absf(_going.y)
		elif _hit_brick():
			_ball.y -= _going.y * by
			_going.y = -_going.y
		elif _going.y > 0.0 and _ball.y + BALL >= BAT_Y and _ball.y + BALL <= BAT_Y + BAT.y + 2.0 \
				and absf(_ball.x + BALL / 2.0 - _bat) <= (BAT.x + BALL) / 2.0:
			# Off the bat: straight up from its middle, steeper the nearer its end.
			var angle := clampf((_ball.x + BALL / 2.0 - _bat) / (BAT.x / 2.0), -1.0, 1.0) * STEEPEST
			_going = Vector2(sin(angle), -cos(angle))
			_ball.y = BAT_Y - BALL
			_aimed = false
		elif _ball.y > GRID.y + 12.0:  # missed: another ball
			_serve = 1.0

	## Breaks the brick the ball is in, if it is in one.
	func _hit_brick() -> bool:
		var first := ((_ball - _origin) / PITCH).floor()
		var last := ((_ball + Vector2(BALL, BALL) - _origin) / PITCH).floor()
		for row in range(maxi(int(first.y), 0), mini(int(last.y), ROWS - 1) + 1):
			for column in range(maxi(int(first.x), 0), mini(int(last.x), COLUMNS - 1) + 1):
				if _wall[row * COLUMNS + column] == 0:
					continue
				if Rect2(_origin + Vector2(column, row) * PITCH, BRICK).intersects(Rect2(_ball, Vector2(BALL, BALL))):
					_break(column, row)
					return true
		return false

	func _break(column: int, row: int) -> void:
		_wall[row * COLUMNS + column] = 0
		_standing -= 1
		burst(_bits, _origin + Vector2(column, row) * PITCH + BRICK / 2.0, 4, 110.0, [_colour(row)], 0.8)

	func _colour(row: int) -> Color:
		return ROW_COLOURS[row].darkened(0.12)

	func draw(canvas: CanvasItem, _bleed: Rect2) -> void:
		for row in ROWS:
			if _clock < row * 0.1:  # a new wall goes up a row at a time
				break
			var colour := _colour(row)
			var shade := colour.darkened(0.3)
			for column in COLUMNS:
				if _wall[row * COLUMNS + column] == 1:
					var at := _origin + Vector2(column, row) * PITCH
					box(canvas, at.x, at.y, BRICK.x, BRICK.y, colour)
					box(canvas, at.x, at.y + BRICK.y - 3.0, BRICK.x, 3.0, shade)
		draw_bits(canvas, _bits, Vector2(9, 5))
		box(canvas, _bat - BAT.x / 2.0, BAT_Y, BAT.x, BAT.y, BONE)
		box(canvas, _bat - BAT.x / 2.0, BAT_Y, 8.0, BAT.y, BEZEL)
		box(canvas, _bat + BAT.x / 2.0 - 8.0, BAT_Y, 8.0, BAT.y, BEZEL)
		if _done < 0.0:
			box(canvas, _ball.x, _ball.y, BALL, BALL, BONE)


# ----------------------------------------------------------------------------- maze

## A maze is dug out of the dark, a passage at a time. A wizard then searches it for a
## gem at its far end, leaving a dot where he has been and a fainter one in each dead
## end. When he has it the walls go, and another maze is dug.
class Maze extends Scene:
	const CELL := 32.0
	const ACROSS := 19
	const DOWN := 11
	const WALL := 3.0
	const DIG_RATE := 70.0  # squares a second
	const PACE := 0.15  # seconds the wizard takes from one square to the next
	const FOUND_FOR := 2.6
	const FADE_FOR := 1.4
	const WALL_COLOUR := Color("18807f")
	# In each square's byte: an opening to the square east of it, to the one south of
	# it, and whether it has been dug.
	const EAST := 1
	const SOUTH := 2
	const DUG := 4
	enum { DIG, RUN, FOUND, FADE }
	const WIZARD_ROWS := [
		".....P.....",
		"....PPP....",
		"....PPP....",
		"...PPPPP...",
		"...AAAAA...",
		".PPPPPPPPP.",
		"...FFFFF...",
		"...FkFkF...",
		"...WWWWW...",
		"..RRWWWRR..",
		"..RRRWRRR..",
		"..RRRRRRR..",
		"..BB...BB..",
	]
	const GEM_ROWS := [
		"....T....",
		"...TMT...",
		"..TMMTT..",
		".TMMTTTT.",
		"TTMTTTTDT",
		".TTTTTDT.",
		"..TTTDT..",
		"...TDT...",
		"....T....",
	]

	var _cells := PackedByteArray()
	var _origin := Vector2.ZERO
	var _phase := DIG
	var _clock := 0.0  # seconds into this phase
	var _stack: Array[int] = []  # the digger's way back, and then the wizard's
	var _owed := 0.0  # squares the digger may dig now
	var _walls: Array[Rect2] = []
	var _stale := true  # the maze has changed since _walls was made
	var _gem := 0
	var _seen := PackedByteArray()  # 1 on the wizard's way, 2 a dead end he is out of
	var _from := 0  # the wizard is between these two squares,
	var _to := 0
	var _along := 0.0  # this far (0 to 1)
	var _wizard: ImageTexture
	var _jewel: ImageTexture

	func begin() -> void:
		if _wizard == null:
			_wizard = art(WIZARD_ROWS, {"P": PLUM, "A": AMBER, "F": SKIN, "k": SHELL, "W": BONE, "R": PLUM_DARK,
				"B": BEZEL}, 2)
			_jewel = art(GEM_ROWS, {"T": PANEL, "M": BONE, "D": PANEL_DARK}, 2)
		# Each maze a little off from the last, so its walls are not where they were.
		_origin = Vector2(2 + randi() % 27, 1 + randi() % 4)
		_cells.resize(ACROSS * DOWN)
		_cells.fill(0)
		_seen.resize(ACROSS * DOWN)
		_seen.fill(0)
		var start := randi() % _cells.size()
		_cells[start] = DUG
		_stack = [start]
		_phase = DIG
		_clock = 0.0
		_owed = 0.0
		_stale = true

	## The squares next to one: north, east, south, west, where the board has them.
	func _around(cell: int) -> PackedInt32Array:
		var around := PackedInt32Array()
		if cell >= ACROSS:
			around.append(cell - ACROSS)
		if cell % ACROSS < ACROSS - 1:
			around.append(cell + 1)
		if cell < ACROSS * (DOWN - 1):
			around.append(cell + ACROSS)
		if cell % ACROSS > 0:
			around.append(cell - 1)
		return around

	## Whether two squares next to each other have an opening between them.
	func _joined(a: int, b: int) -> bool:
		var low := mini(a, b)
		return _cells[low] & (EAST if maxi(a, b) == low + 1 else SOUTH) != 0

	## Digs one more square. False once there is none left to dig.
	func _dig() -> bool:
		while not _stack.is_empty():
			var cell: int = _stack.back()
			var fresh := PackedInt32Array()
			for next in _around(cell):
				if _cells[next] & DUG == 0:
					fresh.append(next)
			if fresh.is_empty():
				_stack.pop_back()
				continue
			var next := fresh[randi() % fresh.size()]
			var low := mini(cell, next)
			_cells[low] |= EAST if maxi(cell, next) == low + 1 else SOUTH
			_cells[next] |= DUG
			_stack.append(next)
			return true
		return false

	## The square farthest from `start` through the passages.
	func _farthest(start: int) -> int:
		var reached := PackedByteArray()
		reached.resize(_cells.size())
		reached[start] = 1
		var queue := PackedInt32Array([start])
		var at := 0
		while at < queue.size():
			var cell := queue[at]
			at += 1
			for next in _around(cell):
				if reached[next] == 0 and _joined(cell, next):
					reached[next] = 1
					queue.append(next)
		return queue[queue.size() - 1]

	func step(delta: float) -> void:
		_clock += delta
		match _phase:
			DIG:
				_owed += DIG_RATE * delta
				while _owed >= 1.0:
					_owed -= 1.0
					_stale = true
					if not _dig():  # all dug: the wizard starts somewhere, the gem farthest from him
						var start := randi() % _cells.size()
						_gem = _farthest(start)
						_stack = [start]
						_seen[start] = 1
						_from = start
						_to = start
						_along = 1.0
						_phase = RUN
						_clock = 0.0
						break
			RUN:
				_along += delta / PACE
				while _along >= 1.0 and _phase == RUN:
					_along -= 1.0
					_walk()
			FOUND:
				if _clock >= FOUND_FOR:
					_walls.shuffle()
					_phase = FADE
					_clock = 0.0
			FADE:
				if _clock >= FADE_FOR:
					rounds += 1
					begin()

	## The wizard is on a square: he chooses the next. An untried passage that leads
	## nearest the gem as the crow flies, or back the way he came out of a dead end.
	func _walk() -> void:
		var cell := _to
		if cell == _gem:
			_from = cell
			_along = 0.0
			_phase = FOUND
			_clock = 0.0
			return
		var best := -1
		var best_far := 0
		for next in _around(cell):
			if _seen[next] == 0 and _joined(cell, next):
				var far := absi(next % ACROSS - _gem % ACROSS) + absi(next / ACROSS - _gem / ACROSS)
				if best < 0 or far < best_far:
					best = next
					best_far = far
		_from = cell
		if best >= 0:
			_seen[best] = 1
			_stack.append(best)
			_to = best
		else:
			_seen[cell] = 2
			_stack.pop_back()
			_to = _stack.back()

	func _make_walls() -> void:
		_stale = false
		_walls.clear()
		for row in DOWN:
			for column in ACROSS:
				var cell := row * ACROSS + column
				var dug := _cells[cell] & DUG != 0
				var at := _origin + Vector2(column, row) * CELL
				# Its north and west sides, shown once the square on either side is dug.
				if (row == 0 and dug) or (row > 0 and _cells[cell - ACROSS] & SOUTH == 0 \
						and (dug or _cells[cell - ACROSS] & DUG != 0)):
					_walls.append(Rect2(at.x, at.y, CELL + WALL, WALL))
				if (column == 0 and dug) or (column > 0 and _cells[cell - 1] & EAST == 0 \
						and (dug or _cells[cell - 1] & DUG != 0)):
					_walls.append(Rect2(at.x, at.y, WALL, CELL + WALL))
				if dug and column == ACROSS - 1:
					_walls.append(Rect2(at.x + CELL, at.y, WALL, CELL + WALL))
				if dug and row == DOWN - 1:
					_walls.append(Rect2(at.x, at.y + CELL, CELL + WALL, WALL))

	## The middle of a square's floor.
	func _middle(cell: int) -> Vector2:
		return _origin + Vector2(cell % ACROSS, cell / ACROSS) * CELL + Vector2(CELL + WALL, CELL + WALL) / 2.0

	func draw(canvas: CanvasItem, _bleed: Rect2) -> void:
		if _stale:
			_make_walls()
		var shown := _walls.size()
		if _phase == FADE:  # the walls go a few at a time
			shown = int(shown * maxf(1.0 - _clock / FADE_FOR, 0.0))
		for i in shown:
			canvas.draw_rect(Rect2(_walls[i].position * U, _walls[i].size * U), WALL_COLOUR)
		if _phase == DIG:
			if not _stack.is_empty():
				var digger := _middle(_stack.back())
				box(canvas, digger.x - 5.0, digger.y - 5.0, 10.0, 10.0, BONE)
			return
		if _phase == FADE:
			return
		for cell in _seen.size():
			if _seen[cell] != 0 and cell != _gem:
				var dot := _middle(cell)
				box(canvas, dot.x - 1.5, dot.y - 1.5, 3.0, 3.0, AMBER if _seen[cell] == 1 else Color(AMBER, 0.3))
		var at := _middle(_from).lerp(_middle(_to), _along) - Vector2(11, 13)
		var jewel := _middle(_gem) - Vector2(9, 9)
		if _phase == FOUND:  # he holds it up, and hops
			at.y -= absf(sin(_clock * 7.0)) * 4.0
			jewel = at + Vector2(2, -21)
			var glint := 13.0 + 3.0 * float(int(_clock * 6.0) % 2)
			for way: Vector2 in [Vector2(-1, -1), Vector2(1, -1), Vector2(-1, 1), Vector2(1, 1)]:
				box(canvas, jewel.x + 8.0 + way.x * glint, jewel.y + 8.0 + way.y * glint, 2.0, 2.0, BONE)
		elif int(_clock * 6.0) % 2 == 0:  # he bobs as he walks
			at.y -= 1.0
		stamp(canvas, _jewel, jewel.x, jewel.y, Color.WHITE if int(_clock * 3.0) % 2 == 0 else Color(0.82, 0.95, 1.0))
		stamp(canvas, _wizard, at.x, at.y)
