extends RefCounted
## The Camera screen: which camera the hand-tracking games use. ../camera.py lists the
## cameras, and streams a small grey picture from the highlighted one so a person can
## tell which is which; this holds the screen's state and words, and launcher.gd draws it
## (_draw_camera).
##
## The choice is kept in camera.json beside guide-seen, {"camera": ID, "name": NAME}, and
## session.py hands it to a game in CONSOLE_CAMERA: "auto", "ribbon", or a camera's name
## under /dev/v4l/by-id, which stays the same when it is unplugged, as /dev/videoN does
## not. The motion library's tracker opens that camera, or Automatic's if it is not there.

const Guide := preload("res://guide.gd")

const LOOKING := 0
const LIST := 1
const LOOK_EVERY := 0.2
const SETTLE := 0.4  # seconds on a row before its picture starts, so passing rows is quick
const NO_PICTURE_AFTER := 6.0  # seconds with no new picture before the screen says so

var state := LOOKING
var cameras: Array = []  # from camera.py list: {id, name, kind, device}
var automatic := ""  # the id Automatic takes now, or "" with no camera
var chosen := "auto"  # camera.json's choice
var chosen_name := ""  # its name when chosen, for when it is not plugged in
var row := 0  # 0 is Automatic, then each camera
var said := ""
var picture: ImageTexture = null  # the newest picture from the highlighted camera
var no_picture := false  # the highlighted camera has sent nothing for a while

var _script := ""
var _job := ""
var _pid := -1
var _out := ""
var _looked := 0.0
var _preview_pid := -1
var _preview_out := ""
var _preview_wait := -1.0  # counts down to starting the highlighted row's picture
var _since_picture := 0.0
var _picture_looked := 0.0
var _picture_number := 0


func _init() -> void:
	_script = ProjectSettings.globalize_path("res://").path_join("../camera.py").simplify_path()
	var saved := read_choice()
	chosen = saved.camera
	chosen_name = saved.name
	_start_list()


static func choice_file() -> String:
	return Guide.seen_file().get_base_dir().path_join("camera.json")


## camera.json, as session.py reads it: {"camera": "auto" or an id, "name": its name}.
static func read_choice() -> Dictionary:
	var parsed: Variant = null
	if FileAccess.file_exists(choice_file()):
		parsed = JSON.parse_string(FileAccess.get_file_as_string(choice_file()))
	if parsed is Dictionary and parsed.get("camera") is String and not str(parsed.camera).is_empty():
		return {"camera": parsed.camera, "name": str(parsed.get("name", ""))}
	return {"camera": "auto", "name": ""}


## The list: [words, id]. Automatic first, naming the camera it takes; then each camera
## plugged in; then the chosen one if it is not, so a person sees what is chosen.
func rows() -> Array:
	var out := [["Automatic" if automatic.is_empty() else "Automatic: %s" % name_of(automatic), "auto"]]
	var here := false
	for camera: Dictionary in cameras:
		out.append([camera.name, camera.id])
		here = here or camera.id == chosen
	if chosen != "auto" and not here:
		out.append(["%s (not plugged in)" % (chosen_name if not chosen_name.is_empty() else "A camera"), chosen])
	return out


func name_of(id: String) -> String:
	for camera: Dictionary in cameras:
		if camera.id == id:
			return camera.name
	return id


## Whether the highlighted row is the one the games use.
func row_chosen() -> bool:
	return state == LIST and rows()[row][1] == chosen


## The highlighted row's camera, by name, for the words under its picture.
func row_name() -> String:
	if state != LIST:
		return ""
	var id: String = rows()[row][1]
	if id == "auto":
		return name_of(automatic) if not automatic.is_empty() else "No camera"
	return name_of(id) if _plugged_in(id) else rows()[row][0]


## A press. True when the screen should close.
func press(what: String) -> bool:
	if what in ["back", "menu"]:
		close()
		return true
	if state != LIST:
		return false
	var count := rows().size()
	match what:
		"up":
			row = wrapi(row - 1, 0, count)
			_highlight()
		"down":
			row = wrapi(row + 1, 0, count)
			_highlight()
		"accept":
			_choose(rows()[row])
	return false


## Takes a moment. True when something on the screen changed.
func poll(delta: float) -> bool:
	var changed := false
	if not _job.is_empty():
		_looked += delta
		if _looked >= LOOK_EVERY:
			_looked = 0.0
			if not OS.is_process_running(_pid):
				var answer: Variant = null
				if FileAccess.file_exists(_out):
					answer = JSON.parse_string(FileAccess.get_file_as_string(_out))
				DirAccess.remove_absolute(_out)
				_take(answer if answer is Dictionary else {"ok": false})
				changed = true
	if _preview_wait >= 0.0:
		_preview_wait -= delta
		if _preview_wait < 0.0:
			_start_preview()
	elif _preview_pid >= 0:
		_since_picture += delta
		_picture_looked += delta
		if _read_picture():
			changed = true
		elif not no_picture and (_since_picture >= NO_PICTURE_AFTER or not OS.is_process_running(_preview_pid)):
			no_picture = true
			changed = true
	return changed


