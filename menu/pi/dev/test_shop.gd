extends SceneTree
## Tests the games list's shop (launcher/shop.gd) with no screen: built for no games, one,
## four and forty, the eye's walk in from the street, a press while walking, left and
## right along the shelf, a box turned into another kind, the system menu opened over
## the walk, and a game started. Through all of it the eye must stay in the street or
## the shop, come in through the doorway with the doors open, keep off the shelves, and
## end each move with the chosen game's box before it.
##
##   godot --headless --path pi/launcher -s "$PWD/pi/dev/test_shop.gd"
##
## It ends with 1 if a check fails. A script error shows as "SCRIPT ERROR" in what it
## prints, and one that stops this script ends it with 1 after GIVE_UP seconds.

const Shop := preload("res://shop.gd")
const Colours := preload("res://theme.gd")
const Cartridges := preload("res://cartridges.gd")
const STEP := 1.0 / 60.0
const GIVE_UP := 120.0

var _failed := 0
var _checks := 0
var _shop: Node3D
var _depth := 0.0  # how deep the shop is built for this many games


func _initialize() -> void:
	create_timer(GIVE_UP).timeout.connect(
		func() -> void:
			print("gave up after %d s: this script was stopped by an error above" % int(GIVE_UP))
			quit(1)
	)
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	_checks += 1
	if not ok:
		_failed += 1
		print("FAILED: " + what)


func _run() -> void:
	var colours := Colours.resolve(Colours.preset(Colours.DEFAULT))
	for count: int in [0, 1, 4, 40]:
		var began := Time.get_ticks_usec()
		_make(count, colours)
		print("%d games: built in %.0f ms" % [count, (Time.get_ticks_usec() - began) / 1000.0])
		_walk_in(count)
		if count > 0:
			_along(count)
		_shop.free()
	_make(4, colours)
	_press_while_walking()
	_paused_while_walking()
	_order_while_walking()
	_turn_a_box()
	_another_theme()
	_start_a_game()
	_shop.free()
	_make(4, colours)
	_shop.still = true  # the Theme screen's copy: no walk, no sway
	_shop.arrive()
	_check(not _shop.entering, "a still shop is at the shelf at once")
	_shop.free()
	print("%d checks, %d failed" % [_checks, _failed])
	quit(1 if _failed > 0 else 0)


## A shop of `count` games, on their kinds in turn, with a picture for each cover.
func _make(count: int, colours: Dictionary) -> void:
	_shop = Shop.new()
	root.add_child(_shop)
	_shop.set_colours(colours)
	var games := []
	var ids: Array[String] = []
	for i in count:
		var id := "game-%02d" % i
		games.append({"id": id, "design": Cartridges.DESIGNS[i % Cartridges.DESIGNS.size()],
			"favourite": i == 1, "dim": i == 2})
		ids.append(id)
	_shop.set_games(games)
	var image := Image.create(16, 16, false, Image.FORMAT_RGBA8)
	image.fill(Color("3a7"))
	var cover := ImageTexture.create_from_image(image)
	for id in ids:
		_shop.set_cover(id, cover)
	_shop.set_order(ids, ids[0] if count > 0 else "")
	_depth = maxf(Shop.AISLE_FROM + maxf(count * (Shop.WIDEST + Shop.GAP) - Shop.GAP, Shop.WIDEST)
		+ Shop.SIDE + Shop.BAY + 300.0, 1500.0)


## Runs the shop for `seconds`, checking where the eye is at every frame.
func _run_for(seconds: float, what: String) -> void:
	for i in int(ceil(seconds / STEP)):
		_shop.step(STEP)
		_eye_is_inside(what)


