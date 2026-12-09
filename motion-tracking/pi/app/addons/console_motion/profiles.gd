extends RefCounted
## Players' sizes, measured once and kept on the console, so that a game can put its
## buttons where each player can reach them.
##
## A game places things by a player's shoulders: so many shoulder-widths up, or out to
## the side. That suits a child and an adult alike only if everybody's arms are as long
## beside their shoulders, and they are not: through the tracker's model a straight arm
## has put its fist anywhere from 2.1 to 2.8 shoulder-widths from its shoulder. A
## square at 2.5 is easy for one player and out of reach for the next.
##
## The Motion Tracking Test's CALIBRATE mode measures a player: how far each arm
## reaches low, out to the side, high and straight up. It keeps that in a file on the
## console, with the shape of their body as the camera sees it, by which they are
## known again. This script reads the file, and gives a game places within the reach
## of the player in front of it.
##
##     const Profiles := preload("res://addons/console_motion/profiles.gd")
##     var profiles := Profiles.new()               # reads what the console has kept
##
##     # At each look, for a player who is followed or is holding their hands up to be:
##     var mine := profiles.fit(player)
##     # Up and out to their right, four fifths of the way to full stretch:
##     button.position = mine.spot(player, Profiles.RIGHT, 45.0, 0.8)
##
##     profiles.forget()                            # with tracker.let_go(): somebody new
##
## fit() learns a player's shape from the looks in which both their hands are up, which
## is how a game picks its player (--pick=hands-up). After a dozen such looks it settles
## on one of three answers, and keeps to it until forget():
##
##   somebody kept     the measured player whose shape is nearest, if it is near enough
##   a guess           nobody near: the usual reach, made longer or shorter by how long
##                     this player's arms are beside their shoulders
##   the usual reach   before it has settled, and for a player whose arms it never saw
##
## A game that keeps a steady middle and shoulder-width of its own, as most do, asks
## for the place in shoulder-widths and scales it itself:
##
##     var at := centre + mine.offset(Profiles.RIGHT, 45.0, 0.8) * unit
##
## And one with a layout made already can stretch it: mine.stretch() is this player's
## reach beside the usual one, 1.0 for a player like most.
##
## Angles are degrees up from straight out to the side: -90 hangs down, 0 is out, 90 is
## straight up. Right and left are the player's own, which in the mirrored picture are
## the right and left of the screen. Lengths are in shoulder-widths, as across() gives
## one. A player's points must be in pixels that keep the picture's shape: set
## `tracker.area` to where the picture is shown.
##
## Nothing here has been tried on a person. How near two shapes must be to be one
## player (SAME), and the usual reach (USUAL), are first guesses, to be set again from
## the profiles real players leave: each has what it was taken for before it was
## measured.

const Tracker := preload("res://addons/console_motion/tracker.gd")

const FORMAT := 1  # of the file: docs/godot.md in the library has its fields
const FILE := "motion-profiles.json"  # in the console's own folder of settings
const MOST := 24  # profiles kept: the oldest goes when there is one more

const RIGHT := 0
const LEFT := 1
const ARMS: Array[String] = ["right", "left"]
## The four places an arm is measured in, and the degrees each is asked for.
const POSES: Array[String] = ["low", "out", "high", "up"]
const DEGREES := {"low": -45.0, "out": 0.0, "high": 45.0, "up": 90.0}
## How far a fist is from its shoulder in each, in shoulder-widths, for a player nobody
## has measured. One man's straight arm, out, read 2.09 to 2.44 through the tracker's
## model; the rest are guessed from that.
const USUAL := {"low": 2.2, "out": 2.3, "high": 2.4, "up": 2.5}
## And how long such a player's arm is, shoulder to elbow to wrist: a fist's middle is
## 0.3 of the forearm beyond the wrist.
const USUAL_ARM := 2.0
## What a player is known again by, each in shoulder-widths with both hands up: the
## nose above the shoulders, the hips below them, and an arm's length.
const KNOWN_BY: Array[String] = ["head", "trunk", "arm"]
const RAISED := 0.3  # a wrist this far above its own shoulder is up, for learning a shape
const SETTLE := 12  # looks with both hands up before fit() settles
## Two shapes this near are taken for one player. The distance is that of whichever
## of the things they are known by differs most, as a share: 0.1 is every one of them
## within about a tenth.
const SAME := 0.1


