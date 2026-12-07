extends RefCounted
## What an entry of the games list needs before it can start: a program the console
## does not carry until somebody wants it. YouTube needs a web browser, and a browser
## is 400 MB that a console with no use for it should not hold.
##
## OK on such an entry opens this in place of starting it. It says what is needed and
## how big it is, fetches it with OK, shows how far that has got, and then starts the
## entry. The next time, the program is there and the entry starts as any other.
##
## The entry's game.json says what, in "needs": {"program", "what", "about", "setup"}.
## "program" is looked for in the folders of PATH (or is a whole path, which may begin
## with "~/" for the home folder: Steam Link's app is in ~/.local/share); "what" is what
## the screen calls it ("a web browser"); "about" is a line on what it is and how big;
## "setup" is the command that fetches it, run by sh in the entry's folder with
## CONSOLE_PROGRESS=1. With no "setup" the screen can only say what is missing.
##
## The command says how far it is as Get Games' setup scripts do (store/pi's): a line
## "@shares 10 60 25 5" for what part of the whole wait each stage is likely to be,
## "@progress N M WORDS" as stage N of its M begins, apt's own "dlstatus:" and
## "pmstatus:" lines within a stage (APT::Status-Fd) and its "Get:" lines for the thing
## in hand. "@failed WORDS" says why it stopped, in words for the TV. Its output goes to
## a file this reads as it grows, and the lines that are not progress to the console's
## log when it ends.
##
## launcher.gd draws the screen (_draw_fetch), and asks a phone the console does not
## trust for the TV's code before a fetch, which changes the console.

const ASK := 0  # says what is needed, and waits for OK
const WORKING := 1
const READY := 2  # fetched: OK starts the entry
const FAILED := 3

const LOOK_EVERY := 0.2
const LOG_LINES := 40  # the last lines the command said that go to the console's log

var state := ASK
var game := {}  # the entry this is for, as launcher.gd keeps it
var why := ""  # what went wrong, when FAILED
## How far a fetch has got (Get Games' Stages, in hub.py, is the same rules).
var stage := 0
var stages := 0
var stage_words := ""
var detail := ""  # the thing in hand: "chromium (98.2 MB), file 3 of 17, 1min 5s left"
var part := -1.0  # how far the stage is, 0 to 1, or -1 for a stage that does not say
var overall := 0.0  # and the whole

var _needs := {}
var _pid := -1
var _out := ""
var _read_to := 0  # bytes of the file taken so far
var _pending := ""  # the end of the file, until its line is whole
var _looked := 0.0
var _shares := PackedFloat32Array()
var _name := ""  # the package apt named last
var _said := PackedStringArray()
var _exit := -1
var _get: RegEx
var _file: RegEx
var _arch: RegEx


func _init(entry: Dictionary) -> void:
	game = entry
	_needs = entry.needs
	_get = RegEx.create_from_string("^Get:\\d+ \\S+ \\S+ \\S+ (\\S+) \\S+ \\S+ \\[([\\d.,]+ ?\\w+)\\]$")
	_file = RegEx.create_from_string("(\\d+) of (\\d+)(?: \\((.+?) remaining\\))?")
	_arch = RegEx.create_from_string("\\s*\\([a-z0-9-]+\\)$")


## What a game.json's "needs" says, made safe to use: {} when it says nothing, or
## nothing this can look for.
static func read(said: Variant) -> Dictionary:
	if not said is Dictionary or not said.get("program") is String or said.program.strip_edges().is_empty():
		return {}
	return {
		"program": said.program.strip_edges(),
		"what": str(said.get("what", "")).strip_edges() if said.get("what") is String else "",
		"about": str(said.get("about", "")).strip_edges() if said.get("about") is String else "",
		"setup": str(said.get("setup", "")).strip_edges() if said.get("setup") is String else "",
	}


## Whether a program is not on this console: a whole path ("~/" for the home folder's),
## or a name looked for in the folders of PATH.
static func missing(program: String) -> bool:
	if program.begins_with("~/"):
		var home := OS.get_environment("HOME")
		if home.is_empty():
			return true
		program = home.path_join(program.substr(2))
	if program.is_absolute_path():
		return not FileAccess.file_exists(program)
	var folders := OS.get_environment("PATH").split(":", false)
	if folders.is_empty():
		folders = PackedStringArray(["/usr/local/bin", "/usr/bin", "/bin"])
	for folder in folders:
		if FileAccess.file_exists(folder.path_join(program)):
			return false
	return true


