extends RefCounted
## Starts the console's tracker and hands a game what it sees.
##
## The tracker is a program of its own, `console-motion`. It watches the camera and
## writes each frame down a pipe with the hands found in that frame. A thread here
## reads the pipe, and take() gives the game the newest frame.
##
##     const Tracker := preload("res://addons/console_motion/tracker.gd")
##     var tracker := Tracker.new()
##
##     func _ready() -> void:
##         tracker.area = Rect2(0, 0, 720, 540)        # where the picture is on the screen
##         var trouble := tracker.start(["--follow=arms", "--picture=240x180"])
##         if not trouble.is_empty():
##             ...                                     # put the words on the screen
##
##     func _process(_delta: float) -> void:
##         var frame := tracker.take()
##         if not tracker.problem.is_empty():
##             ...                                     # the camera has stopped: say so, and leave
##         if frame != null:
##             for hand in frame.hands:
##                 ...                                 # hand.box and hand.points, in `area`'s pixels
##
##     func _exit_tree() -> void:
##         tracker.stop()                              # stops the camera too
##
## With --follow=arms a frame has its players too, each a whole figure of seventeen
## points with its own two fists. With --players=2 there is a player in each half of
## the picture, and they are looked at by turns: a frame has the one it looked at.
##
##             for player in frame.players:
##                 ...                                 # player.side, player.head(), player.fists
##
## In a room with more people than players, the figure nearest the middle may be
## somebody watching. Add --pick=hands-up and the tracker follows nobody until they
## have held both hands up for a moment, and then that body alone. Meanwhile the frames
## have no fists, and the one holding their hands up comes as a player who is not
## followed yet, to show them that they have been seen:
##
##                 if not player.followed():
##                     ...                             # player.picked, 0 to 1: how nearly they are
##
## let_go() has the tracker forget its player, for the next to hold their hands up:
## call it as a new game begins.
##
## Named with preload, not class_name: a game run with `godot --path` and never opened
## in the editor has no list of class names.

const VERSION := "0.3.0"
const PROTOCOL := 1  # the messages read here: docs/protocol.md in the library

## Where setup.sh puts the tracker on a console, under the home folder.
const INSTALLED := "console-motion/venv/bin/console-motion"

const MAGIC := "MTRK"
const HEADER_BYTES := 32
const HAND_BYTES := 196
const FRAME := 1
const WORDS := 2
const LAST_WORDS := 3
const PLAYERS := 4
const POINTS := 21
const PLAYER_BYTES := 212  # what is read of every player
const PLAYER_BYTES_PICKED := 216  # since tracker 0.3.0: and how far they are picked
const JOINTS := 17

## A player's seventeen points. Right and left are the player's own, which in the
## mirrored picture are the right and left of the screen too.
const NOSE := 0
const RIGHT_EYE := 1
const LEFT_EYE := 2
const RIGHT_EAR := 3
const LEFT_EAR := 4
const RIGHT_SHOULDER := 5
const LEFT_SHOULDER := 6
const RIGHT_ELBOW := 7
const LEFT_ELBOW := 8
const RIGHT_WRIST := 9
const LEFT_WRIST := 10
const RIGHT_HIP := 11
const LEFT_HIP := 12
const RIGHT_KNEE := 13
const LEFT_KNEE := 14
const RIGHT_ANKLE := 15
const LEFT_ANKLE := 16
## Pairs of those points to join, to draw a figure.
const BODY_BONES: Array[int] = [
	RIGHT_SHOULDER, LEFT_SHOULDER, RIGHT_SHOULDER, RIGHT_ELBOW, RIGHT_ELBOW, RIGHT_WRIST,
	LEFT_SHOULDER, LEFT_ELBOW, LEFT_ELBOW, LEFT_WRIST,
	RIGHT_SHOULDER, RIGHT_HIP, LEFT_SHOULDER, LEFT_HIP, RIGHT_HIP, LEFT_HIP,
	RIGHT_HIP, RIGHT_KNEE, RIGHT_KNEE, RIGHT_ANKLE, LEFT_HIP, LEFT_KNEE, LEFT_KNEE, LEFT_ANKLE]
## A point the model was less sure of than this is a guess: has() says.
const POINT_SURE := 0.2