## One player's reach. `id` is 0 for one nobody measured: the usual reach, or a guess.
class Profile:
	var id := 0
	var name := ""  ## nobody is asked for one: the library's tools/profiles.py sets it
	var made := ""  ## when, as "2026-12-07 19:58"
	var build := {}  ## what they are known again by: KNOWN_BY's three, with both hands up
	## For "right" and "left", each place measured: {"out": [degrees, widths], ...}. The
	## degrees are where the arm really was, which is near what was asked.
	var reach := {"right": {}, "left": {}}
	## Whatever else the file has of them, as it is there: where they stood, the places
	## the picture cut short, the squares they were timed on (docs/godot.md).
	var notes := {}

	var _curves := {}

	## Whether this arm was measured at all. One that was not borrows the other's.
	func measured(arm: int) -> bool:
		return not _pairs(arm).is_empty()

	## Notes one place an arm reached.
	func set_reach(arm: int, pose: String, degrees: float, far: float) -> void:
		if not reach.has(ARMS[arm]):
			reach[ARMS[arm]] = {}
		reach[ARMS[arm]][pose] = [snappedf(degrees, 0.1), snappedf(far, 0.001)]
		_curves.clear()

	## How far this arm's fist gets from its shoulder at an angle, in shoulder-widths:
	## between two places measured, part way from one to the other, and beyond the
	## last, as far as that one.
	func widths(arm: int, degrees: float) -> float:
		var curve := _curve(arm)
		if degrees <= curve[0].x:
			return curve[0].y
		for i in range(1, curve.size()):
			if degrees <= curve[i].x:
				return lerpf(curve[i - 1].y, curve[i].y,
					(degrees - curve[i - 1].x) / maxf(curve[i].x - curve[i - 1].x, 0.001))
		return curve[curve.size() - 1].y

	## Where a fist is at `share` of the way to full stretch, from the middle of the
	## shoulders, in shoulder-widths: x to the right of the screen, y down.
	func offset(arm: int, degrees: float, share := 1.0) -> Vector2:
		var far := widths(arm, degrees) * share
		var turn := deg_to_rad(degrees)
		return Vector2((1.0 if arm == RIGHT else -1.0) * (0.5 + cos(turn) * far), -sin(turn) * far)

	## The same on the screen, for a player as they are in this look. Four fifths of
	## the way is easy to hold; all of it is a stretch. Given the picture's place in
	## `inside`, a spot the picture has no room for is pulled in along the arm.
	func spot(player: Tracker.Player, arm: int, degrees: float, share := 0.8, inside := Rect2()) -> Vector2:
		return place(player.shoulders(), player.across(), arm, degrees, share, inside)

	## And for a game that keeps the middle of the shoulders and their width itself.
	func place(middle: Vector2, unit: float, arm: int, degrees: float, share := 0.8, inside := Rect2()) -> Vector2:
		var at := middle + offset(arm, degrees, share) * unit
		if not inside.has_area() or inside.has_point(at):
			return at
		var shoulder := middle + Vector2((0.5 if arm == RIGHT else -0.5) * unit, 0.0)
		if not inside.has_point(shoulder):
			return at.clamp(inside.position, inside.end)
		# As far along the arm as the picture goes.
		var way := at - shoulder
		var most := 1.0
		for axis in 2:
			if way[axis] > 0.0:
				most = minf(most, (inside.end[axis] - shoulder[axis]) / way[axis])
			elif way[axis] < 0.0:
				most = minf(most, (inside.position[axis] - shoulder[axis]) / way[axis])
		return shoulder + way * clampf(most, 0.0, 1.0)

	## Whether either hand gets to a place on the screen, for a layout made already:
	## the nearer arm's reach the way the place lies, or `share` of it. Arms are
	## measured on their own side, so a place across the body is judged too kindly.
	func reaches(middle: Vector2, unit: float, point: Vector2, share := 1.0) -> bool:
		for arm in 2:
			var side := 1.0 if arm == RIGHT else -1.0
			var from := (point - middle) / maxf(unit, 0.001) - Vector2(side * 0.5, 0.0)
			if from.length() <= widths(arm, rad_to_deg(atan2(-from.y, side * from.x))) * share:
				return true
		return false

	## This player's reach beside the usual one: 1.0 for a player like most, less for
	## shorter arms. A game multiplies a layout it has in shoulder-widths by it.
	func stretch() -> float:
		var mine := 0.0
		var usual := 0.0
		for pose in POSES:
			usual += 2.0 * USUAL[pose]
			for arm in 2:
				mine += widths(arm, DEGREES[pose])
		return mine / usual

	## As the file has it.
	func to_dictionary() -> Dictionary:
		var all := {"id": id, "name": name, "made": made, "build": build, "reach": reach}
		all.merge(notes)
		return all

	static func from_dictionary(all: Dictionary) -> Profile:
		var profile := Profile.new()
		profile.id = int(all.get("id", 0))
		profile.name = str(all.get("name", ""))
		profile.made = str(all.get("made", ""))
		if all.get("build") is Dictionary:
			profile.build = all["build"]
		if all.get("reach") is Dictionary:
			for arm in ARMS:
				if all["reach"].get(arm) is Dictionary:
					profile.reach[arm] = all["reach"][arm]
		for key: String in all:
			if key not in ["id", "name", "made", "build", "reach"]:
				profile.notes[key] = all[key]
		return profile

	## An arm's places as [degrees, widths], whatever the file made of them.
	func _pairs(arm: int) -> Array[Vector2]:
		var pairs: Array[Vector2] = []
		var places: Variant = reach.get(ARMS[arm])
		if places is Dictionary:
			for pose: Variant in places:
				var pair: Variant = places[pose]
				if pair is Array and pair.size() >= 2 and (pair[0] is float or pair[0] is int) \
						and (pair[1] is float or pair[1] is int) and pair[1] > 0.0:
					pairs.append(Vector2(pair[0], pair[1]))
		return pairs

	func _curve(arm: int) -> Array[Vector2]:
		if _curves.has(arm):
			return _curves[arm]
		var curve := _pairs(arm)
		if curve.is_empty():
			curve = _pairs(1 - arm)
		if curve.is_empty():
			for pose in POSES:
				curve.append(Vector2(DEGREES[pose], USUAL[pose]))
		curve.sort_custom(func(a: Vector2, b: Vector2) -> bool: return a.x < b.x)
		_curves[arm] = curve
		return curve


