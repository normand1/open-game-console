extends RefCounted
## The USB screen: games on a USB stick, to install, and games installed from sticks, to
## remove. The menu opens it when a stick with games on it is plugged in, and "USB stick"
## in the system menu opens it again. ../usb.py does the work, one command at a time in a
## process of its own; this holds the screen's state and words, and launcher.gd draws it
## (_draw_usb).
##
## A game is a program the console will run, with all the console's rights: the screen
## says so first, and nothing is copied until OK.

const LOOKING := 0
const WARN := 1  # the warning, before anything can be installed
const LIST := 2
const WORKING := 3  # copying or removing
const LOOK_EVERY := 0.2

var state := LOOKING
var sticks: Array = []  # from usb.py look: {device, label, games: [{id, title, size, installed}]}
var installed: Array = []  # games installed from sticks: {id, title}
var row := 0
var said := ""  # the last thing done, or why not
var changed_games := false  # a game was installed or removed: the menu lists its games again
var working_on := ""

var _script := ""
var _job := ""
var _pid := -1
var _out := ""
var _looked := 0.0


## `answer`: a look already made (the one that found the stick), or {} to look now.
func _init(answer := {}) -> void:
	_script = ProjectSettings.globalize_path("res://").path_join("../usb.py").simplify_path()
	if answer.is_empty():
		_start(["look"])
	else:
		_take("look", answer)


## What the console found: "Found 2 games on the USB stick", or the screen's own title.
func title() -> String:
	var count := 0
	for stick: Dictionary in sticks:
		count += stick.games.size()
	if count == 0:
		return "Games from USB sticks"
	return "Found %d game%s on the USB stick" % [count, "" if count == 1 else "s"]


## The rows of the list: [words, what OK does ("install", "remove", "done"), game id,
## device].
func rows() -> Array:
	var out := []
	for stick: Dictionary in sticks:
		for game: Dictionary in stick.games:
			if game.installed:
				out.append(["%s  (installed)" % game.title, "remove", game.id, stick.device])
			else:
				out.append(["%s  %s" % [game.title, _size(game.size)], "install", game.id, stick.device])
	for game: Dictionary in installed:
		var on_stick := false
		for line: Array in out:
			on_stick = on_stick or line[2] == game.id
		if not on_stick:
			out.append(["%s  (installed)" % game.title, "remove", game.id, ""])
	out.append(["Done", "done", "", ""])
	return out


## What OK would do on the chosen row, for the hints: "Install", "Remove", "Done".
func action() -> String:
	if state != LIST:
		return ""
	return {"install": "Install", "remove": "Remove", "done": "Done"}[rows()[row][1]]


## Whether a press needs a trusted phone (it changes the console).
func changes(what: String) -> bool:
	return state == LIST and what == "accept" and rows()[row][1] in ["install", "remove"]


## A press. True when the screen should close.
func press(what: String) -> bool:
	match state:
		WARN:
			if what == "accept":
				state = LIST
				row = 0
			elif what in ["back", "menu"]:
				return true
		LIST:
			var lines := rows()
			match what:
				"up":
					row = wrapi(row - 1, 0, lines.size())
				"down":
					row = wrapi(row + 1, 0, lines.size())
				"accept":
					var line: Array = lines[row]
					match line[1]:
						"done":
							return true
						"install":
							working_on = line[0].get_slice("  ", 0)
							state = WORKING
							_start(["copy", line[3], line[2]])
						"remove":
							working_on = line[0].get_slice("  ", 0)
							state = WORKING
							_start(["remove", line[2]])
				"back", "menu":
					return true
		LOOKING:
			if what in ["back", "menu"]:
				return true
	return false


## Takes a moment. True when something changed.
func poll(delta: float) -> bool:
	if _job.is_empty():
		return false
	_looked += delta
	if _looked < LOOK_EVERY:
		return false
	_looked = 0.0
	if OS.is_process_running(_pid):
		return false
	var answer: Variant = JSON.parse_string(FileAccess.get_file_as_string(_out)) if FileAccess.file_exists(_out) else null
	DirAccess.remove_absolute(_out)
	_take(_job, answer if answer is Dictionary else {"ok": false, "why": "error"})
	return true


func phone_words() -> Array:
	match state:
		LOOKING:
			return ["USB stick", "Looking at it"]
		WARN:
			return [title(), "A game can do anything on this console. Install only games you trust. OK goes on."]
		WORKING:
			return ["USB stick", "Working on %s" % working_on]
	return ["USB stick", rows()[row][0] if said.is_empty() else said]


func _take(job: String, answer: Dictionary) -> void:
	_job = ""
	if not answer.get("ok", false):
		said = _why(str(answer.get("why", "error")))
		state = LIST if job != "look" else LIST
		if job != "look":
			_start(["look"])
		return
	if answer.has("installed"):
		installed = answer.installed
	match job:
		"look":
			sticks = answer.get("sticks", [])
			if state == LOOKING:
				state = WARN if not sticks.is_empty() else LIST
			elif state == WORKING:
				state = LIST
			row = clampi(row, 0, rows().size() - 1)
		"copy":
			said = "Installed %s. It is in the menu now." % working_on
			changed_games = true
			_start(["look"])
		"remove":
			said = "Removed %s." % working_on
			changed_games = true
			_start(["look"])


func _start(args: Array) -> void:
	var folder := OS.get_environment("XDG_RUNTIME_DIR")
	if folder.is_empty():
		folder = OS.get_user_data_dir()
	_out = folder.path_join("console-usb-%d.json" % Time.get_ticks_usec())
	var command := PackedStringArray([_script])
	command.append_array(args)
	command.append("--out=" + _out)
	_job = args[0]
	_looked = 0.0
	_pid = OS.create_process("python3", command)


static func _why(why: String) -> String:
	match why:
		"room":
			return "There is not enough room on the card for that game."
		"gone":
			return "The stick, or the game, is not there now."
		"copy":
			return "The copy stopped, so nothing was installed. Was the stick pulled out?"
		"mount":
			return "The console could not read the stick."
	return "That did not work (%s)." % why


static func _size(bytes: int) -> String:
	if bytes >= 1000000:
		return "%.0f MB" % (bytes / 1e6)
	return "%d kB" % maxi(1, bytes / 1000)