## One hand in a frame, or with --follow=arms one fist.
class Hand:
	var id := 0  ## stays the same for as long as the hand is followed
	var score := 0.0  ## 0 to 1, how sure the model is of it
	var right := 0.0  ## 0 to 1, how sure that it is a right hand, in the mirrored picture
	var box := Rect2()  ## round the hand; round the fist, a square
	## A hand's 21 points: the wrist, then each finger from the thumb, knuckle to tip
	## (fingers.gd names them). A fist's are its arm: see wrist(), elbow(), shoulder().
	var points := PackedVector2Array()
	var arm := false  ## a fist, found from the arm

	## The middle of the box: for a fist, the fist's middle.
	func middle() -> Vector2:
		return box.get_center()

	## For a fist, the joints of its arm. A joint the model was unsure of is a guess.
	func wrist() -> Vector2:
		return points[0]

	func elbow() -> Vector2:
		return points[1]

	func shoulder() -> Vector2:
		return points[2]


## One player's whole figure, found with --follow=arms.
class Player:
	## 0 for the only player, or with two the one on the left of the picture; 1 for the
	## one on the right.
	var side := 0
	var score := 0.0  ## 0 to 1, how sure the model is that a player is there
	var points := PackedVector2Array()  ## the seventeen points, NOSE to LEFT_ANKLE
	var sure := PackedFloat32Array()  ## 0 to 1 for each point, how sure the model is of it
	## This player's fists in this frame: none, one or two. Their ids are 1 and 2 on
	## side 0, 3 and 4 on side 1, the right arm first.
	var fists: Array[Hand] = []
	## 1 for a player who is followed. With --pick=hands-up, less for somebody who is
	## holding both hands up and is not followed yet: 0 as their hands go up, nearly 1
	## as they are about to be. They have no fists until then.
	var picked := 1.0

	## Whether this is a player the tracker follows, and not somebody still holding
	## their hands up to be one.
	func followed() -> bool:
		return picked >= 1.0

	## Whether a point was found, and is not a guess. Knees and ankles are often out
	## of the picture.
	func has(point: int) -> bool:
		return sure[point] >= POINT_SURE

	func head() -> Vector2:
		return points[NOSE]

	## The middle of the two shoulders: where a player is, for most games.
	func shoulders() -> Vector2:
		return (points[RIGHT_SHOULDER] + points[LEFT_SHOULDER]) / 2.0

	## From one shoulder to the other: a measure of how big the player is on the
	## screen, to size and to space things by.
	func across() -> float:
		return points[RIGHT_SHOULDER].distance_to(points[LEFT_SHOULDER])

	func hips() -> Vector2:
		return (points[RIGHT_HIP] + points[LEFT_HIP]) / 2.0

	## A made-up player standing square to the camera, for a test, a stand-in or a
	## script: the middle of their shoulders at `at_shoulders`, `width` from one
	## shoulder to the other, and a fist at each of the two places, with arms bent to
	## reach them. All in the same pixels, x to the right and y down. Every point is
	## there and sure.
	##
	## `build` makes them another shape, in shoulder-widths: "head" (the nose above
	## the shoulders, 0.62 left out), "trunk" (the hips below them, 1.4), "upper" and
	## "fore" (the two halves of an arm, 0.8 and 0.7). An arm too short to reach its
	## fist's place is stretched, unless "stretch" is false: its fist then stops where
	## a real arm would, at full stretch on the way there.
	static func standing(player_side: int, at_shoulders: Vector2, width: float, right_fist: Vector2,
			left_fist: Vector2, build := {}) -> Player:
		var player := Player.new()
		player.side = player_side
		player.score = 0.9
		player.points.resize(JOINTS)
		player.sure.resize(JOINTS)
		player.sure.fill(0.9)
		# A figure in shoulder-widths, from the middle of the shoulders.
		var head: float = build.get("head", 0.62)
		var trunk: float = build.get("trunk", 1.4)
		player.points[NOSE] = at_shoulders + Vector2(0, -head) * width
		player.points[RIGHT_EYE] = at_shoulders + Vector2(0.09, -head - 0.1) * width
		player.points[LEFT_EYE] = at_shoulders + Vector2(-0.09, -head - 0.1) * width
		player.points[RIGHT_EAR] = at_shoulders + Vector2(0.2, -head - 0.04) * width
		player.points[LEFT_EAR] = at_shoulders + Vector2(-0.2, -head - 0.04) * width
		player.points[RIGHT_SHOULDER] = at_shoulders + Vector2(0.5, 0) * width
		player.points[LEFT_SHOULDER] = at_shoulders + Vector2(-0.5, 0) * width
		player.points[RIGHT_HIP] = at_shoulders + Vector2(0.32, trunk) * width
		player.points[LEFT_HIP] = at_shoulders + Vector2(-0.32, trunk) * width
		player.points[RIGHT_KNEE] = at_shoulders + Vector2(0.34, trunk + 1.1) * width
		player.points[LEFT_KNEE] = at_shoulders + Vector2(-0.34, trunk + 1.1) * width
		player.points[RIGHT_ANKLE] = at_shoulders + Vector2(0.36, trunk + 2.15) * width
		player.points[LEFT_ANKLE] = at_shoulders + Vector2(-0.36, trunk + 2.15) * width
		var fists := [right_fist, left_fist]
		for arm in 2:
			var shoulder := player.points[RIGHT_SHOULDER + arm]
			var fist: Vector2 = fists[arm]
			# The upper arm is 0.8 of a shoulder-width and the forearm 0.7, and the
			# fist's middle is 0.3 of the forearm beyond the wrist, as the tracker
			# puts it. An arm too short to reach is stretched, or its fist stops short.
			var upper: float = build.get("upper", 0.8) * width
			var lower: float = build.get("fore", 0.7) * 1.3 * width
			if not build.get("stretch", true) and shoulder.distance_to(fist) > upper + lower:
				fist = shoulder + (fist - shoulder).normalized() * (upper + lower)
			var reach := maxf(shoulder.distance_to(fist), 0.001)
			var stretch := maxf(reach / (upper + lower), 1.0)
			upper *= stretch
			lower *= stretch
			reach = maxf(reach, absf(upper - lower))
			var along := (reach * reach + upper * upper - lower * lower) / (2.0 * reach)
			var off := sqrt(maxf(upper * upper - along * along, 0.0))
			var way := (fist - shoulder).normalized() if fist != shoulder else Vector2.DOWN
			var across_way := Vector2(-way.y, way.x)
			# Of the two ways an elbow can bend, the one that hangs lower and
			# further out from the body.
			var out := 0.75 if arm == 0 else -0.75
			var elbow := shoulder + way * along + across_way * off
			var other := shoulder + way * along - across_way * off
			if other.y + out * other.x > elbow.y + out * elbow.x:
				elbow = other
			var wrist := elbow + (fist - elbow) / 1.3
			player.points[RIGHT_ELBOW + arm] = elbow
			player.points[RIGHT_WRIST + arm] = wrist
			var hand := Hand.new()
			hand.id = 1 + 2 * player_side + arm
			hand.score = 0.9
			hand.right = 1.0 if arm == 0 else 0.0
			hand.arm = true
			var half := 0.225 * width
			hand.box = Rect2(fist - Vector2(half, half), Vector2(2.0 * half, 2.0 * half))
			hand.points.resize(POINTS)
			hand.points.fill(fist)
			hand.points[0] = wrist
			hand.points[1] = elbow
			hand.points[2] = shoulder
			player.fists.append(hand)
		return player