## What fit() has seen of one player so far.
class Watch:
	var seen := {"head": [], "trunk": [], "arm": []}
	var looks := 0
	var chosen: Profile


var path := ""  ## the file
var kept: Array[Profile] = []  ## everybody measured, the oldest first
var trouble := ""  ## why the file could not be read or written, for a log: "" if it could

var _watched := {}  # a player's side -> Watch


## Reads what the console has kept. `file` names another file than the console's own.
func _init(file := "") -> void:
	path = file if not file.is_empty() else kept_at()
	read()


## Where a console keeps its players: with its other settings (CONSOLE_STATE_DIR names
## another folder), which a factory reset erases.
static func kept_at() -> String:
	var folder := OS.get_environment("CONSOLE_STATE_DIR")
	if folder.is_empty():
		folder = OS.get_environment("HOME").path_join(".config/console")
	return folder.path_join(FILE)


## Reads the file again. A file that is not there is nobody kept, and no trouble.
func read() -> void:
	kept.clear()
	trouble = ""
	if not FileAccess.file_exists(path):
		return
	var json := JSON.new()  # which says nothing in the log of a file it cannot read
	var all: Variant = json.data if json.parse(FileAccess.get_file_as_string(path)) == OK else null
	if not all is Dictionary or not all.get("profiles") is Array:
		trouble = "%s is not a list of players" % path
		return
	for one: Variant in all["profiles"]:
		if one is Dictionary and int(one.get("id", 0)) > 0:
			kept.append(Profile.from_dictionary(one))


