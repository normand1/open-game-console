extends RefCounted
## The Update screen: is there a newer version, fetch it, swap it in. "Update" in the
## system menu opens it. ../update.py does the work, one command at a time in a process
## of its own, as wifi.gd runs wifi.py; this holds the screen's state and words.
## launcher.gd draws it (_draw_update) and, once the swap is done, hands session.py the
## choice {"action": "update"}, which runs the root steps and restarts the console.
##
## The menu also makes one of these as the console starts, and draws nothing of it until
## it has found a newer version: then it shows it as a question (offer()).
##
## The screen carries the TV's code for phones, as the controller guide does: a console
## with nothing plugged in is answered from a phone, and the question comes up over the
## games list, whose code a phone would otherwise scan. phone_note() is the words beside
## it.
##
## CONSOLE_UPDATE_FAKE=FILE stands in for update.py and its host, for pictures on a
## computer: FILE holds {"check": answer, "fetch": answer, "apply": answer}, each given
## after a second (a fetch's progress counts up meanwhile).

const CHECKING := 0
const UP_TO_DATE := 1
const READY := 2  # a newer version, to fetch with OK
const FETCHING := 3
const APPLYING := 4
const DONE := 5  # swapped in: the menu leaves for session.py
const FAILED := 6

const LOOK_EVERY := 0.2
## An offer takes no press for this long, in seconds: it comes up unasked, and a press
## meant for the games list must not start an update.
const DEAF_FOR := 0.7

var state := CHECKING
var installed := ""
var latest := ""
var size := 0
var done_bytes := 0
var why := ""  # update.py's reason, when FAILED or not READY
var offered := false  # shown unasked as the console started, as a question
var taken_back := false  # the newest version is one this console took back (update-check.sh)

var _script := ""
var _job := ""
var _pid := -1
var _out := ""
var _progress := ""
var _looked := 0.0
var _fake := {}
var _fake_at := 0.0
var _offered_at := 0.0


func _init() -> void:
	_script = ProjectSettings.globalize_path("res://").path_join("../update.py").simplify_path()
	installed = FileAccess.get_file_as_string(_script.get_base_dir().path_join("VERSION")).strip_edges()
	var fake := OS.get_environment("CONSOLE_UPDATE_FAKE")
	if not fake.is_empty():
		var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(fake))
		_fake = data if data is Dictionary else {"check": {"ok": false, "why": "error", "detail": "bad fake"}}
	_start("check")


func title() -> String:
	return "Update"


## Shown from now on as a question the console asks, not a screen the player opened.
func offer() -> void:
	offered = true
	_offered_at = Time.get_ticks_msec() / 1000.0


## The big line, and the smaller one under it.
func words() -> Array:
	match state:
		CHECKING:
			return ["Looking for an update", "This console has version %s." % _or(installed, "?")]
		UP_TO_DATE:
			return ["Up to date", "This console has the newest version, %s." % installed]
		READY:
			if offered:
				return ["Update to version %s?" % latest, "OK fetches it (%s) and restarts the console. Back keeps %s." % [
					_size(size), _or(installed, "this one")]]
			return ["Version %s is ready" % latest, "OK fetches it (%s) and restarts the console. This one has %s." % [_size(size), installed]]
		FETCHING:
			return ["Fetching %s" % latest, "%s of %s" % [_size(done_bytes), _size(size)]]
		APPLYING:
			return ["Putting %s in place" % latest, "The console restarts in a moment."]
		DONE:
			return ["Restarting into %s" % latest, ""]
	return [_failed_words(), "Nothing has been changed."]


## How a phone answers, beside the TV's code for phones, while a newer version waits
## for OK or Back. `kind` is what that code is now (remote.gd's code_kind): the menu's
## page ("code"), the console's own Wi-Fi ("join"), or why there is none ("no network",
## "port in use"). Empty in every other state: the code stays, and needs no words.
func phone_note(kind: String) -> String:
	if state != READY:
		return ""
	match kind:
		"code":
			return "To answer from a phone, point its camera at the code and tap the link that comes up."
		"join":
			return "To answer from a phone, point its camera at the code to join the console's own Wi-Fi. The code for the menu shows here next."
		"no network":
			return "A phone cannot answer until the console is on a network."
	return "A phone cannot answer: something else on the console is using the port its page needs."


