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
## Named with preload, not class_name: a game run with `godot --path` and never opened
## in the editor has no list of class names.

const VERSION := "0.1.0"
const PROTOCOL := 1  # the messages read here: docs/protocol.md in the library

## Where setup.sh puts the tracker on a console, under the home folder.
const INSTALLED := "console-motion/venv/bin/console-motion"

const MAGIC := "MTRK"
const HEADER_BYTES := 32
const HAND_BYTES := 196
const FRAME := 1
const WORDS := 2
const LAST_WORDS := 3
const POINTS := 21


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


## One look at the camera: the picture, and the hands found in that very picture.
class Frame:
	var number := 0  ## the camera's count of frames; a gap is a frame passed over
	var arms := false  ## the hands are fists, found from the arms
	var width := 0  ## of the picture sent
	var height := 0
	## YUV 4:2:0 (picture.gd shows it), or empty with --no-picture and from a puppet alone.
	var picture := PackedByteArray()
	var hands: Array[Hand] = []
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
## Hands from a script in place of the tracker's (puppet.gd), to test with nobody
## there. With the tracker started, its picture and its pace are kept. Without it,
## frames with no picture come `puppet_looks` times a second.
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
	hands.assign(puppet.hands(now - _puppet_from))
	for hand in hands:
		_place(hand)
	frame.hands = hands
	frame.arms = false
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