## The eye is in the street, or in the shop and off its shelves, and comes through the
## front only by the doorway, with the doors open.
func _eye_is_inside(what: String) -> void:
	var eye: Vector3 = _shop._camera.global_position
	if eye.z > 4.0:  # the street
		_check(absf(eye.x) < Shop.FRONT and eye.y > 60.0 and eye.y < Shop.DOOR_HIGH + 200.0,
			"%s: the eye in the street at %s" % [what, eye])
		return
	if eye.z > -24.0:  # in the doorway
		_check(absf(eye.x) < Shop.DOOR - 20.0 and eye.y < Shop.DOOR_HIGH - 20.0,
			"%s: the eye goes through the front at %s, not the doorway" % [what, eye])
		_check(_shop._door > 0.95, "%s: the eye in the doorway with the doors %.2f open" % [what, _shop._door])
		return
	# In the shop: off the games' shelf (its front at AISLE_X + 10, the boxes 40 beyond)
	# and the stock across the aisle, under the ceiling, before the back wall.
	_check(eye.x > Shop.AISLE_X + 90.0 and eye.x < Shop.RIGHT_WALL - 90.0,
		"%s: the eye at x %.0f, against a shelf" % [what, eye.x])
	_check(eye.y > 60.0 and eye.y < Shop.CEILING - 40.0, "%s: the eye at height %.0f" % [what, eye.y])
	_check(eye.z > -_depth + 40.0, "%s: the eye at z %.0f, through the back wall (%.0f)" % [what, eye.z, -_depth])


## Where `id`'s box is seen, as a share of the way from the middle of the picture to its
## left or right edge (0 the middle, 1 the edge), or 9 when it is behind the eye.
func _across(id: String) -> float:
	var box = _shop._boxes[id]
	var size: Vector3 = box.parts.size
	var at: Vector3 = box.node.global_transform * Vector3(0, size.y / 2.0, size.z / 2.0)
	var seen: Vector3 = _shop._camera.global_transform.affine_inverse() * at
	if seen.z >= -1.0:
		return 9.0
	var half := tan(deg_to_rad(_shop._camera.fov / 2.0)) * 16.0 / 9.0
	return absf(seen.x / -seen.z) / half


func _walk_in(count: int) -> void:
	var what := "%d games, walking in" % count
	_shop.arrive()
	_check(_shop.entering, what + ": entering")
	_check(_shop._camera.global_position.z > 600.0, what + ": starts in the street")
	var walked := 0.0
	while _shop.entering and walked < Shop.WALK_FOR + 3.0:
		_shop.step(STEP)
		walked += STEP
		_eye_is_inside(what)
	_check(not _shop.entering, what + ": still walking after %.1f s" % walked)
	_check(walked <= Shop.WALK_FOR + 1.05, what + ": took %.2f s" % walked)
	_run_for(1.0, what)
	if count > 0:
		var id: String = _shop.chosen()
		_check(_across(id) < 0.12, what + ": the first game's box is %.2f from the middle" % _across(id))
		_check(_shop._boxes[id].pull > 0.95, what + ": the first game's box is not held out")
	else:
		_check(_shop.chosen() == "", what + ": a game chosen on an empty shelf")


## Right along every game to the end, then left back to the first, a step every 0.25 s.
func _along(count: int) -> void:
	var what := "%d games, along the shelf" % count
	var places: Array = range(1, count) + range(count - 2, -1, -1)
	for index: int in places:
		_shop.choose(index)
		_run_for(0.25, what)
	_run_for(1.2, what)
	var id: String = _shop.chosen()
	_check(id == "game-00", what + ": back at %s, not the first" % id)
	_check(_across(id) < 0.1, what + ": the chosen box is %.2f from the middle" % _across(id))
	for other: String in _shop._boxes:
		if other != id:
			_check(_shop._boxes[other].pull < 0.05, what + ": %s is still held out" % other)
	if count > 1:
		_shop.choose(count - 1)
		_run_for(1.5, what)
		id = _shop.chosen()
		_check(id == "game-%02d" % (count - 1), what + ": %s chosen, not the last" % id)
		_check(_across(id) < 0.1, what + ": the last box is %.2f from the middle" % _across(id))
		_shop.choose(count + 5)
		_check(_shop.chosen() == id, what + ": past the last game is the last")
		_shop.choose(0)
		_run_for(1.5, what)


