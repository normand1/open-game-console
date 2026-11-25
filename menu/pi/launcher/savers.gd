extends RefCounted
## The screen savers: what the menu shows while it rests, in place of the dim logo
## (launcher.gd's _rest(); the Screen screen chooses one). Seven small scenes that play
## themselves:
##
##   bounce   the console's logo off the walls, a new colour each time, a cheer for a corner
##   warp     a flight through the stars, with a wizard on a broom now and then
##   snake    a snake that finds its own food and grows until it shuts itself in
##   bricks   a bat and ball that knock down a wall of bricks
##   maze     a maze dug out of the dark, and a wizard who searches it for a gem
##   dogfight from a fighter's cockpit, a chase after raiders round an armada of big ships
##   town     a painted village whose people go about their days, with a fair now and then
##
## The first six are mostly black and never still, so nothing stays lit in one place on
## the TV, and each is drawn with small rectangles and small textures only: on this Pi a
## draw that covers the screen costs about 9 ms. The town is the exception: a painting
## covers the screen, lit through a day and a night and drifting up and down (town.gd).
## They play on launcher.gd's 640 x 360 grid, inside the margin a TV cuts off. The
## launcher makes one, then calls step() and draw() each frame. CONSOLE_SAVER_TRACE=1
## prints the frames drawn every ten seconds.

const U := 3.0  # screen pixels to a grid square, as in launcher.gd
const GRID := Vector2(640, 360)

const NAMES := ["bounce", "warp", "snake", "bricks", "maze", "dogfight", "town"]
## With any other choice ("shuffle"), a different one of NAMES takes over this often.
const SHUFFLE_EVERY := 180.0
const TOWN := preload("res://town.gd")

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
		"dogfight":
			_scene = Dogfight.new()
		"town":
			_scene = Town.new()
		_:
			_scene = Maze.new()
	_scene.font = _font
	_scene.font_size = _font_size
	_scene.begin()


## How many games the scene has finished (walls hit, for bounce; riders, for warp;
## raiders shot down, for dogfight; errands run, for the town).
func rounds() -> int:
	return _scene.rounds


## Frames a second the one playing now wants: 60, or 30 for the town, which covers the
## screen with a painting and would draw an uneven 36 or so on the Pi.
func frame_rate() -> int:
	return _scene.frame_rate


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


## What the seven have in common: the helpers they draw with, in grid squares.
class Scene:
	var font: Font
	var font_size := 0
	var rounds := 0
	var frame_rate := 60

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


# ------------------------------------------------------------------------- dogfight

