extends RefCounted
## The cartridges a game can be shown on in the games list, and the deck each kind
## plugs into when its game starts.
##
## Five designs a game can be put on, none a copy of a real one: four cartridges and a
## disc. A sixth, a video tape, is what a streaming service is always on (TAPE): no game
## is given it, and Up and Down do not reach it. Each is a body (plastic, in its own
## colours whatever the theme) and a label, the face that carries the game's cover. A
## design is drawn once, with the front towards +z and its middle at the origin, in the
## menu's grid squares. shelf.gd places and turns them.
##
## A new design is an id in DESIGNS, its name, and a function here that returns what
## _slab() returns.

const Sculpt := preload("res://sculpt.gd")

## The designs, in the order Up and Down step through them.
const DESIGNS := ["slab", "loaf", "pocket", "card", "disc"]
## What a streaming service is shown on: not one of DESIGNS, so no game is.
const TAPE := "tape"
const NAMES := {"slab": "Slab", "loaf": "Loaf", "pocket": "Pocket", "card": "Card", "disc": "Disc",
	"tape": "Tape"}

const GOLD := Color("d8a93a")
const SLOT_DARK := Color("0c0c0f")

## A star for a favourite, as rows of squares: the shelf's is these pushed out into
## blocks, and the menu's small picture is the same rows.
const STAR_ROWS := [
	"....#....",
	"....#....",
	"...###...",
	"#########",
	".#######.",
	"..#####..",
	"..#####..",
	".###.###.",
	".#.....#.",
]
const STAR_BLOCK := 3.6  # the side of one square of it, on the shelf

var _made := {}  # design -> what its function returned


## A design's parts: {body, label: meshes; size: its width, height and depth; slot: the
## width and depth of the opening it drops into; sink: how far in it goes; collar: the
## colour round that opening}.
func design(id: String) -> Dictionary:
	if not _made.has(id):
		match id:
			"loaf":
				_made[id] = _loaf()
			"pocket":
				_made[id] = _pocket()
			"card":
				_made[id] = _card()
			"disc":
				_made[id] = _disc()
			"tape":
				_made[id] = _tape()
			_:
				_made[id] = _slab()
	return _made[id]


## The design a game has before anyone chooses one: by its id, so a shelf of games
## shows them all, and the same game is always on the same one.
static func first_for(game_id: String) -> String:
	var sum := 0
	for i in game_id.length():
		sum = (sum * 31 + game_id.unicode_at(i)) % 9973
	return DESIGNS[sum % DESIGNS.size()]


# ------------------------------------------------------------------- the designs

## A tall grey cartridge with a ribbed grip along its top.
static func _slab() -> Dictionary:
	var grey := Color("b9bbc4")
	var shade := Color("8f919c")
	var deep := Color("4c4e56")
	var s := Sculpt.new()
	s.slab(PackedVector2Array([
		Vector2(-62, -88), Vector2(62, -88), Vector2(62, -78), Vector2(75, -78), Vector2(75, 81),
		Vector2(68, 88), Vector2(-68, 88), Vector2(-75, 81), Vector2(-75, -78), Vector2(-62, -78),
	]), -11.0, 11.0, grey, 2.0)
	for face: float in [1.0, -1.0]:
		for i in 3:
			s.box(Vector3(0, 67.0 + i * 6.5, face * 11.5), Vector3(116, 2.8, 1.4), shade)
	_frame(s, Rect2(-67, -76, 134, 134), 11.0, 2.5, 1.4, shade)
	_contacts(s, -88.0, 112.0, 9.0, 13, deep)
	# The back: a sunk panel, two screws and a sticker.
	s.box(Vector3(0, -20, -11.3), Vector3(128, 108, 0.8), shade)
	for x: float in [-56.0, 56.0]:
		s.box(Vector3(x, 47, -11.6), Vector3(8, 8, 0.8), deep)
	s.box(Vector3(0, -32, -11.9), Vector3(70, 34, 0.6), Color("e9e2cd"))
	s.box(Vector3(0, -19, -12.3), Vector3(70, 7, 0.4), Color("c8493f"))
	return {
		"body": s.mesh(), "label": _label(Vector2(0, -9), 134.0, 11.5),
		"size": Vector3(150, 176, 22), "slot": Vector2(160, 32), "sink": 70.0, "collar": grey,
	}