func phone_words() -> Array:
	if state == LOOKING:
		return ["Camera", "Looking for cameras"]
	if not said.is_empty():
		return [rows()[row][0], said]
	if row_chosen():
		return [rows()[row][0], "Hand-tracking games use this camera."]
	return [rows()[row][0], "OK makes hand-tracking games use it."]


## Stops the picture: the screen is closing, or the menu is.
func close() -> void:
	_stop_preview()


func _take(answer: Dictionary) -> void:
	_job = ""
	state = LIST
	if not answer.get("ok", false):
		said = "The console could not look for cameras"
		return
	cameras = answer.get("cameras", [])
	automatic = str(answer.get("auto", ""))
	row = 0
	var lines := rows()
	for i in lines.size():
		if lines[i][1] == chosen:
			row = i
	_highlight()


func _choose(line: Array) -> void:
	if line[1] == chosen:
		said = ""
		return
	var name: String = "" if line[1] == "auto" else name_of(line[1])
	# Written whole, then put in place: a power cut leaves the old choice, not half a file.
	var file := FileAccess.open(choice_file() + ".part", FileAccess.WRITE)
	if file == null:
		said = "The choice could not be kept"
		return
	file.store_string(JSON.stringify({"camera": line[1], "name": name}))
	file.close()
	DirAccess.rename_absolute(choice_file() + ".part", choice_file())
	chosen = line[1]
	chosen_name = name
	said = "Hand-tracking games use %s now." % ("whichever camera Automatic finds" if line[1] == "auto" else name)


func _plugged_in(id: String) -> bool:
	for camera: Dictionary in cameras:
		if camera.id == id:
			return true
	return false


func _highlight() -> void:
	said = ""
	_stop_preview()
	picture = null
	no_picture = false
	_preview_wait = SETTLE


func _start_preview() -> void:
	_preview_wait = -1.0
	var id: String = rows()[row][1]
	if (id == "auto" and automatic.is_empty()) or (id != "auto" and not _plugged_in(id)):
		no_picture = true
		return
	_preview_out = _runtime_file("console-camera-%d.raw" % Time.get_ticks_usec())
	_since_picture = 0.0
	_picture_number = 0
	_preview_pid = OS.create_process("python3", PackedStringArray([_script, "preview", id, "--out=" + _preview_out]))
	if _preview_pid < 0:
		no_picture = true


## Stopped politely (TERM, not Godot's KILL), so the helper lets the camera go at once
## and the next row's picture can have it.
func _stop_preview() -> void:
	_preview_wait = -1.0
	if _preview_pid >= 0:
		if OS.is_process_running(_preview_pid):
			OS.create_process("kill", PackedStringArray([str(_preview_pid)]))
		_preview_pid = -1
	if not _preview_out.is_empty():
		DirAccess.remove_absolute(_preview_out)
		_preview_out = ""


## The newest picture, if one came since the last: True if so.
func _read_picture() -> bool:
	if _picture_looked < LOOK_EVERY:
		return false
	_picture_looked = 0.0
	if not FileAccess.file_exists(_preview_out):
		return false
	var data := FileAccess.get_file_as_bytes(_preview_out)
	var end := data.find(10)  # the header's line: "WIDTH HEIGHT NUMBER"
	if end < 0:
		return false
	var head := data.slice(0, end).get_string_from_ascii().split(" ")
	if head.size() != 3 or int(head[2]) == _picture_number:
		return false
	var width := int(head[0])
	var height := int(head[1])
	var grey := data.slice(end + 1)
	if width <= 0 or height <= 0 or grey.size() != width * height:
		return false
	_picture_number = int(head[2])
	_since_picture = 0.0
	no_picture = false
	var image := Image.create_from_data(width, height, false, Image.FORMAT_L8, grey)
	if picture == null or picture.get_size() != Vector2(width, height):
		picture = ImageTexture.create_from_image(image)
	else:
		picture.update(image)
	return true


func _start_list() -> void:
	_out = _runtime_file("console-camera-%d.json" % Time.get_ticks_usec())
	_job = "list"
	_looked = 0.0
	_pid = OS.create_process("python3", PackedStringArray([_script, "list", "--out=" + _out]))
	if _pid < 0:
		_take({"ok": false})


static func _runtime_file(name: String) -> String:
	var folder := OS.get_environment("XDG_RUNTIME_DIR")
	if folder.is_empty():
		folder = OS.get_user_data_dir()
	return folder.path_join(name)