## One look at the camera: the picture, and the hands found in that very picture.
class Frame:
	var number := 0  ## the camera's count of frames; a gap is a frame passed over
	var arms := false  ## the hands are fists, found from the arms
	var width := 0  ## of the picture sent
	var height := 0
	## YUV 4:2:0 (picture.gd shows it), or empty with --no-picture and from a puppet alone.
	var picture := PackedByteArray()
	var hands: Array[Hand] = []
	## With --follow=arms, the players looked at and found in this frame, each with
	## those of `hands` that are theirs. With two players that is one of them, by
	## turns: a player not in this frame was not looked at in it.
	var players: Array[Player] = []
	var spent := 0.0  ## milliseconds the tracker took over this frame's hands
	var rate := 0.0  ## frames a second the tracker is sending


## Where on the screen the camera's picture is shown. Hands come in its pixels. Left
## alone, they run 0 to 1 across and down the picture.
var area := Rect2(0, 0, 1, 1)
## Set once the tracker has said why it stopped, or has just stopped: words for the
## screen. Nothing more will come.
var problem := ""
## Anything else it has said for the screen.
var words := ""
var rate := 0.0  ## frames a second it is sending
var spent := 0.0  ## milliseconds it took over the last frame's hands
## Hands from a script in place of the tracker's (puppet.gd), or players
## (figures.gd), to test with nobody there. With the tracker started, its picture and
## its pace are kept. Without it, frames with no picture come `puppet_looks` times a
## second.
var puppet: RefCounted
var puppet_looks := 18.0

var _pipe: FileAccess
var _errors: FileAccess
var _pid := -1
var _reader: Thread
var _logger: Thread
# Written by the reader thread, taken by take().
var _mutex := Mutex.new()
var _newest := {}
var _found := {}  # the newest message of players, for the frame that follows it
var _said: Array[Dictionary] = []
var _ended := false
var _puppet_from := -1.0
var _puppet_due := 0.0
var _puppet_frames := 0