## A wide dark cartridge with rounded shoulders and a stripe down each side.
static func _loaf() -> Dictionary:
	var plum := Color("4a4563")
	var lilac := Color("756e9b")
	var deep := Color("2a273b")
	var outline := PackedVector2Array([Vector2(-80, -77), Vector2(80, -77), Vector2(86, -71)])
	outline.append_array(Sculpt.arc(Vector2(60, 51), 26.0, 0.0, 5))
	outline.append_array(Sculpt.arc(Vector2(-60, 51), 26.0, 90.0, 5))
	outline.append(Vector2(-86, -71))
	var s := Sculpt.new()
	s.slab(outline, -10.0, 10.0, plum, 2.5)
	_frame(s, Rect2(-65, -74, 130, 130), 10.0, 2.5, 1.4, lilac)
	for side: float in [1.0, -1.0]:
		s.box(Vector3(side * 72.5, -24, 10.5), Vector3(4, 70, 1.2), Color("3fbfb0"))
		s.box(Vector3(side * 79.0, -24, 10.5), Vector3(4, 70, 1.2), Color("f2796b"))
	s.box(Vector3(0, 66.5, 10.6), Vector3(84, 6, 1.4), lilac)
	_contacts(s, -77.0, 130.0, 8.0, 15, deep)
	# The back: a panel, a screw, three slots.
	s.box(Vector3(0, -12, -10.3), Vector3(144, 110, 0.8), lilac.darkened(0.25))
	s.box(Vector3(0, 58, -10.6), Vector3(9, 9, 0.8), deep)
	for i in 3:
		s.box(Vector3(0, -40.0 - i * 9.0, -10.8), Vector3(104, 3.5, 0.6), deep)
	return {
		"body": s.mesh(), "label": _label(Vector2(0, -9), 130.0, 10.5),
		"size": Vector3(172, 154, 20), "slot": Vector2(182, 30), "sink": 60.0, "collar": plum,
	}


## A chunky yellow cartridge for a machine held in the hands, with a corner cut out.
static func _pocket() -> Dictionary:
	var yellow := Color("e3b93a")
	var shade := Color("b88d1c")
	var deep := Color("5f4a10")
	var s := Sculpt.new()
	s.slab(PackedVector2Array([
		Vector2(-70, -83), Vector2(70, -83), Vector2(75, -78), Vector2(75, 58), Vector2(60, 58),
		Vector2(60, 78), Vector2(55, 83), Vector2(-70, 83), Vector2(-75, 78), Vector2(-75, -78),
	]), -12.0, 12.0, yellow, 3.0)
	_frame(s, Rect2(-63, -77, 126, 126), 12.0, 2.5, 1.4, shade)
	# Which way up: a bar and an arrow of three steps over the label.
	s.box(Vector3(-26, 67, 12.6), Vector3(58, 7, 1.4), shade)
	for i in 3:
		s.box(Vector3(26, 61.0 + i * 5.0, 12.6), Vector3(25.0 - i * 10.0, 5, 1.4), shade)
	_contacts(s, -83.0, 116.0, 10.0, 12, deep)
	# The back: a panel, a screw, a grip of five ridges.
	s.box(Vector3(-6, 4, -12.3), Vector3(118, 110, 0.8), shade)
	s.box(Vector3(-6, 30, -12.7), Vector3(9, 9, 0.6), deep)
	for i in 5:
		s.box(Vector3(0, -62.0 - i * 4.4, -12.5), Vector3(64, 2.2, 1.2), deep)
	return {
		"body": s.mesh(), "label": _label(Vector2(0, -14), 126.0, 12.5),
		"size": Vector3(150, 166, 24), "slot": Vector2(160, 34), "sink": 66.0, "collar": yellow,
	}


