extends SceneTree
## Tests theme.gd: the themes the console comes with, the colours made from five,
## theme.json, and the Theme screen's presses. Needs no screen:
##
##   godot --headless --path pi/launcher -s "$PWD/pi/dev/test_theme.gd"
##
## It keeps its theme.json in a folder of its own (CONSOLE_STATE_DIR), and prints each
## test and the contrast of each theme's pairs.

const Colours := preload("res://theme.gd")

var _failed := 0
var _ran := 0


func _initialize() -> void:
	var folder := OS.get_cache_dir().path_join("console-theme-test-%d" % Time.get_ticks_usec())
	DirAccess.make_dir_recursive_absolute(folder)
	OS.set_environment("CONSOLE_STATE_DIR", folder)
	OS.unset_environment("CONSOLE_THEME")

	_presets_read_well()
	_case_theme_is_the_old_colours()
	_no_file_is_the_case()
	_kept_and_read_again()
	_broken_files()
	_hard_to_read_is_not_kept()
	_grid()
	_env_over_file()

	DirAccess.remove_absolute(Colours.file())
	DirAccess.remove_absolute(folder)
	print("%d of %d tests passed" % [_ran - _failed, _ran])
	quit(1 if _failed > 0 else 0)


func _check(what: String, ok: bool, detail := "") -> void:
	_ran += 1
	if not ok:
		_failed += 1
	print("%s  %s%s" % ["ok  " if ok else "FAIL", what, "" if detail.is_empty() else ": " + detail])


func _presets_read_well() -> void:
	var ids := {}
	for preset: Dictionary in Colours.PRESETS:
		var colours := Colours.resolve(preset)
		var why := Colours.problem(colours)
		_check("%s reads well" % preset.name, why.is_empty(), why)
		_check("%s has all ten" % preset.name, colours.size() == 10, str(colours.keys()))
		ids[preset.id] = true
		print("      text/band %.1f  text/background %.1f (%.1f to %.1f)  band/accent %.1f  accent/background %.1f  tint/band %.1f" % [
			Colours.contrast(colours.bone, colours.shell), Colours.contrast(colours.bone, colours.field),
			Colours.contrast(colours.bone, colours["field-dark"]), Colours.contrast(colours.bone, colours["field-light"]),
			Colours.contrast(colours.bezel, colours.shell), Colours.contrast(colours.bezel, colours.field),
			Colours.contrast(colours.panel, colours.shell)])
	_check("ids are all different", ids.size() == Colours.PRESETS.size())
	_check("the default is a preset", not Colours.preset(Colours.DEFAULT).is_empty())


func _case_theme_is_the_old_colours() -> void:
	# The constants launcher.gd had before it had themes.
	var old := {
		"shell": "222326", "bezel": "f2796b", "panel": "34bdb5", "field": "0e5e62",
		"field-dark": "0a4b50", "field-light": "18807f", "bone": "f5efe2", "mist": "a9d9d3",
	}
	var colours := Colours.resolve(Colours.preset(Colours.DEFAULT))
	var wrong := []
	for key: String in old:
		if (colours[key] as Color).to_html(false) != old[key]:
			wrong.append(key)
	_check("Arcade Wedge is the menu's old colours", wrong.is_empty(), str(wrong))


func _no_file_is_the_case() -> void:
	DirAccess.remove_absolute(Colours.file())
	var saved := Colours.read()
	_check("no theme.json: Arcade Wedge", saved.id == Colours.DEFAULT, saved.id)
	_check("no theme.json: Custom starts as it", saved.custom.bone == Colours.preset(Colours.DEFAULT).bone)