## Whether an entry (launcher.gd's) cannot start until something is fetched.
static func wanted(entry: Dictionary) -> bool:
	var needs: Variant = entry.get("needs")
	return needs is Dictionary and not needs.is_empty() and missing(needs.program)


func title() -> String:
	return str(game.title)


func what() -> String:
	return str(_needs.what) if not str(_needs.what).is_empty() else "a program it runs with"


func can_fetch() -> bool:
	return not str(_needs.setup).is_empty()


## The big line, and the smaller one under it.
func words() -> Array:
	match state:
		ASK:
			var about: String = _needs.about
			if not can_fetch():
				return ["%s needs %s" % [title(), what()], (about + " " if not about.is_empty() else "")
					+ "This console has no way to fetch it."]
			return ["%s needs %s" % [title(), what()], (about + " " if not about.is_empty() else "")
				+ "It is fetched once, and kept."]
		WORKING:
			if stage == 0:
				return ["Fetching %s" % what(), "Getting ready."]
			return [stage_words if not stage_words.is_empty() else "Fetching %s" % what(), detail]
		READY:
			return ["%s is ready" % title(), "The console has %s now." % what()]
	var named := what()
	return ["%s could not be fetched" % (named.left(1).to_upper() + named.substr(1)), why]


## Where a fetch is among its stages, in words: "Step 2 of 4", or "" before it says.
func step_words() -> String:
	return "Step %d of %d" % [stage, stages] if state == WORKING and stage > 0 else ""


## For the phones, which have no bars: the same words, with how far each is.
func phone_words() -> Array:
	var said := words()
	match state:
		ASK:
			return [said[0], said[1] + (" OK fetches it. Back leaves it." if can_fetch() else " Back leaves it.")]
		WORKING:
			var line := step_words()
			if part >= 0.0:
				line += ", %d%%" % roundi(part * 100.0)
			if not detail.is_empty():
				line += ": " + detail
			if stage > 0:
				line += ". %d%% in all." % roundi(overall * 100.0)
			return [said[0], line if stage > 0 else said[1]]
		READY:
			return [said[0], "OK starts it."]
	return [said[0], said[1] + (" OK tries again." if can_fetch() else "")]


func busy() -> bool:
	return state == WORKING


## Whether a press would change the console: OK where it starts a fetch.
func changes(pressed: String) -> bool:
	return pressed == "accept" and state in [ASK, FAILED] and can_fetch()


## A press. "" for nothing more, "close" to leave the screen, "play" to start the entry.
func press(pressed: String) -> String:
	if pressed in ["back", "menu"]:
		# A fetch goes on behind the list: the entry starts once it has ended.
		return "close"
	if pressed == "accept":
		match state:
			ASK, FAILED:
				if can_fetch():
					_start()
			READY:
				return "play"
	return ""


## Takes a moment. True when something changed.
func poll(delta: float) -> bool:
	if state != WORKING:
		return false
	_looked += delta
	if _looked < LOOK_EVERY:
		return false
	_looked = 0.0
	var before := [stage, stage_words, detail, part, overall]
	_read()
	if _exit < 0 and OS.is_process_running(_pid):
		return before != [stage, stage_words, detail, part, overall]
	_read()  # what it said as it ended
	_end()
	return true


func _start() -> void:
	state = WORKING
	why = ""
	stage = 0
	stages = 0
	stage_words = ""
	detail = ""
	part = -1.0
	overall = 0.0
	_shares = PackedFloat32Array()
	_name = ""
	_said = PackedStringArray()
	_exit = -1
	_read_to = 0
	_pending = ""
	_looked = 0.0
	var folder := OS.get_environment("XDG_RUNTIME_DIR")
	if folder.is_empty():
		folder = OS.get_user_data_dir()
	_out = folder.path_join("console-fetch-%d.log" % Time.get_ticks_usec())
	# The command's own words are given as arguments, so nothing in them is read as
	# part of this line.
	_pid = OS.create_process("sh", PackedStringArray(["-c",
		"{ cd \"$1\" && CONSOLE_PROGRESS=1 sh -c \"$2\"; echo \"@exit $?\"; } >\"$3\" 2>&1 </dev/null",
		"console-fetch", str(game.dir), str(_needs.setup), _out]))
	print("[menu] fetching %s for %s: %s" % [what(), title(), _needs.setup])
	if _pid < 0:
		_exit = 127
		_said.append("the command would not start")
		_end()