## A thin ivory card, its cover nearly edge to edge over a row of gold contacts.
static func _card() -> Dictionary:
	var ivory := Color("ece6d6")
	var ink := Color("26262b")
	var s := Sculpt.new()
	s.slab(PackedVector2Array([
		Vector2(-68, -90), Vector2(68, -90), Vector2(75, -83), Vector2(75, 83),
		Vector2(68, 90), Vector2(-68, 90), Vector2(-75, 83), Vector2(-75, -83),
	]), -2.6, 2.6, ivory, 0.8)
	s.box(Vector3(0, -72.5, 2.8), Vector3(140, 28, 0.5), ink)
	for i in 9:
		s.box(Vector3(-60.0 + i * 15.0, -73.5, 3.1), Vector3(9, 19, 0.4), GOLD)
	s.box(Vector3(0, -55.5, 2.8), Vector3(140, 3, 0.5), Color("d2452f"))
	# The back: ink, a stripe and a square of gold.
	s.box(Vector3(0, 0, -2.8), Vector3(140, 168, 0.5), ink)
	s.box(Vector3(0, 50, -3.1), Vector3(140, 8, 0.4), ivory)
	s.box(Vector3(0, -6, -3.1), Vector3(30, 30, 0.4), GOLD)
	return {
		"body": s.mesh(), "label": _label(Vector2(0, 17), 140.0, 2.9),
		"size": Vector3(150, 180, 5.2), "slot": Vector2(160, 13), "sink": 74.0, "collar": ivory,
	}


## A disc, the cover printed on it, silver and many-coloured behind.
static func _disc() -> Dictionary:
	const SIDES := 48
	const OUTER := 88.0
	const PRINT := 86.0  # the cover reaches this far out
	const HUB := 22.0  # and this far in
	const HOLE := 8.0
	const HALF := 1.2
	var silver := Color("cfd2da")
	var clear := Color("aeb2bd")
	var s := Sculpt.new()
	s.ring(PRINT, OUTER, HALF, SIDES, silver)
	s.ring(HOLE, HUB - 2.0, HALF, SIDES, clear)
	s.ring(HUB - 2.0, HUB, HALF, SIDES, silver)
	# The playing side: two turns of the rainbow round it, pale.
	s.ring(HUB, OUTER, -HALF, SIDES,
		func(angle: float) -> Color: return Color.from_hsv(fposmod(angle / TAU * 2.0, 1.0), 0.3, 0.96), -1.0)
	s.ring(HOLE, HUB, -HALF, SIDES, clear, -1.0)
	s.wall(OUTER, -HALF, HALF, SIDES, silver)
	s.wall(HOLE, -HALF, HALF, SIDES, clear, -1.0)

	# The label is the ring between the hub and the rim, showing the cover's inner circle.
	var print_on := Sculpt.new()
	var z := HALF + 0.05
	for i in SIDES:
		var a := TAU * i / SIDES
		var b := TAU * (i + 1) / SIDES
		var corners: Array[Vector3] = []
		var uvs: Array[Vector2] = []
		for spot: Array in [[a, HUB], [a, PRINT], [b, PRINT], [b, HUB]]:
			var at := Vector2(cos(spot[0]), sin(spot[0])) * float(spot[1])
			corners.append(Vector3(at.x, at.y, z))
			uvs.append(Vector2(0.5 + at.x / (2.0 * PRINT), 0.5 - at.y / (2.0 * PRINT)))
		print_on.tri(corners[0], corners[1], corners[2], Color.WHITE, uvs[0], uvs[1], uvs[2])
		print_on.tri(corners[0], corners[2], corners[3], Color.WHITE, uvs[0], uvs[2], uvs[3])
	return {
		"body": s.mesh(), "label": print_on.mesh(),
		"size": Vector3(176, 176, 2.4), "slot": Vector2(188, 9), "sink": 84.0, "collar": silver,
	}