func _kept_and_read_again() -> void:
	DirAccess.remove_absolute(Colours.file())
	var screen := Colours.new(Colours.read())
	screen.press("right")
	_check("right goes to the next theme", screen.id == Colours.PRESETS[1].id, screen.id)
	_check("and the menu is told", screen.changed)
	screen.press("left")
	screen.press("left")
	_check("left from the first goes round to Custom", screen.id == Colours.CUSTOM, screen.id)
	screen.press("right")  # back to Arcade Wedge
	screen.press("down")  # the background
	screen.press("down")  # the band
	screen.press("accept")
	_check("OK on a colour opens the grid", screen.picking)
	var black := Vector2i(Colours.HUES, Colours.SHADES.size() - 1)
	screen.at = black - Vector2i(0, 1)
	screen.press("down")
	_check("a move in the grid makes it Custom", screen.id == Colours.CUSTOM, screen.id)
	_check("with the colour moved to", screen.custom.shell == Color.BLACK, screen.custom.shell.to_html())
	_check("and the others the theme's", screen.custom.bezel == Colours.preset(Colours.DEFAULT).bezel)
	screen.press("accept")
	_check("OK closes the grid", not screen.picking)
	_check("Back closes the screen", screen.press("back"))

	var saved := Colours.read()
	_check("Custom kept", saved.id == Colours.CUSTOM, saved.id)
	_check("its band kept", saved.custom.shell == Color.BLACK)
	var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(Colours.file()))
	_check("theme.json has the ten for the pages", data.colours.size() == 10 and data.colours.shell == "#000000",
		str(data.colours))

	screen = Colours.new(Colours.read())
	screen.press("down")
	screen.press("down")
	screen.press("accept")
	screen.press("up")
	screen.press("back")
	_check("Back in the grid puts the colour back", screen.custom.shell == Color.BLACK and not screen.picking)


func _broken_files() -> void:
	for text: String in ["not json", "[]", "{\"theme\": 7}", "{\"theme\": \"no-such-theme\"}",
			"{\"theme\": \"custom\", \"custom\": {\"bone\": \"#ffffff\"}}"]:
		var out := FileAccess.open(Colours.file(), FileAccess.WRITE)
		out.store_string(text)
		out.close()
		var saved := Colours.read()
		_check("theme.json %s: the case's" % text, saved.id == Colours.DEFAULT, saved.id)


## A Custom whose text is the band's colour is shown only on the copy of the games
## list: the menu keeps the last that read well, and so does theme.json.
func _hard_to_read_is_not_kept() -> void:
	DirAccess.remove_absolute(Colours.file())
	var screen := Colours.new(Colours.read())
	screen.press("down")
	screen.press("down")  # the band
	screen.press("accept")
	screen.at = Vector2i(Colours.HUES, 1)  # a light grey
	screen.press("down")  # a lighter one: the text is hardly seen on it
	screen.press("up")
	_check("light band, light text: trouble", not screen.trouble().is_empty(), screen.trouble())
	var applied: Dictionary = screen.applied()
	_check("the menu keeps the last that read well",
		Colours.problem(applied).is_empty() and applied.shell != screen.custom.shell)
	screen.press("accept")
	screen.press("back")
	var saved := Colours.read()
	_check("theme.json keeps one that reads", Colours.problem(Colours.kept()).is_empty(), saved.id)

	var file := FileAccess.open(Colours.file(), FileAccess.WRITE)
	file.store_string(JSON.stringify({"theme": "custom", "custom": {
		"field": "#ffffff", "shell": "#ffffff", "bezel": "#000000", "panel": "#000000", "bone": "#ffffff"}}))
	file.close()
	_check("a theme.json too hard to read: the case's", Colours.read().id == Colours.DEFAULT)


func _grid() -> void:
	var seen := {}
	for y in Colours.SHADES.size():
		for x in Colours.COLUMNS:
			seen[Colours.swatch(Vector2i(x, y)).to_html(false)] = true
	_check("the grid's colours are all different", seen.size() == Colours.COLUMNS * Colours.SHADES.size(), str(seen.size()))
	_check("it has black and white", seen.has("000000") and seen.has("ffffff"))
	var square := Vector2i(4, 3)
	_check("nearest finds a grid colour", Colours.nearest(Colours.swatch(square)) == square)


func _env_over_file() -> void:
	OS.set_environment("CONSOLE_THEME", "forest")
	_check("CONSOLE_THEME over the file", Colours.read().id == "forest")
	OS.set_environment("CONSOLE_THEME", "nonsense")
	_check("CONSOLE_THEME that is no theme: the file's or the case's", Colours.read().id != "nonsense")
	OS.unset_environment("CONSOLE_THEME")