## The tracker a game would start: `command` if given, else the one named in
## CONSOLE_MOTION, else the console's own.
static func find(command := "") -> String:
	if command.is_empty():
		command = OS.get_environment("CONSOLE_MOTION")
	if command.is_empty():
		command = OS.get_environment("HOME").path_join(INSTALLED)
	return command


## Starts the tracker with these arguments (the library's README lists them). Returns
## what went wrong, in words for the screen, or "".
func start(arguments: PackedStringArray = PackedStringArray(), command := "") -> String:
	if _pid > 0:
		return ""
	command = find(command)
	if command.contains("/") and not FileAccess.file_exists(command):
		return "This game needs the console's hand tracker.\nIt is not installed."
	var started := OS.execute_with_pipe(command, arguments)
	if started.is_empty():
		return "The hand tracker did not start."
	_pipe = started.stdio
	_errors = started.stderr
	_pid = started.pid
	_ended = false
	problem = ""
	_reader = Thread.new()
	_reader.start(_read_messages)
	_logger = Thread.new()
	_logger.start(_copy_errors)
	return ""


## Whether the tracker has been started and not yet stopped.
func started() -> bool:
	return _pid > 0


## The newest frame not yet taken, or null if there is none. Call it every frame the
## game draws, and look at `problem` after.
func take() -> Frame:
	_mutex.lock()
	var message := _newest
	_newest = {}
	var said := _said
	_said = []
	var ended := _ended
	_mutex.unlock()

	for line in said:
		if line.last:
			problem = line.words
		else:
			words = line.words
	if ended and message.is_empty() and problem.is_empty() and _pid > 0:
		problem = "The hand tracker stopped."

	var frame: Frame = null
	if not message.is_empty():
		frame = _decode(message)
		spent = frame.spent
		rate = frame.rate
	if puppet != null:
		frame = _with_puppet(frame)
	return frame


## With --pick=hands-up: has the tracker forget the player it follows, so that somebody
## must hold both hands up again, the same player or another. Call it as a new game
## begins. With two players, `side` 0 or 1 forgets that one alone.
func let_go(side := -1) -> void:
	if puppet != null and puppet.has_method("let_go"):
		puppet.let_go(side)
	if _pid <= 0 or _pipe == null:
		return
	# A line of words down the tracker's standard input.
	_pipe.store_string("pick\n" if side < 0 else "pick %d\n" % side)
	_pipe.flush()


## Stops the tracker, and with it the camera. Call it as the game closes, from
## _exit_tree: nothing here does it for a game that forgets. (The tracker then stops by
## itself at the first frame it cannot send, once the game's process has gone.)
func stop() -> void:
	if _pid <= 0:
		return
	# Ask it to stop, so that it stops the camera too. Both threads end when its
	# pipes close.
	OS.execute("kill", [str(_pid)])
	var patience := 20
	while _reader.is_alive() and patience > 0:
		OS.delay_msec(50)
		patience -= 1
	if _reader.is_alive():
		OS.kill(_pid)
	_reader.wait_to_finish()
	_logger.wait_to_finish()
	_pid = -1


func _decode(message: Dictionary) -> Frame:
	var header: PackedByteArray = message.header
	var records: PackedByteArray = message.hands
	var frame := Frame.new()
	frame.arms = header.decode_u16(6) == 1
	frame.number = header.decode_u32(8)
	frame.width = header.decode_u16(12)
	frame.height = header.decode_u16(14)
	frame.spent = header.decode_float(16)
	frame.rate = header.decode_float(20)
	frame.picture = message.picture
	var count := header[5]
	# A later tracker may send more for each hand: what is known here comes first.
	@warning_ignore("integer_division")
	var each := maxi(records.size() / maxi(count, 1), HAND_BYTES)
	for i in count:
		var at := i * each
		if at + HAND_BYTES > records.size():
			break
		var hand := Hand.new()
		hand.id = records.decode_u32(at)
		hand.score = records.decode_float(at + 4)
		hand.right = records.decode_float(at + 8)
		hand.box = Rect2(records.decode_float(at + 12), records.decode_float(at + 16),
			records.decode_float(at + 20), records.decode_float(at + 24))
		hand.points.resize(POINTS)
		for j in POINTS:
			hand.points[j] = Vector2(records.decode_float(at + 28 + 8 * j), records.decode_float(at + 32 + 8 * j))
		hand.arm = frame.arms
		_place(hand)
		frame.hands.append(hand)

	var found: Dictionary = message.get("players", {})
	if not found.is_empty():
		records = found.records
		count = found.header[5]
		@warning_ignore("integer_division")
		each = maxi(records.size() / maxi(count, 1), PLAYER_BYTES)
		for i in count:
			var at := i * each
			if at + PLAYER_BYTES > records.size():
				break
			var player := Player.new()
			player.side = records.decode_u32(at)
			player.score = records.decode_float(at + 4)
			player.points.resize(JOINTS)
			player.sure.resize(JOINTS)
			for j in JOINTS:
				player.points[j] = area.position + area.size * Vector2(
					records.decode_float(at + 8 + 12 * j), records.decode_float(at + 12 + 12 * j))
				player.sure[j] = records.decode_float(at + 16 + 12 * j)
			if each >= PLAYER_BYTES_PICKED:  # a tracker before 0.3.0 sends only players it follows
				player.picked = records.decode_float(at + PLAYER_BYTES)
			for hand in frame.hands:
				@warning_ignore("integer_division")
				if (hand.id - 1) / 2 == player.side:
					player.fists.append(hand)
			frame.players.append(player)
	return frame