## A video tape, lying on its long edge: black, wider than any cartridge, a flap along
## its top, and a window either side of the label with a reel of tape behind each.
static func _tape() -> Dictionary:
	const WIDE := 204.0
	const TALL := 126.0
	const HALF := 13.0  # its depth, from the middle
	const LABEL := 94.0
	const LABEL_Y := -5.0
	const WINDOW := Vector2(38.0, 54.0)
	const WINDOW_X := 75.0
	const REEL := 9.5  # a reel's hub
	var black := Color("2b2c33")
	var shade := Color("44464f")
	var deep := Color("17181c")
	var clear := Color("59616b")  # the windows' plastic
	var tape := Color("1d1a1b")
	var reel := Color("e9e6dc")
	var w := WIDE / 2.0
	var h := TALL / 2.0
	var s := Sculpt.new()
	s.slab(PackedVector2Array([
		Vector2(-w + 4, -h), Vector2(w - 4, -h), Vector2(w, -h + 4), Vector2(w, h - 3),
		Vector2(w - 3, h), Vector2(-w + 3, h), Vector2(-w, h - 3), Vector2(-w, -h + 4),
	]), -HALF, HALF, black, 2.0)
	_frame(s, Rect2(-LABEL / 2.0, LABEL_Y - LABEL / 2.0, LABEL, LABEL), HALF, 2.5, 1.4, shade)
	# The flap the machine lifts to reach the tape: a strip along the top, with a row of
	# short ribs and a notch at each end.
	s.box(Vector3(0, h - 8.0, HALF + 0.5), Vector3(WIDE - 12.0, 9.0, 1.0), shade)
	for i in 9:
		s.box(Vector3(-32.0 + i * 8.0, h - 8.0, HALF + 1.3), Vector3(3.0, 5.0, 0.8), black)
	for side: float in [-1.0, 1.0]:
		s.box(Vector3(side * (w - 14.0), h - 8.0, HALF + 1.3), Vector3(7.0, 5.0, 0.8), deep)
		# A window, and the reel behind it: the tape wound on it, dark, round a white hub
		# with a hole for the machine's spindle and three slots. The left reel is the
		# fuller: the tape is a little way in.
		var x := side * WINDOW_X
		var wound := 18.0 if side < 0.0 else 12.5
		s.box(Vector3(x, LABEL_Y, HALF + 0.3), Vector3(WINDOW.x + 5.0, WINDOW.y + 5.0, 0.6), shade)
		s.box(Vector3(x, LABEL_Y, HALF + 0.7), Vector3(WINDOW.x, WINDOW.y, 0.4), clear)
		s.at = Transform3D(Basis.IDENTITY, Vector3(x, LABEL_Y, HALF + 1.0))
		s.ring(REEL, wound, 0.0, 20, tape)
		s.ring(3.5, REEL, 0.1, 20, reel)
		s.ring(0.0, 3.5, 0.1, 20, deep)
		for slot in 3:
			var angle := TAU * slot / 3.0 + (0.5 if side > 0.0 else 0.0)
			s.box(Vector3(cos(angle) * 6.6, sin(angle) * 6.6, 0.3), Vector3(2.2, 2.2, 0.3), deep)
		s.at = Transform3D.IDENTITY
	# Under the label, a grip of ridges.
	for i in 3:
		s.box(Vector3(0, -h + 3.0 + i * 2.6, HALF + 0.4), Vector3(60.0 - i * 8.0, 1.2, 0.8), shade)
	# The back: a sunk panel, the two holes the machine's spindles go in, five screws and
	# a sticker for writing what is on it.
	s.box(Vector3(0, -4, -HALF - 0.3), Vector3(WIDE - 16.0, TALL - 30.0, 0.8), shade)
	for side: float in [-1.0, 1.0]:
		s.at = Transform3D(Basis(Vector3.UP, PI), Vector3(side * 46.0, -6.0, -HALF - 0.8))
		s.ring(0.0, 9.0, 0.0, 14, deep)
		s.ring(9.0, 12.5, 0.0, 14, black)
		s.at = Transform3D.IDENTITY
		for y: float in [-h + 9.0, h - 22.0]:
			s.box(Vector3(side * (w - 12.0), y, -HALF - 0.9), Vector3(6, 6, 0.6), deep)
	s.box(Vector3(0, -h + 9.0, -HALF - 0.9), Vector3(6, 6, 0.6), deep)
	s.box(Vector3(0, h - 26.0, -HALF - 0.9), Vector3(96, 20, 0.6), Color("e9e2cd"))
	s.box(Vector3(0, h - 20.0, -HALF - 1.2), Vector3(96, 4, 0.4), Color("c8493f"))
	return {
		"body": s.mesh(), "label": _label(Vector2(0, LABEL_Y), LABEL, HALF + 0.5),
		"size": Vector3(WIDE, TALL, HALF * 2.0), "slot": Vector2(WIDE + 10.0, HALF * 2.0 + 10.0), "sink": 50.0,
		"collar": shade,
	}


