extends SceneTree
## Tests fetch.gd: what a game.json's "needs" may say, whether a program is on the
## console, the lines a fetching command says (the stages, apt's own, a failure in
## words), and a whole fetch run by a stand-in command, one that works and two that do
## not. Needs no screen, and nothing but sh:
##
##   godot --headless --path pi/launcher -s "$PWD/pi/dev/test_fetch.gd"

const Fetch := preload("res://fetch.gd")

var _failed := 0
var _ran := 0
var _folder := ""


func _initialize() -> void:
	_folder = OS.get_cache_dir().path_join("console-fetch-test-%d" % Time.get_ticks_usec())
	DirAccess.make_dir_recursive_absolute(_folder.path_join("entry"))
	OS.set_environment("XDG_RUNTIME_DIR", _folder)

	_needs()
	_missing()
	_lines()
	_a_fetch_that_works()
	_a_fetch_that_fails()
	_no_way_to_fetch()

	OS.execute("rm", ["-rf", _folder])
	print("%d of %d tests passed" % [_ran - _failed, _ran])
	quit(1 if _failed > 0 else 0)


func _check(what: String, ok: bool, detail := "") -> void:
	_ran += 1
	if not ok:
		_failed += 1
	print("%s  %s%s" % ["ok  " if ok else "FAIL", what, "" if detail.is_empty() else ": " + detail])


func _entry(needs: Variant) -> Dictionary:
	var entry := {"id": "tube", "title": "Tube", "dir": _folder.path_join("entry"), "streaming": true,
		"needs": Fetch.read(needs)}
	return entry


func _needs() -> void:
	_check("no \"needs\": nothing", Fetch.read(null).is_empty())
	for wrong: Variant in ["chromium", 7, [], {}, {"program": 7}, {"program": "  "}, {"setup": "sh x.sh"}]:
		_check("%s is nothing to look for" % JSON.stringify(wrong), Fetch.read(wrong).is_empty())
	var read := Fetch.read({"program": " chromium ", "what": "a web browser", "about": 7, "setup": "sh ../x.sh"})
	_check("a program, what to call it and how to fetch it are kept",
		read.program == "chromium" and read.what == "a web browser" and read.setup == "sh ../x.sh", str(read))
	_check("a word that is no word is left out", read.about == "", str(read))
	_check("an entry with no \"needs\" wants nothing", not Fetch.wanted({"needs": {}}) and not Fetch.wanted({}))


func _missing() -> void:
	_check("sh is on this machine", not Fetch.missing("sh"))
	_check("a program nobody has is not", Fetch.missing("console-no-such-program-%d" % Time.get_ticks_usec()))
	var path := _folder.path_join("a-program")
	_check("a whole path with nothing there is missing", Fetch.missing(path))
	FileAccess.open(path, FileAccess.WRITE).close()
	_check("and is not, once a file is there", not Fetch.missing(path))
	_check("so an entry that needs it wants nothing fetched", not Fetch.wanted(_entry({"program": path})))
	DirAccess.remove_absolute(path)
	_check("and wants it fetched without", Fetch.wanted(_entry({"program": path})))
	# "~/" is the home folder's: Steam Link's app is looked for in ~/.local/share.
	var home := OS.get_environment("HOME")
	OS.set_environment("HOME", _folder)
	var in_home := "~/.local/share/App/bin/shell"
	_check("a path in the home folder with nothing there is missing", Fetch.missing(in_home))
	DirAccess.make_dir_recursive_absolute(_folder.path_join(".local/share/App/bin"))
	FileAccess.open(_folder.path_join(".local/share/App/bin/shell"), FileAccess.WRITE).close()
	_check("and is not, once the file is there", not Fetch.missing(in_home))
	_check("so an entry that needs it wants nothing fetched", not Fetch.wanted(_entry({"program": in_home})))
	OS.set_environment("HOME", "")
	_check("with no home folder known, it is missing", Fetch.missing(in_home))
	OS.set_environment("HOME", home)
	_check("\"~\" alone or \"~name/\" is no home folder", Fetch.missing("~") and Fetch.missing("~x/.local/share/App/bin/shell"))


## The lines a command says, as apt and setup-browser.sh say them.
func _lines() -> void:
	var fetch := Fetch.new(_entry({"program": "/nowhere/x", "what": "a web browser", "setup": "true"}))
	fetch.state = Fetch.WORKING
	_check("before it says anything: getting ready", fetch.words() == ["Fetching a web browser", "Getting ready."]
		and fetch.step_words() == "", str(fetch.words()))
	fetch.take("@shares 8 62 25 5")
	fetch.take("@progress 1 4 Fetching the list of programs")
	_check("a stage: its number and its words", fetch.stage == 1 and fetch.stages == 4
		and fetch.words()[0] == "Fetching the list of programs" and fetch.step_words() == "Step 1 of 4", str(fetch.words()))
	_check("a stage that does not say how far it is has no part", fetch.part < 0.0 and is_zero_approx(fetch.overall))
	fetch.take("@progress 2 4 Downloading the browser")
	_check("the stages before count for their shares", is_equal_approx(fetch.overall, 0.08), str(fetch.overall))
	fetch.take("Get:2 http://archive.raspberrypi.com/debian trixie/main arm64 chromium arm64 1:156.0.8078.129-1~deb13u1+rpt1 [98.2 MB]")
	fetch.take("dlstatus:2:50.0000:Retrieving file 8 of 11 (20s remaining)")
	_check("apt downloading: how far, which file, how long", is_equal_approx(fetch.part, 0.5)
		and fetch.detail == "chromium (98.2 MB), file 8 of 11, 20s left", fetch.detail)
	_check("half of a stage is half of its share", is_equal_approx(fetch.overall, 0.08 + 0.31), str(fetch.overall))
	fetch.take("@progress 3 4 Installing the browser")
	_check("a new stage starts with nothing in hand", fetch.detail.is_empty() and fetch.part < 0.0)
	fetch.take("pmstatus:chromium:40.0000:Unpacking chromium (arm64)")
	_check("apt installing: what it is doing, without the board's name",
		fetch.detail == "Unpacking chromium" and is_equal_approx(fetch.part, 0.4), fetch.detail)
	_check("the phones are told both in words", fetch.phone_words()
		== ["Installing the browser", "Step 3 of 4, 40%: Unpacking chromium. 80% in all."], str(fetch.phone_words()))
	fetch.take("@progress 9 4 Past the end")
	fetch.take("@progress two 4 Not a number")
	fetch.take("@shares 1 nothing")
	fetch.take("dlstatus:1:lots:")
	_check("lines that make no sense change nothing", fetch.stage == 3 and is_equal_approx(fetch.part, 0.4)
		and is_equal_approx(fetch.overall, 0.8), "%d %s %s" % [fetch.stage, fetch.part, fetch.overall])
	var even := Fetch.new(_entry({"program": "/nowhere/x", "setup": "true"}))
	even.state = Fetch.WORKING
	even.take("@progress 2 4 Second")
	_check("with no shares said, each stage counts the same", is_equal_approx(even.overall, 0.25), str(even.overall))
	_check("a program with no name for it is \"a program it runs with\"", even.what() == "a program it runs with")