## Takes what the command has said since the last look, a whole line at a time.
func _read() -> void:
	var file := FileAccess.open(_out, FileAccess.READ)
	if file == null:
		return
	var length := file.get_length()
	if length <= _read_to:
		return
	file.seek(_read_to)
	var text := _pending + file.get_buffer(length - _read_to).get_string_from_utf8()
	_read_to = length
	var lines := text.split("\n")
	_pending = lines[lines.size() - 1]
	for i in lines.size() - 1:
		take(lines[i].strip_edges())


## One line of the command's. Public for the tests.
func take(line: String) -> void:
	if line.is_empty():
		return
	var first := line.get_slice(" ", 0)
	if first == "@exit":
		_exit = int(line.get_slice(" ", 1))
	elif first == "@failed":
		why = line.substr(first.length() + 1).strip_edges()
	elif first == "@shares":
		var shares := PackedFloat32Array()
		for share in line.split(" ", false).slice(1):
			if not share.is_valid_float() or float(share) <= 0.0:
				return
			shares.append(float(share))
		_shares = shares
	elif first == "@progress":
		var said := line.split(" ", false, 3)
		if said.size() < 3 or not said[1].is_valid_int() or not said[2].is_valid_int():
			return
		var n := int(said[1])
		var count := int(said[2])
		if n >= 1 and n <= count:
			stage = n
			stages = count
			stage_words = said[3].strip_edges() if said.size() > 3 else ""
			detail = ""
			part = -1.0
			_name = ""
	elif line.begins_with("dlstatus:") or line.begins_with("pmstatus:"):
		var said := line.split(":", true, 3)
		if said.size() < 3 or not said[2].is_valid_float():
			return
		part = clampf(float(said[2]) / 100.0, 0.0, 1.0)
		var rest := said[3].strip_edges() if said.size() > 3 else ""
		if said[0] == "dlstatus":
			var pieces := PackedStringArray()
			if not _name.is_empty():
				pieces.append(_name)
			var found := _file.search(rest)
			if found != null:
				pieces.append("file %s of %s" % [found.get_string(1), found.get_string(2)])
				if not found.get_string(3).is_empty():
					pieces.append("%s left" % found.get_string(3))
			detail = ", ".join(pieces)
		else:
			detail = _arch.sub(rest, "")
	else:
		var found := _get.search(line)
		if found != null:
			_name = "%s (%s)" % [found.get_string(1), found.get_string(2)]
		_said.append(line)
		return
	_count()


## How far the whole is: each stage counts for its share, or the same as the others
## when the command gave no shares, or not one for each stage.
func _count() -> void:
	if stage == 0:
		overall = 0.0
		return
	var total := 0.0
	var done := 0.0
	for i in stages:
		var share := _shares[i] if _shares.size() == stages else 1.0
		total += share
		if i < stage - 1:
			done += share
		elif i == stage - 1:
			done += share * maxf(part, 0.0)
	overall = clampf(done / total, 0.0, 1.0) if total > 0.0 else 0.0


func _end() -> void:
	for line in _said.slice(maxi(_said.size() - LOG_LINES, 0)):
		print("[menu] fetch: %s" % line)
	if not _out.is_empty():
		DirAccess.remove_absolute(_out)
	if _exit == 0 and not missing(_needs.program):
		state = READY
		print("[menu] fetched %s for %s" % [what(), title()])
		return
	state = FAILED
	if why.is_empty():
		if _exit == 0:
			why = "The fetch ended, and %s is still not there." % _needs.program
		elif _exit < 0:
			why = "The fetch stopped without saying why."
		else:
			why = "The fetch stopped (%d). The console's log has what it said." % _exit
	print("[menu] could not fetch %s for %s: %s" % [what(), title(), why])