# -------------------------------------------------------------------- their parts

## The face that carries the cover: a square of `side`, its middle at `middle`, at z.
static func _label(middle: Vector2, side: float, z: float) -> ArrayMesh:
	var s := Sculpt.new()
	var h := side / 2.0
	s.picture(Vector3(middle.x - h, middle.y - h, z), Vector3(middle.x + h, middle.y - h, z),
		Vector3(middle.x + h, middle.y + h, z), Vector3(middle.x - h, middle.y + h, z))
	return s.mesh()


## Four bars round a rectangle on the front face (at z), `wide` across and standing
## `proud` of it: the lip a label sits inside.
static func _frame(s: Sculpt, rect: Rect2, z: float, wide: float, proud: float, colour: Color) -> void:
	var middle := rect.get_center()
	var at := z + proud / 2.0
	for side: float in [-1.0, 1.0]:
		s.box(Vector3(middle.x, middle.y + side * (rect.size.y + wide) / 2.0, at),
			Vector3(rect.size.x + wide * 2.0, wide, proud), colour)
		s.box(Vector3(middle.x + side * (rect.size.x + wide) / 2.0, middle.y, at),
			Vector3(wide, rect.size.y, proud), colour)


## The edge that goes into the machine, at the cartridge's foot (y): a dark strip
## with a row of gold contacts in it.
static func _contacts(s: Sculpt, y: float, width: float, depth: float, count: int, dark: Color) -> void:
	s.box(Vector3(0, y - 0.3, 0), Vector3(width, 0.6, depth), dark)
	var pitch := width / count
	for i in count:
		s.box(Vector3(-width / 2.0 + pitch * (i + 0.5), y - 0.8, 0), Vector3(pitch * 0.55, 0.6, depth * 0.8), GOLD)


## A favourite's star: STAR_ROWS as blocks, each run of squares one block.
static func star(colour: Color) -> ArrayMesh:
	var s := Sculpt.new()
	var rows := STAR_ROWS.size()
	for y in rows:
		var row: String = STAR_ROWS[y]
		var x := 0
		while x < row.length():
			if row[x] != "#":
				x += 1
				continue
			var run := 0
			while x + run < row.length() and row[x + run] == "#":
				run += 1
			s.box(Vector3((x + run / 2.0 - row.length() / 2.0) * STAR_BLOCK, (rows / 2.0 - y - 0.5) * STAR_BLOCK, 0),
				Vector3(run * STAR_BLOCK, STAR_BLOCK, STAR_BLOCK * 1.4), colour)
			x += run
	return s.mesh()