func _press_while_walking() -> void:
	var what := "a press while walking in"
	_shop.arrive()
	_run_for(0.8, what)
	_shop.choose(2)
	_run_for(Shop.SKIP_FOR + 0.05, what)
	_check(not _shop.entering, what + ": still walking")
	_run_for(1.2, what)
	_check(_shop.chosen() == "game-02", what + ": %s chosen" % _shop.chosen())
	_check(_across("game-02") < 0.1, what + ": its box is %.2f from the middle" % _across("game-02"))


func _paused_while_walking() -> void:
	var what := "the system menu over the walk"
	_shop.arrive()
	_run_for(0.5, what)
	_shop.paused = true
	_shop.step(STEP)
	_check(not _shop.entering, what + ": still walking")
	_shop.paused = false
	_run_for(0.5, what)


func _order_while_walking() -> void:
	var what := "the order changed while walking in"
	_shop.arrive()
	_run_for(0.5, what)
	var ids: Array[String] = ["game-03", "game-00"]
	_shop.set_order(ids, "game-03")
	_run_for(Shop.SKIP_FOR + 1.5, what)
	_check(not _shop.entering, what + ": still walking")
	_check(_across("game-03") < 0.1, what + ": its box is %.2f from the middle" % _across("game-03"))
	_check(not _shop._boxes["game-01"].node.visible, what + ": a box left out is still on the shelf")
	var all: Array[String] = ["game-00", "game-01", "game-02", "game-03"]
	_shop.set_order(all, "game-00")
	_run_for(1.5, what)
	_check(_shop._boxes["game-01"].node.visible, what + ": a box put back is not on the shelf")


func _turn_a_box() -> void:
	var what := "a box turned into another kind"
	_shop.settle()
	var box = _shop._boxes["game-00"]
	var to := "card" if box.design != "card" else "disc"
	_shop.set_design("game-00", to)
	_check(box.swap >= 0.0, what + ": not turning")
	_run_for(Shop.SWAP_FOR + 0.3, what)
	_check(box.design == to, what + ": it is a %s, not a %s" % [box.design, to])
	_check(box.swap < 0.0, what + ": still turning")
	_check(_across("game-00") < 0.1, what + ": it is %.2f from the middle" % _across("game-00"))


func _another_theme() -> void:
	var what := "another theme"
	var before: String = _shop._built
	_shop.set_colours(Colours.resolve(Colours.PRESETS[1]))
	_check(_shop._built != before, what + ": the shop was not built again")
	_run_for(0.5, what)


func _start_a_game() -> void:
	var what := "a game starting"
	_shop.settle()
	var id: String = _shop.chosen()
	var box = _shop._boxes[id]
	_shop.launch(id)
	_check(_shop.launching(), what + ": not launching")
	var seen_open := false
	var t := 0.0
	while t < Shop.LAUNCH_FOR:
		_shop.step(STEP)
		t += STEP
		_eye_is_inside(what)
		if t < Shop.LAUNCH_HOME:
			_check(_across(id) < 0.6, what + ": its box is %.2f from the middle at %.2f s" % [_across(id), t])
		if box.lid.rotation.y < -deg_to_rad(160.0):
			seen_open = true
	_check(seen_open, what + ": the lid never opened")
	_check(box.inside.visible, what + ": nothing inside the open box")
	var size: Vector3 = box.parts.size
	var inside: Vector3 = box.node.global_transform * Vector3(0, size.y / 2.0, size.z / 2.0)
	var eye: Vector3 = _shop._camera.global_position
	_check(eye.distance_to(inside) < 90.0, what + ": the eye ends %.0f from the box" % eye.distance_to(inside))
