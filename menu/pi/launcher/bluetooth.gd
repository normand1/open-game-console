extends RefCounted
## The Bluetooth screen: pairs wireless controllers, and forgets them. "Bluetooth" in the
## system menu opens it. ../bluetooth.py does the work through bluez, one command at a
## time in a process of its own, as wifi.gd runs wifi.py; launcher.gd draws it
## (_draw_bluetooth). A pad must be in its pairing mode to be found (each has its own
## way: often a button held until a light flashes).

const LOOKING := 0
const LIST := 1
const WORKING := 2
const LOOK_EVERY := 0.2

var state := LOOKING
var found: Array = []  # controllers in reach, in pairing mode: {address, name, icon}
var paired: Array = []  # {address, name, connected}
var row := 0
var said := ""
var working_on := ""

var _script := ""
var _job := ""
var _pid := -1
var _out := ""
var _looked := 0.0


func _init() -> void:
	_script = ProjectSettings.globalize_path("res://").path_join("../bluetooth.py").simplify_path()
	_start(["scan"])


## [words, what OK does ("pair", "forget", "scan", "done"), address].
func rows() -> Array:
	var out := []
	for device: Dictionary in found:
		out.append(["Pair %s" % device.name, "pair", device.address])
	for device: Dictionary in paired:
		out.append(["%s  (%s)" % [_name(device), "connected" if device.connected else "paired"], "forget", device.address])
	out.append(["Look again", "scan", ""])
	out.append(["Done", "done", ""])
	return out


func action() -> String:
	if state != LIST:
		return ""
	return {"pair": "Pair", "forget": "Forget", "scan": "Look", "done": "Done"}[rows()[row][1]]


## Whether a press changes the console (pairs or forgets): a phone shows the TV's code first.
func changes(what: String) -> bool:
	return state == LIST and what == "accept" and rows()[row][1] in ["pair", "forget"]


## A press. True when the screen should close.
func press(what: String) -> bool:
	if state != LIST:
		return what in ["back", "menu"] and state == LOOKING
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
				"scan":
					state = LOOKING
					said = ""
					_start(["scan"])
				"pair":
					working_on = line[0].trim_prefix("Pair ")
					state = WORKING
					_start(["pair", line[2]])
				"forget":
					working_on = line[0].get_slice("  ", 0)
					state = WORKING
					_start(["forget", line[2]])
		"back", "menu":
			return true
	return false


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
			return ["Bluetooth", "Looking for controllers in pairing mode"]
		WORKING:
			return ["Bluetooth", "Working on %s" % working_on]
	return ["Bluetooth", said if not said.is_empty() else rows()[row][0]]


func _take(job: String, answer: Dictionary) -> void:
	_job = ""
	state = LIST
	if answer.has("paired"):
		paired = answer.paired
	if not answer.get("ok", false):
		said = _why(str(answer.get("why", "error")))
	elif job == "scan":
		found = answer.get("found", [])
		said = "" if not found.is_empty() else "No controller in pairing mode is in reach. Put one in it, then Look again."
	elif job == "pair":
		said = "Paired %s. Its buttons work now, and after a restart." % working_on
		found = found.filter(func(d: Dictionary) -> bool: return d.address != answer.get("address"))
	elif job == "forget":
		said = "Forgot %s." % working_on
	row = clampi(row, 0, rows().size() - 1)


func _start(args: Array) -> void:
	var folder := OS.get_environment("XDG_RUNTIME_DIR")
	if folder.is_empty():
		folder = OS.get_user_data_dir()
	_out = folder.path_join("console-bt-%d.json" % Time.get_ticks_usec())
	var command := PackedStringArray([_script])
	command.append_array(args)
	command.append("--out=" + _out)
	_job = args[0]
	_looked = 0.0
	_pid = OS.create_process("python3", command)


static func _name(device: Dictionary) -> String:
	return device.name if not str(device.name).is_empty() else device.address


static func _why(why: String) -> String:
	match why:
		"off":
			return "The console's Bluetooth would not turn on."
		"pair":
			return "It would not pair. Put it in pairing mode again, then Look again."
		"connect":
			return "It paired but would not connect. Press a button on it."
		"forget":
			return "It could not be forgotten."
	return "That did not work (%s)." % why