# ----------------------------------------------------------------------- the deck

## The machine a cartridge of `id` drops into, in the theme's colours: its top is at
## y = 0 and its opening's middle at the origin. {body, lamp: meshes}. The lamp is
## the small light on its front, shown once the cartridge is home.
func deck(id: String, colours: Dictionary) -> Dictionary:
	var made := design(id)
	var slot: Vector2 = made.slot
	var shell: Color = colours.shell
	var bezel: Color = colours.bezel
	var s := Sculpt.new()
	# The body, drawn from its side and pushed out across the screen: a block with its
	# top front edge cut away.
	s.at = Transform3D(Basis(Vector3.UP, PI / 2.0), Vector3.ZERO)
	s.slab(PackedVector2Array([
		Vector2(-130, -170), Vector2(130, -170), Vector2(130, 0), Vector2(-116, 0), Vector2(-130, -14),
	]), -210.0, 210.0, shell)
	s.at = Transform3D.IDENTITY
	s.box(Vector3(0, -24, 130.5), Vector3(420, 5, 1.0), bezel)
	s.box(Vector3(-122, -62, 130.5), Vector3(96, 44, 1.0), colours.panel)
	s.box(Vector3(-122, -62, 131.0), Vector3(20, 20, 1.0), colours.bone)

	# The opening: dark, with a collar in the cartridge's own plastic round it.
	var collar: Color = made.collar
	var lip := 6.0
	var rise := 4.0 if id == "disc" else 8.0
	s.box(Vector3(0, 0.3, 0), Vector3(slot.x, 0.6, slot.y), SLOT_DARK)
	for side: float in [-1.0, 1.0]:
		s.box(Vector3(0, rise / 2.0, side * (slot.y + lip) / 2.0), Vector3(slot.x + lip * 2.0, rise, lip), collar)
		s.box(Vector3(side * (slot.x + lip) / 2.0, rise / 2.0, 0), Vector3(lip, rise, slot.y), collar)
	match id:
		"slab":  # a flap standing open behind the opening
			s.box(Vector3(0, 15, -slot.y / 2.0 - lip - 3.0), Vector3(slot.x, 30, 3), collar.darkened(0.2))
		"loaf":  # a wide lever in front of it
			s.box(Vector3(0, 2, 66), Vector3(120, 4, 16), collar.lightened(0.2))
		"pocket":  # a speaker's slots to one side
			for i in 5:
				s.box(Vector3(150, 0.8, -40.0 + i * 12.0), Vector3(44, 1.6, 5), SLOT_DARK)
		"card":  # a ramp the card slides down
			s.box(Vector3(0, 1.2, slot.y / 2.0 + lip + 9.0), Vector3(slot.x, 2.4, 18), collar.darkened(0.15))
		"tape":  # a row of keys to press down, in front of it, and a counter to one side
			for i in 5:
				s.box(Vector3(-56.0 + i * 28.0, 2.5, 60.0), Vector3(22, 5, 20),
					colours.bezel if i == 2 else collar.lightened(0.25))
			s.box(Vector3(158, 1.0, -12), Vector3(46, 2, 20), SLOT_DARK)
			for i in 3:
				s.box(Vector3(146.0 + i * 12.0, 2.2, -12), Vector3(9, 0.6, 13), colours.bone)
		"disc":  # a round window to see the disc turn
			s.at = Transform3D(Basis(Vector3.RIGHT, -PI / 2.0), Vector3(0, 0.4, -62))
			s.ring(0.0, 30.0, 0.0, 20, SLOT_DARK)
			s.ring(30.0, 36.0, 0.6, 20, collar)
			s.at = Transform3D.IDENTITY

	var lamp := Sculpt.new()
	lamp.box(Vector3(150, -62, 131.0), Vector3(16, 8, 2.0), colours.bone)
	return {"body": s.mesh(), "lamp": lamp.mesh()}
