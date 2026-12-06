extends RefCounted
## What the console's receiver for games sent from a computer tells the menu. The
## receiver (Get Games' portal/receiver.py, which session.py keeps running) writes
## console-portal.json in the session's runtime folder, and the menu reads it twice a
## second: the code a computer was asked for, that the games in ~/games changed and a
## line to say so, and the thing being put in now with how far it is. The menu tells
## the receiver nothing.
##
##   {"port": 4263,
##    "pairing": {"id", "code": "482913", "name": "Tess's laptop", "until": 1796500000.0} or null,
##    "games": a number that changes when a game came or went,
##    "notice": {"at": 1796500000.0, "text": "Racer is in, sent from Tess's laptop."} or null,
##    "waiting": 2,
##    "doing": {"title", "step", "detail", "progress", "overall", "from"} or null}
##
## "until" and "at" are seconds on the clock (Unix time); "progress" and "overall" are
## how far the step in hand and the whole wait are, from 0 to 1, or null when unknown.

const PORT := 4263  # the receiver's, until its file says otherwise
const EVERY := 0.5
const NOTICE_WITHIN := 30.0  # a line written this long before the menu opened is still said

var port := PORT
var code := ""       # the code to show now, or ""
var code_for := ""   # the computer that asked for it
var code_left := 0   # whole seconds it stays
var doing := {}      # the thing being put in now, or {}
var waiting := 0     # things waiting to be put in, with that one

var _file := ""
var _since := EVERY
var _read := ""        # the file's text when last read
var _first := true
var _games := 0.0
var _notice_at := 0.0
var _until := 0.0
var _new_games := false
var _new_notice := ""
var _pairing := ""  # which asking the code is for
var _away := ""     # an asking whose code was put away at the TV


func _init(folder := "") -> void:
	if folder.is_empty():
		folder = OS.get_environment("XDG_RUNTIME_DIR")
	_file = folder.path_join("console-portal.json") if not folder.is_empty() else ""


## Each frame. True when what the menu shows of this has changed: draw again.
func poll(delta: float) -> bool:
	_since += delta
	if _since < EVERY:
		return false
	_since = 0.0
	var changed := false
	var text := FileAccess.get_file_as_string(_file) if not _file.is_empty() and FileAccess.file_exists(_file) else ""
	if text != _read:
		_read = text
		var reader := JSON.new()  # which says nothing in the log about a file it cannot read
		var told: Variant = reader.data if not text.is_empty() and reader.parse(text) == OK else null
		_take(told if told is Dictionary else {})
		changed = true
	# The code leaves by the clock, and its seconds count down, with nothing written.
	if not code.is_empty():
		var left := ceili(_until - Time.get_unix_time_from_system())
		if left <= 0:
			code = ""
			changed = true
		elif left != code_left:
			code_left = left
			changed = true
	return changed or _new_games  # a game that came while the menu could not take it


## Back, at the TV: the code is no longer shown. Nobody can read it, so nobody can type it.
func put_away() -> void:
	_away = _pairing
	code = ""


func _take(told: Dictionary) -> void:
	port = int(told.get("port", PORT)) if int(told.get("port", 0)) > 0 else PORT
	var now := Time.get_unix_time_from_system()
	var pairing: Variant = told.get("pairing")
	code = ""
	if pairing is Dictionary and float(pairing.get("until", 0.0)) > now and str(pairing.get("id", "")) != _away:
		var digits := str(pairing.get("code", ""))
		if digits.is_valid_int() and digits.length() <= 8:
			_pairing = str(pairing.get("id", ""))
			code = digits
			code_for = plain(str(pairing.get("name", "")), 40)
			_until = float(pairing.until)
			code_left = ceili(_until - now)
	var games := float(told.get("games", 0.0))
	var notice: Variant = told.get("notice")
	var notice_at := float(notice.get("at", 0.0)) if notice is Dictionary else 0.0
	if _first:
		# What was written before the menu opened: its games are the ones just read
		# from the folder. A line is still said if it is new, as when what arrived
		# during a game went in the moment that game ended.
		_first = false
		if notice_at > now - NOTICE_WITHIN:
			_new_notice = plain(str(notice.get("text", "")), 200)
	else:
		if games != _games:
			_new_games = true
		if notice_at != _notice_at and notice is Dictionary:
			_new_notice = plain(str(notice.get("text", "")), 200)
	_games = games
	_notice_at = notice_at
	var now_doing: Variant = told.get("doing")
	doing = {}
	if now_doing is Dictionary:
		doing = {"title": plain(str(now_doing.get("title", "")), 60), "step": plain(str(now_doing.get("step", "")), 90),
			"detail": plain(str(now_doing.get("detail", "")), 90), "from": plain(str(now_doing.get("from", "")), 40),
			"progress": _part(now_doing.get("progress")), "overall": _part(now_doing.get("overall"))}
	waiting = int(told.get("waiting", 0))


## A measure from 0 to 1, or -1 for one that is not known.
static func _part(value: Variant) -> float:
	return clampf(float(value), 0.0, 1.0) if value is float or value is int else -1.0


## True once, after a game came or went: the menu reads its games folder again.
func take_games() -> bool:
	var new := _new_games
	_new_games = false
	return new


## A line to say across the top of the TV, once; "" when there is none.
func take_notice() -> String:
	var text := _new_notice
	_new_notice = ""
	return text


## The letters the menu's fonts are sure to have, and are rendered ahead of time: a
## computer's name is its owner's, and a Mac's has a curly apostrophe in it.
static func plain(text: String, most: int) -> String:
	text = text.replace("’", "'").replace("‘", "'").replace("“", "\"").replace("”", "\"")
	text = text.replace("–", "-").replace("—", "-").replace("…", "...")
	var out := ""
	for i in text.length():
		var letter := text.unicode_at(i)
		out += text[i] if letter >= 32 and letter <= 126 else "?"
	return out.left(most)


## Where a computer's browser finds the receiver, from the address the menu's own
## remote has ("http://192.168.1.20:8080"): the same machine, the receiver's port.
func address(remote: String) -> String:
	var host := remote.trim_prefix("http://")
	var colon := host.rfind(":")
	if colon > 0:
		host = host.left(colon)
	return "" if host.is_empty() else "%s:%d" % [host, port]