## Writes the file. False, and `trouble`, if it could not.
func write() -> bool:
	var profiles := []
	for profile in kept:
		profiles.append(profile.to_dictionary())
	DirAccess.make_dir_recursive_absolute(path.get_base_dir())
	# Whole or not at all: a game may be reading it.
	var file := FileAccess.open(path + ".new", FileAccess.WRITE)
	if file == null:
		trouble = "could not write %s" % path
		return false
	file.store_string(JSON.stringify({"format": FORMAT, "profiles": profiles}, "  ") + "\n")
	file.close()
	if DirAccess.rename_absolute(path + ".new", path) != OK:
		trouble = "could not write %s" % path
		return false
	trouble = ""
	return true


## Keeps a player just measured, gives them the next number, and writes the file.
func add(profile: Profile) -> int:
	var last := 0
	for other in kept:
		last = maxi(last, other.id)
	profile.id = last + 1
	kept.append(profile)
	while kept.size() > MOST:
		kept.remove_at(0)
	write()
	return profile.id


## Forgets a kept player. False if there is none of that number.
func remove(id: int) -> bool:
	for i in kept.size():
		if kept[i].id == id:
			kept.remove_at(i)
			write()
			return true
	return false


## The kept player of that number, or null.
func find(id: int) -> Profile:
	for profile in kept:
		if profile.id == id:
			return profile
	return null


## The profile to place things by for this player: call it at every look. See the top.
func fit(player: Tracker.Player) -> Profile:
	var watch: Watch = _watched.get(player.side)
	if watch == null:
		watch = Watch.new()
		_watched[player.side] = watch
	if watch.chosen != null:
		return watch.chosen
	var shape := measure(player)
	if shape.get("up", false):
		for key in KNOWN_BY:
			if shape.has(key):
				watch.seen[key].append(shape[key])
		watch.looks += 1
	if watch.looks < SETTLE:
		return usual()
	watch.chosen = for_build(middling(watch.seen))
	return watch.chosen


## Whether fit() has settled on this player's profile.
func settled(side := 0) -> bool:
	return _watched.has(side) and _watched[side].chosen != null


## Has fit() begin again, for somebody new: call it with tracker.let_go(). With two
## players, `side` 0 or 1 forgets that one alone.
func forget(side := -1) -> void:
	if side < 0:
		_watched.clear()
	else:
		_watched.erase(side)


## The profile for a shape: the kept player it is nearest, if near enough, or a guess.
func for_build(build: Dictionary) -> Profile:
	var near := nearest(build)
	if near.profile != null and near.off <= SAME:
		return near.profile
	return guess(build)


## The kept player a shape is nearest, and how far off it is: {profile, off}. Nobody
## kept, or nothing to tell them by, is {null, INF}.
func nearest(build: Dictionary) -> Dictionary:
	var best := {"profile": null, "off": INF}
	for i in range(kept.size() - 1, -1, -1):  # the newest of two as near
		var off := apart(build, kept[i].build)
		if off < best.off:
			best = {"profile": kept[i], "off": off}
	return best