## From the cockpit of a fighter that guards an armada: it weaves among the big ships,
## chases the raiders that make runs at them and shoots them down, while the big ships'
## guns fire past. The ships are built of boxes, shaded flat and drawn far to near over
## the stars and a planet. The cockpit, its radar and its target screen are drawn over
## them and sway as the fighter turns. All of it is quads, lines and small rects, and
## most of the screen stays black.
class Dogfight extends Scene:
	const HALF_VIEW := 0.66  # radians from straight ahead to the side of the screen
	const NEAR := 2.0  # nearer than this, ahead of the eye, is cut off
	const FAR := 7000.0
	const RAIDERS := 3
	const BOLT := 1500.0  # how fast the fighter's bolts fly, units a second
	const FLAK := 900.0  # and the big ships' and the raiders'
	const TURN := 1.25  # the fighter's fastest turn, radians a second
	const ROLL := 1.9  # and roll
	const RAIDER_TURN := 1.0
	const RANGE := 2500.0  # the radar's, ahead and to each side
	const GUNS := [Vector3(-7, -2.5, -4), Vector3(7, -2.5, -4)]  # the fighter's, from the eye
	const CARRIER_GUNS := [Vector3(52, -2, 90), Vector3(-52, -2, 90), Vector3(52, -2, -30),
		Vector3(-52, -2, -30), Vector3(0, 40, -200), Vector3(0, 40, 180)]
	const FRIGATE_GUNS := [Vector3(84, 9, -105), Vector3(-84, 9, -105), Vector3(0, 60, 96)]
	const SUN := Vector3(-0.46, 0.38, -0.8)  # the way to the sun
	const PLANET := Vector3(0.7, -0.22, -0.68)  # and to the middle of the planet
	const PLANET_SIZE := 0.2  # its radius, at a distance of one
	const GLOBE_ROWS := 14
	const GLOBE_COLUMNS := 20
	const HULL := Color("b7b5ac")
	const STEEL := Color("6f777d")
	const MINT := Color("9df2dc")
	const GLASS := Color("2b2440")
	const DASH := Color("111215")
	const FRAME_COLOUR := Color("18191e")
	const EDGE := Color("3a3d46")
	const SCREEN := Color("071b1b")
	# The dashboard's top edge, and the canopy's frame (two struts and a bar across the
	# top), as fractions of the screen across and down.
	const DASH_TOP := [Vector2(-0.02, 0.86), Vector2(0.2, 0.85), Vector2(0.3, 0.79), Vector2(0.7, 0.79),
		Vector2(0.8, 0.85), Vector2(1.02, 0.86)]
	const FRAME := [
		[Vector2(0.05, 0.86), Vector2(0.1, 0.86), Vector2(0.262, 0.045), Vector2(0.232, 0.045)],
		[Vector2(0.9, 0.86), Vector2(0.95, 0.86), Vector2(0.768, 0.045), Vector2(0.738, 0.045)],
		[Vector2(0.232, 0.045), Vector2(0.768, 0.045), Vector2(0.79, -0.02), Vector2(0.21, -0.02)],
	]
	# The window's edges, which light up when the shield is struck.
	const WINDOW := [[Vector2(0.1, 0.86), Vector2(0.262, 0.045)], [Vector2(0.9, 0.86), Vector2(0.738, 0.045)],
		[Vector2(0.262, 0.045), Vector2(0.738, 0.045)]]
	# A piece's six faces, each four corners in turn: its two ends, its two sides across,
	# and its two sides up (_piece).
	const FACES := [[0, 1, 3, 2], [4, 5, 7, 6], [0, 2, 6, 4], [1, 3, 7, 5], [0, 1, 5, 4], [2, 3, 7, 6]]
	# The sights' digits, three pixels by five.
	const DIGITS := ["111101101101111", "110010010010111", "111001111100111", "111001011001111",
		"101101111001001", "111100111001111", "111100111101111", "111001001001001", "111101111101111",
		"111101111001111"]
	enum { PART, SHOT, SPARK, BLAST, MOTE }  # what is drawn
	enum { RUN, BREAK }  # a raider making a run at something, or turning away for another
	enum { BY_US, BY_RAIDER, BY_SHIP }  # who fired a shot
	enum { BURST, JUMP }  # a raider blown up, or one arriving

	var _fleet: Array[Craft] = []
	var _raiders: Array[Craft] = []
	var _wrecks: Array[Craft] = []
	var _shots: Array[Shot] = []
	var _sparks: Array[Spark] = []
	var _blasts: Array[Spark] = []
	var _raider: Array[Part] = []  # the raiders' model
	var _grow := 1.0  # the size the next piece is made at
	var _stars := PackedVector3Array()
	var _star_sizes := PackedFloat32Array()
	var _star_colours := PackedColorArray()
	var _motes := PackedVector3Array()  # dust near the eye, which streams past
	var _globe := PackedVector3Array()  # the planet's points, the way from its middle
	var _globe_colours := PackedColorArray()
	var _globe_faces := PackedInt32Array()  # the quads of it that face the eye, four points each
	var _globe_seen := PackedVector2Array()
	var _ring := PackedVector2Array()  # a circle one across, in 16 steps
	var _lamps: Array = []  # the dashboard's: [side, row, place, colour, rate, phase]
	var _eye := Transform3D.IDENTITY  # the fighter
	var _speed := 280.0
	var _turn := 0.0  # how fast it turns, radians a second
	var _spin := Vector3.ZERO  # and about which of its own axes
	var _target: Craft
	var _locked := false  # the target is in the sights
	var _chased := 0.0  # seconds on this target
	var _settle := 0.0  # seconds to watch a blast before the next target
	var _reload := 0.0
	var _gun := 0  # the one to fire next
	var _flare := PackedFloat32Array([0.0, 0.0])  # each gun's flash, 1 to 0
	var _kills := 0  # the fighter's own
	var _shield := 1.0
	var _hit := 0.0  # the shield's flash, 1 as it is struck
	var _cheer := 0.0  # the kills counter's flash
	var _bob := Vector2.ZERO  # how far the pilot's head sways, in screen pixels
	var _clock := 0.0
	var _due := PackedFloat32Array([0.5, 1.6, 2.8])  # seconds until each raider still to come
	# For drawing, each frame:
	var _mid := Vector2.ZERO
	var _focal := 1.0
	var _view := Transform3D.IDENTITY  # the world as the eye sees it
	var _sun_seen := Vector3.ZERO
	var _fill_seen := Vector3.ZERO  # the way to the planet, whose glow lights the shaded sides
	var _keys := PackedFloat64Array()  # how far, and which: sorted, far to near
	var _kinds := PackedByteArray()
	var _things: Array = []
	var _parts: Array = []
	var _corners := PackedVector3Array()
	var _quad := PackedVector2Array()
	var _tints := PackedColorArray()

	func begin() -> void:
		_corners.resize(8)
		_quad.resize(4)
		_tints.resize(4)
		_raider = _make_raider()
		var carrier := _make_carrier()
		var frigate := _make_frigate()
		_grow = 1.9
		var flagship := _make_carrier()
		_grow = 1.0
		for spec: Array in [[carrier, Vector3(0, 0, 0), 0.0, CARRIER_GUNS],
				[frigate, Vector3(-480, 130, 330), 0.1, FRIGATE_GUNS],
				[frigate, Vector3(540, -110, -140), -0.08, FRIGATE_GUNS],
				[carrier, Vector3(330, 280, 1150), 0.06, CARRIER_GUNS],
				[frigate, Vector3(-360, -300, -960), 0.03, FRIGATE_GUNS],
				[carrier, Vector3(-1250, -180, -500), 0.04, CARRIER_GUNS],
				[frigate, Vector3(1100, 260, 1500), -0.06, FRIGATE_GUNS],
				[frigate, Vector3(1250, -320, -1250), 0.02, FRIGATE_GUNS],
				[flagship, Vector3(-1700, 450, 2500), -0.05, []]]:  # the flagship last, far off
			var ship := Craft.new()
			ship.model = spec[0]
			ship.xform = Transform3D(Basis(Vector3.UP, spec[2]), spec[1])
			for gun: Vector3 in spec[3]:
				ship.guns.append(gun)
			# Its length, end to end, and how far round that line it reaches: the room
			# others keep clear of.
			var ends := Vector2(INF, -INF)
			for part in ship.model:
				for point in part.points:
					ends = Vector2(minf(ends.x, point.z), maxf(ends.y, point.z))
					ship.reach = maxf(ship.reach, Vector2(point.x, point.y).length())
			ship.bow = ship.xform * Vector3(0, 0, ends.x)
			ship.stern = ship.xform * Vector3(0, 0, ends.y)
			ship.middle = (ship.bow + ship.stern) / 2.0
			ship.span = (ends.y - ends.x) / 2.0 + ship.reach
			ship.reload = randf()
			_fleet.append(ship)
		for i in 240:
			_stars.append(_random_way())
			_star_sizes.append(6.0 if randf() < 0.08 else 3.0)
			var colour: Color = [BONE, BONE, BONE, MIST, MIST, AMBER, PLUM, PANEL].pick_random()
			_star_colours.append(Color(colour, randf_range(0.3, 1.0)))
		for i in 30:
			_motes.append(Vector3(randf_range(-250, 250), randf_range(-250, 250), randf_range(-250, 250)))
		_make_globe()
		for i in 17:
			_ring.append(Vector2.from_angle(TAU * i / 16.0))
		for side in 2:
			for row in 2:
				for place in 6:
					_lamps.append([side, row, place, [BEZEL, AMBER, LEAF, PANEL, AMBER].pick_random(),
						randf_range(0.6, 3.0), randf() * TAU])
		_eye = Transform3D(_facing(Vector3(-0.15, -0.12, -1.0), Vector3.UP), Vector3(160, 150, 980))

	# ---- the ships

	## A piece from end `a` to end `b`, each end square to `axis` (0 x, 1 y, 2 z) and
	## `size_a` or `size_b` across: a box, or tapered, a nose or a wing.
	func _piece(model: Array[Part], axis: int, a: Vector3, b: Vector3, size_a: Vector2, size_b: Vector2,
			colour: Color, glow := false) -> Part:
		var across: Vector3 = [Vector3.BACK, Vector3.RIGHT, Vector3.RIGHT][axis]
		var up: Vector3 = [Vector3.UP, Vector3.BACK, Vector3.UP][axis]
		var part := Part.new()
		for end in 2:
			var size := (size_a if end == 0 else size_b) * _grow / 2.0
			for corner in 4:
				part.points.append((a if end == 0 else b) * _grow + across * size.x * (1 if corner & 1 else -1)
					+ up * size.y * (1 if corner & 2 else -1))
		part.centre = (a + b) * _grow / 2.0
		for point in part.points:
			part.reach = maxf(part.reach, point.distance_to(part.centre))
		var p := part.points
		for face: Array in FACES:
			var middle: Vector3 = (p[face[0]] + p[face[1]] + p[face[2]] + p[face[3]]) / 4.0
			var normal: Vector3 = (p[face[2]] - p[face[0]]).cross(p[face[3]] - p[face[1]])
			for corner: int in (face if normal.dot(middle - part.centre) > 0.0 else [face[0], face[3], face[2], face[1]]):
				part.faces.append(corner)
		part.colour = colour
		part.glow = glow
		model.append(part)
		return part

	## Lit windows in a row on one face of a piece.
	func _windows(part: Part, face: int, from: Vector3, to: Vector3, count: int, colour: Color) -> void:
		for i in count:
			part.lights.append([from.lerp(to, (i + 0.5) / count) * _grow, face, colour, false])

	## A light that blinks, seen from every side.
	func _beacon(part: Part, at: Vector3, colour: Color) -> void:
		part.lights.append([at * _grow, -1, colour, true])

	## A raider: a dark body with wings swept forward, fins at their tips, an engine behind.
	func _make_raider() -> Array[Part]:
		var model: Array[Part] = []
		_piece(model, 2, Vector3(0, 0, 7), Vector3(0, 0, -7), Vector2(4.2, 3), Vector2(3.4, 2.6), PLUM_DARK)
		_piece(model, 2, Vector3(0, 0, -7), Vector3(0, -0.4, -15), Vector2(3.4, 2.6), Vector2(0.4, 0.4), PLUM)
		_piece(model, 2, Vector3(0, 1.6, -1), Vector3(0, 1.3, -6), Vector2(2.4, 1.2), Vector2(1.4, 0.4), GLASS)
		_piece(model, 2, Vector3(0, 0, 7), Vector3(0, 0, 7.8), Vector2(3, 2), Vector2(2.4, 1.4), BEZEL, true)
		for side: float in [-1.0, 1.0]:
			_piece(model, 0, Vector3(side * 2, 0, 3), Vector3(side * 12, -1.4, -3), Vector2(8, 0.9), Vector2(3, 0.5), PLUM)
			_piece(model, 1, Vector3(side * 12, -1.6, -2.5), Vector3(side * 12, 2.8, -1), Vector2(0.6, 4.5),
				Vector2(0.4, 2), BEZEL)
		return model

	## A carrier: a long hull with a deck over it, an island to one side, two engines.
	func _make_carrier() -> Array[Part]:
		var model: Array[Part] = []
		var hull := _piece(model, 2, Vector3(0, 0, 260), Vector3(0, 0, -170), Vector2(90, 56), Vector2(84, 52), HULL)
		var prow := _piece(model, 2, Vector3(0, -2, -170), Vector3(0, -10, -300), Vector2(84, 52), Vector2(24, 16), HULL)
		var deck := _piece(model, 2, Vector3(0, 33, 236), Vector3(0, 33, -236), Vector2(126, 10), Vector2(112, 10), STEEL)
		var island := _piece(model, 1, Vector3(18, 38, 140), Vector3(18, 94, 150), Vector2(30, 64), Vector2(22, 38), HULL)
		_windows(island, 4, Vector3(9, 86, 127), Vector3(27, 86, 127), 6, MINT)
		_beacon(prow, Vector3(0, -10, -302), BEZEL)
		for side: float in [-1.0, 1.0]:
			_piece(model, 2, Vector3(side * 25, -6, 260), Vector3(side * 25, -6, 292), Vector2(34, 34), Vector2(30, 30), STEEL)
			_piece(model, 2, Vector3(side * 25, -6, 292), Vector3(side * 25, -6, 296), Vector2(26, 26), Vector2(26, 26),
				AMBER, true)
			_piece(model, 2, Vector3(side * 52, -14, 120), Vector3(side * 52, -14, -60), Vector2(22, 20), Vector2(18, 16), STEEL)
			_piece(model, 2, Vector3(side * 62, 33, 200), Vector3(side * 57, 33, -200), Vector2(3, 11), Vector2(3, 11), PANEL)
			_windows(hull, 3 if side > 0.0 else 2, Vector3(side * 45.5, 8, 240), Vector3(side * 42.5, 8, -150), 16, AMBER)
			_beacon(deck, Vector3(side * 56, 39, 236), LEAF)
		return model

	## A frigate: a spine with a crossbar near its nose, a pod at each end of the bar, a fin.
	func _make_frigate() -> Array[Part]:
		var model: Array[Part] = []
		var spine := _piece(model, 2, Vector3(0, 0, 150), Vector3(0, 0, -140), Vector2(28, 30), Vector2(24, 26), HULL)
		var nose := _piece(model, 2, Vector3(0, 0, -140), Vector3(0, -4, -230), Vector2(24, 26), Vector2(6, 6), HULL)
		_piece(model, 1, Vector3(0, 15, 40), Vector3(0, 60, 96), Vector2(6, 96), Vector2(4, 40), STEEL)
		_piece(model, 2, Vector3(0, 0, 150), Vector3(0, 0, 182), Vector2(40, 40), Vector2(48, 48), STEEL)
		_piece(model, 2, Vector3(0, 0, 182), Vector3(0, 0, 185), Vector2(40, 40), Vector2(40, 40), AMBER, true)
		_beacon(nose, Vector3(0, -4, -232), BEZEL)
		for side: float in [-1.0, 1.0]:
			_piece(model, 0, Vector3(side * 12, 0, -105), Vector3(side * 80, 0, -92), Vector2(36, 14), Vector2(18, 10), STEEL)
			var pod := _piece(model, 2, Vector3(side * 84, 0, -60), Vector3(side * 84, 0, -150), Vector2(16, 16),
				Vector2(10, 10), HULL)
			_beacon(pod, Vector3(side * 84, 0, -152), LEAF if side > 0.0 else BEZEL)
			_windows(spine, 3 if side > 0.0 else 2, Vector3(side * 14.5, 6, 130), Vector3(side * 12.5, 6, -130), 12, AMBER)
		return model

	## A banded planet, lit from the side. Being so far off, the same half of it always
	## faces the eye, and the sun never moves: its colours and the quads to draw are
	## worked out once.
	func _make_globe() -> void:
		var tilt := Basis(Vector3(0.35, 0.0, 1.0).normalized(), 0.4)
		var middle := PLANET.normalized()
		for row in GLOBE_ROWS + 1:
			var lat := PI * (float(row) / GLOBE_ROWS - 0.5)
			for column in GLOBE_COLUMNS:
				var lon := TAU * column / GLOBE_COLUMNS
				var normal := tilt * Vector3(cos(lat) * cos(lon), sin(lat), cos(lat) * sin(lon))
				_globe.append(normal)
				var colour := PLUM_DARK.lerp(PLUM, 0.5 + 0.5 * sin(lat * 9.0 + sin(lon * 3.0) * 0.6))
				if absf(lat - 0.35) < 0.12:
					colour = colour.lerp(BEZEL, 0.55)
				elif absf(lat + 0.55) < 0.08:
					colour = colour.lerp(AMBER, 0.35)
				var light := 0.04 + 0.96 * clampf(normal.dot(SUN.normalized()) * 1.3 + 0.1, 0.0, 1.0)
				_globe_colours.append(Color(colour.r * light, colour.g * light, colour.b * light))
		for row in GLOBE_ROWS:
			for column in GLOBE_COLUMNS:
				var next := (column + 1) % GLOBE_COLUMNS
				var quad := [row * GLOBE_COLUMNS + column, row * GLOBE_COLUMNS + next,
					(row + 1) * GLOBE_COLUMNS + next, (row + 1) * GLOBE_COLUMNS + column]
				var normal := Vector3.ZERO
				for point: int in quad:
					normal += _globe[point]
				if normal.normalized().dot(middle) < -PLANET_SIZE + 0.08:
					for point: int in quad:
						_globe_faces.append(point)
		_globe_seen.resize(_globe.size())

	# ---- flying

	func step(delta: float) -> void:
		_clock += delta
		_hit = maxf(_hit - delta * 1.6, 0.0)
		_cheer = maxf(_cheer - delta, 0.0)
		_settle -= delta
		_shield = minf(_shield + delta * 0.05, 1.0)
		for gun in 2:
			_flare[gun] = maxf(_flare[gun] - delta * 8.0, 0.0)
		for i in range(_due.size() - 1, -1, -1):
			_due[i] -= delta
			if _due[i] <= 0.0:
				_due.remove_at(i)
				_spawn()
		for raider in _raiders:
			_fly_raider(raider, delta)
		_fly(delta)
		_fire_flak(delta)
		_move_shots(delta)
		_move_wrecks(delta)
		for i in range(_sparks.size() - 1, -1, -1):
			var spark := _sparks[i]
			spark.life -= delta
			if spark.life <= 0.0:
				_sparks.remove_at(i)
				continue
			spark.at += spark.going * delta
			spark.going *= 1.0 - 1.2 * delta
		for i in range(_blasts.size() - 1, -1, -1):
			_blasts[i].life -= delta
			if _blasts[i].life <= 0.0:
				_blasts.remove_at(i)
		for i in _motes.size():  # the dust keeps to a box round the eye
			var near := _motes[i] - _eye.origin
			_motes[i] = _eye.origin + Vector3(wrapf(near.x, -250.0, 250.0), wrapf(near.y, -250.0, 250.0),
				wrapf(near.z, -250.0, 250.0))

	## The fighter: it picks the raider easiest to reach, steers for where its bolts will
	## meet it, banks into the turn, and fires once it is in the sights.
	func _fly(delta: float) -> void:
		_chased += delta
		_reload -= delta
		if _target != null and _chased > 20.0:  # it has got away: another
			_target = _choose(_target)
			_chased = 0.0
		if _target == null and _settle <= 0.0:
			_target = _choose(null)
			_chased = 0.0
		var at := _eye.origin
		var forward := -_eye.basis.z
		# With nothing to chase, round the armada.
		var want := (Vector3(cos(_clock * 0.15) * 700.0, 120.0, sin(_clock * 0.15) * 700.0) - at).normalized()
		_locked = false
		if _target != null:
			var there := _target.xform.origin
			var gap := at.distance_to(there)
			var lead := there - _target.xform.basis.z * _target.speed * gap / BOLT
			want = (lead - at).normalized()
			_speed = move_toward(_speed, clampf(_target.speed + (gap - 170.0) * 0.7, 170.0, 420.0), 120.0 * delta)
			_locked = gap < 900.0 and forward.dot(want) > 0.995
			if _locked and _reload <= 0.0:
				_fire(lead)
		else:
			_speed = move_toward(_speed, 280.0, 60.0 * delta)
		if at.length() > 2400.0:  # back toward the armada
			want = (want - at.normalized() * 1.5).normalized()
		want = (want + _avoid(at, forward, _speed, 150.0)).normalized()
		# The nose swings toward it, easing in and out of the turn...
		var now := _eye.basis.get_rotation_quaternion()
		_turn = move_toward(_turn, minf(forward.angle_to(want) * 3.0, TURN), 3.0 * delta)
		var nose := _turned(forward, want, _turn * delta)
		var basis := Basis(Quaternion(forward, nose)) * _eye.basis
		# ...and for a wide turn it rolls till the way to turn is overhead, then pulls.
		var across := want - nose * nose.dot(want)
		var bank := clampf((across.length() - 0.08) / 0.3, 0.0, 1.0)
		if bank > 0.0:
			var roll := basis.y.signed_angle_to(across.normalized(), nose) * bank
			basis = Basis(nose, clampf(roll * 3.0, -ROLL, ROLL) * delta) * basis
		var next := basis.orthonormalized().get_rotation_quaternion()
		var moved := now.inverse() * next
		if moved.w < 0.0:
			moved = -moved
		var spin := Vector3.ZERO
		if moved.get_angle() > 0.00001:
			spin = moved.get_axis() * moved.get_angle() / maxf(delta, 0.001)
		_spin = _spin.lerp(spin, minf(5.0 * delta, 1.0))
		_eye.basis = Basis(next)
		_eye.origin = _clear(at - _eye.basis.z * _speed * delta, 40.0)
		# The pilot's head lags the turn, so the cockpit sways the other way.
		_bob = _bob.lerp(Vector2(-_spin.y * 42.0, -_spin.x * 36.0).limit_length(24.0), minf(4.0 * delta, 1.0))

	## The raider nearest ahead, or with `skip`, any other.
	func _choose(skip: Craft) -> Craft:
		var best: Craft = null
		var score := INF
		var forward := -_eye.basis.z
		for raider in _raiders:
			if raider == skip and _raiders.size() > 1:
				continue
			var to := raider.xform.origin - _eye.origin
			var far := to.length() * (2.2 - forward.dot(to.normalized()))
			if far < score:
				best = raider
				score = far
		return best

	func _fire(lead: Vector3) -> void:
		_reload = 0.13
		var gun: Vector3 = GUNS[_gun]
		var from := _eye * gun
		_flare[_gun] = 1.0
		_gun = 1 - _gun
		_shoot(from, ((lead - from).normalized() + _random_way() * 0.005).normalized() * BOLT, MINT, BY_US, null)

	## A raider jumps in, far out, and turns toward the armada.
	func _spawn() -> void:
		var raider := Craft.new()
		raider.model = _raider
		raider.speed = randf_range(215.0, 250.0)
		raider.life = 3.0  # the hits it can take
		raider.reach = 12.0
		var at := _somewhere(1900.0, 2300.0)
		raider.xform = Transform3D(_facing(-at, Vector3.UP), at)
		_plan(raider)
		_raiders.append(raider)
		_blast(at, JUMP, -raider.xform.basis.z)

	## Its next run: at a big ship, or now and then head on at the fighter.
	func _plan(raider: Craft) -> void:
		raider.mode = RUN
		raider.clock = 0.0
		raider.prey = null
		if randf() < 0.25:
			return  # at the fighter, which it follows (_fly_raider)
		var ship: Craft = _fleet[randi() % (_fleet.size() - 1)]  # not the flagship, far off
		var axis := (ship.stern - ship.bow).normalized()
		var out := _random_way()
		out = (out - axis * out.dot(axis)).normalized()
		var along := ship.bow.lerp(ship.stern, randf_range(0.1, 0.9))
		raider.prey = ship
		raider.aim = along + out * ship.reach * 0.3
		raider.goal = along + out * (ship.reach + randf_range(50.0, 130.0))

	func _fly_raider(raider: Craft, delta: float) -> void:
		raider.clock += delta
		raider.reload -= delta
		var at := raider.xform.origin
		var forward := -raider.xform.basis.z
		if raider.mode == RUN:
			if raider.prey == null:  # head on, passing close by
				raider.aim = _eye.origin
				raider.goal = _eye.origin + _eye.basis.x * 30.0
			var to_aim := raider.aim - at
			if at.distance_to(raider.goal) < 80.0 or raider.clock > 14.0 \
					or (raider.prey == null and raider.clock > 3.0 and forward.dot(to_aim) < 0.0):
				raider.mode = BREAK
				raider.clock = 0.0
				raider.goal = _somewhere(700.0, 1300.0)
			elif raider.reload <= 0.0 and to_aim.length() < 800.0 and forward.dot(to_aim.normalized()) > 0.95:
				raider.reload = randf_range(0.3, 0.6)
				var from := at + forward * 16.0
				_shoot(from, ((raider.aim - from).normalized() + _random_way() * 0.03).normalized() * FLAK, BEZEL,
					BY_RAIDER, raider)
		elif at.distance_to(raider.goal) < 160.0 or raider.clock > 9.0:
			_plan(raider)
		var want := (raider.goal - at).normalized()
		if raider == _target and at.distance_to(_eye.origin) < 700.0:  # chased, it jinks
			want += raider.xform.basis.x * sin(raider.clock * 2.7) * 0.5 \
				+ raider.xform.basis.y * sin(raider.clock * 1.9 + 1.0) * 0.3
		want = (want.normalized() + _avoid(at, forward, raider.speed, 40.0)).normalized()
		var next := _turned(forward, want, RAIDER_TURN * delta)
		# It banks into its turns, and rights itself after.
		var pull := (next - forward) / maxf(delta, 0.001) * raider.speed
		var up := raider.xform.basis.y.lerp((Vector3.UP + pull * 0.012).normalized(), minf(3.0 * delta, 1.0))
		raider.xform.basis = _facing(next, up)
		raider.xform.origin = _clear(at + next * raider.speed * delta, 8.0)

	## The big ships fire at any raider near them, and miss more than they hit.
	func _fire_flak(delta: float) -> void:
		for ship in _fleet:
			ship.reload -= delta
			if ship.reload > 0.0 or ship.guns.is_empty():
				continue
			ship.reload = randf_range(0.15, 0.45)
			for raider in _raiders:
				var there := raider.xform.origin
				if there.distance_to(ship.xform.origin) < 1000.0:
					var from := ship.xform * ship.guns[randi() % ship.guns.size()]
					var lead := there - raider.xform.basis.z * raider.speed * from.distance_to(there) / FLAK
					_shoot(from, (lead + _random_way() * 90.0 - from).normalized() * FLAK, AMBER, BY_SHIP, ship)
					break

	func _shoot(from: Vector3, going: Vector3, colour: Color, by: int, shooter: Craft) -> void:
		if _shots.size() >= 90:
			return
		var shot := Shot.new()
		shot.at = from
		shot.going = going
		shot.colour = colour
		shot.by = by
		shot.shooter = shooter
		shot.life = [1.0, 1.5, randf_range(0.7, 1.3)][by]
		_shots.append(shot)

	func _move_shots(delta: float) -> void:
		for i in range(_shots.size() - 1, -1, -1):
			var shot := _shots[i]
			var from := shot.at
			shot.at += shot.going * delta
			shot.life -= delta
			var spent := shot.life <= 0.0
			if spent and shot.by == BY_SHIP:  # flak bursts where it runs out
				_burst(shot.at, 3, 45.0, [AMBER, BONE, BEZEL], 0.45, shot.going * 0.05)
			if not spent and shot.by == BY_RAIDER:
				spent = _near(_eye.origin, from, shot.at) < 9.0
				if spent:  # on the fighter's shield
					_shield = maxf(_shield - 0.15, 0.0)
					_hit = 1.0
			elif not spent:
				for raider in _raiders:
					if _near(raider.xform.origin, from, shot.at) < raider.reach * 0.8:
						_struck(raider, shot)
						spent = true
						break
			if not spent:
				for ship in _fleet:
					if ship != shot.shooter and shot.at.distance_squared_to(ship.middle) < ship.span * ship.span \
							and _near(shot.at, ship.bow, ship.stern) < ship.reach * 0.4:
						_burst(shot.at, 6, 50.0, [AMBER, BONE], 0.5, Vector3.ZERO)
						spent = true
						break
			if spent:
				_shots.remove_at(i)

	func _struck(raider: Craft, shot: Shot) -> void:
		raider.life -= 1.0
		_burst(shot.at, 5, 60.0, [MINT, BONE] if shot.by == BY_US else [AMBER, BONE], 0.35,
			-raider.xform.basis.z * raider.speed)
		if raider.life <= 0.0:
			_explode(raider, shot.by == BY_US)

	## A raider blows apart: each piece of it tumbles away, hot and then dark.
	func _explode(raider: Craft, ours: bool) -> void:
		rounds += 1
		if ours:
			_kills += 1
			_cheer = 1.2
		_raiders.erase(raider)
		_due.append(randf_range(1.5, 3.5))
		if raider == _target:
			_target = null
			_settle = 0.8
		var way := -raider.xform.basis.z * raider.speed
		for part in raider.model:
			var wreck := Craft.new()
			var model: Array[Part] = [part]
			wreck.model = model
			wreck.xform = raider.xform
			wreck.drift = way * 0.5 + (raider.xform.basis * part.centre).normalized() * randf_range(20.0, 60.0) \
				+ _random_way() * 15.0
			wreck.spin = _random_way() * randf_range(3.0, 8.0)
			wreck.life = randf_range(1.3, 2.4)
			wreck.full = wreck.life
			_wrecks.append(wreck)
		_burst(raider.xform.origin, 22, 140.0, [AMBER, BEZEL, BONE, AMBER], 1.3, way * 0.4)
		_blast(raider.xform.origin, BURST, way * 0.3)

	func _move_wrecks(delta: float) -> void:
		for i in range(_wrecks.size() - 1, -1, -1):
			var wreck := _wrecks[i]
			wreck.life -= delta
			if wreck.life <= 0.0:
				_wrecks.remove_at(i)
				continue
			wreck.burn = 1.0 - wreck.life / wreck.full
			var pivot := wreck.xform * wreck.model[0].centre
			wreck.xform = Transform3D(Basis(wreck.spin.normalized(), wreck.spin.length() * delta), Vector3.ZERO) \
				* wreck.xform.translated(-pivot)
			wreck.xform = wreck.xform.translated(pivot + wreck.drift * delta)
			if randf() < delta * 8.0 * (1.0 - wreck.burn):  # embers
				_burst(pivot, 1, 20.0, [AMBER, BEZEL], 0.6, wreck.drift)

	func _burst(at: Vector3, count: int, speed: float, colours: Array, life: float, carry: Vector3) -> void:
		for i in count:
			if _sparks.size() >= 160:
				return
			var spark := Spark.new()
			spark.at = at
			spark.going = carry + _random_way() * speed * randf_range(0.3, 1.0)
			spark.life = life * randf_range(0.5, 1.0)
			spark.full = spark.life
			spark.colour = colours[i % colours.size()]
			_sparks.append(spark)

	func _blast(at: Vector3, kind: int, going: Vector3) -> void:
		var blast := Spark.new()
		blast.at = at
		blast.going = going
		blast.kind = kind
		blast.life = 0.7 if kind == BURST else 0.45
		blast.full = blast.life
		_blasts.append(blast)

	## A push away from any big ship that a craft is in, or soon will be.
	func _avoid(at: Vector3, forward: Vector3, speed: float, room: float) -> Vector3:
		var push := Vector3.ZERO
		for ship in _fleet:
			if at.distance_to(ship.middle) > ship.span + room + speed * 1.4:
				continue
			for probe: Vector3 in [at, at + forward * speed * 1.4]:
				var near := Geometry3D.get_closest_point_to_segment(probe, ship.bow, ship.stern)
				var gap := probe.distance_to(near)
				var clear := ship.reach + room
				if gap < clear:
					push += (probe - near) / maxf(gap, 1.0) * (1.0 - gap / clear) * 2.5
		return push

	## Where a craft at `at` is, made to keep `room` outside every big ship: should
	## steering fail, it slides along the hull rather than through it.
	func _clear(at: Vector3, room: float) -> Vector3:
		for ship in _fleet:
			if at.distance_to(ship.middle) > ship.span + room:
				continue
			var near := Geometry3D.get_closest_point_to_segment(at, ship.bow, ship.stern)
			var gap := at.distance_to(near)
			if gap < ship.reach + room:
				at = near + (at - near) / maxf(gap, 0.001) * (ship.reach + room)
		return at

	## How near a point comes to the line from `a` to `b`.
	func _near(point: Vector3, a: Vector3, b: Vector3) -> float:
		return point.distance_to(Geometry3D.get_closest_point_to_segment(point, a, b))

	## `from` turned toward `to`, by at most `most` radians.
	func _turned(from: Vector3, to: Vector3, most: float) -> Vector3:
		var axis := from.cross(to)
		if axis.length_squared() < 0.000001:
			axis = from.cross(Vector3.UP if absf(from.y) < 0.9 else Vector3.RIGHT)
		return from.rotated(axis.normalized(), minf(from.angle_to(to), most))

	## Facing `forward`, with its top as near `up` as it can be.
	func _facing(forward: Vector3, up: Vector3) -> Basis:
		if up.length_squared() < 0.000001 or absf(forward.normalized().dot(up.normalized())) > 0.995:
			up = Vector3.RIGHT if absf(forward.normalized().x) < 0.9 else Vector3.BACK
		return Basis.looking_at(forward, up)

	func _random_way() -> Vector3:
		return Vector3(randfn(0.0, 1.0), randfn(0.0, 1.0), randfn(0.0, 1.0)).normalized()

	## Somewhere round the armada, between about `near` and `far` from its middle.
	func _somewhere(near: float, far: float) -> Vector3:
		return _random_way() * Vector3(1.0, 0.45, 1.0) * randf_range(near, far)

	# ---- drawing

	func draw(canvas: CanvasItem, bleed: Rect2) -> void:
		var screen := Rect2(bleed.position * U, bleed.size * U)
		_mid = screen.get_center()
		_focal = screen.size.x / 2.0 / tan(HALF_VIEW)
		_view = _eye.affine_inverse()
		_sun_seen = _view.basis * SUN.normalized()
		_fill_seen = _view.basis * PLANET.normalized()
		_draw_sky(canvas, screen)
		_draw_world(canvas, screen)
		_draw_sights(canvas, screen)
		_draw_cockpit(canvas, screen)

	func _project(seen: Vector3) -> Vector2:
		return _mid + Vector2(seen.x, -seen.y) * (_focal / -seen.z)

	## The stars, the planet and the sun: so far off that only turning moves them.
	func _draw_sky(canvas: CanvasItem, screen: Rect2) -> void:
		var turn := _view.basis
		for i in _stars.size():
			var seen := turn * _stars[i]
			if seen.z < -0.1:
				var at := _project(seen)
				if screen.has_point(at):
					canvas.draw_rect(Rect2(at.round(), Vector2.ONE * _star_sizes[i]), _star_colours[i])
		var middle := turn * PLANET.normalized()
		if middle.z < -0.5 and screen.grow(_focal * PLANET_SIZE * 1.5).has_point(_project(middle)):
			for i in _globe.size():
				_globe_seen[i] = _project(turn * (PLANET.normalized() + _globe[i] * PLANET_SIZE))
			for q in range(0, _globe_faces.size(), 4):
				for i in 4:
					_quad[i] = _globe_seen[_globe_faces[q + i]]
					_tints[i] = _globe_colours[_globe_faces[q + i]]
				canvas.draw_primitive(_quad, _tints, PackedVector2Array())
			# Its air, lit along the edge toward the sun.
			var centre := _project(middle)
			var radius := _focal * PLANET_SIZE / -middle.z
			var lit := Vector2(_sun_seen.x - middle.x, middle.y - _sun_seen.y).angle()
			for i in 10:
				var from := Vector2.from_angle(lit + (i - 5) * 0.24)
				var to := Vector2.from_angle(lit + (i - 4) * 0.24)
				var strength := 1.0 - absf(i - 4.5) / 5.0
				canvas.draw_line(centre + from * (radius + 3.0), centre + to * (radius + 3.0), Color(MIST, 0.55 * strength), 4.0)
				canvas.draw_line(centre + from * (radius + 8.0), centre + to * (radius + 8.0), Color(PANEL, 0.2 * strength), 6.0)
		if _sun_seen.z > -0.2:
			return
		var sun := _project(_sun_seen).round()
		if not screen.grow(80.0).has_point(sun):
			return
		for glow: Array in [[64.0, Color(AMBER, 0.1)], [40.0, Color(AMBER, 0.25)], [21.0, BONE]]:
			var size: float = glow[0]
			canvas.draw_rect(Rect2(sun - Vector2(size, size) / 2.0, Vector2(size, size)), glow[1])
		canvas.draw_rect(Rect2(sun - Vector2(80, 1.5), Vector2(160, 3)), Color(BONE, 0.45))
		canvas.draw_rect(Rect2(sun - Vector2(1.5, 80), Vector2(3, 160)), Color(BONE, 0.45))
		# Its flare: rings back through the middle of the canopy.
		for ghost: Array in [[0.55, 10.0, Color(PANEL, 0.45)], [1.25, 30.0, Color(PLUM, 0.4)],
				[1.65, 7.0, Color(AMBER, 0.5)], [2.15, 52.0, Color(PANEL, 0.25)]]:
			var spot := sun.lerp(_mid, ghost[0])
			var radius: float = ghost[1]
			for i in 16:
				canvas.draw_line(spot + _ring[i] * radius, spot + _ring[i + 1] * radius, ghost[2], 2.0)

	## Everything out there, far to near: each piece of each ship, each shot, spark,
	## blast and mote of dust.
	func _draw_world(canvas: CanvasItem, screen: Rect2) -> void:
		_keys.resize(0)
		_kinds.resize(0)
		_things.clear()
		_parts.clear()
		var wide := screen.size.x / 2.0 / _focal
		var high := screen.size.y / 2.0 / _focal
		for crafts: Array in [_fleet, _raiders, _wrecks]:
			for craft: Craft in crafts:
				# The whole craft first: a big ship round the middle of its length.
				var big := craft.span > 0.0
				var whole := _view * (craft.middle if big else craft.xform.origin)
				var bound := craft.span if big else 20.0
				var deepest := -whole.z + bound
				if deepest < NEAR or absf(whole.x) - bound > deepest * wide or absf(whole.y) - bound > deepest * high:
					continue
				craft.view = _view * craft.xform
				if craft.burn > 0.0:  # a wreck shrinks about its middle as it burns out
					var keep := 1.0 - 0.75 * craft.burn
					craft.view *= Transform3D(Basis.from_scale(Vector3.ONE * keep), craft.model[0].centre * (1.0 - keep))
				for part in craft.model:
					var middle := craft.view * part.centre
					var back := -middle.z + part.reach  # its farthest from the eye
					if back < NEAR or back > FAR or absf(middle.x) - part.reach > back * wide \
							or absf(middle.y) - part.reach > back * high:
						continue
					_add(middle.length(), PART, craft, part)
		for shot in _shots:
			_add_at(shot.at, SHOT, shot)
		for spark in _sparks:
			_add_at(spark.at, SPARK, spark)
		for blast in _blasts:
			_add_at(blast.at, BLAST, blast)
		for mote in _motes:
			var seen := _view * mote
			if seen.z < -NEAR:
				_add(-seen.z, MOTE, null, seen)
		_keys.sort()
		for k in range(_keys.size() - 1, -1, -1):
			var i := int(fmod(_keys[k], 16384.0))
			var depth := maxf(floorf(_keys[k] / 16384.0) / 4.0, NEAR)
			match _kinds[i]:
				PART:
					_draw_part(canvas, _things[i], _parts[i], depth)
				SHOT:
					_draw_shot(canvas, _things[i], _parts[i])
				SPARK:
					_draw_spark(canvas, _things[i], _parts[i], depth)
				BLAST:
					_draw_blast(canvas, _things[i], _parts[i], depth)
				MOTE:
					_draw_mote(canvas, _parts[i])

	func _add(depth: float, kind: int, thing: Object, part: Variant) -> void:
		_keys.append(floorf(minf(depth, FAR * 2.0) * 4.0) * 16384.0 + _kinds.size())
		_kinds.append(kind)
		_things.append(thing)
		_parts.append(part)

	## Something at a point, kept with where the eye sees it.
	func _add_at(at: Vector3, kind: int, thing: Object) -> void:
		var seen := _view * at
		if seen.z < -NEAR and seen.z > -FAR:
			_add(seen.length(), kind, thing, seen)

	## A piece of a ship: the faces that face the eye, lit by the sun in five steps and
	## faded by distance, then its lit windows and blinking lights.
	func _draw_part(canvas: CanvasItem, craft: Craft, part: Part, depth: float) -> void:
		for i in 8:
			_corners[i] = craft.view * part.points[i]
		var fog := clampf((depth - 1800.0) / 5000.0, 0.0, 0.8)
		var shown := 0  # a bit for each face drawn
		for f in 6:
			var a := _corners[part.faces[f * 4]]
			var b := _corners[part.faces[f * 4 + 1]]
			var c := _corners[part.faces[f * 4 + 2]]
			var d := _corners[part.faces[f * 4 + 3]]
			var normal := (c - a).cross(d - b)
			if normal.dot(a + c) >= 0.0:  # it faces away
				continue
			shown |= 1 << f
			var colour := part.colour
			if part.glow:
				colour = colour.lightened(0.2 + 0.15 * sin(_clock * 40.0 + depth))
			else:
				var facing := normal.normalized()
				var light := 0.3 + 0.7 * snappedf(clampf(facing.dot(_sun_seen), 0.0, 1.0), 0.25)
				var fill := maxf(facing.dot(_fill_seen), 0.0) * 0.3
				colour = Color(colour.r * light + PLUM.r * fill, colour.g * light + PLUM.g * fill,
					colour.b * light + PLUM.b * fill)
			if craft.burn > 0.0:  # a wreck: hot, then dark
				colour = colour.lerp(BEZEL, 0.6 * (1.0 - craft.burn)).darkened(craft.burn * 0.7)
			_face(canvas, a, b, c, d, colour.lerp(Color.BLACK, fog))
		if depth > 2400.0:
			return
		var blink := fmod(_clock + craft.xform.origin.x * 0.002, 1.5) < 0.15
		for light: Array in part.lights:
			var face: int = light[1]
			if (face >= 0 and shown & (1 << face) == 0) or (light[3] and not blink):
				continue
			var seen := craft.view * (light[0] as Vector3)
			if seen.z > -NEAR:
				continue
			var size := clampf(_focal * 2.5 / -seen.z, 2.0, 6.0) * (2.0 if light[3] else 1.0)
			canvas.draw_rect(Rect2(_project(seen) - Vector2(size, size) / 2.0, Vector2(size, size)),
				(light[2] as Color).lerp(Color.BLACK, fog))

	## A face of four corners, as seen from the eye; what is behind the eye cut off.
	func _face(canvas: CanvasItem, a: Vector3, b: Vector3, c: Vector3, d: Vector3, colour: Color) -> void:
		_tints.fill(colour)
		if a.z < -NEAR and b.z < -NEAR and c.z < -NEAR and d.z < -NEAR:
			_quad[0] = _project(a)
			_quad[1] = _project(b)
			_quad[2] = _project(c)
			_quad[3] = _project(d)
			canvas.draw_primitive(_quad, _tints, PackedVector2Array())
			return
		var kept := PackedVector2Array()
		var corners := [a, b, c, d]
		for i in 4:
			var p: Vector3 = corners[i]
			var q: Vector3 = corners[(i + 1) % 4]
			if p.z < -NEAR:
				kept.append(_project(p))
			if (p.z < -NEAR) != (q.z < -NEAR):
				kept.append(_project(p.lerp(q, (-NEAR - p.z) / (q.z - p.z))))
		for i in range(1, kept.size() - 1, 2):  # a fan of quads, and a last triangle
			var points := PackedVector2Array([kept[0], kept[i], kept[i + 1]])
			if i + 2 < kept.size():
				points.append(kept[i + 2])
			var tints := PackedColorArray()
			tints.resize(points.size())
			tints.fill(colour)
			canvas.draw_primitive(points, tints, PackedVector2Array())

	func _draw_shot(canvas: CanvasItem, shot: Shot, head: Vector3) -> void:
		var tail := _view * (shot.at - shot.going.normalized() * (20.0 if shot.by == BY_US else 12.0))
		if tail.z > -NEAR:
			tail = head.lerp(tail, (-NEAR - head.z) / (tail.z - head.z))
		var width := clampf(_focal * 1.2 / -head.z, 2.0, 10.0)
		var from := _project(tail)
		var to := _project(head)
		canvas.draw_line(from, to, Color(shot.colour, 0.3), width * 2.5)
		canvas.draw_line(from, to, shot.colour.lightened(0.5), width)

	func _draw_spark(canvas: CanvasItem, spark: Spark, seen: Vector3, depth: float) -> void:
		var size := clampf(_focal * 1.6 / depth, 3.0, 9.0)
		canvas.draw_rect(Rect2(_project(seen) - Vector2(size, size) / 2.0, Vector2(size, size)),
			Color(spark.colour, spark.life / spark.full))

	## A raider blown up: a flash and a ring that spreads. Or one arriving: a streak
	## along its way in.
	func _draw_blast(canvas: CanvasItem, blast: Spark, seen: Vector3, depth: float) -> void:
		var at := _project(seen)
		var gone := 1.0 - blast.life / blast.full  # 0 as it begins, 1 as it ends
		if blast.kind == JUMP:
			var tail := _view * (blast.at - blast.going * 500.0 * (1.0 - gone))
			if tail.z < -NEAR:
				canvas.draw_line(_project(tail), at, Color(BONE, 1.0 - gone), 3.0)
			var spot := 4.0 + 20.0 * (1.0 - gone)
			canvas.draw_rect(Rect2(at - Vector2(spot, spot) / 2.0, Vector2(spot, spot)), Color(MIST, 1.0 - gone))
			return
		var core := clampf(_focal * (6.0 + 30.0 * gone) / depth, 4.0, 300.0)
		var hot := Color(BONE.lerp(AMBER, gone), 1.0 - gone)
		_tints.fill(hot)
		_quad[0] = at + Vector2(0, -core)
		_quad[1] = at + Vector2(core, 0)
		_quad[2] = at + Vector2(0, core)
		_quad[3] = at + Vector2(-core, 0)
		canvas.draw_primitive(_quad, _tints, PackedVector2Array())
		canvas.draw_rect(Rect2(at - Vector2(core, core) * 0.35, Vector2(core, core) * 0.7), Color(BONE, 1.0 - gone))
		var radius := _focal * (10.0 + 150.0 * gone) / depth
		var ring := Color(AMBER, (1.0 - gone) * 0.8)
		var width := clampf(_focal * 3.0 / depth, 2.0, 6.0)
		for i in 16:
			canvas.draw_line(at + _ring[i] * radius, at + _ring[i + 1] * radius, ring, width)

	## Dust, streaked by the fighter's speed.
	func _draw_mote(canvas: CanvasItem, near: Vector3) -> void:
		var was := near + Vector3(0, 0, -_speed * 0.05)
		canvas.draw_line(_project(was), _project(near), Color(MIST, 0.5 * (1.0 + near.z / 250.0)), 2.0)

	## The sights on the canopy: a cross in the middle, brackets round the target with
	## how far off it is, or an arrow the way to turn for it.
	func _draw_sights(canvas: CanvasItem, screen: Rect2) -> void:
		var mid := (_mid + _bob).round()
		var colour := AMBER if _locked else Color(MINT, 0.7)
		for way: Vector2 in [Vector2.LEFT, Vector2.RIGHT, Vector2.UP, Vector2.DOWN]:
			var tick := Vector2(absf(way.x), absf(way.y)) * 15.0 + Vector2(3, 3)
			canvas.draw_rect(Rect2(mid + way * 21.0 - tick / 2.0, tick), colour)
		canvas.draw_rect(Rect2(mid - Vector2(1.5, 1.5), Vector2(3, 3)), colour)
		if _target == null:
			return
		var seen := _view * _target.xform.origin
		var mark := BONE if _locked and int(_clock * 8.0) % 2 == 0 else AMBER
		if seen.z < -NEAR:
			var at := _project(seen).round()
			if screen.grow(-60.0).has_point(at):
				var half := clampf(_focal * 16.0 / -seen.z, 22.0, 120.0)
				var arm := maxf(half * 0.4, 9.0)
				for corner: Vector2 in [Vector2(-1, -1), Vector2(1, -1), Vector2(-1, 1), Vector2(1, 1)]:
					var tip := at + corner * half
					canvas.draw_rect(Rect2(Vector2(minf(tip.x, tip.x - corner.x * arm), tip.y - 1.5), Vector2(arm, 3)), mark)
					canvas.draw_rect(Rect2(Vector2(tip.x - 1.5, minf(tip.y, tip.y - corner.y * arm)), Vector2(3, arm)), mark)
				_digits(canvas, str(roundi(seen.length())), at + Vector2(-half, half + 9.0), 3.0, mark)
				return
		var way := Vector2(seen.x, -seen.y)
		way = way.normalized() if way.length() > 0.001 else Vector2.DOWN
		var tip := _mid + _bob + way * Vector2(screen.size.x * 0.3, screen.size.y * 0.24)  # inside the window
		var side := Vector2(-way.y, way.x)
		canvas.draw_primitive(PackedVector2Array([tip + way * 18.0, tip + side * 11.0, tip - side * 11.0]),
			PackedColorArray([AMBER, AMBER, AMBER]), PackedVector2Array())

	## A number in the sights' digits, each of their pixels `pixel` across.
	func _digits(canvas: CanvasItem, text: String, at: Vector2, pixel: float, colour: Color) -> void:
		for n in text.length():
			var cells: String = DIGITS[text.unicode_at(n) - 48]
			for cell in 15:
				if cells[cell] == "1":
					canvas.draw_rect(Rect2(at + Vector2(n * 4 + cell % 3, cell / 3) * pixel, Vector2(pixel, pixel)), colour)

	## The cockpit over it all: the canopy's frame and the dashboard, with the radar, the
	## target screen, the kills, the shield and the throttle, and lamps that blink.
	func _draw_cockpit(canvas: CanvasItem, screen: Rect2) -> void:
		var shake := Vector2(randf_range(-1.0, 1.0), randf_range(-1.0, 1.0)) * 9.0 * _hit * _hit
		var lift := _bob + shake
		var corner := screen.position + lift
		var size := screen.size
		for quad: Array in FRAME:
			_fill(canvas, corner, size, quad, FRAME_COLOUR)
		for edge: Array in WINDOW:
			canvas.draw_line(corner + size * (edge[0] as Vector2), corner + size * (edge[1] as Vector2), EDGE, 4.0)
		for strut: Array in WINDOW.slice(0, 2):  # rivets
			for along: float in [0.2, 0.45, 0.7]:
				var at := corner + size * ((strut[0] as Vector2).lerp(strut[1], along) + Vector2(-0.012 if strut == WINDOW[0] else 0.012, 0))
				canvas.draw_rect(Rect2(at.round() - Vector2(3, 3), Vector2(6, 6)), EDGE)
		for i in DASH_TOP.size() - 1:
			var a: Vector2 = DASH_TOP[i]
			var b: Vector2 = DASH_TOP[i + 1]
			_fill(canvas, corner, size, [a, b, Vector2(b.x, 1.02), Vector2(a.x, 1.02)], DASH)
			canvas.draw_line(corner + size * a, corner + size * b, EDGE, 4.0)
		canvas.draw_line(corner + size * Vector2(0.3, 0.79) + Vector2(4, 9), corner + size * Vector2(0.7, 0.79) + Vector2(-4, 9),
			Color(PANEL_DARK, 0.7), 3.0)
		for gun in 2:  # each gun's flash lights the frame beside it
			if _flare[gun] > 0.0:
				var glow := corner + size * Vector2(0.1 if gun == 0 else 0.9, 0.83)
				canvas.draw_rect(Rect2(glow - Vector2(40, 18), Vector2(80, 36)), Color(MINT, 0.22 * _flare[gun]))
				canvas.draw_rect(Rect2(glow - Vector2(14, 6), Vector2(28, 12)), Color(BONE, 0.6 * _flare[gun]))
		if _hit > 0.0:  # the shield, struck, lights round the window
			var glow := Color(MINT, 0.7 * _hit)
			for edge: Array in WINDOW:
				canvas.draw_line(corner + size * (edge[0] as Vector2), corner + size * (edge[1] as Vector2), glow, 8.0)
			canvas.draw_line(corner + size * Vector2(0.1, 0.845), corner + size * Vector2(0.9, 0.845), Color(glow, glow.a * 0.5), 6.0)
		# The instruments, inside the margin a TV cuts off.
		var top := screen.position.y + size.y * 0.79 + 18.0
		var bottom := minf(GRID.y * U, screen.end.y) - 16.0
		var left := screen.position.x + size.x * 0.3 + 30.0
		var right := screen.position.x + size.x * 0.7 - 30.0
		var tall := bottom - top
		var wide := minf(tall * 1.4, (right - left) * 0.3)
		_draw_radar(canvas, Rect2(Vector2(left, top) + lift, Vector2(wide, tall)))
		_draw_scope(canvas, Rect2(Vector2(right - wide, top) + lift, Vector2(wide, tall)))
		var middle := (left + right) / 2.0 + lift.x
		if font != null:
			var words := "KILLS %02d" % _kills
			var width := font.get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x
			canvas.draw_string(font, Vector2(middle - width / 2.0, top + lift.y + font_size * 0.7).round(), words,
				HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, BONE if int(_cheer * 8.0) % 2 == 1 else AMBER)
		for bar in 2:  # the shield, and the throttle
			var amount := _shield if bar == 0 else inverse_lerp(150.0, 420.0, _speed)
			var lit := MINT if bar == 0 else AMBER
			var y := top + lift.y + tall * (0.6 if bar == 0 else 0.8)
			for i in 10:
				canvas.draw_rect(Rect2(Vector2(middle - 127.0 + i * 26.0, y).round(), Vector2(20, 9)),
					lit if amount * 10.0 > i + 0.5 else Color(lit, 0.15))
		var low := screen.position.y + size.y * 0.85 + 16.0
		for lamp: Array in _lamps:
			var from := maxf(screen.position.x + size.x * 0.05, 16.0)
			var to := screen.position.x + size.x * 0.27
			if lamp[0] == 1:
				from = screen.position.x + size.x * 0.73
				to = minf(screen.end.x - size.x * 0.05, GRID.x * U - 16.0)
			var at := Vector2(lerpf(from, to - 16.0, lamp[2] / 5.0), lerpf(low, bottom - 8.0, 0.3 + 0.5 * lamp[1])) + lift
			var colour: Color = lamp[3]
			canvas.draw_rect(Rect2(at.round(), Vector2(16, 8)),
				colour if sin(_clock * lamp[4] + lamp[5]) > 0.1 else Color(colour, 0.18))

	## A quad of the cockpit, its corners fractions of the screen.
	func _fill(canvas: CanvasItem, corner: Vector2, size: Vector2, quad: Array, colour: Color) -> void:
		for i in 4:
			_quad[i] = corner + size * (quad[i] as Vector2)
		_tints.fill(colour)
		canvas.draw_primitive(_quad, _tints, PackedVector2Array())

	## The radar, from above: the big ships, the raiders, the target blinking.
	func _draw_radar(canvas: CanvasItem, area: Rect2) -> void:
		canvas.draw_rect(area, SCREEN)
		var middle := area.get_center()
		canvas.draw_rect(Rect2(area.position.x, middle.y - 1.0, area.size.x, 2.0), Color(PANEL, 0.25))
		canvas.draw_rect(Rect2(middle.x - 1.0, area.position.y, 2.0, area.size.y), Color(PANEL, 0.25))
		canvas.draw_line(middle, middle + Vector2.from_angle(_clock * 2.2) * area.size * 0.48, Color(PANEL, 0.45), 2.0)
		var scale := area.size * 0.5 / RANGE
		var turn := _view.basis
		for ship in _fleet:
			var seen := turn * (ship.xform.origin - _eye.origin)
			_blip(canvas, area, middle + Vector2(seen.x, seen.z) * scale, Vector2(10, 6), Color(BONE, 0.7))
		for raider in _raiders:
			var seen := turn * (raider.xform.origin - _eye.origin)
			var colour := BEZEL
			if raider == _target:
				colour = AMBER if int(_clock * 6.0) % 2 == 0 else Color(AMBER, 0.3)
			_blip(canvas, area, middle + Vector2(seen.x, seen.z) * scale, Vector2(6, 6), colour)
		canvas.draw_primitive(PackedVector2Array([middle + Vector2(0, -8), middle + Vector2(6, 6), middle + Vector2(-6, 6)]),
			PackedColorArray([MINT, MINT, MINT]), PackedVector2Array())
		_outline(canvas, area)

	func _blip(canvas: CanvasItem, area: Rect2, at: Vector2, size: Vector2, colour: Color) -> void:
		at = at.clamp(area.position + size / 2.0 + Vector2(3, 3), area.end - size / 2.0 - Vector2(3, 3))
		canvas.draw_rect(Rect2((at - size / 2.0).round(), size), colour)

	## The target screen: the target turning slowly, in green, with the hits it can still take.
	func _draw_scope(canvas: CanvasItem, area: Rect2) -> void:
		canvas.draw_rect(area, SCREEN)
		var middle := area.get_center()
		if _target == null:  # looking for one
			for i in 3:
				canvas.draw_rect(Rect2(middle + Vector2(i * 16 - 19, -3), Vector2(6, 6)),
					Color(MINT, 0.8 if int(_clock * 3.0) % 3 == i else 0.2))
		else:
			var turn := Basis(Vector3.UP, _clock * 0.9) * Basis(Vector3.RIGHT, 0.5)
			var scale := area.size.y * 0.38 / 13.0
			var order: Array = []
			for part in _target.model:
				order.append([(turn * part.centre).z, part])
			order.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
			for pair: Array in order:
				var part: Part = pair[1]
				for f in 6:
					for i in 4:
						_corners[i] = turn * part.points[part.faces[f * 4 + i]]
					var normal := (_corners[2] - _corners[0]).cross(_corners[3] - _corners[1])
					if normal.z <= 0.0:
						continue
					var light := snappedf(clampf(normal.normalized().dot(Vector3(0.35, 0.6, 0.72)), 0.0, 1.0), 0.25)
					_tints.fill(BEZEL if part.glow else PANEL_DARK.darkened(0.5).lerp(MINT, light))
					for i in 4:
						_quad[i] = middle + Vector2(_corners[i].x, -_corners[i].y) * scale
					canvas.draw_primitive(_quad, _tints, PackedVector2Array())
			for i in 3:  # the hits it can take
				canvas.draw_rect(Rect2(area.position + Vector2(8 + i * 12, 8), Vector2(8, 8)),
					MINT if i < _target.life else Color(MINT, 0.15))
		for y in range(int(area.position.y), int(area.end.y), 9):  # scan lines
			canvas.draw_rect(Rect2(area.position.x, y, area.size.x, 3), Color(0, 0, 0, 0.35))
		_outline(canvas, area)

	func _outline(canvas: CanvasItem, area: Rect2) -> void:
		canvas.draw_rect(Rect2(area.position - Vector2(3, 3), Vector2(area.size.x + 6, 3)), EDGE)
		canvas.draw_rect(Rect2(area.position.x - 3, area.end.y, area.size.x + 6, 3), EDGE)
		canvas.draw_rect(Rect2(area.position - Vector2(3, 0), Vector2(3, area.size.y)), EDGE)
		canvas.draw_rect(Rect2(area.end.x, area.position.y, 3, area.size.y), EDGE)