## Runs a fetch to its end: up to ten seconds of looking, as the menu looks.
func _run(fetch: Fetch) -> Array:
	var seen := []
	var until := Time.get_ticks_msec() + 10000
	while fetch.busy() and Time.get_ticks_msec() < until:
		OS.delay_msec(50)
		if fetch.poll(0.25) and fetch.busy() and fetch.stage > 0:
			seen.append(fetch.stage)
	return seen


func _a_fetch_that_works() -> void:
	var program := _folder.path_join("fetched-program")
	var script := _folder.path_join("works.sh")
	var out := FileAccess.open(script, FileAccess.WRITE)
	out.store_string("""echo "@shares 50 50"
echo "@progress 1 2 Downloading it"
echo "said in $CONSOLE_PROGRESS from $(basename "$PWD")" >"$1.said"
sleep 0.6
echo "@progress 2 2 Checking it"
sleep 0.4
: >"$1"
""")
	out.close()
	var fetch := Fetch.new(_entry({"program": program, "what": "a thing", "about": "Small.",
		"setup": "sh '%s' '%s'" % [script, program]}))
	_check("it asks first, and says what it is", fetch.state == Fetch.ASK
		and fetch.words() == ["Tube needs a thing", "Small. It is fetched once, and kept."], str(fetch.words()))
	_check("OK there changes the console, and nothing else does", fetch.changes("accept") and not fetch.changes("back")
		and not fetch.changes("left"))
	_check("OK starts the fetch", fetch.press("accept") == "" and fetch.busy())
	_check("Back puts the screen away, and the fetch goes on", fetch.press("back") == "close" and fetch.busy())
	var seen := _run(fetch)
	_check("it said its stages as they came", 1 in seen or 2 in seen, str(seen))
	_check("it ends ready, the program there", fetch.state == Fetch.READY and not Fetch.missing(program), fetch.why)
	_check("and says so", fetch.words()[0] == "Tube is ready" and fetch.phone_words()[1] == "OK starts it.")
	_check("OK then starts the entry", fetch.press("accept") == "play")
	var said := FileAccess.get_file_as_string(program + ".said").strip_edges()
	_check("the command ran in the entry's folder, told to say how far it is", said == "said in 1 from entry", said)
	var left := Array(DirAccess.get_files_at(_folder)).filter(
		func(file: String) -> bool: return file.begins_with("console-fetch-"))
	_check("its file of lines is cleared away", left.is_empty(), str(left))


func _a_fetch_that_fails() -> void:
	var fetch := Fetch.new(_entry({"program": _folder.path_join("never"), "what": "a web browser",
		"setup": "echo '@progress 1 4 Fetching the list'; echo '@failed The browser could not be downloaded. Is the console on a network?'; exit 1"}))
	fetch.press("accept")
	_run(fetch)
	_check("a command that says why it failed: its words", fetch.state == Fetch.FAILED
		and fetch.why == "The browser could not be downloaded. Is the console on a network?", fetch.why)
	_check("the screen says what could not be fetched", fetch.words()[0] == "A web browser could not be fetched", fetch.words()[0])
	_check("OK tries again", fetch.changes("accept") and fetch.press("accept") == "" and fetch.busy())
	_run(fetch)

	var silent := Fetch.new(_entry({"program": _folder.path_join("never"), "setup": "exit 3"}))
	silent.press("accept")
	_run(silent)
	_check("one that only stops: its number, and where to look", silent.state == Fetch.FAILED and "(3)" in silent.why, silent.why)

	var empty := Fetch.new(_entry({"program": _folder.path_join("never"), "setup": "true"}))
	empty.press("accept")
	_run(empty)
	_check("one that ends well with the program still missing has failed", empty.state == Fetch.FAILED
		and "still not there" in empty.why, empty.why)


func _no_way_to_fetch() -> void:
	var fetch := Fetch.new(_entry({"program": _folder.path_join("never"), "what": "a web browser"}))
	_check("with no command, the screen can only say so", not fetch.can_fetch() and not fetch.changes("accept")
		and "no way to fetch it" in fetch.words()[1], str(fetch.words()))
	_check("and OK does nothing", fetch.press("accept") == "" and fetch.state == Fetch.ASK)
	_check("Back leaves it", fetch.press("back") == "close")
