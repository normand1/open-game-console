extends SceneTree
## Tests update.gd as the question the console asks when it starts and finds a newer
## version: its words, the moment in which it takes no press, what OK and Back do, and
## what it makes of update.py's answers. Needs no screen, and takes about ten seconds,
## since a made-up answer comes after one:
##
##   godot --headless --path pi/launcher -s "$PWD/pi/dev/test_update_screen.gd"
##
## update.py and its host are stood in for (CONSOLE_UPDATE_FAKE). When the menu makes
## the look, and when it shows it, is launcher.gd's _look_for_update.

const Update := preload("res://update.gd")

const NEWER := {"ok": true, "installed": "0.3.0", "latest": "0.4.0", "newer": true, "size": 38700000,
	"ready": "", "taken_back": false}

var _failed := 0
var _ran := 0
var _folder := ""


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	_folder = OS.get_cache_dir().path_join("console-update-test-%d" % Time.get_ticks_usec())
	DirAccess.make_dir_recursive_absolute(_folder)

	var look: RefCounted = await _look({"check": NEWER, "fetch": {"ok": true, "version": "0.4.0"}})
	_check("a newer version is ready", look.state == Update.READY and look.latest == "0.4.0")
	_check("a look is not a question until it is offered",
		not look.offered and look.words()[0] == "Version 0.4.0 is ready", str(look.words()))
	look.offer()
	_check("offered, it asks", look.words()[0] == "Update to version 0.4.0?", str(look.words()))
	_check("and says what OK and Back do, with the size and the version it has",
		look.words()[1] == "OK fetches it (38.7 MB) and restarts the console. Back keeps 0.3.0.", str(look.words()[1]))
	_check("beside the TV's code, it says how a phone answers",
		look.phone_note("code") == "To answer from a phone, point its camera at the code and tap the link that comes up.",
		look.phone_note("code"))
	_check("and, on the console's own Wi-Fi, that the code joins it first",
		look.phone_note("join").contains("join the console's own Wi-Fi"), look.phone_note("join"))
	_check("and why a phone cannot, with no network or no port",
		look.phone_note("no network").contains("network") and look.phone_note("port in use").contains("port"))
	_check("in its first moment Back does not close it", not look.press("back") and look.state == Update.READY)
	_check("nor Menu", not look.press("menu") and look.state == Update.READY)
	_check("nor does OK fetch", not look.press("accept") and look.state == Update.READY)
	await create_timer(Update.DEAF_FOR + 0.1).timeout
	_check("after it, Back closes it", look.press("back"))

	look = await _look({"check": NEWER, "fetch": {"ok": true, "version": "0.4.0"}})
	look.offer()
	await create_timer(Update.DEAF_FOR + 0.1).timeout
	_check("and OK fetches", not look.press("accept") and look.state == Update.FETCHING)
	_check("a fetch under way cannot be backed out of", not look.press("back"))
	_check("and has nothing for a phone to answer", look.phone_note("code").is_empty())

	var opened: RefCounted = await _look({"check": NEWER})
	_check("the Update screen the player opened says how a phone answers too", not opened.phone_note("code").is_empty())
	_check("and takes a press at once", opened.press("back"))

	var again := NEWER.duplicate()
	again["taken_back"] = true
	look = await _look({"check": again})
	_check("a version this console took back is told apart", look.state == Update.READY and look.taken_back)
	_check("and one it did not", not opened.taken_back)

	var same := NEWER.duplicate()
	same.merge({"latest": "0.3.0", "newer": false}, true)
	look = await _look({"check": same})
	_check("the same version is up to date", look.state == Update.UP_TO_DATE)

	for why: String in ["offline", "network", "signature", "no host"]:
		look = await _look({"check": {"ok": false, "why": why}})
		_check("a look that failed says why (%s)" % why, look.state == Update.FAILED and look.why == why)
		_check("and asks a phone nothing", look.phone_note("code").is_empty())

	for name in DirAccess.get_files_at(_folder):
		DirAccess.remove_absolute(_folder.path_join(name))
	DirAccess.remove_absolute(_folder)
	print("%d of %d tests passed" % [_ran - _failed, _ran])
	quit(1 if _failed > 0 else 0)


## A look with made-up answers, once it has its first one.
func _look(answers: Dictionary) -> RefCounted:
	var path := _folder.path_join("answers-%d.json" % Time.get_ticks_usec())
	var out := FileAccess.open(path, FileAccess.WRITE)
	out.store_string(JSON.stringify(answers))
	out.close()
	OS.set_environment("CONSOLE_UPDATE_FAKE", path)
	var look: RefCounted = Update.new()
	var waited := 0.0
	while look.state == Update.CHECKING and waited < 5.0:
		await create_timer(0.1).timeout
		waited += 0.1
		look.poll(0.25)
	return look


func _check(what: String, ok: bool, detail := "") -> void:
	_ran += 1
	if not ok:
		_failed += 1
	print("%s  %s%s" % ["ok  " if ok else "FAIL", what, "" if detail.is_empty() else ": " + detail])