## How unlike two shapes are: of what both are known by, how far the one that differs
## most is out, as a share. The most and not the middle, so that arms a seventh longer
## are not hidden by a head and a trunk alike. INF with fewer than two things to tell
## them by.
static func apart(a: Dictionary, b: Dictionary) -> float:
	var most := 0.0
	var count := 0
	for key in KNOWN_BY:
		if _number(a.get(key)) and _number(b.get(key)) and a[key] > 0.0 and b[key] > 0.0:
			most = maxf(most, absf(log(a[key] / b[key])))
			count += 1
	return most if count >= 2 else INF


## The usual reach: for a player nobody has measured and whose arms were never seen.
func usual() -> Profile:
	var profile := Profile.new()
	for arm in 2:
		for pose in POSES:
			profile.set_reach(arm, pose, DEGREES[pose], USUAL[pose])
	return profile


## A guess for a player nobody has measured, from how long their arms are: as much
## further than their arm as the kept players reach, or with nobody kept, as the usual
## player does.
func guess(build: Dictionary) -> Profile:
	var profile := usual()
	profile.build = build
	if not _number(build.get("arm")) or build["arm"] <= 0.0:
		return profile
	for pose in POSES:
		var beside: Array[float] = []
		for other in kept:
			if not _number(other.build.get("arm")) or other.build["arm"] <= 0.0:
				continue
			for arm in 2:
				var pair: Variant = other.reach.get(ARMS[arm], {}).get(pose)
				if pair is Array and pair.size() >= 2 and _number(pair[1]):
					beside.append(pair[1] / other.build["arm"])
		var far: float = build["arm"] * (_middle(beside) if not beside.is_empty() else USUAL[pose] / USUAL_ARM)
		for arm in 2:
			profile.set_reach(arm, pose, DEGREES[pose], far)
	return profile


## One look's worth of a player's shape, in shoulder-widths: "head", "trunk" and "arm"
## where the model was sure of their points, and "up" when both hands are. {} with a
## shoulder unsure.
static func measure(player: Tracker.Player) -> Dictionary:
	if not player.has(Tracker.RIGHT_SHOULDER) or not player.has(Tracker.LEFT_SHOULDER):
		return {}
	var across := player.across()
	if across <= 0.0:
		return {}
	var shape := {"across": across, "up": true}
	if player.has(Tracker.NOSE):
		shape["head"] = player.head().distance_to(player.shoulders()) / across
	if player.has(Tracker.RIGHT_HIP) and player.has(Tracker.LEFT_HIP):
		shape["trunk"] = player.hips().distance_to(player.shoulders()) / across
	var arms := 0.0
	var count := 0
	for arm in 2:
		var shoulder := player.points[Tracker.RIGHT_SHOULDER + arm]
		var wrist := player.points[Tracker.RIGHT_WRIST + arm]
		if not player.has(Tracker.RIGHT_WRIST + arm) or shoulder.y - wrist.y < RAISED * across:
			shape["up"] = false
		if player.has(Tracker.RIGHT_ELBOW + arm) and player.has(Tracker.RIGHT_WRIST + arm):
			var elbow := player.points[Tracker.RIGHT_ELBOW + arm]
			arms += (shoulder.distance_to(elbow) + elbow.distance_to(wrist)) / across
			count += 1
	if count > 0:
		shape["arm"] = arms / count
	return shape


## The middle one of each list of looks: a shape from many looks at it. A list with
## nothing in it is left out.
static func middling(seen: Dictionary) -> Dictionary:
	var build := {}
	for key: String in seen:
		if not (seen[key] as Array).is_empty():
			build[key] = snappedf(_middle(seen[key]), 0.001)
	return build


static func _middle(numbers: Array) -> float:
	var sorted := numbers.duplicate()
	sorted.sort()
	@warning_ignore("integer_division")
	var half := sorted.size() / 2
	return sorted[half] if sorted.size() % 2 == 1 else (sorted[half - 1] + sorted[half]) / 2.0


static func _number(value: Variant) -> bool:
	return value is float or value is int