## Puts a hand that runs 0 to 1 across the picture into the pixels of `area`.
func _place(hand: Hand) -> void:
	hand.box = Rect2(area.position + hand.box.position * area.size, hand.box.size * area.size)
	for j in hand.points.size():
		hand.points[j] = area.position + hand.points[j] * area.size


func _with_puppet(frame: Frame) -> Frame:
	var now := Time.get_ticks_msec() / 1000.0
	if _puppet_from < 0.0:
		_puppet_from = now
		_puppet_due = now
	if _pid <= 0:
		# No tracker: the puppet sets the pace.
		if now < _puppet_due:
			return null
		_puppet_due = maxf(_puppet_due + 1.0 / puppet_looks, now - 1.0 / puppet_looks)
		_puppet_frames += 1
		frame = Frame.new()
		frame.number = _puppet_frames
		frame.rate = puppet_looks
		rate = puppet_looks
	elif frame == null:
		return null
	var hands: Array[Hand] = []
	var players: Array[Player] = []
	var figures := puppet.has_method("players")
	if figures:
		# Made-up players: the hands are their fists.
		players.assign(puppet.players(now - _puppet_from))
		for player in players:
			for j in player.points.size():
				player.points[j] = area.position + player.points[j] * area.size
			hands.append_array(player.fists)
	else:
		hands.assign(puppet.hands(now - _puppet_from))
	for hand in hands:
		_place(hand)
	frame.hands = hands
	frame.players = players
	frame.arms = figures
	return frame


## Runs on its own thread: reads whole messages, keeping only the newest frame.
func _read_messages() -> void:
	while true:
		var header := _read(HEADER_BYTES)
		if header.size() < HEADER_BYTES or header.slice(0, 4).get_string_from_ascii() != MAGIC:
			break
		var first_bytes := header.decode_u32(24)
		var second_bytes := header.decode_u32(28)
		var first := _read(first_bytes)
		var second := _read(second_bytes)
		if first.size() < first_bytes or second.size() < second_bytes:
			break
		_mutex.lock()
		if header[4] == FRAME:
			_newest = {"header": header, "hands": first, "picture": second}
			# The players found in a frame are sent just before it.
			if not _found.is_empty() and _found.header.decode_u32(8) == header.decode_u32(8):
				_newest["players"] = _found
			_found = {}
		elif header[4] == PLAYERS:
			_found = {"header": header, "records": first}
		elif header[4] == WORDS or header[4] == LAST_WORDS:
			_said.append({"words": first.get_string_from_utf8(), "last": header[4] == LAST_WORDS})
		# Any other kind is from a later tracker: passed over.
		_mutex.unlock()
	_mutex.lock()
	_ended = true
	_mutex.unlock()


## Waits for `count` bytes from the tracker. Fewer come back only once it has gone.
func _read(count: int) -> PackedByteArray:
	var bytes := PackedByteArray()
	while bytes.size() < count:
		var more := _pipe.get_buffer(count - bytes.size())
		if more.is_empty():
			break
		if bytes.is_empty():
			bytes = more
		else:
			bytes.append_array(more)
	return bytes


## Runs on its own thread: what the tracker and the camera print goes into the log.
func _copy_errors() -> void:
	while true:
		var line := _errors.get_line()
		if line.is_empty() and _errors.get_error() != OK:
			break
		if not line.is_empty():
			print("[tracker] ", line)