# ----------------------------------------------------------------------------- town

## Willowbend, a painted village, with its people living their days over it: town.gd,
## with its pictures in town/ (art/town/make.py makes them).
class Town extends Scene:
	var _town: RefCounted

	func begin() -> void:
		frame_rate = 30
		_town = TOWN.new()
		_town.begin()

	func step(delta: float) -> void:
		_town.step(delta)
		rounds = _town.rounds

	func draw(canvas: CanvasItem, bleed: Rect2) -> void:
		_town.draw(canvas, Rect2(bleed.position * U, bleed.size * U))


## A piece of a ship in the dogfight: a box with its ends square to one axis, each end
## its own size, so a nose or a wing is one piece too.
class Part:
	var points := PackedVector3Array()  # its eight corners
	var faces := PackedInt32Array()  # its six faces, four corners each, in turn round it seen from outside
	var centre := Vector3.ZERO
	var reach := 0.0  # from its centre to its farthest corner
	var colour := Color.WHITE
	var glow := false  # lit from inside, so not shaded
	var lights: Array = []  # [point, face (-1 for all), colour, whether it blinks]


## A ship in the dogfight, or a piece of one flying apart.
class Craft:
	var model: Array[Part] = []
	var xform := Transform3D.IDENTITY
	var view := Transform3D.IDENTITY  # as the eye sees it, this frame
	var speed := 0.0
	var reach := 0.0  # a raider's size; a big ship's, round the line from bow to stern
	var bow := Vector3.ZERO
	var stern := Vector3.ZERO
	var middle := Vector3.ZERO  # between them
	var span := 0.0  # from there to farthest it reaches
	var guns := PackedVector3Array()
	var reload := 0.0
	var life := 0.0  # the hits a raider can take; a wreck's seconds left
	var full := 0.0  # a wreck's seconds, all told
	var burn := 0.0  # a wreck's, from 0 to 1 as it goes dark
	var drift := Vector3.ZERO  # a wreck's way
	var spin := Vector3.ZERO  # and its tumble, its axis times radians a second
	var mode := 0  # a raider's: RUN or BREAK
	var clock := 0.0  # seconds since that began
	var prey: Craft  # the big ship it makes its run at, or null for the fighter
	var goal := Vector3.ZERO  # where it flies
	var aim := Vector3.ZERO  # and what it shoots at


class Shot:
	var at := Vector3.ZERO
	var going := Vector3.ZERO
	var colour := Color.WHITE
	var by := 0
	var shooter: Craft
	var life := 0.0


## A spark, or a blast (Dogfight's BURST or JUMP).
class Spark:
	var at := Vector3.ZERO
	var going := Vector3.ZERO
	var colour := Color.WHITE
	var life := 0.0
	var full := 0.0
	var kind := 0
