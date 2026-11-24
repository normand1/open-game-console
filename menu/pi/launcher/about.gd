extends RefCounted
## The About screen: what someone can read out about a console that is not working
## right. "About" in the system menu opens it. The values come from ../about.py, run
## again every two seconds while the screen is open, in a process of its own (as
## wifi.gd runs wifi.py), so the menu keeps drawing.
##
## launcher.gd draws it (_draw_about) and also asks once as the menu opens, for its
## notice when the power supply is too weak.

const EVERY := 2.0  # seconds between looks while the screen is open
const LOOK_EVERY := 0.2  # seconds between looks for the running helper's answer

## The last answer, or {} before the first.
var answer := {}

var _script := ""
var _pid := -1
var _out := ""
var _looked := 0.0
var _since := 0.0  # seconds since the last answer
var _again := true  # whether to keep asking (the screen), or ask once (the notice)


func _init(again := true) -> void:
	_again = again
	_script = ProjectSettings.globalize_path("res://").path_join("../about.py").simplify_path()
	_start()


## Takes a moment. True when there is a new answer.
func poll(delta: float) -> bool:
	_since += delta
	if _pid < 0:
		if _again and _since >= EVERY:
			_start()
		return false
	_looked += delta
	if _looked < LOOK_EVERY:
		return false
	_looked = 0.0
	if OS.is_process_running(_pid):
		return false
	_pid = -1
	_since = 0.0
	var got: Variant = JSON.parse_string(FileAccess.get_file_as_string(_out)) if FileAccess.file_exists(_out) else null
	DirAccess.remove_absolute(_out)
	if not got is Dictionary:
		return false
	answer = got
	return true


func done() -> bool:
	return not _again and _pid < 0 and not answer.is_empty()


## Rows of [what, value], in the order the screen shows them.
func rows() -> Array:
	if answer.is_empty():
		return [["Looking", "..."]]
	var free: Variant = answer.get("free")
	var size: Variant = answer.get("size")
	var temperature: Variant = answer.get("temperature")
	return [
		["Version", _or(answer.get("version"), "not known")],
		["Name", _or(answer.get("name"), "")],
		["Cable", _or(answer.get("wired"), "not connected")],
		["Wi-Fi", _or(answer.get("wifi"), "not connected")],
		["Room left", "not known" if free == null else "%s of %s" % [_size(free), _size(size)]],
		["Temperature", "not known" if temperature == null else "%.0f degrees C%s" % [temperature, _hot()]],
		["Power", power_words()],
		["System", _or(answer.get("system"), "")],
		["Board", _or(answer.get("model"), "")],
	]


## The power supply's state in a few words.
func power_words() -> String:
	if answer.get("power_low_now") == true:
		return "Too weak now"
	if answer.get("power_low_since_start") == true:
		return "Was too weak since power-on"
	if answer.get("power_low_now") == false:
		return "Good"
	return "not known"


## A warning for the screen and the menu's notice, or "".
func warning() -> String:
	if answer.get("power_low_now") == true or answer.get("power_low_since_start") == true:
		return "The power supply is too weak: use the Pi's own 3 A supply, not a TV's USB port."
	return ""


func phone_words() -> Array:
	var warn := warning()
	if not warn.is_empty():
		return ["About", warn]
	if answer.is_empty():
		return ["About", "Looking"]
	return ["About", "Version %s. %s" % [_or(answer.get("version"), "?"),
		_or(answer.get("wired"), _or(answer.get("wifi"), "Not on a network"))]]


func _hot() -> String:
	if answer.get("hot_now") == true or answer.get("slowed_now") == true:
		return ", too hot: slowed down"
	return ""


func _start() -> void:
	var folder := OS.get_environment("XDG_RUNTIME_DIR")
	if folder.is_empty():
		folder = OS.get_user_data_dir()
	_out = folder.path_join("console-about-%d.json" % Time.get_ticks_usec())
	_pid = OS.create_process("python3", [_script, "--out=" + _out])
	_looked = 0.0


static func _or(value: Variant, otherwise: String) -> String:
	return otherwise if value == null or str(value).is_empty() else str(value)


static func _size(bytes: Variant) -> String:
	var value := float(bytes)
	if value >= 1e9:
		return "%.1f GB" % (value / 1e9)
	return "%d MB" % int(value / 1e6)