## How far a fetch has got, 0 to 1, or -1 when not fetching.
func progress() -> float:
	if state != FETCHING or size <= 0:
		return -1.0
	return clampf(float(done_bytes) / size, 0.0, 1.0)


func busy() -> bool:
	return state in [CHECKING, FETCHING, APPLYING, DONE]


## A press. True when the screen should close.
func press(what: String) -> bool:
	if offered and state == READY and Time.get_ticks_msec() / 1000.0 - _offered_at < DEAF_FOR:
		return false
	if what in ["back", "menu"]:
		return not busy() or state == CHECKING
	if what == "accept":
		match state:
			READY:
				state = FETCHING
				done_bytes = 0
				_start("fetch")
			UP_TO_DATE:
				return true
			FAILED:
				state = CHECKING
				_start("check")
	return false


## Takes a moment. True when something changed.
func poll(delta: float) -> bool:
	if _job.is_empty():
		return false
	_looked += delta
	if _looked < LOOK_EVERY:
		return false
	_looked = 0.0
	if not _fake.is_empty():
		return _poll_fake()
	var moved := false
	if _job == "fetch" and FileAccess.file_exists(_progress):
		var step: Variant = JSON.parse_string(FileAccess.get_file_as_string(_progress))
		if step is Dictionary and int(step.get("done", 0)) != done_bytes:
			done_bytes = int(step.get("done", 0))
			size = maxi(size, int(step.get("size", 0)))
			moved = true
	if OS.is_process_running(_pid):
		return moved
	var answer: Variant = JSON.parse_string(FileAccess.get_file_as_string(_out)) if FileAccess.file_exists(_out) else null
	DirAccess.remove_absolute(_out)
	DirAccess.remove_absolute(_progress)
	if not answer is Dictionary:
		answer = {"ok": false, "why": "error", "detail": "the update helper stopped without answering"}
	_take(_job, answer)
	return true


func _poll_fake() -> bool:
	var waited := Time.get_ticks_msec() / 1000.0 - _fake_at
	if _job == "fetch" and waited < 1.0:
		done_bytes = int(size * waited)
		return true
	if waited < 1.0:
		return false
	_take(_job, _fake.get(_job, {"ok": false, "why": "error"}))
	return true


func _take(job: String, answer: Dictionary) -> void:
	_job = ""
	if not answer.get("ok", false):
		why = str(answer.get("why", "error"))
		state = UP_TO_DATE if why == "up to date" else FAILED
		installed = str(answer.get("installed", installed))
		return
	match job:
		"check":
			installed = str(answer.get("installed", ""))
			latest = str(answer.get("latest", ""))
			size = int(answer.get("size", 0))
			taken_back = bool(answer.get("taken_back", false))
			state = READY if answer.get("newer", false) else UP_TO_DATE
		"fetch":
			latest = str(answer.get("version", latest))
			state = APPLYING
			_start("apply")
		"apply":
			latest = str(answer.get("version", latest))
			state = DONE


func _failed_words() -> String:
	match why:
		"no host":
			return "No place to fetch updates from is set yet"
		"offline":
			return "The console is not on a network"
		"network":
			return "The update could not be fetched: the network or its host failed"
		"signature":
			return "The update was refused: it is not signed by this console's maker"
		"hash":
			return "The update was refused: it arrived changed"
		"room":
			return "There is not enough room on the card for the update"
		"busy":
			return "Another update is already running"
	return "The update did not work (%s)" % why


func _start(job: String) -> void:
	_job = job
	_looked = 0.0
	_fake_at = Time.get_ticks_msec() / 1000.0
	if not _fake.is_empty():
		return
	var folder := OS.get_environment("XDG_RUNTIME_DIR")
	if folder.is_empty():
		folder = OS.get_user_data_dir()
	_out = folder.path_join("console-update-%d.json" % Time.get_ticks_usec())
	_progress = _out.trim_suffix(".json") + "-progress.json"
	var command := PackedStringArray([_script, job, "--out=" + _out])
	if job == "fetch":
		command.append("--progress=" + _progress)
	_pid = OS.create_process("python3", command)
	if _pid < 0:
		_take(job, {"ok": false, "why": "error", "detail": "the update helper would not start"})


static func _or(value: String, otherwise: String) -> String:
	return otherwise if value.is_empty() else value


static func _size(bytes: int) -> String:
	if bytes >= 1000000:
		return "%.1f MB" % (bytes / 1e6)
	return "%d kB" % maxi(1, bytes / 1000)
