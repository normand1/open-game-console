extends Control

const Opening := preload("res://opening.gd")
const IntroSound := preload("res://intro_sound.gd")
const Guide := preload("res://guide.gd")
const Remote := preload("res://remote.gd")
const Wifi := preload("res://wifi.gd")
const About := preload("res://about.gd")
const Update := preload("res://update.gd")
const Usb := preload("res://usb.gd")
const PadSetup := preload("res://padsetup.gd")
const Bluetooth := preload("res://bluetooth.gd")
const Camera := preload("res://camera.gd")
const Colours := preload("res://theme.gd")
const QrCode := preload("res://qr_code.gd")
const Savers := preload("res://savers.gd")
const Library := preload("res://library.gd")
const Shelf := preload("res://shelf.gd")
const Shop := preload("res://shop.gd")
const Cartridges := preload("res://cartridges.gd")
const Computers := preload("res://computers.gd")
const Fetch := preload("res://fetch.gd")
const ForChildren := preload("res://children.gd")
## The console's game menu.
##
## Shows one cartridge per folder in the games directory, in a row (shelf.gd), or one
## box per game on a shop's shelf (shop.gd), as the Screen screen sets it, and lets
## the player pick one with a keyboard, a gamepad, or a phone (remote.gd). It then quits,
## leaving the choice in the file named by --next=PATH for session.py to carry out. A
## player can mark favourites, choose the cartridge a game is shown on, list only the
## console's own apps, and search by name (library.gd keeps what is kept). The list
## always shows the code that makes a phone a controller (_draw_phone_code). With --intro it first plays the
## opening run (opening.gd), which ends on the console's logo, and then the logo
## animation.
##
## The first time a console is switched on, the controller guide (guide.gd) comes
## before the menu. --guide shows it whatever has gone before, --no-guide never. After
## it, and at the first start of a console that has never been asked, comes the
## question of whether children use the console (children.gd): "For children" in the
## system menu asks it again, --children opens it at the start, and --no-guide leaves
## it unasked too.
## "Wi-Fi" in the system menu opens the Wi-Fi screen (wifi.gd); --wifi opens it at the
## start, for checking it. "Theme" opens the Theme screen (theme.gd), which changes the
## colours everything is drawn in; --theme opens it at the start.
##
## With --look-for-update the menu looks once for a newer version of the console's
## software and, if there is one, asks whether to fetch it (_look_for_update). session.py
## passes it to the menus of a start until one of them has looked.
##
## Everything sits on a 640 x 360 grid of 3-pixel squares (1920 x 1080) and is drawn with
## rectangles, textures and text only: the Pi's graphics driver is slow at circles and
## polygons. The one thing in 3D is the games list's row of cartridges, drawn under the
## words, and only while that list shows.

const U := 3.0
const GRID := Vector2(640, 360)

# The colours everything is drawn in: the theme's (theme.gd), set by _use_colours().
# These are the printed case's, the first theme: charcoal shell, coral bezel, turquoise
# front panel. Named as they were when they were the case's alone.
var SHELL := Color("222326")  # the band
var BEZEL := Color("f2796b")  # the accent
var PANEL := Color("34bdb5")  # the tint
var FIELD := Color("0e5e62")  # the background: the panel colour, deepened so text reads on it
var FIELD_DARK := Color("0a4b50")
var FIELD_LIGHT := Color("18807f")
var BONE := Color("f5efe2")  # the text
var MIST := Color("a9d9d3")
# The case's own, whatever the theme, for the intro: it is drawn over the icon and the
# opening run, which are in the case's colours.
const CASE_PANEL := Color("34bdb5")
const CASE_BONE := Color("f5efe2")

# Font sizes that put one font pixel on exactly one grid square.
const BIG := 123  # Jersey 25
const SMALL := 56  # Jersey 10

# The games list: the shelf of cartridges (shelf.gd) has the screen from its top to the
# front edge of its floor, at about 253, and the chosen game's words are under that.
const TITLE_BASELINE := 282.0
const TEXT_BASELINE := 300.0
const TEXT_LINE := 20.0
const TEXT_WIDTH := 590.0
const INFO_BASELINE := 318.0
const FOOT_BASELINE := 342.0
# The list's own buttons, one under another in the top left corner.
const TOOLS_BASELINE := 24.0
const TOOLS_LINE := 19.0
# What a gamepad types a search with, a letter at a time.
const LETTERS := "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 "

# The controller guide: a heading, a taller band with a picture and the steps beside
# it, and under the band what has been seen of phones and controllers so far.
const GUIDE_TITLE_BASELINE := 46.0
const GUIDE_BAND_TOP := 62.0
const GUIDE_BAND_HEIGHT := 206.0
const GUIDE_PICTURE := Rect2(40, 78, 174, 174)  # the square the code or a picture is in
const GUIDE_TEXT_LEFT := 240.0
const GUIDE_TEXT_WIDTH := 376.0
const GUIDE_STEP_GAP := 12.0  # between one step and the next
const GUIDE_NOTE_GAP := 16.0  # between the steps and the smaller words
const GUIDE_STATUS_BASELINE := 300.0
const NEW_CODE_BLINKS := 12.0  # seconds the frame round the guide's second code blinks
const UPDATE_BAR := Vector2(300, 12)  # the Update screen's bar for a fetch, under its first words
const UPDATE_BAR_GAP := 10.0
const CODE_QUIET := 2  # the light border round the code, in its squares
## The games list's own code for phones, in its top right corner: three grid squares to
## each square of the usual code. The words for it end this far to its left.
const LIST_CODE := Rect2(517, 11, 99, 99)
const LIST_CODE_GAP := 8.0
## The room for those words, between the widest cartridge when it is the chosen one
## (Card, which reaches 404) and the code. A line that needs more is given a ground of
## its own, to read over the cartridge.
const LIST_CODE_WORDS := 101.0

# A game controller, 29 x 17: B the body, M its shadow and cable, K the d-pad and the
# two small buttons, C and T the four big ones.
const PAD_ROWS := [
	"..............M..............",
	"..............M..............",
	".....BBBBBBBBBBBBBBBBBBB.....",
	"...BBBBBBBBBBBBBBBBBBBBBBB...",
	"..BBBBBBBBBBBBBBBBBBBBBBBBB..",
	".BBBBBKKBBBBBBBBBBBBBTTBBBBB.",
	".BBBBBKKBBBBBBBBBBBBBTTBBBBB.",
	".BBBKKKKKKBBKKBKKBBCCBBCCBBB.",
	".BBBKKKKKKBBBBBBBBBCCBBCCBBB.",
	".BBBBBKKBBBBBBBBBBBBBTTBBBBB.",
	".BBBBBKKBBBBBBBBBBBBBTTBBBBB.",
	".BBBBBBBBBBBBBBBBBBBBBBBBBBB.",
	".BBBBBBBBBB.......BBBBBBBBBB.",
	".BBBBBBBBB.........BBBBBBBBB.",
	".MBBBBBBB...........BBBBBBBM.",
	"..MMBBBB.............BBBBMM..",
	"...MMMM...............MMMM...",
]
# A tick, 9 x 7.
const TICK_ROWS := [
	".......##",
	"......###",
	"##...###.",
	"###.###..",
	".#####...",
	"..###....",
	"...#.....",
]

# The ways a game is played ("input" in its game.json), as small pictures beside its
# line: a phone, a gamepad, a keyboard, a hand (the camera). # is drawn, k is cut out.
const INPUT_ROWS := {
	"phones": [
		"#######",
		"#kkkkk#",
		"#kkkkk#",
		"#kkkkk#",
		"#kkkkk#",
		"#kkkkk#",
		"#kkkkk#",
		"#######",
		"###k###",
		"#######",
	],
	"pad": [
		"..............",
		"..............",
		"..##########..",
		".############.",
		"##k#######k###",
		"#kkk#####k#k##",
		"##k#######k###",
		"##############",
		"####......####",
		".##........##.",
	],
	"keyboard": [
		"...............",
		"...............",
		"...............",
		"###############",
		"#k#k#k#k#k#k#k#",
		"###############",
		"##k#k#k#k#k#k##",
		"###############",
		"#k#kkkkkkkkk#k#",
		"###############",
	],
	"mouse": [
		".#######.",
		"####k####",
		"####k####",
		"####k####",
		"#########",
		"#########",
		"#########",
		"#########",
		".#######.",
		"..#####..",
	],
	"hands": [
		"...#.#.....",
		".#.#.#.#...",
		".#.#.#.#...",
		".#.#.#.#...",
		".#######.#.",
		".#######.#.",
		".########..",
		".#######...",
		"..#####....",
		"..#####....",
	],
}
## What to plug in for a way of playing that is not there. Phones, pads and a mouse
## always are: a phone is a gamepad, or a touchpad, on the console's own page
## (session.py).
const INPUT_NEEDS := {"keyboard": "a keyboard", "hands": "a camera"}

# Intro. ICON_Y and NAME_BASELINE match boot-logo/gameconsole.script, so the icon is
# where the boot logo had it. The times are from the moment the icon is in place: at
# once without the opening run, as the run's last picture settles with it.
const ICON_PIXEL := 3.0  # grid squares per pixel of art/icon.png (34 x 28)
const ICON_SIZE := Vector2(34, 28) * ICON_PIXEL
const ICON_Y := 140.0
const NAME_BASELINE := 228.0
const TYPE_AT := 0.2
const TYPE_FOR := 0.7
const PRESS_AT := 1.15
const GROW_AT := 1.45
const GROW_FOR := 0.7
const BAND_FOR := 0.3
const INTRO_END := GROW_AT + GROW_FOR + BAND_FOR

const LEAVE_FOR := 0.3
## The console's name, typed out under its icon in the intro. CONSOLE_NAME, if set,
## takes its place.
const NAME := "open game console"
# Each letter of the name blips one note higher, round a five-note scale.
const TYPE_NOTES := [1.0, 1.125, 1.25, 1.5, 1.667]

const LEFT := -1
const RIGHT := 1
const UP := -2
const DOWN := 2

# What the player is holding, which decides the names the hints give the buttons.
enum { KEYS, PAD, PHONE, REMOTE }
# REMOTE is the TV's own remote, over HDMI-CEC (../tv_remote.py): its OK, Back, and
# Play for Menu. It has nothing for a favourite, the apps, a search, a game's page in
# Get Games or the streaming services: the phone's keys are named for those.
const BUTTON_NAMES := {
	KEYS: {"accept": "Enter", "back": "Esc", "menu": "Esc", "fav": "F", "apps": "Tab", "search": "/", "store": "G", "stream": "V", "clear": "Bksp"},
	PAD: {"accept": "A", "back": "B", "menu": "Start", "fav": "Y", "apps": "X", "search": "Select", "store": "RB", "stream": "LB", "clear": "B"},
	PHONE: {"accept": "OK", "back": "Back", "menu": "Menu", "fav": "Fav", "apps": "Apps", "search": "Find", "store": "Store", "stream": "Stream", "clear": "Back"},
	REMOTE: {"accept": "OK", "back": "Back", "menu": "Play", "fav": "Fav", "apps": "Apps", "search": "Find", "store": "Store", "stream": "Stream", "clear": "Back"},
}
# The presses the TV's remote shares with a keyboard: they leave the hints worded for
# the remote, where its own keys put them.
const REMOTE_AND_KEYS := ["left", "right", "up", "down", "accept"]

## The system menu's rows, in order: what each says, what choosing it does, and when it
## shows ("keyboard": only while a keyboard is plugged in, for whoever is developing on
## the console). A new row needs a line here and its action in _choose_row().
const MENU_ROWS := [
	{"name": "Back to games", "action": ""},
	{"name": "Controllers", "action": "guide"},
	{"name": "Bluetooth controllers", "action": "bluetooth"},
	{"name": "Wi-Fi", "action": "wifi"},
	{"name": "Screen", "action": "screen"},
	{"name": "Theme", "action": "theme"},
	{"name": "Sound", "action": "sound"},
	{"name": "Camera", "action": "camera", "shows": "camera"},
	{"name": "For children", "action": "children"},
	{"name": "Make a game", "action": "make"},
	{"name": "Send from a computer", "action": "computer"},
	{"name": "About", "action": "about"},
	{"name": "Update", "action": "update"},
	{"name": "USB stick", "action": "usb", "shows": "usb"},
	{"name": "Factory reset", "action": "reset"},
	{"name": "Licences", "action": "licences"},
	{"name": "Trust this phone", "action": "trust"},
	{"name": "Restart", "action": "restart"},
	{"name": "Shut down", "action": "shutdown"},
	{"name": "SSH", "action": "ssh", "shows": "keyboard"},
	{"name": "Exit to terminal", "action": "exit", "shows": "keyboard"},
]
const MENU_SHOWN := 9  # rows on the screen at once; a longer list scrolls
## The screen's sizes the Screen row offers, as session.py sets them, and their names.
const SCREEN_MODES := ["1920x1080", "1280x720"]
const SCREEN_NAMES := {"1920x1080": "1080p", "1280x720": "720p"}
const KEEP_FOR := 15.0  # seconds to keep a new size before it is taken back
## What the menu shows while it rests, as the Screen row offers them: the dim logo, one
## of savers.gd's seven, or a different one of the seven each time and every few minutes.
const SAVERS := ["logo", "bounce", "warp", "snake", "bricks", "maze", "dogfight", "town", "shuffle"]
const SAVER_NAMES := {"logo": "Dim logo", "bounce": "Bounce", "warp": "Warp", "snake": "Snake",
	"bricks": "Bricks", "maze": "Maze", "dogfight": "Dogfight", "town": "Town",
	"shuffle": "All seven, shuffled"}
## How the games list shows the games, as the Screen row offers it: a row of cartridges
## (shelf.gd), or a shop to walk into with each game a box on its shelf (shop.gd).
const LISTS := ["cartridges", "shop"]
const LIST_NAMES := {"cartridges": "Cartridges", "shop": "Game shop"}
const RESET_HOLD := 3.0  # seconds OK is held to erase the console
## The look for a newer version as the console starts (--look-for-update): it waits for
## a network, and looks again while the network is still coming up.
const LOOK_AGAIN_AFTER := 10.0  # seconds between looks that found no network
const LOOK_TRIES := 6
## Left in the session's runtime folder once this start's look is done, for session.py.
const LOOKED_FILE := "console-update-looked"
## Where sound can go (session.py's names), and what the Sound screen calls each.
const SOUND_OUTPUTS := ["auto", "hdmi1", "hdmi2", "headphones"]
const SOUND_NAMES := {"auto": "Auto", "hdmi1": "HDMI 1", "hdmi2": "HDMI 2", "headphones": "Headphones"}
## The sound cards session.py chooses among (its CARDS), by the kernel's names for them:
## a Raspberry Pi's, then an Orange Pi 5's.
const SOUND_CARDS := {"vc4hdmi0": "HDMI 1", "vc4hdmi1": "HDMI 2", "Headphones": "Headphones",
	"HDMI0": "HDMI 1", "hdmi0": "HDMI 1", "rockchiphdmi0": "HDMI 1", "rockchipes8388": "Headphones"}
## The Licences screen: the list of what ships, with a link to each licence
## (licences/LICENCES.md). The texts themselves are not shown.
const LICENCE_SHOWN := 11  # lines on the screen at once
const LICENCE_LINE := 18.0
const LICENCE_CHARS := 80  # characters a line, about the band's width in the small font
## Rows that change the console: a phone must first type a code shown on the TV, to
## show its owner can see it. Moving, playing, the guide and About are open to all.
## The Make a game screen's page: how to make a game for the console with an AI agent,
## and the skill for the agent (skills/open-game-console in the console's repo, served by
## the website). In its QR code, and on the phones as a link.
const MAKE_ADDRESS := "https://opengameconsole.org/make-a-game"
const GUARDED := ["wifi", "screen", "update", "reset", "trust", "restart", "shutdown", "ssh", "exit", "children"]
const CODE_TRIES := 5  # wrong codes before that phone must wait
const CODE_WAIT := 60.0  # seconds it waits
const MENU_ROW := 24.0
const MENU_WIDTH := 260.0
## Turns the SSH server on or off, as root (setup-pi.sh installs it from ../ssh.sh).
const SSH_HELPER := "/usr/local/sbin/console-ssh"
## Sets the time zone, as root (from ../timezone.sh).
const ZONE_HELPER := "/usr/local/sbin/console-timezone"

## What a game.json's "input" list may hold: how the game is played. "phones" means the
## game serves its own page for phones on port 8080; "mouse" that phones get a touchpad.
const INPUTS := ["phones", "pad", "mouse", "keyboard", "hands"]
## Get Games' folder: it is listed last, after every game.
const STORE_ID := "get-games"
## Where the menu writes its order of games as it opens, one id a line, for scripts
## that start a game from it (dev/order.py), in the session's runtime folder. The
## streaming services are a row of their own, and so a file of their own.
const ORDER_FILE := "console-menu-order"
const STREAMING_ORDER_FILE := "console-menu-order-streaming"

var _version := ""  # the console software's, from ../VERSION
var _games: Array[Dictionary] = []
var _games_dir := ""
var _selected := 0  # the chosen game, as its place in _games
var _shown: Array[int] = []  # the games on the shelf now, as places in _games: all, or those a filter leaves
var _played := {}  # when each game was last started, by id (session.py's played.json)
var _library: RefCounted  # favourites, each game's cartridge, the Apps filter and the search (library.gd)
var _shelf: Node3D  # the row of cartridges (shelf.gd), or the games shop (shop.gd)
var _was_entering := false  # the games shop's eye was walking in, at the last frame
var _shelf_seen := false  # the cartridges have dropped in once
var _margin_set := -1  # the TV's margin the shelf was last told
var _searching := false  # a search is being typed
var _search_pad := -1  # the phone typing it in its box, or -1 (a keyboard, a gamepad)
var _search_from := ""  # the game that was chosen as it opened, chosen again if it is stopped
var _letter := 0  # the letter of LETTERS a gamepad is on
var _star_art: ImageTexture  # the favourite's star, small
var _covers_left: Array[Dictionary] = []  # games whose covers are still to be loaded
var _cover_job := -1  # the cover being loaded on another thread, or -1
var _cover_game := {}  # the game it is for
var _cover_made := {}  # what that thread makes of it (_make_cover)
var _idle := 0.0  # seconds since the last press
var _rest_after := 300.0  # CONSOLE_IDLE, in seconds
var _resting := false  # the menu has gone dark, to spare the TV
var _tv_away := false  # the TV is not showing the console (tv_remote.py's console-tv-away)
var _rested_for_tv := false  # the menu is resting because of it
var _tv_looked := 0.0  # seconds since the last look for it
var _rest_moved := 0.0  # seconds since the resting logo last moved
var _rest_step := 0  # where on its path the resting logo is
var _saver: RefCounted  # the screen saver playing (savers.gd), while the menu rests with one
var _awake_sleep := 0  # the engine's sleep between frames while awake, in microseconds
var _menu_open := false
var _menu_rows: Array[Dictionary] = []  # the rows showing now, from MENU_ROWS
var _menu_row := 0
var _menu_top := 0  # the first row on the screen, when the list is longer than it
var _menu_looked := 0.0  # seconds since the menu last looked for a keyboard
var _keyboard := false  # whether one is plugged in
var _ssh := ""  # "on", "off", or "" where there is no SSH server to ask about
var _ssh_wait := 0.0  # seconds left to wait for the SSH server to do as it was told
var _zone_tried := false  # whether this menu has tried to set the time zone
var _have := {}  # each way of playing -> whether the console has it now
var _have_looked := 0.0  # seconds since it last looked
var _input_art := {}  # each way of playing -> its picture
var _using := KEYS  # what the hints are worded for: the last thing pressed
var _remote: RefCounted  # phones as the remote (remote.gd)
var _guide: RefCounted  # the controller guide (guide.gd), while it is showing
var _wifi: RefCounted  # the Wi-Fi screen (wifi.gd), while it is showing
var _about: RefCounted  # the About screen (about.gd), while it is showing
var _update: RefCounted  # the Update screen (update.gd), while it is showing
var _update_wanted := false  # this start's look for a newer version is still to do, or to ask about
var _update_look: RefCounted  # that look (update.gd), with nothing of it on the screen
var _update_looks := 0  # looks begun
var _update_wait := 0.0  # seconds until the next
var _usb: RefCounted  # the USB screen (usb.gd), while it is showing
var _camera: RefCounted  # the Camera screen (camera.gd), while it is showing
var _children: RefCounted  # the question of whether children use the console (children.gd), while it shows
var _fetch: RefCounted  # what an entry needs fetched before it starts (fetch.gd), while that is asked or done
var _fetch_open := false  # its screen shows. A fetch goes on with the screen put away
var _row_chosen := {}  # the game last chosen in each row of the list: false the games, true the streaming services
var _usb_look: RefCounted  # a look at a stick just plugged in, before its screen shows
var _usb_disks := PackedStringArray()  # the USB disks there were at the last look
var _usb_any := false  # a stick with games is in, or games from sticks are installed
var _pad_setup: RefCounted  # setting up an unknown pad's buttons (padsetup.gd), in the guide
var _licences := PackedStringArray()  # the Licences screen's lines, while it shows
var _licence_top := 0  # the first line on the screen
var _sound_settings := {}  # sound.json: {"output", "blips"} (session.py)
var _sound_open := false  # the Sound screen shows
var _make_open := false  # the Make a game screen shows, or the Send from a computer one
var _make_page := "make"  # which of the two: "make" or "computer"
var _computers := Computers.new()  # what the receiver for games sent from a computer says
var _computer_said := ""  # the line it last put across the top
var _computer_progress := false  # that line says how far a thing is, and goes when the thing is done
var _sound_row := 0  # 0 the output, 1 the blips, 2 the test sound
var _blips := false  # the menu makes its sounds (they are on, and there is a sound driver)
var _bluetooth: RefCounted  # the Bluetooth screen (bluetooth.gd), while it shows
var _theme: RefCounted  # the Theme screen (theme.gd), while it shows
var _colours := {}  # the theme's ten colours drawn with now (theme.gd's resolve())
var _card: Control  # the Theme screen's copy of the games list, cut to its frame
var _card_view: SubViewport  # the shelf in that copy: a second one, standing still
var _card_shelf: Node3D
var _card_made := ""  # the colours that one was last made in
var _screen := {}  # screen.json: {"mode", "margin", "saver", "list", "trying", "was"} (session.py)
var _screen_open := false  # the Screen screen is showing
var _screen_row := 0  # 0 the size, 1 the margin, 2 the screen saver, 3 the games list
var _screen_size := ""  # the size chosen on that screen, not yet tried
var _keep_left := -1.0  # seconds left to keep a new size, while asking
var _reset_step := 0  # the Factory reset screen: 0 not showing, 1 asked once, 2 asked to hold
var _held_since := -1.0  # when OK went down on that screen's second step, in seconds
var _press_pad := -1  # the phone the press being handled came from, or -1 (keys, a pad)
var _phone_code := ""  # the code the TV shows while a phone is asked for it
var _code_pad := -1  # that phone
var _code_row := {}  # the row it chose, done once the code is right
var _code_wrong := {}  # token -> wrong codes in a row
var _code_locked := {}  # token -> when, in seconds, it may try again
var _power_check: RefCounted  # about.gd asked once as the menu opens, for its notice
var _lock_art: Array[ImageTexture] = []  # the padlock, in bone and in charcoal
var _codes := {}  # the QR codes drawn now, by where ("guide", "list"): {"of", "art"} (_code_for)
var _code_grids := {}  # the squares of the last few texts made into codes
var _code_job := -1  # a text's squares being worked out on another thread, or -1
var _code_job_text := ""
var _code_job_made: Array = []  # what that thread makes of it: one item, the squares
## The setup hotspot (TASK-11): with no network for this long, the menu asks wifi.py
## (setup), which joins a saved network in reach or raises the console's own. The wait
## is short, so that a new console has the code for a phone up as its guide opens (the
## opening plays meanwhile): its first owner was shown "plug a cable in" for the twenty
## seconds this used to be, and took the cable for the only way (4 Dec 2026). wifi.py
## answers with nothing raised while a cable or a saved network is coming up, and the
## menu then asks again every HOTSPOT_AGAIN seconds. CONSOLE_HOTSPOT_AFTER changes the
## first wait.
const HOTSPOT_AFTER := 3.0
const HOTSPOT_AGAIN := 10.0
## With the Wi-Fi screen open the network is that screen's, but not for ever: a console
## with no network, and nobody pressing anything for this long, is out of every phone's
## reach, and its own Wi-Fi is the only way back to it.
const HOTSPOT_AFTER_WIFI := 60.0
var _hotspot_after := HOTSPOT_AFTER
var _hotspot_after_wifi := HOTSPOT_AFTER_WIFI  # CONSOLE_HOTSPOT_AFTER_WIFI changes it
var _hotspot_wait := HOTSPOT_AFTER  # the wait before the next ask
var _offline := 0.0  # seconds the console has had no address
var _hotspot_job := ""  # "setup", "hotspot-down" or "rejoin", while wifi.py runs it
var _hotspot_pid := -1
var _hotspot_out := ""
var _hotspot_asked := false  # asked whether the console's own Wi-Fi is up already
## With its own Wi-Fi up, the radio cannot look for networks, so NetworkManager never
## joins a saved one by itself: a router that starts after the console would leave it
## there for good (wizardbox sat five hours so on 3 Dec 2026). So the menu asks for a
## look now and then (wifi.py rejoin), which takes the hotspot down for about seven
## seconds and brings the same one back if it joins nothing. The first comes a minute
## after the hotspot, and each wait is twice the last, up to ten minutes. None while a
## phone is on the hotspot or the Wi-Fi screen is open: someone is setting it up.
## CONSOLE_REJOIN_AFTER changes the first wait.
const REJOIN_AFTER := 60.0
const REJOIN_LONGEST := 600.0
var _rejoin_after := REJOIN_AFTER
var _rejoin_every := REJOIN_AFTER  # the wait before the next look
var _rejoin_wait := -1.0  # seconds to the next look; negative, none is coming
var _guide_for_hotspot := false  # the guide is open because the hotspot went up, and untouched
var _wifi_from_guide := false  # the Wi-Fi screen was opened from the guide's third step
var _client_looked := 0.0  # seconds since the last look for a phone on the console's own Wi-Fi
var _code_new_at := -100.0  # when the guide's code changed to its second (seconds since start)
var _pad_art: ImageTexture
var _icon_art: ImageTexture
var _blink := false
var _blink_time := 0.0
var _intro := -1.0  # seconds into the intro, -1 once it is over
var _opening: Control  # the opening run, while the intro shows it
var _logo_at := 0.0  # when, in the intro, the icon is in place
var _sound: Node  # the intro's sounds (intro_sound.gd)
var _leaving := -1.0
var _choice := {}
var _notice := ""
var _next_path := ""
var _stick := 0
var _stick_wait := 0.0
var _console_name := ""
var _drawn := false
var _ready_at := 0.0

var _big: FontFile
var _small: FontFile
var _icon: Texture2D
var _canvas: Control


func _ready() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_HIDDEN

	var select := ""
	var guide_wanted := not Guide.seen()
	var setup_wanted := true  # the first start's questions, if they are still to ask
	var children_wanted := false
	var wifi_wanted := false
	var about_wanted := false
	var make_wanted := false
	var theme_wanted := false
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--next="):
			_next_path = arg.trim_prefix("--next=")
		elif arg.begins_with("--select="):
			select = arg.trim_prefix("--select=")
		elif arg.begins_with("--notice="):
			_notice = arg.trim_prefix("--notice=")
		elif arg == "--intro":
			_intro = 0.0
		elif arg == "--guide":
			guide_wanted = true
		elif arg == "--no-guide":
			guide_wanted = false
			setup_wanted = false
		elif arg == "--children":
			children_wanted = true
		elif arg == "--wifi":
			wifi_wanted = true
		elif arg == "--about":
			about_wanted = true
		elif arg == "--make":
			make_wanted = true
		elif arg == "--theme":
			theme_wanted = true
		elif arg == "--update":
			_update = Update.new()
		elif arg == "--look-for-update":
			_update_wanted = true
		elif arg == "--keep-screen":
			_keep_left = KEEP_FOR

	_big = _load_font("res://fonts/Jersey25-Regular.ttf")
	_small = _load_font("res://fonts/Jersey10-Regular.ttf")
	_console_name = OS.get_environment("CONSOLE_NAME")
	if _console_name.is_empty():
		_console_name = NAME
	_version = read_version()
	_use_colours(Colours.kept())  # before the covers, whose backdrops are made in them

	var icon := Image.load_from_file(ProjectSettings.globalize_path("res://art/icon.png"))
	if icon != null:
		icon.resize(int(ICON_SIZE.x * U), int(ICON_SIZE.y * U), Image.INTERPOLATE_NEAREST)
		_icon = ImageTexture.create_from_image(icon)

	_screen = read_screen()
	_sound_settings = read_sound()
	var silent := "Dummy" in OS.get_cmdline_args()
	_blips = _sound_settings.blips and not silent
	var sound_wanted := "--sound" in OS.get_cmdline_user_args()
	if OS.has_environment("CONSOLE_IDLE"):
		_rest_after = maxf(float(OS.get_environment("CONSOLE_IDLE")), 1.0)
	if OS.has_environment("CONSOLE_HOTSPOT_AFTER"):
		_hotspot_after = maxf(float(OS.get_environment("CONSOLE_HOTSPOT_AFTER")), 1.0)
		_hotspot_wait = _hotspot_after
	if OS.has_environment("CONSOLE_HOTSPOT_AFTER_WIFI"):
		_hotspot_after_wifi = maxf(float(OS.get_environment("CONSOLE_HOTSPOT_AFTER_WIFI")), 1.0)
	if OS.has_environment("CONSOLE_REJOIN_AFTER"):
		_rejoin_after = maxf(float(OS.get_environment("CONSOLE_REJOIN_AFTER")), 1.0)
	_load_pad_layouts()
	_look_for_inputs()
	_library = Library.new()
	_load_games()
	for i in _games.size():
		if _games[i].id == select:
			_selected = i
			# Back from a streaming service, the menu opens on its row.
			_library.streaming = _games[i].streaming

	# The row of cartridges or the shop, in 3D under everything drawn here. It shows
	# only while the games list does (_process), and nothing is drawn in 3D the rest of
	# the time.
	_shelf = _new_shelf()
	_shelf.visible = false
	add_child(_shelf)
	get_viewport().disable_3d = true
	_shelf.set_colours(_colours)
	_stock_shelf()

	if _intro >= 0.0 and Opening.available():
		_opening = Opening.new()
		_opening.set_anchors_preset(Control.PRESET_FULL_RECT)
		add_child(_opening)
		_logo_at = Opening.END
		# Low-processor mode sleeps between frames, which would hold the run under 60.
		OS.low_processor_usage_mode = false

	if _intro >= 0.0:
		_sound = IntroSound.new()
		add_child(_sound)
		_sound.set_cues(_intro_cues())

	_canvas = Control.new()
	_canvas.set_anchors_preset(Control.PRESET_FULL_RECT)
	_canvas.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	_canvas.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_canvas.draw.connect(_draw_screen)
	add_child(_canvas)
	# The Theme screen's copy of the games list: the menu's own drawing at a third of
	# its size, so a grid square is one pixel and the letters stay sharp.
	_card = Control.new()
	_card.clip_contents = true
	_card.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS
	_card.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_card.visible = false
	_card.draw.connect(_draw_card)
	_canvas.add_child(_card)
	_canvas.resized.connect(_place_card)

	_remote = Remote.new()
	_remote.console_name = _console_name
	_remote.set_theme(Colours.hex(_colours))
	_remote.pressed.connect(
		func(what: String, pad: int) -> void:
			_use(PHONE)
			_press_pad = pad
			_press(what)
			_press_pad = -1
	)
	_remote.changed.connect(
		func() -> void:
			if _code_pad >= 0 and not _remote.connected(_code_pad):
				_end_code()
			if _search_pad >= 0 and not _remote.connected(_search_pad):
				_search_answer("", false)  # the phone typing has gone: what it found stays
			_use(_plugged_in())
			if _wifi != null:
				_wifi.hint_region(_remote.region())
			_set_zone_once()
			_tell_phones()
			_canvas.queue_redraw()
	)
	_remote.released.connect(func(what: String) -> void: _release(what))
	_remote.typed.connect(
		func(text: String, pad: int) -> void:
			if pad == _search_pad and _searching:
				_use(PHONE)
				_idle = 0.0
				_search_for(text)
				_tell_phones()
				_canvas.queue_redraw()
	)
	_remote.answered.connect(
		func(text: String, cancelled: bool) -> void:
			if _code_pad >= 0:
				_code_answer(text, cancelled)
			elif _search_pad >= 0:
				_search_answer(text, cancelled)
			elif _wifi != null:
				_use(PHONE)
				_wifi.answer(text, cancelled)
				_wifi_changed()
	)
	_using = _plugged_in()
	Input.joy_connection_changed.connect(
		func(device: int, connected: bool) -> void:
			if _guide != null and not connected:
				_guide.pad_gone(device)
			_use(_plugged_in())
			_canvas.queue_redraw()
	)
	RenderingServer.set_default_clear_color(FIELD)
	if guide_wanted:
		_open_guide(true)  # and the question about children after it (_close_guide)
	elif children_wanted:
		_open_children(not ForChildren.asked())
	elif wifi_wanted:
		_open_wifi()
	elif about_wanted:
		_open_about()
	elif make_wanted:
		_open_make()
	elif theme_wanted:
		_open_theme()
	elif setup_wanted and not ForChildren.asked():
		# A console that had no such question before it was updated is asked at its
		# first start since, rather than finding YouTube gone with nothing said.
		_open_children(true)
	_power_check = About.new(false)
	if (_blips or sound_wanted) and _sound == null:
		_sound = IntroSound.new()
		add_child(_sound)
	if sound_wanted:
		_sound_open = true
		_sound_row = 2
		_sound.play.call_deferred("menu", -6.0)  # the test sound, on the output just chosen
	_usb_disks = _usb_disks_now()
	# A stick already in when the menu opens is only looked at for the system menu's row;
	# one plugged in while it shows opens the screen. CONSOLE_USB_FAKE opens it at once.
	_usb_look = Usb.new()
	if OS.has_environment("CONSOLE_USB_FAKE"):
		_usb_look.set_meta("show", true)
	_tell_phones()
	_ready_at = Time.get_ticks_msec() / 1000.0


func _load_font(path: String) -> FontFile:
	var font := FontFile.new()
	font.load_dynamic_font(path)
	font.antialiasing = TextServer.FONT_ANTIALIASING_NONE
	font.hinting = TextServer.HINTING_NONE
	font.subpixel_positioning = TextServer.SUBPIXEL_POSITIONING_DISABLED
	return font


## The console software's version: the one line of the VERSION file beside this
## project's folder (~/console/VERSION on the Pi). "" if it is not there.
static func read_version() -> String:
	var folder := ProjectSettings.globalize_path("res://").rstrip("/").get_base_dir()
	return FileAccess.get_file_as_string(folder.path_join("VERSION")).strip_edges()


## What is wrong with a game.json's "input", in words short enough for the tile's one
## line under the file's name. "" when it is a list of INPUTS.
static func _wrong_input(value: Variant) -> String:
	if not value is Array:
		return "\"input\" must be a list of phones, pad, mouse, keyboard or hands."
	for item: Variant in value:
		if not item is String or not item in INPUTS:
			return "\"input\" has %s, not phones, pad, mouse, keyboard or hands." % JSON.stringify(item)
	return ""


## One game per folder that holds a game.json, and after them the streaming services
## the console carries, a folder each (streaming_dir). A folder of the same name in the
## games folder takes a carried one's place.
func _load_games() -> void:
	_games_dir = OS.get_environment("GAMES_DIR")
	if _games_dir.is_empty():
		_games_dir = OS.get_environment("HOME").path_join("games")

	var seen := {}
	for folder in DirAccess.get_directories_at(_games_dir):
		if _load_game(folder, _games_dir.path_join(folder), false):
			seen[folder] = true
	var carried := streaming_dir()
	if DirAccess.dir_exists_absolute(carried):
		for folder in DirAccess.get_directories_at(carried):
			if not seen.has(folder):
				_load_game(folder, carried.path_join(folder), true)

	# session.py notes each start in played.json.
	_played = _read_played()
	_sort_games()
	_selected = 0
	for game in _games:
		if game.has("cover_path"):
			_covers_left.append(game)
		else:
			game.cover = _blank_cover(game)


## Where the console's own streaming services are: ../streaming, a folder each, as a
## game's is. CONSOLE_STREAMING_DIR names another folder, or none (""), for tests and
## pictures.
static func streaming_dir() -> String:
	if OS.has_environment("CONSOLE_STREAMING_DIR"):
		return OS.get_environment("CONSOLE_STREAMING_DIR")
	return ProjectSettings.globalize_path("res://").path_join("../streaming").simplify_path()


## The game in one folder, added to the list. False if the folder holds no game.json. A
## broken game.json still gets a tile, so whoever added the game can see what is wrong
## with it. `service`: it is one of the console's own streaming services.
func _load_game(folder: String, dir: String, service: bool) -> bool:
	var file := dir.path_join("game.json")
	if not FileAccess.file_exists(file):
		return false
	var game := {
		"id": folder, "dir": dir, "title": folder, "description": "", "info": "",
		"command": "", "problem": "", "cover": null,
		# One of the console's own apps (the Apps button lists only these).
		"app": folder == STORE_ID,
		# A streaming service: in the list's other row, on a video tape.
		"streaming": service,
		# How it is played, as its game.json says. null when it does not say.
		"input": null,
		"keys": null,  # the phone gamepad's buttons as keys, for a keyboard game
		# Get Games installed it, and has a page for it there (library.gd's from_store).
		"store": false,
		# A program it cannot start without, and how that is fetched (fetch.gd), or {}.
		"needs": {},
		"wanted": false,  # that program is not on the console yet
		# false: not for children, and not listed on a console set for them (library.gd).
		"children": true,
	}
	var cover := "cover.png"
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(file))
	if data is Dictionary:
		game.title = str(data.get("title", folder))
		game.description = str(data.get("description", ""))
		game.info = str(data.get("info", ""))
		game.command = str(data.get("command", ""))
		game.app = game.app or data.get("app") == true
		game.streaming = service or data.get("streaming") == true
		game.children = not (data.get("children") is bool and not data.children)
		if data.get("keys") is Dictionary:
			game.keys = data["keys"]
		game.store = Library.from_store(folder, data.get("store"))
		game.needs = Fetch.read(data.get("needs"))
		game.wanted = Fetch.wanted(game)
		cover = str(data.get("cover", cover))
		if game.command.is_empty():
			game.problem = "%s has no \"command\", so there is nothing to start." % file
		elif data.has("input"):
			var wrong := _wrong_input(data["input"])
			if wrong.is_empty():
				game.input = data["input"]
			else:
				game.problem = "%s: %s" % [file, wrong]
	else:
		game.problem = "%s is not valid JSON." % file
	if FileAccess.file_exists(dir.path_join(cover)):
		game.cover_path = dir.path_join(cover)
	_games.append(game)
	return true


## The games, then the streaming services. In each, favourites first, then the one
## played last, then those never played in title order; Get Games is last of the games
## that are no favourite (library.gd's rule). The chosen game stays chosen.
func _sort_games() -> void:
	var chosen: String = _games[_selected].id if _selected < _games.size() else ""
	_games.sort_custom(
		func(a: Dictionary, b: Dictionary) -> bool: return _library.before(a, b, _played, STORE_ID))
	for i in _games.size():
		if _games[i].id == chosen:
			_selected = i
	_write_order()

## When each game was last started, by id, from the file session.py keeps beside the
## guide's. Empty if there is none.
static func _read_played() -> Dictionary:
	var path := Guide.seen_file().get_base_dir().path_join("played.json")
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(path)) if FileAccess.file_exists(path) else null
	return data if data is Dictionary else {}


## The two rows as the menu has them, a file each, for scripts that count presses
## (dev/order.py): the games, and the streaming services.
func _write_order() -> void:
	var folder := OS.get_environment("XDG_RUNTIME_DIR")
	if folder.is_empty():
		return
	for row: Array in [[ORDER_FILE, false], [STREAMING_ORDER_FILE, true]]:
		var lines := PackedStringArray()
		for game in _games:
			if game.streaming == row[1] and not (_library.children and game.children == false):
				lines.append(game.id)
		var path := folder.path_join(row[0])
		var file := FileAccess.open(path + ".part", FileAccess.WRITE)
		if file == null:
			return
		file.store_string("\n".join(lines) + ("\n" if not lines.is_empty() else ""))
		file.close()
		DirAccess.rename_absolute(path + ".part", path)


## The shelf as the menu opens: a cartridge for every game, the games listed now in
## their places. The chosen game's cover is loaded at once and the rest behind the menu
## (_load_some_covers), so thirty games open as soon as five.
func _stock_shelf() -> void:
	_shown = _library.shown(_games)
	if not _shown.is_empty() and not _selected in _shown:
		_selected = _shown[0]
	if not _games.is_empty():
		_load_cover(_games[_selected])
	_fill(_shelf)


## Gives a shelf every game, the covers loaded so far, and the games listed now, all
## in their places at once.
func _fill(shelf: Node3D) -> void:
	var stock := []
	for game in _games:
		stock.append({"id": game.id, "design": _library.design_of(game.id, game.streaming),
			"favourite": _library.is_favourite(game.id), "dim": not _needs(game).is_empty()})
	shelf.set_games(stock)
	for game in _games:
		if game.cover != null:
			shelf.set_cover(game.id, game.cover, game.get("shades", PackedFloat32Array()))
	shelf.set_order(_shown_ids(), "" if _shown.is_empty() else str(_games[_selected].id))
	shelf.settle()


func _shown_ids() -> Array[String]:
	var ids: Array[String] = []
	for place in _shown:
		ids.append(_games[place].id)
	return ids


## Puts on the shelf the games that are listed now: all of them, or those the Apps
## button and the search leave (library.gd). The chosen game stays chosen if it is
## still listed, else the first that is.
func _restock() -> void:
	_shown = _library.shown(_games)
	if not _shown.is_empty() and not _selected in _shown:
		_selected = _shown[0]
	_shelf.set_order(_shown_ids(), "" if _shown.is_empty() else str(_games[_selected].id))


## How big a cover is kept, in pixels a side: about what the chosen cartridge's label
## covers of a 1080p screen, and less with many games, so a hundred covers do not take
## a hundred big pictures of graphics memory.
func _cover_side() -> int:
	if _games.size() <= 16:
		return 448
	return 352 if _games.size() <= 40 else 256


## Loads a game's cover now: the chosen game's, as the menu opens.
func _load_cover(game: Dictionary) -> void:
	if not game in _covers_left:
		return
	_covers_left.erase(game)
	_take_cover(game, _make_cover(game.cover_path, _cover_side()))


## Loads the other covers one at a time on another thread, the nearest to the chosen
## game first. Reading and shrinking a picture takes this Pi tens of milliseconds, which
## the row would show as a stutter: only handing it to the graphics card is done here.
func _load_some_covers() -> void:
	if _cover_job >= 0:
		if not WorkerThreadPool.is_task_completed(_cover_job):
			return
		WorkerThreadPool.wait_for_task_completion(_cover_job)
		_cover_job = -1
		_take_cover(_cover_game, _cover_made)
		if _covers_left.is_empty():
			print("[menu] %d covers loaded by %.1f s" % [_games.size(), Time.get_ticks_msec() / 1000.0])
	if _covers_left.is_empty():
		return
	var next: Dictionary = _covers_left[0]
	var best := INF
	for game in _covers_left:
		var away := absf(_games.find(game) - _selected)
		if away < best:
			best = away
			next = game
	_covers_left.erase(next)
	_cover_game = next
	_cover_made = {}
	var made := _cover_made
	var path: String = next.cover_path
	var side := _cover_side()
	_cover_job = WorkerThreadPool.add_task(func() -> void: made.merge(_make_cover(path, side)))


## A cover, cut to its middle square and shrunk to `side`, and how bright it is in 64 x
## 36 places (the shelf tints the squares behind the row by it). Empty if the file is
## no picture. It touches nothing of the menu's, so it can run on another thread.
static func _make_cover(path: String, side: int) -> Dictionary:
	var image := Image.load_from_file(path)
	if image == null or image.is_empty():
		return {}
	image.convert(Image.FORMAT_RGBA8)
	var least := mini(image.get_width(), image.get_height())
	image = image.get_region(Rect2i(
		(image.get_width() - least) / 2, (image.get_height() - least) / 2, least, least))
	image.resize(side, side, Image.INTERPOLATE_LANCZOS)
	# The middle 16:9 strip, as the screen is shaped.
	var strip := image.get_region(Rect2i(0, side * 7 / 32, side, side * 9 / 16))
	strip.resize(64, 36, Image.INTERPOLATE_LANCZOS)
	var shades := PackedFloat32Array()
	shades.resize(64 * 36)
	for y in 36:
		for x in 64:
			shades[y * 64 + x] = strip.get_pixel(x, y).get_luminance()
	image.generate_mipmaps()
	return {"image": image, "shades": shades}


## Gives a game the cover made for it, or a plain label if its file was no picture.
func _take_cover(game: Dictionary, made: Dictionary) -> void:
	if made.is_empty():
		game.erase("cover_path")
		game.cover = _blank_cover(game)
	else:
		game.cover = ImageTexture.create_from_image(made.image)
		game.shades = made.shades
	var shades: PackedFloat32Array = game.get("shades", PackedFloat32Array())
	if _shelf != null:
		_shelf.set_cover(game.id, game.cover, shades)
	if _card_shelf != null:  # the Theme screen's copy is drawn again with it
		_card_shelf.set_cover(game.id, game.cover, shades)
		_card_view.render_target_update_mode = SubViewport.UPDATE_ONCE
		_card.queue_redraw()


## The label of a game with no cover: its initial, big, on the accent. The letter is
## taken from the font's own sheet of letters, each of its squares made four.
func _blank_cover(game: Dictionary) -> ImageTexture:
	const SIDE := 256
	var image := Image.create(SIDE, SIDE, false, Image.FORMAT_RGBA8)
	image.fill(BEZEL)
	var letter := str(game.title).left(1).to_upper()
	var server := TextServerManager.get_primary_interface()
	var rids := _big.get_rids()
	if not letter.is_empty() and not rids.is_empty():
		var size := Vector2i(BIG, 0)
		var glyph := server.font_get_glyph_index(rids[0], BIG, letter.unicode_at(0), 0)
		server.font_render_glyph(rids[0], size, glyph)
		var page := server.font_get_glyph_texture_idx(rids[0], size, glyph)
		var area := Rect2i(server.font_get_glyph_uv_rect(rids[0], size, glyph))
		if page >= 0 and area.has_area() and area.size.x * 2 <= SIDE and area.size.y * 2 <= SIDE:
			var cut := server.font_get_texture_image(rids[0], size, page).get_region(area)
			cut.convert(Image.FORMAT_RGBA8)
			cut.resize(cut.get_width() * 2, cut.get_height() * 2, Image.INTERPOLATE_NEAREST)
			var ink := Image.create(cut.get_width(), cut.get_height(), false, Image.FORMAT_RGBA8)
			ink.fill(SHELL)
			image.blit_rect_mask(ink, cut, Rect2i(Vector2i.ZERO, cut.get_size()),
				(Vector2i(SIDE, SIDE) - cut.get_size()) / 2)
	image.generate_mipmaps()
	return ImageTexture.create_from_image(image)


## Words the hints for a keyboard, a gamepad or a phone.
func _use(what: int) -> void:
	if _using != what:
		_using = what
		_canvas.queue_redraw()


## What to word the hints for before anything is pressed: what is plugged in. Last of
## all the TV's remote, where the TV answered the console (tv_remote.py leaves a mark).
func _plugged_in() -> int:
	if not Input.get_connected_joypads().is_empty():
		return PAD
	if _remote.phones() > 0:
		return PHONE
	var mark := OS.get_environment("XDG_RUNTIME_DIR").path_join("console-tv-remote")
	return REMOTE if FileAccess.file_exists(mark) else KEYS


func _button(what: String) -> String:
	return BUTTON_NAMES[_using][what]


## Gives the phones the words for what the TV shows now, and whether their Store key
## does anything.
func _tell_phones() -> void:
	# Once the menu is going, the phones have heard what is starting, or why it is
	# closing: words after that would take it off their screens.
	if _leaving >= 0.0:
		return
	_remote.store_key = _store_page_ready()
	if not _phone_code.is_empty():
		_remote.show("A phone is typing the code on the TV", "Back on the TV, or on that phone, stops it.")
	elif _keep_left >= 0.0:
		_remote.show("Keep this screen size?", "OK keeps it. Back, or nothing for %d seconds, goes back." % ceili(_keep_left))
	elif _resting:
		_remote.show(_console_name, "Resting. Any button wakes it.")
	elif _intro >= 0.0:
		_remote.show(_console_name, "OK skips the opening.")
	elif _pad_setup != null:
		_remote.show("Setting up a controller", _pad_setup.ask() + ". Back stops.")
	elif _sound_open:
		_remote.show("Sound", _sound_words()[_sound_row])
	elif _bluetooth != null:
		var words: Array = _bluetooth.phone_words()
		_remote.show(words[0], words[1])
	elif not _licences.is_empty():
		_remote.show("Licences", "Line %d of %d. Up and down read on, left and right a page." % [
			_licence_top + 1, _licences.size()])
	elif _guide != null:
		var words: Array = _guide.phone_words()
		_remote.show(words[0], words[1])
	elif _wifi != null:
		var words: Array = _wifi.phone_words()
		_remote.show(words[0], words[1])
	elif _about != null:
		var words: Array = _about.phone_words()
		_remote.show(words[0], words[1])
	elif _make_open and _make_page == "computer":
		_remote.show("Send from a computer", "On a computer on this network, open %s in a browser." % _computers.address(_remote.address()))
	elif _make_open:
		_remote.show("Make a game", "", MAKE_ADDRESS)  # the page's link, under the heading
	elif _update != null:
		var words: Array = _update.words()
		_remote.show(words[0], words[1])
	elif _usb != null:
		var words: Array = _usb.phone_words()
		_remote.show(words[0], words[1])
	elif _camera != null:
		var words: Array = _camera.phone_words()
		_remote.show(words[0], words[1])
	elif _children != null:
		var words: Array = _children.phone_words()
		_remote.show(words[0], words[1])
	elif _fetch_open:
		var words: Array = _fetch.phone_words()
		_remote.show(words[0], words[1])
	elif _theme != null:
		var words: Array = _theme.phone_words()
		_remote.show(words[0], words[1])
	elif _reset_step == 1:
		_remote.show("Erase this console?", "OK goes on. Back keeps everything.")
	elif _reset_step == 2:
		_remote.show("Erase this console?", "Hold OK for three seconds to erase it all. Back keeps everything.")
	elif _screen_open:
		_remote.show("Screen", ["Size: %s" % SCREEN_NAMES[_screen_size], "Margin: %d%%" % _screen.margin,
			"Screen saver: %s. OK shows it." % SAVER_NAMES[_screen.saver],
			"Games list: %s" % LIST_NAMES[_screen.list]][_screen_row])
	elif _menu_open:
		_remote.show("Menu", _row_words(_menu_rows[_menu_row]))
	elif _games.is_empty() or (_shown.is_empty() and not _library.narrowed() and not _searching):
		_remote.show("No games yet", "")
	elif _searching:
		_remote.show("Search: " + _library.query, _found_words())
	elif _shown.is_empty():
		var words := _none_words()
		_remote.show(words[0], words[1])
	elif not _games[_selected].problem.is_empty():
		_remote.show(_games[_selected].title, "This game cannot start.")
	elif not _needs(_games[_selected]).is_empty():
		_remote.show(_games[_selected].title, _needs(_games[_selected]) + ". OK starts it anyway.")
	elif not _notice.is_empty():  # what the TV says across its top, the phones say too
		_remote.show(_games[_selected].title, _notice)
	elif _games[_selected].wanted:
		_remote.show(_games[_selected].title, "It needs %s first. OK says more." % _what_wanted(_games[_selected]))
	elif _library.narrowed():
		_remote.show(_games[_selected].title, _found_words() + (" Back shows the games."
			if _library.streaming and _library.query.strip_edges().is_empty() else " Back lists every game."))
	else:  # what a phone's own keys have set, as it cannot be read off them
		var id: String = _games[_selected].id
		_remote.show(_games[_selected].title, "%s%s. OK plays it." % [
			"Favourite. " if _library.is_favourite(id) else "", _design_words(id)])


## Every letter of both sizes, rendered before a screen of words asks for them all in
## one frame (CLAUDE.md: "Render the letters before drawing them").
func _warm_letters() -> void:
	var server := TextServerManager.get_primary_interface()
	for sized: Array in [[_big, BIG], [_small, SMALL]]:
		for rid: RID in sized[0].get_rids():
			server.font_render_range(rid, Vector2i(sized[1], 0), 32, 126)


func _open_guide(first_run: bool) -> void:
	_warm_letters()
	_guide = Guide.new(_remote)
	_guide.first_run = first_run
	_guide_for_hotspot = false


func _close_guide() -> void:
	Guide.mark_seen()
	_guide = null
	_guide_for_hotspot = false
	if not ForChildren.asked():  # a new console's last question
		_open_children(true)


## The question of whether children use the console. `asking`: it came up by itself.
func _open_children(asking: bool) -> void:
	_warm_letters()
	_children = ForChildren.new(asking)


## The answer is kept (children.gd): the list leaves out, or lists again, what is not
## for children.
func _close_children() -> void:
	_children = null
	var now := ForChildren.on()
	print("[menu] for children: %s" % ("yes" if now else "no"))
	if now != _library.children:
		_library.children = now
		_restock()
		_write_order()


func _open_wifi() -> void:
	_warm_letters()
	_wifi = Wifi.new(_remote.region())


func _open_about() -> void:
	_warm_letters()
	_about = About.new()


func _open_make(page := "make") -> void:
	_warm_letters()
	_make_page = page
	_make_open = true


func _close_wifi() -> void:
	_wifi = null
	_wifi_from_guide = false
	_remote.unask()


## After the Wi-Fi screen changed: the phones' box for a password, their words, the TV.
func _wifi_changed() -> void:
	if _wifi != null and not _wifi.own_failed.is_empty():
		# A join from the console's own Wi-Fi failed. That network went down for the try
		# and took its phones with it, so nobody is left to press anything here: the guide
		# instead, saying what went wrong over the code that joins the console's Wi-Fi
		# again. Its first owner was left on this screen with no way back (4 Dec 2026).
		var failed: Dictionary = _wifi.own_failed
		print("[menu] own Wi-Fi: a join from it failed (%s); %s" % [failed.why,
			"a new one is up" if not failed.raised.is_empty() else "it is back" if failed.up else "it would not come back"])
		_close_wifi()
		if not failed.raised.is_empty():
			_set_hotspot(failed.raised)
		elif failed.up:
			_remote.hotspot_client = false  # its phones went with it
		else:  # asked for anew, as at a start with no network
			_set_hotspot({})
			_hotspot_asked = false
			_hotspot_wait = _hotspot_after
		_offline = 0.0
		if failed.why == "address":  # the password was right, and is kept: worth a look later
			_rejoin_every = _rejoin_after
			_rejoin_wait = _rejoin_every
		_open_guide(not Guide.seen())
		_guide.failed = failed.words
		_tell_phones()
		_canvas.queue_redraw()
		return
	if _wifi != null and _wifi.hotspot_dropped:
		# Joined from the console's own network, which has gone with its phones: show the
		# code for the new one on the TV, where they can find it.
		var ssid: String = _wifi.connected
		_set_hotspot({})
		_close_wifi()
		_open_guide(not Guide.seen())
		_guide.joined = ssid
		_remote.unask()
		_tell_phones()
		_canvas.queue_redraw()
		return
	if _wifi != null and _wifi.asking():
		var words: Array = _wifi.ask_words()
		_remote.ask(words[0], words[1], words[2])
	else:
		_remote.unask()
	_tell_phones()
	_canvas.queue_redraw()


## A keyboard's keys while the Wi-Fi screen wants a password: letters, not choices.
func _type(event: InputEventKey) -> void:
	_use(KEYS)
	match event.keycode:
		KEY_ENTER, KEY_KP_ENTER:
			if not event.echo:
				_press("accept")
			return
		KEY_ESCAPE:
			if not event.echo:
				_press("back")
			return
		KEY_BACKSPACE:
			_wifi.erase()
		_:
			if event.unicode >= 32:
				_wifi.add_character(char(event.unicode))
	_wifi_changed()


# ---------------------------------------------------------------------------- input

func _unhandled_input(event: InputEvent) -> void:
	if _pad_setup != null and (event is InputEventJoypadButton or event is InputEventJoypadMotion) \
			and event.device == _pad_setup.device:
		if _pad_setup.take(event):
			_pad_setup_moved()
		return
	if _wifi != null and _wifi.typing() and event is InputEventKey and event.pressed:
		_type(event)
		return
	if _searching and _search_pad < 0 and event is InputEventKey and event.pressed and not _resting:
		_search_key(event)
		return
	var press := ""
	if event is InputEventKey and event.pressed:
		match event.keycode:
			KEY_LEFT, KEY_A:
				press = "left"
			KEY_RIGHT, KEY_D:
				press = "right"
			KEY_UP, KEY_W:
				press = "up"
			KEY_DOWN, KEY_S:
				press = "down"
			KEY_ENTER, KEY_KP_ENTER, KEY_SPACE:
				press = "" if event.echo else "accept"
			KEY_ESCAPE:
				press = "" if event.echo else "menu"
			KEY_BACKSPACE:
				press = "" if event.echo else "back"
			KEY_F:
				press = "" if event.echo else "fav"
			KEY_TAB:
				press = "" if event.echo else "apps"
			KEY_SLASH:
				press = "" if event.echo else "search"
			KEY_G:
				press = "" if event.echo else "store"
			KEY_V:
				press = "" if event.echo else "stream"
			# The TV's remote: tv_remote.py gives its Back and Play these keys, and its
			# OK Enter.
			KEY_BACK:
				press = "" if event.echo else "back"
			KEY_MEDIAPLAY:
				press = "" if event.echo else "menu"
		if event.keycode in [KEY_BACK, KEY_MEDIAPLAY]:
			_use(REMOTE)
		elif not press.is_empty() and not (_using == REMOTE and press in REMOTE_AND_KEYS):
			_use(KEYS)
	elif event is InputEventKey and not event.pressed and event.keycode in [KEY_ENTER, KEY_KP_ENTER, KEY_SPACE]:
		_release("accept")
	elif event is InputEventJoypadButton and not event.pressed and event.button_index == JOY_BUTTON_A:
		_release("accept")
	elif event is InputEventJoypadButton and event.pressed:
		_use(PAD)
		if _guide != null and _guide.pad_pressed(event.device):
			_canvas.queue_redraw()
			return
		# A pad with no layout cannot press the right button to set itself up: any of
		# its buttons does, on the guide's controller page.
		if _guide != null and _guide.page == Guide.PAD and not Input.is_joy_known(event.device):
			_pad_setup = PadSetup.new(event.device)
			_tell_phones()
			_canvas.queue_redraw()
			return
		match event.button_index:
			JOY_BUTTON_DPAD_LEFT:
				press = "left"
			JOY_BUTTON_DPAD_RIGHT:
				press = "right"
			JOY_BUTTON_DPAD_UP:
				press = "up"
			JOY_BUTTON_DPAD_DOWN:
				press = "down"
			JOY_BUTTON_A:
				press = "accept"
			JOY_BUTTON_B:
				press = "back"
			JOY_BUTTON_START:
				press = "menu"
			JOY_BUTTON_Y:
				press = "fav"
			JOY_BUTTON_X:
				press = "apps"
			JOY_BUTTON_BACK:
				press = "search"
			JOY_BUTTON_RIGHT_SHOULDER:
				press = "store"
			JOY_BUTTON_LEFT_SHOULDER:
				press = "stream"
	if not press.is_empty():
		_press(press)


func _press(what: String) -> void:
	if _leaving >= 0.0:
		return
	_idle = 0.0
	_guide_for_hotspot = false  # someone is here: the guide is theirs to close
	_update_good()
	if _resting:  # the first press only wakes the menu
		_wake()
		return
	if _blips and _intro < 0.0 and _sound != null:
		_sound.play({"accept": "ok", "back": "back", "menu": "back"}.get(what, "move"))
	if not _phone_code.is_empty():  # a phone is typing the TV's code: Back stops it
		if what in ["back", "menu"]:
			_end_code()
		_canvas.queue_redraw()
		return
	if not _computers.code.is_empty() and _intro < 0.0:  # a computer's code shows: Back puts it away
		if what in ["back", "menu"]:
			_computers.put_away()
		_canvas.queue_redraw()
		return
	if _keep_left >= 0.0:
		if what == "accept":
			_keep_screen()
		elif what in ["back", "menu"]:
			_screen_back()
		_tell_phones()
		_canvas.queue_redraw()
		return
	if _intro >= 0.0:
		_end_intro()  # any press skips the intro
		_sound.hush()
	elif _pad_setup != null:
		if what in ["back", "menu"]:  # from a phone or a keyboard: stop, keeping nothing
			_pad_setup = null
	elif _bluetooth != null:
		if _bluetooth.changes(what) and _press_pad >= 0 and not _remote.trusted(_press_pad):
			_ask_code(_press_pad, {"name": "Bluetooth controllers", "action": "bluetooth"})
		elif _bluetooth.press(what):
			_close_bluetooth()
	elif _sound_open:
		_sound_press(what)
	elif not _licences.is_empty():
		var page := LICENCE_SHOWN - 1
		match what:
			"up":
				_licence_top -= 1
			"down":
				_licence_top += 1
			"left":
				_licence_top -= page
			"right", "accept":
				_licence_top += page
			"back", "menu":
				_licences = PackedStringArray()
		_licence_top = clampi(_licence_top, 0, maxi(_licences.size() - LICENCE_SHOWN, 0))
	elif _guide != null:
		var unknown := _unknown_pad()
		if what == "accept" and _guide.page == Guide.PAD and unknown >= 0:
			_pad_setup = PadSetup.new(unknown)
		elif what == "accept" and _guide.accept_does() == "wifi":
			# A phone on the console's own Wi-Fi has the menu's page: the home network is
			# next. The guide is not over: it comes back with the last code once the
			# console has joined, or if this is backed out of.
			_guide = null
			_open_wifi()
			_wifi_from_guide = true
			_wifi_changed()
		elif _guide.press(what):
			_close_guide()
	elif _wifi != null:
		_offline = 0.0  # someone is here
		if _wifi.press(what):
			var to_guide: bool = _wifi_from_guide and not _remote.hotspot.is_empty()
			_close_wifi()
			if to_guide:
				_open_guide(not Guide.seen())
		_wifi_changed()
	elif _about != null:
		if what in ["accept", "back", "menu"]:
			_about = null
	elif _make_open:
		if what in ["accept", "back", "menu"]:
			_make_open = false
	elif _update != null:
		# The system menu asks a phone for the TV's code before this screen opens. Shown
		# unasked, it asks before it fetches.
		if what == "accept" and _update.state == Update.READY and _press_pad >= 0 \
				and not _remote.trusted(_press_pad):
			_ask_code(_press_pad, {"name": "Update", "action": "fetch-update"})
		elif _update.press(what):
			_update = null
	elif _camera != null:
		if _camera.press(what):
			_camera = null
	elif _children != null:
		if _children.press(what):
			_close_children()
	elif _theme != null:
		var closing: bool = _theme.press(what)
		if _theme.changed:
			_theme.changed = false
			_set_colours(_theme.applied())
		if closing:
			_close_theme()
	elif _usb != null:
		# Installing or removing changes the console: a phone shows the TV's code first.
		if _usb.changes(what) and _press_pad >= 0 and not _remote.trusted(_press_pad):
			_ask_code(_press_pad, {"name": "USB stick", "action": "usb"})
		elif _usb.press(what):
			_usb = null
	elif _fetch_open:
		# Fetching a program changes the console: a phone shows the TV's code first.
		if _fetch.changes(what) and _press_pad >= 0 and not _remote.trusted(_press_pad):
			_ask_code(_press_pad, {"name": "Fetching %s" % _fetch.what(), "action": "fetch"})
		else:
			_fetch_press(what)
	elif _reset_step > 0:
		_reset_press(what)
	elif _screen_open:
		_screen_press(what)
	elif _menu_open:
		match what:
			"up":
				_move_row(-1)
			"down":
				_move_row(1)
			"accept":
				_choose_row(_menu_rows[_menu_row])
			"back", "menu":
				_menu_open = false
	elif _searching:
		_search_press(what)
	else:
		match what:
			"left":
				_step(-1)
			"right":
				_step(1)
			"up":
				_change_design(-1)
			"down":
				_change_design(1)
			"fav":
				_toggle_favourite()
			"apps":
				var only: bool = not _library.apps_only
				if _library.streaming:
					_show_row(false)  # the apps are among the games
				_library.apps_only = only
				_notice = ""
				_restock()
			"search":
				_open_search()
			"store":
				_open_store_page()
			"stream":
				_show_row(not _library.streaming)
			"back":
				_list_all()
			"accept":
				if not _shown.is_empty() and _games[_selected].problem.is_empty():
					var game := _games[_selected]
					game.wanted = Fetch.wanted(game)
					var fetching: bool = _fetch != null and _fetch.busy()
					if fetching and _fetch.game.id != game.id and not game.wanted:
						# Nothing starts beside a fetch: the menu would leave it to
						# run with nobody to say how it ended.
						_notice = "%s starts once %s is fetched for %s." % [game.title, _fetch.what(), _fetch.game.title]
						_tell_phones()
					elif game.wanted or fetching:
						_open_fetch(game)
					else:
						_play(game)
			"menu":
				_open_menu()
	_tell_phones()
	_canvas.queue_redraw()


## A phone that is not trusted chose a row that changes the console: the TV shows a
## code, and only that phone is asked to type it. Right, and the phone is trusted from
## then on (remote.gd keeps it), and the row is done.
func _ask_code(pad: int, row: Dictionary) -> void:
	var token: String = _remote.token_of(pad)
	var now := Time.get_ticks_msec() / 1000.0
	if token.is_empty():
		_notice = "This phone's browser keeps no settings, so it cannot be trusted. Use a keyboard or gamepad."
		_menu_open = false
		return
	if float(_code_locked.get(token, 0.0)) > now:
		_notice = "Too many wrong codes from that phone. It can try again in %d seconds." % ceili(_code_locked[token] - now)
		_menu_open = false
		return
	_phone_code = "%04d" % randi_range(0, 9999)
	if OS.has_environment("CONSOLE_PHONE_CODE"):  # the same code each time, for tests
		_phone_code = OS.get_environment("CONSOLE_PHONE_CODE")
	_code_pad = pad
	_code_row = row
	_remote.ask("Type the code on the TV", "Once, and this phone may change the console.", false, pad, "OK", true)
	print("[menu] a phone was asked for the TV's code, for %s" % row.name)


func _code_answer(text: String, cancelled: bool) -> void:
	var token: String = _remote.token_of(_code_pad)
	if cancelled:
		_end_code()
	elif text.strip_edges() == _phone_code:
		_code_wrong.erase(token)
		_remote.trust(_code_pad)
		print("[menu] a phone typed the right code, and is trusted")
		var row := _code_row
		var pad := _code_pad
		_end_code()
		_press_pad = pad
		_choose_row(row)
		_press_pad = -1
	else:
		var wrong := int(_code_wrong.get(token, 0)) + 1
		_code_wrong[token] = wrong
		if wrong >= CODE_TRIES:
			_code_wrong.erase(token)
			_code_locked[token] = Time.get_ticks_msec() / 1000.0 + CODE_WAIT
			_end_code()
			_notice = "Too many wrong codes from that phone. It can try again in a minute."
		else:
			_remote.ask("Wrong code. Type the one on the TV",
				"%d tries left." % (CODE_TRIES - wrong), true, _code_pad, "OK", true)
	_tell_phones()
	_canvas.queue_redraw()


func _end_code() -> void:
	_phone_code = ""
	_code_pad = -1
	_code_row = {}
	_remote.unask()
	_tell_phones()
	_canvas.queue_redraw()


func _draw_code(bleed: Rect2) -> void:
	_canvas.draw_rect(bleed, _veil())
	var size := Vector2(380.0, 110.0)
	var at := ((GRID - size) / 2.0).round()
	_box(at.x, at.y, size.x, size.y, BEZEL)
	_box(at.x + 3.0, at.y + 3.0, size.x - 6.0, size.y - 6.0, SHELL)
	_text(_small, SMALL, "A phone asks to change the console. Its code:", 320.0, at.y + 24.0, MIST, 0)
	_text(_big, BIG, " ".join(_phone_code.split("")), 320.0, at.y + 68.0, BONE, 0)
	_text(_small, SMALL, "Type it on that phone.", 320.0, at.y + 94.0, MIST, 0)
	_hint(24.0, [_button("back")], "Stop")


## The Factory reset screen: asked once, then OK held for RESET_HOLD seconds, so no
## stray press erases a console. Back leaves it at either step.
func _reset_press(what: String) -> void:
	match what:
		"accept":
			if _reset_step == 1:
				_reset_step = 2
			elif _held_since < 0.0:
				_held_since = Time.get_ticks_msec() / 1000.0
		"back", "menu":
			_reset_step = 0
			_held_since = -1.0


## A button let go: on the Factory reset screen, OK let go too soon starts the hold over.
func _release(what: String) -> void:
	if what == "accept" and _reset_step == 2 and _held_since >= 0.0 and _leaving < 0.0:
		_held_since = -1.0
		_canvas.queue_redraw()


## The screen's settings, as session.py keeps them (read_screen there).
static func read_screen() -> Dictionary:
	var path := Guide.seen_file().get_base_dir().path_join("screen.json")
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(path)) if FileAccess.file_exists(path) else null
	var screen: Dictionary = data if data is Dictionary else {}
	if not screen.get("mode") in SCREEN_MODES:
		screen.mode = SCREEN_MODES[0]
	screen.margin = clampi(int(screen.get("margin", 0)), 0, 10)
	if not screen.get("saver") in SAVERS:
		screen.saver = SAVERS[0]
	if not screen.get("list") in LISTS:
		screen.list = LISTS[0]
	return screen


func _write_screen() -> void:
	var path := Guide.seen_file().get_base_dir().path_join("screen.json")
	DirAccess.make_dir_recursive_absolute(path.get_base_dir())
	var file := FileAccess.open(path + ".part", FileAccess.WRITE)
	if file == null:
		return
	file.store_string(JSON.stringify(_screen, " ", true) + "\n")
	file.close()
	DirAccess.rename_absolute(path + ".part", path)


## The Screen screen: up and down choose the size, the margin, the screen saver or the
## games list's look, left and right change it. The margin shows at once, and so does
## the look, once the screen is left. A new size is tried by session.py (the menu closes
## and comes back at it), then kept with OK or taken back. OK on the screen saver shows
## it, until the next press.
func _screen_press(what: String) -> void:
	match what:
		"up":
			_screen_row = wrapi(_screen_row - 1, 0, 4)
		"down":
			_screen_row = wrapi(_screen_row + 1, 0, 4)
		"left", "right":
			var by := -1 if what == "left" else 1
			if _screen_row == 0:
				_screen_size = SCREEN_MODES[wrapi(SCREEN_MODES.find(_screen_size) + by, 0, SCREEN_MODES.size())]
			elif _screen_row == 1:
				_screen.margin = clampi(int(_screen.margin) + by, 0, 10)
			elif _screen_row == 2:
				_screen.saver = SAVERS[wrapi(SAVERS.find(_screen.saver) + by, 0, SAVERS.size())]
			else:
				_screen.list = LISTS[wrapi(LISTS.find(_screen.list) + by, 0, LISTS.size())]
				_swap_shelf()
		"accept":
			if _screen_row == 2:
				_write_screen()
				_rest(true)
				return
			if _screen_row == 0 and _screen_size != _screen.mode:
				_screen.was = _screen.mode
				_screen.mode = _screen_size
				_screen.trying = true
				_write_screen()
				_leave({"action": "screen"})
				return
			_close_screen()
		"back", "menu":
			_close_screen()


func _close_screen() -> void:
	_screen_open = false
	_write_screen()


## OK while asking: the new size stays.
func _keep_screen() -> void:
	_keep_left = -1.0
	_screen.trying = false
	_screen.erase("was")
	_write_screen()


## Back, or no answer in time: the old size again, through session.py.
func _screen_back() -> void:
	_keep_left = -1.0
	_screen.mode = _screen.get("was", SCREEN_MODES[0])
	_screen.trying = false
	_screen.erase("was")
	_write_screen()
	_leave({"action": "screen"})


## The console takes the time zone of the first phone to reach its remote, once ever:
## the file timezone-set beside guide-seen says it is done. A later phone in another
## zone changes nothing.
func _set_zone_once() -> void:
	var zone: String = _remote.zone()
	if _zone_tried or zone.is_empty():
		return
	_zone_tried = true
	var marker := Guide.seen_file().get_base_dir().path_join("timezone-set")
	if FileAccess.file_exists(marker):
		return
	var out := []
	var code := OS.execute("sudo", ["-n", ZONE_HELPER, zone], out, true)
	if code != 0:
		print("[menu] could not set the time zone to %s: %s" % [zone, "".join(out).strip_edges()])
		return
	print("[menu] time zone set to %s, from a phone" % zone)
	DirAccess.make_dir_recursive_absolute(marker.get_base_dir())
	var file := FileAccess.open(marker, FileAccess.WRITE)
	if file != null:
		file.store_string(zone + "\n")


## The menu goes dark after a while with nothing pressed, as a TV left on a still
## picture can keep a ghost of it. Only a small dim logo moves about, or the screen
## saver chosen on the Screen screen plays (savers.gd). The backdrop goes, and nothing
## covers the whole screen: on this Pi each full-screen draw costs. `asked` is the
## Screen screen showing the saver because OK was pressed there.
func _rest(asked := false, away := false) -> void:
	_resting = true
	_rested_for_tv = away
	_rest_moved = 0.0
	_awake_sleep = OS.low_processor_usage_mode_sleep_usec
	if _screen.saver == "logo" or away:  # nobody sees a saver on a TV showing something else
		# The loop itself is most of what an idle menu costs: tick ten times a second.
		OS.low_processor_usage_mode_sleep_usec = 100000
	else:
		_saver = Savers.new(_screen.saver, _small, SMALL)
		OS.low_processor_usage_mode_sleep_usec = _saver_sleep()
	RenderingServer.set_default_clear_color(Color.BLACK)
	if away:
		print("[menu] resting: the TV is not showing the console")
	elif asked:
		print("[menu] showing the screen saver: %s" % _screen.saver)
	else:
		print("[menu] resting after %d s with nothing pressed (%s)" % [int(_rest_after), _screen.saver])
	_tell_phones()
	_canvas.queue_redraw()


## Microseconds between frames while a saver plays: 60 a second, or 30 for the town.
func _saver_sleep() -> int:
	return int(1000000.0 / _saver.frame_rate())


## Whether nothing is under way that resting would cut short: the intro, a screen of
## the system menu, a choice being made, the menu leaving.
func _restful() -> bool:
	return _intro < 0.0 and _guide == null and _wifi == null and _about == null and not _make_open and _update == null \
		and _usb == null and _licences.is_empty() and not _sound_open and _bluetooth == null and _camera == null \
		and not _screen_open and _theme == null and _keep_left < 0.0 and _reset_step == 0 and _leaving < 0.0 \
		and not _fetch_open and _children == null


## The TV showing something else, or off (tv_remote.py and cec_watch.py leave
## console-tv-away while it is): the menu rests at once, with no saver, and wakes when
## the TV shows it again. A press wakes it as at any rest, so a wrong word costs nothing.
func _watch_tv(delta: float) -> void:
	_tv_looked += delta
	if _tv_looked < 1.0:
		return
	_tv_looked = 0.0
	var away := FileAccess.file_exists(OS.get_environment("XDG_RUNTIME_DIR").path_join("console-tv-away"))
	if away == _tv_away:
		return
	_tv_away = away
	if away and _restful():
		if _resting:
			_wake()  # from a saver to the plain rest
		_rest(false, true)
	elif not away and _resting and _rested_for_tv:
		print("[menu] the TV is showing the console again")
		_wake()
		_idle = 0.0


func _wake() -> void:
	_resting = false
	_rested_for_tv = false
	_saver = null
	OS.low_processor_usage_mode_sleep_usec = _awake_sleep
	RenderingServer.set_default_clear_color(FIELD)
	_tell_phones()
	_canvas.queue_redraw()


## The screen saver, or with none the dim logo, somewhere on a slow path round the
## screen, moved a step at a time.
func _draw_resting(bleed: Rect2) -> void:
	if _saver != null:
		_saver.draw(_canvas, bleed)
		return
	if _icon == null:
		return
	var size := _icon.get_size() / 2.0
	var room := bleed.size - size - Vector2(48, 48)
	var t := _rest_step * 0.37
	var at := bleed.position + Vector2(24, 24) + Vector2(
		room.x * (0.5 + 0.5 * sin(t * 0.71)), room.y * (0.5 + 0.5 * sin(t * 1.13 + 1.0)))
	_canvas.draw_texture_rect(_icon, Rect2(at.snappedf(U), size), false, Color(0.35, 0.35, 0.35))


# ---------------------------------------------------------------------- system menu

func _open_menu() -> void:
	_menu_open = true
	_keyboard = has_keyboard()
	_ssh = ssh_state()
	_menu_looked = 0.0
	_menu_rows = _rows_showing()
	_menu_row = 0
	_menu_top = 0


## The rows of MENU_ROWS that show now. CONSOLE_MENU_TEST_ROWS=N adds N rows that do
## nothing, to see a list too long for the screen.
func _rows_showing() -> Array[Dictionary]:
	var rows: Array[Dictionary] = []
	for row: Dictionary in MENU_ROWS:
		if row.get("shows", "") == "keyboard" and not _keyboard:
			continue
		if row.action == "ssh" and _ssh.is_empty():
			continue
		if row.get("shows", "") == "usb" and not _usb_any:
			continue
		if row.get("shows", "") == "camera" and not _have.get("hands", false):
			continue
		rows.append(row)
	var extra := int(OS.get_environment("CONSOLE_MENU_TEST_ROWS"))
	for i in extra:
		rows.insert(3 + i, {"name": "Test row %d" % (i + 1), "action": "none"})
	return rows


## The rows changed while the menu is open (a keyboard came or went): the same row stays
## chosen if it is still there, else the first.
func _rows_changed() -> void:
	var was: String = _menu_rows[_menu_row].name
	_menu_rows = _rows_showing()
	_menu_row = 0
	for i in _menu_rows.size():
		if _menu_rows[i].name == was:
			_menu_row = i
	_move_row(0)
	_tell_phones()
	_canvas.queue_redraw()


## Moves the choice, round from the last row to the first, and scrolls to keep it on
## the screen.
func _move_row(by: int) -> void:
	_menu_row = wrapi(_menu_row + by, 0, _menu_rows.size())
	if _menu_row < _menu_top:
		_menu_top = _menu_row
	elif _menu_row >= _menu_top + MENU_SHOWN:
		_menu_top = _menu_row - MENU_SHOWN + 1
	_menu_top = clampi(_menu_top, 0, maxi(_menu_rows.size() - MENU_SHOWN, 0))


func _choose_row(row: Dictionary) -> void:
	if row.action in GUARDED and _press_pad >= 0 and not _remote.trusted(_press_pad):
		_ask_code(_press_pad, row)
		return
	match row.action:
		"":
			_menu_open = false
		"none":
			pass
		"guide":
			_menu_open = false
			_open_guide(false)
		"wifi":
			_menu_open = false
			_open_wifi()
		"about":
			_menu_open = false
			_open_about()
		"make":
			_menu_open = false
			_open_make()
		"computer":
			_menu_open = false
			_open_make("computer")
		"update":
			_menu_open = false
			_warm_letters()
			_update = Update.new()
		"fetch-update":  # a phone's OK on the Update screen, now that it has typed the code
			if _update != null:
				_update.press("accept")
		"fetch":  # and on the screen that fetches what a streaming service needs
			if _fetch_open:
				_fetch_press("accept")
		"camera":
			_menu_open = false
			if _camera == null:
				_warm_letters()
				_camera = Camera.new()
		"children":
			_menu_open = false
			_open_children(false)
		"usb":
			_menu_open = false
			if _usb == null:
				_warm_letters()
				_usb = Usb.new()
		"trust":
			_menu_open = false
			_notice = "This phone is trusted." if _press_pad >= 0 \
				else "Choose Trust this phone from the phone to trust."
		"licences":
			_menu_open = false
			_open_licences()
		"bluetooth":
			_menu_open = false
			if _bluetooth == null:
				_warm_letters()
				_bluetooth = Bluetooth.new()
		"sound":
			_menu_open = false
			_sound_open = true
			_sound_row = 0
		"theme":
			_menu_open = false
			_open_theme()
		"reset":
			_menu_open = false
			_reset_step = 1
			_held_since = -1.0
		"screen":
			_menu_open = false
			_screen_open = true
			_screen_row = 0
			_screen_size = _screen.mode
		"ssh":
			if _ssh_wait <= 0.0:
				OS.create_process("sudo", ["-n", SSH_HELPER, "off" if _ssh == "on" else "on"])
				_ssh_wait = 8.0
		_:
			_leave({"action": row.action})


## What a row says, with its setting where it has one: on the TV beside it, and on
## the phones after it.
func _row_value(row: Dictionary) -> String:
	if row.action == "children":
		return "Yes" if _library.children else "No"
	if row.action == "ssh":
		if _ssh_wait > 0.0:
			return "Turning off" if _ssh == "on" else "Turning on"
		return "On" if _ssh == "on" else "Off"
	return ""


func _row_words(row: Dictionary) -> String:
	var value := _row_value(row)
	return row.name if value.is_empty() else "%s: %s" % [row.name, value]


## Whether a keyboard is plugged in: an input device with the letter keys, which a
## TV's remote, a camera's buttons and a gamepad have not. True where there is no
## Linux list of devices to read (a computer, which has its keyboard).
static func has_keyboard() -> bool:
	var file := FileAccess.open("/proc/bus/input/devices", FileAccess.READ)
	if file == null:
		return true
	while true:
		var line := file.get_line()
		if file.eof_reached() and line.is_empty():
			break
		if line.begins_with("B: KEY="):
			# The lowest 32 keys are the last eight hex digits: Q to P are 16 to 25, A is 30.
			var low := line.get_slice(" ", line.get_slice_count(" ") - 1).right(8).hex_to_int()
			if low & 0x43FF0000 == 0x43FF0000:
				return true
	return false


## "on" or "off" for the SSH server, or "" where there is none to ask about.
static func ssh_state() -> String:
	var out := []
	var code := OS.execute("systemctl", ["is-active", "ssh.service"], out)
	if code < 0:
		return ""
	var said: String = out[0].strip_edges() if not out.is_empty() else ""
	if said == "active":
		return "on"
	return "off" if said in ["inactive", "failed", "activating", "deactivating"] else ""


func _step(by: int) -> void:
	if _shown.size() < 2:
		return
	var to := wrapi(_shown.find(_selected) + by, 0, _shown.size())
	_selected = _shown[to]
	_notice = ""
	_shelf.choose(to)


## The chosen game goes onto the next kind of cartridge (or the one before), and is
## kept on it (library.gd). A streaming service stays on its tape.
func _change_design(by: int) -> void:
	if _shown.is_empty() or _games[_selected].streaming:
		return
	var id: String = _games[_selected].id
	_shelf.set_design(id, _library.step_design(id, by))


## Puts the list's other row on the screen: the streaming services, or the games.
## Either way the row is whole (no search, every game), and opens on what was chosen
## in it the last time it showed.
func _show_row(streaming: bool) -> void:
	if not _shown.is_empty():
		_row_chosen[_library.streaming] = _games[_selected].id
	_library.streaming = streaming
	_library.apps_only = false
	_library.query = ""
	_notice = ""
	var back: String = _row_chosen.get(streaming, "")
	_shown = _library.shown(_games)
	for place in _shown:
		if _games[place].id == back:
			_selected = place
	_restock()


## Starts a game: the menu leaves, and session.py runs it.
func _play(game: Dictionary) -> void:
	_leave({
		"action": "game", "id": game.id, "title": game.title,
		"dir": game.dir, "command": game.command,
		# session.py serves phones a gamepad unless the game has its own page for
		# them, which only this says.
		"input": game.input,
		# For a game that reads only a keyboard: which key each of the phone
		# gamepad's buttons presses.
		"keys": game.keys,
	})


## The chosen entry needs a program the console has not got: the screen that says so
## and fetches it (fetch.gd). One fetch at a time: while one runs, its screen is what
## opens, whichever entry asked.
func _open_fetch(game: Dictionary) -> void:
	if _fetch == null or not _fetch.busy():
		_fetch = Fetch.new(game)
	_fetch_open = true
	_warm_letters()


func _fetch_press(what: String) -> void:
	match _fetch.press(what):
		"close":
			_fetch_open = false
			if not _fetch.busy():
				_fetch = null
		"play":
			var game: Dictionary = _fetch.game
			_fetch_open = false
			_fetch = null
			game.wanted = false
			_play(game)


## A fetch moved on, or ended. One that ends with its screen put away says so across
## the top of the list.
func _fetch_moved() -> void:
	if not _fetch.busy():
		for game in _games:  # by what is on the console now: the list may have been read again since
			game.wanted = Fetch.wanted(game)
		if not _fetch_open:
			var words: Array = _fetch.words()
			_notice = "%s. %s" % [words[0], words[1]] if _fetch.state == Fetch.FAILED else "%s." % words[0]
			_fetch = null
	_tell_phones()
	_canvas.queue_redraw()


## Marks the chosen game as a favourite, or takes the mark off. It moves to its new
## place in the list, and stays chosen.
func _toggle_favourite() -> void:
	if _shown.is_empty():
		return
	var id: String = _games[_selected].id
	_shelf.set_favourite(id, _library.toggle_favourite(id))
	_sort_games()
	_restock()


## Get Games' own entry in the list, or {} on a console without it, or with one that
## cannot start.
func _store_entry() -> Dictionary:
	for game in _games:
		if game.id == STORE_ID:
			return game if game.problem.is_empty() else {}
	return {}


## Whether the chosen game has a page in Get Games to open: Get Games installed it,
## and is here to show it.
func _has_store_page() -> bool:
	return not _shown.is_empty() and _games[_selected].store and not _store_entry().is_empty()


## Whether the Store button does anything now: the games list has the keys, with
## nothing over it, and the chosen game has a page.
func _store_page_ready() -> bool:
	return _list_showing() and _nothing_open() and _computers.code.is_empty() and not _games.is_empty() \
		and _has_store_page()


## The chosen game's page in Get Games, where it was installed from. Get Games starts
## as it does from its own cartridge, told which game to open on: "show", the game's
## folder, which session.py hands it (CONSOLE_SHOW). The menu after it opens on the
## game again. Nothing for a game that did not come from Get Games.
func _open_store_page() -> void:
	if not _has_store_page():
		return
	var store := _store_entry()
	_leave({
		"action": "game", "id": store.id, "title": store.title, "dir": store.dir,
		"command": store.command, "input": store.input, "keys": store.keys,
		"show": _games[_selected].id,
	})


## Back on the games list: every game is listed again.
func _list_all() -> void:
	if not _library.narrowed():
		return
	if _library.streaming and _library.query.strip_edges().is_empty():
		_show_row(false)
		return
	_library.query = ""  # a search of the streaming services leaves their row whole first
	_library.apps_only = false
	_restock()


## How many games a search, the Apps button or the streaming row leaves, in words.
func _found_words() -> String:
	var what := "streaming service" if _library.streaming else ("app" if _library.apps_only else "game")
	return "%d %s%s." % [_shown.size(), what, "" if _shown.size() == 1 else "s"]


## What the list says when nothing is left on it: a heading and a line.
func _none_words() -> Array:
	var back := "%s lists every game." % ("Backspace" if _using == KEYS else _button("clear"))
	if _library.streaming and _library.query.strip_edges().is_empty():
		back = "%s shows the games." % ("Backspace" if _using == KEYS else _button("clear"))
	if _searching:
		back = "Take a letter off, or go on typing."
	if not _library.query.strip_edges().is_empty():
		return ["No %s has that name" % ("streaming service" if _library.streaming
			else ("app" if _library.apps_only else "game")), back]
	if _library.streaming:
		return ["No streaming services on this console", back]
	if _library.apps_only:
		return ["No apps on this console", back]
	# The row of games, with nothing in it: only streaming services are here.
	return ["No games yet", "Give each game its own folder in %s, with a game.json file inside." % _games_dir]


# ------------------------------------------------------------------------ searching

## Opens the search: a name is typed, and the list follows each letter. A phone types
## in a box on its own page, a keyboard on its keys, and a gamepad chooses letters from
## a row on the TV.
func _open_search() -> void:
	if _games.is_empty():
		return
	_searching = true
	_search_from = "" if _shown.is_empty() else str(_games[_selected].id)
	_notice = ""
	_letter = 0
	_search_pad = _press_pad
	if _search_pad >= 0:
		_remote.ask("Search", "Type some of a game's name.", false, _search_pad, "Done", false, _library.query)


## Ends the typing. `keep`: the games found stay listed, until Back. Otherwise every
## game is listed again, with the game that was chosen before the search chosen.
func _close_search(keep: bool) -> void:
	_searching = false
	if _search_pad >= 0:
		_remote.unask()
		_search_pad = -1
	if not keep:
		_library.query = ""
		for i in _games.size():
			if _games[i].id == _search_from:
				_selected = i
		_restock()


func _search_for(typed: String) -> void:
	_library.query = typed.left(Library.LONGEST_QUERY)
	_restock()


## The phone that is typing answered: Done, or Cancel. Or it has gone.
func _search_answer(_text: String, cancelled: bool) -> void:
	_close_search(not cancelled)
	_tell_phones()
	_canvas.queue_redraw()


## A keyboard's keys while a search is typed: letters, not choices.
func _search_key(event: InputEventKey) -> void:
	_use(KEYS)
	_idle = 0.0
	match event.keycode:
		KEY_ENTER, KEY_KP_ENTER:
			if not event.echo:
				_close_search(true)
		KEY_ESCAPE:
			if not event.echo:
				_close_search(false)
		KEY_BACKSPACE:
			if _library.query.is_empty() and not event.echo:
				_close_search(false)
			else:
				_search_for(_library.query.left(-1))
		KEY_LEFT:
			_step(-1)
		KEY_RIGHT:
			_step(1)
		_:
			if event.unicode >= 32:
				_search_for(_library.query + char(event.unicode))
	_tell_phones()
	_canvas.queue_redraw()


## A gamepad's buttons while a search is typed, and any other phone's.
func _search_press(what: String) -> void:
	var typing := _using == PAD
	match what:
		"left":
			if typing:
				_letter = wrapi(_letter - 1, 0, LETTERS.length())
			else:
				_step(-1)
		"right":
			if typing:
				_letter = wrapi(_letter + 1, 0, LETTERS.length())
			else:
				_step(1)
		"up":
			_step(-1)
		"down":
			_step(1)
		"accept":
			if typing:
				_search_for(_library.query + LETTERS[_letter])
			else:
				_close_search(true)
		"apps", "back":  # X or B takes a letter off
			if _library.query.is_empty():
				_close_search(false)
			else:
				_search_for(_library.query.left(-1))
		"menu", "search":
			_close_search(true)


func _leave(choice: Dictionary) -> void:
	_choice = choice
	_leaving = 0.0
	# The phones hear before the menu goes.
	match choice.action:
		"game":
			_remote.starting(choice.title)
			_shelf.launch(choice.id)
			if _blips and _sound != null:
				_sound.play("leap", -10.0)
		"restart":
			_remote.closing("Restarting")
		"shutdown":
			_remote.closing("Shutting down. Goodbye!")
		"screen":
			_remote.closing("Changing the screen size")
		"sound":
			_remote.closing("Changing where the sound goes")
		"reset":
			_remote.closing("Erasing this console. It starts again as new.")
		"update":
			_remote.closing("Updating to %s. The console restarts." % choice.get("version", ""))
		_:
			_remote.closing("The menu has closed")


## Hand the choice to session.py and quit; it starts the game and reopens the menu after.
func _finish() -> void:
	if _cover_job >= 0:  # a cover half loaded is let finish, so its thread is not left behind
		WorkerThreadPool.wait_for_task_completion(_cover_job)
		_cover_job = -1
	_remote.close_tv()  # so is a press of a phone's TV menu
	var text := JSON.stringify(_choice)
	if _next_path.is_empty():
		print(text)
	else:
		var file := FileAccess.open(_next_path, FileAccess.WRITE)
		if file != null:
			file.store_string(text)
			file.close()
	get_tree().quit()


## How long the menu takes to go: a moment, or for a game the time its cartridge takes
## to reach its deck, or its box to open.
func _leave_for() -> float:
	return _shelf.LAUNCH_FOR if _shelf.launching() else LEAVE_FOR


## The games list's look the Screen screen has set: a new row of cartridges, or a new
## shop.
func _new_shelf() -> Node3D:
	return Shop.new() if _screen.get("list") == "shop" else Shelf.new()


## The look changed on the Screen screen: the new one takes the old one's place, with
## every game, and plays its way in when the list next shows.
func _swap_shelf() -> void:
	var old := _shelf
	remove_child(old)
	old.queue_free()
	_shelf = _new_shelf()
	_shelf.visible = false
	add_child(_shelf)
	_shelf_seen = false
	_margin_set = -1
	_shelf.set_colours(_colours)
	_fill(_shelf)


## What Up and Down have set for a game, in words: its cartridge, or its box in the shop.
func _design_words(id: String) -> String:
	var design: String = _library.design_of(id)
	if _shelf is Shop:
		return "%s: %s" % [Shop.WORD, Shop.NAMES.get(design, design)]
	return "Cartridge: %s" % Cartridges.NAMES[design]


## The shop's eye is walking in to the shelf: the list's words wait for it.
func _entering() -> bool:
	return _shelf.get("entering") == true


## Whether the games list is what the screen shows (the system menu or a question may
## be over it): the shelf is drawn then, and at no other time.
func _list_showing() -> bool:
	return not _resting and _pad_setup == null and _licences.is_empty() and not _sound_open \
		and _bluetooth == null and _guide == null and _wifi == null and _about == null and not _make_open \
		and not _screen_open and _reset_step == 0 and _update == null and _usb == null \
		and _camera == null and _theme == null and not _fetch_open and _children == null \
		and (_intro < 0.0 or _intro - _logo_at >= GROW_AT + GROW_FOR)


## Shows or hides the shelf with the list, and moves it on. While it moves the menu
## draws every frame; the rest of the time only when something changes.
func _run_shelf(delta: float) -> void:
	var showing := _list_showing()
	if showing != _shelf.visible:
		_shelf.visible = showing
		get_viewport().disable_3d = not showing
		if showing and not _shelf_seen:  # the cartridges drop in, the first time
			_shelf_seen = true
			_shelf.arrive()
	var margin := int(_screen.get("margin", 0))
	if margin != _margin_set:
		_margin_set = margin
		_shelf.set_margin(1.0 - margin * 0.02)
	_shelf.paused = _menu_open or _keep_left >= 0.0 or not _phone_code.is_empty()
	var lively: bool = showing and (not _shelf.paused or _shelf.launching())
	if _opening == null and OS.low_processor_usage_mode == lively:
		OS.low_processor_usage_mode = not lively
	if showing:
		var clunk: bool = _shelf.launching() and _leaving < _shelf.LAUNCH_HOME
		_shelf.step(delta)
		if clunk and _leaving + delta >= _shelf.LAUNCH_HOME and _blips and _sound != null:
			_sound.play("land", -8.0)
		if _entering() != _was_entering:  # the shop's eye has reached the shelf
			_was_entering = not _was_entering
			_canvas.queue_redraw()
	if OS.has_environment("CONSOLE_SHELF_TRACE"):
		_trace_shelf(delta, showing)


var _trace_time := 0.0
var _trace_frames := 0

## CONSOLE_SHELF_TRACE=1: the frames drawn a second while the list shows, every five
## seconds, for measuring it on the Pi. "free" also stops waiting for the screen, to
## see how long a frame really takes.
func _trace_shelf(delta: float, showing: bool) -> void:
	if OS.get_environment("CONSOLE_SHELF_TRACE") == "free" \
			and DisplayServer.window_get_vsync_mode() != DisplayServer.VSYNC_DISABLED:
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	if not showing:
		_trace_time = 0.0
		_trace_frames = 0
		return
	_trace_time += delta
	_trace_frames += 1
	if _trace_time >= 5.0:
		print("[menu] shelf: %.1f frames a second (%.1f ms), %d games" % [
			_trace_frames / _trace_time, 1000.0 * _trace_time / _trace_frames, _shown.size()])
		_trace_time = 0.0
		_trace_frames = 0


func _end_intro() -> void:
	_intro = -1.0
	_drop_opening()
	_tell_phones()


## The intro's sounds: the run's (if it plays), then the logo's.
func _intro_cues() -> Array:
	var cues: Array = Opening.cues() if _opening != null else []
	var count := _console_name.length()
	var note := 0
	for i in count:
		if _console_name[i] != " ":  # a space types out silently
			cues.append([_logo_at + TYPE_AT + i * TYPE_FOR / count, "type", -12.0, TYPE_NOTES[note % TYPE_NOTES.size()]])
			note += 1
	cues.append([_logo_at + PRESS_AT, "press", -6.0, 1.0])
	cues.append([_logo_at + GROW_AT, "flood", -7.0, 1.0])
	cues.append([_logo_at + GROW_AT + GROW_FOR, "menu", -8.0, 1.0])
	return cues


func _drop_opening() -> void:
	if _opening != null:
		_opening.queue_free()
		_opening = null
		OS.low_processor_usage_mode = true


func _process(delta: float) -> void:
	_remote.poll(delta)
	_take_code()
	_run_shelf(delta)
	_watch_network(delta)
	if _computers.poll(delta):
		_computers_changed()
	if _wifi != null and _wifi.poll(delta):
		_wifi_changed()
	if _reset_step == 2 and _held_since >= 0.0 and _leaving < 0.0:
		if Time.get_ticks_msec() / 1000.0 - _held_since >= RESET_HOLD:
			_reset_step = 0
			_leave({"action": "reset"})
		_canvas.queue_redraw()  # the bar fills while OK is held
	if _keep_left >= 0.0 and _leaving < 0.0:
		var before := ceili(_keep_left)
		_keep_left -= delta
		if _keep_left <= 0.0:
			_screen_back()
		elif ceili(_keep_left) != before:
			_tell_phones()
			_canvas.queue_redraw()
	if _usb_look != null:
		_usb_look.poll(delta)
		if _usb_look.state != Usb.LOOKING:
			var any: bool = not _usb_look.sticks.is_empty() or not _usb_look.installed.is_empty()
			if any != _usb_any:
				_usb_any = any
				if _menu_open:
					_rows_changed()
			if not _usb_look.get_meta("show", false) or _usb_look.sticks.is_empty() or _usb != null:
				_usb_look = null
			elif _nothing_open():  # else it waits for the intro, a screen or the menu to close
				if _resting:
					_wake()
				_usb = _usb_look
				_usb_look = null
				_warm_letters()
				_tell_phones()
				_canvas.queue_redraw()
	if _bluetooth != null and _bluetooth.poll(delta):
		_tell_phones()
		_canvas.queue_redraw()
	if _camera != null:
		var said: Array = _camera.phone_words()
		if _camera.poll(delta):  # a new picture, five times a second: the phones only when words change
			if _camera.phone_words() != said:
				_tell_phones()
			_canvas.queue_redraw()
	if _usb != null and _usb.poll(delta):
		if _usb.changed_games:
			_usb.changed_games = false
			_reload_games()
		_usb_any = not _usb.sticks.is_empty() or not _usb.installed.is_empty()
		_tell_phones()
		_canvas.queue_redraw()
	if _fetch != null and _leaving < 0.0 and _fetch.poll(delta):
		_fetch_moved()
	if _update != null and _leaving < 0.0 and _update.poll(delta):
		if _update.state == Update.DONE:
			_leave({"action": "update", "version": _update.latest})
		_tell_phones()
		_canvas.queue_redraw()
	_look_for_update(delta)
	if _about != null and _about.poll(delta):
		_tell_phones()
		_canvas.queue_redraw()
	if _power_check != null and _power_check.poll(delta):
		var warning: String = _power_check.warning()
		if not warning.is_empty() and _notice.is_empty():
			_notice = warning
			_canvas.queue_redraw()
		_power_check = null
	var redraw := false
	if _intro >= 0.0:
		if _opening != null and _opening.broken():  # play the plain intro instead
			_drop_opening()
			_intro = 0.0
			_logo_at = 0.0
			_sound.set_cues(_intro_cues())
		# The first frame can be long, and the run's pictures load as it plays: don't
		# skip ahead for either.
		if _opening == null or _opening.ready_for(_intro):
			_intro += minf(delta, 0.05)
			_sound.play_to(_intro)
		if _intro >= _logo_at + INTRO_END:
			_end_intro()
		elif _intro >= _logo_at + GROW_AT + GROW_FOR:  # the panel covers the run now
			_drop_opening()
		elif _opening != null:
			_opening.show_at(_intro, _icon_rect())
		redraw = true
	if _leaving >= 0.0:
		_leaving += delta
		redraw = true
		if _leaving >= _leave_for() + 0.05:
			_finish()
			return

	_load_some_covers()

	_watch_tv(delta)
	if _resting:
		if _saver != null:
			_saver.step(delta)
			OS.low_processor_usage_mode_sleep_usec = _saver_sleep()  # "shuffle" changes savers
			_canvas.queue_redraw()
			return
		_rest_moved += delta
		if _rest_moved >= 3.0:  # a step every few seconds, so nothing stays lit in one place
			_rest_moved = 0.0
			_rest_step += 1
			_canvas.queue_redraw()
		return
	if _restful():
		_idle += delta
		if _idle >= _rest_after:
			_rest()
			return

	_blink_time += delta
	if _blink_time >= 0.45:
		_blink_time = 0.0
		_blink = not _blink
		redraw = true

	if not _remote.hotspot.is_empty():
		_client_looked += delta
		if _client_looked >= 0.5:
			_client_looked = 0.0
			var client := _hotspot_client()
			if client != _remote.hotspot_client:
				_remote.hotspot_client = client
				if client:
					# The code on the TV is another now, and looks much like the first: a
					# chime, a frame that blinks and a tag say so (_draw_new_code).
					_code_new_at = Time.get_ticks_msec() / 1000.0
					if _guide != null:
						_guide.failed = ""
					if _blips and _intro < 0.0 and _sound != null:
						_sound.play("chime")
				_tell_phones()
				redraw = true

	_have_looked += delta
	if _have_looked >= 2.0:
		_have_looked = 0.0
		if _look_for_inputs():
			for game in _games:  # what cannot be played now is shown dark
				_shelf.set_dim(game.id, not _needs(game).is_empty())
			if _menu_open:  # a camera plugged in or out: its row comes or goes
				_rows_changed()
			_tell_phones()
			redraw = true
		var disks := _usb_disks_now()
		if disks != _usb_disks:
			var added := false
			for disk in disks:
				added = added or not disk in _usb_disks
			_usb_disks = disks
			if _usb_look == null:
				_usb_look = Usb.new()
				_usb_look.set_meta("show", added)

	if _menu_open:
		_menu_looked += delta
		if _ssh_wait > 0.0 and _menu_looked >= 0.5:
			_menu_looked = 0.0
			_ssh_wait -= 0.5
			var now := ssh_state()
			if now != _ssh:
				_ssh = now
				_ssh_wait = 0.0
			if _ssh_wait <= 0.0:
				_ssh_wait = 0.0
				_tell_phones()
			redraw = true
		elif _menu_looked >= 2.0:
			_menu_looked = 0.0
			var plugged := has_keyboard()
			if plugged != _keyboard:
				_keyboard = plugged
				_rows_changed()

	_read_stick(delta)
	if redraw:
		_canvas.queue_redraw()


## The left stick acts as the d-pad: one step when pushed, then repeats while held.
func _read_stick(delta: float) -> void:
	var push := 0
	for pad in Input.get_connected_joypads():
		var x := Input.get_joy_axis(pad, JOY_AXIS_LEFT_X)
		var y := Input.get_joy_axis(pad, JOY_AXIS_LEFT_Y)
		if absf(x) > 0.6 and absf(x) >= absf(y):
			push = RIGHT if x > 0.0 else LEFT
		elif absf(y) > 0.6:
			push = DOWN if y > 0.0 else UP
	if push == 0:
		_stick = 0
		return
	if push != _stick:
		_stick = push
		_stick_wait = 0.4
	else:
		_stick_wait -= delta
		if _stick_wait > 0.0:
			return
		_stick_wait = 0.18
	_use(PAD)
	_press({LEFT: "left", RIGHT: "right", UP: "up", DOWN: "down"}[push])


# -------------------------------------------------------------------------- drawing

func _draw_screen() -> void:
	# The 1920 x 1080 layout is centred; `bleed` is the whole screen in layout pixels,
	# for the things that run edge to edge on a screen that isn't 16:9.
	if not _drawn:  # for console.log: how long the menu took to appear
		_drawn = true
		print("[menu] loaded %.1f s after starting, first frame at %.1f s" % [
			_ready_at, Time.get_ticks_msec() / 1000.0])
		# For session.py, which waits for it while an update is new (update-check.sh).
		var folder := OS.get_environment("XDG_RUNTIME_DIR")
		if not folder.is_empty():
			var mark := FileAccess.open(folder.path_join("console-menu-drew"), FileAccess.WRITE)
			if mark != null:
				mark.close()
	# Inside the margin a TV may cut off: the layout shrinks about the middle, and the
	# bleed (the whole screen, in layout pixels) still reaches the edges.
	var scale := 1.0 - int(_screen.get("margin", 0)) * 0.02 if _intro < 0.0 else 1.0
	var origin := ((_canvas.size - GRID * U * scale) / 2.0).floor()
	var bleed := Rect2(-origin / scale, _canvas.size / scale)
	_canvas.draw_set_transform(origin, 0.0, Vector2(scale, scale))
	if _resting:
		_draw_resting(bleed)
		return

	var band := 1.0
	if _intro >= 0.0:
		var grow := (_intro - _logo_at - GROW_AT) / GROW_FOR
		if grow < 1.0:
			_draw_intro(bleed, grow)
			return
		band = clampf((_intro - _logo_at - GROW_AT - GROW_FOR) / BAND_FOR, 0.0, 1.0)

	if _pad_setup != null:
		_draw_pad_setup(bleed)
	elif not _licences.is_empty():
		_draw_licences(bleed)
	elif _sound_open:
		_draw_sound(bleed)
	elif _bluetooth != null:
		_draw_bluetooth(bleed)
	elif _guide != null:
		_draw_guide(bleed, band)
	elif _wifi != null:
		_draw_wifi(bleed, band)
	elif _about != null:
		_draw_about(bleed, band)
	elif _make_open:
		_draw_make(bleed, band)
	elif _screen_open:
		_draw_screen_settings(bleed)
	elif _reset_step > 0:
		_draw_reset(bleed)
	elif _update != null:
		_draw_update(bleed)
	elif _usb != null:
		_draw_usb(bleed)
	elif _camera != null:
		_draw_camera(bleed)
	elif _children != null:
		_draw_children(bleed, band)
	elif _theme != null:
		_draw_theme(bleed)
	elif _fetch_open:
		_draw_fetch(bleed)
	# The games list: its words, over the shelf. A game that is starting has the screen
	# to its cartridge, and the shop's eye walking in has it to the shop.
	if band >= 1.0 and _list_showing() and not _shelf.launching() and not _entering():
		_draw_list()
		_draw_phone_code()
		if not _notice.is_empty():
			_draw_notice(bleed)
		if _menu_open:
			_draw_menu(bleed)
		if _keep_left < 0.0 and _phone_code.is_empty():
			_draw_footer()  # last, so the open menu's own hints aren't dimmed with the rest

	if _keep_left >= 0.0:
		_draw_keep(bleed)
	if not _phone_code.is_empty():
		_draw_code(bleed)
	elif not _computers.code.is_empty() and _keep_left < 0.0:
		_draw_computer_code(bleed)

	if _leaving >= 0.0:  # three hard steps to black, at the end
		var since := _leaving - (_leave_for() - LEAVE_FOR)
		var step := clampf(floorf(since / LEAVE_FOR * 3.0) + 1.0, 0.0, 3.0)
		if step > 0.0:
			_canvas.draw_rect(bleed, Color(0, 0, 0, step / 3.0))


## The icon (where the boot logo had it, on black or over the opening run's last world),
## the console's name typed out under it, the button lights, then the front panel
## floods the screen and becomes the menu.
func _draw_intro(bleed: Rect2, grow: float) -> void:
	if _opening == null:
		_canvas.draw_rect(bleed, Color.BLACK)
	var t := _intro - _logo_at
	if t < 0.0:
		return  # the run is still on; it draws the icon rising into place
	var icon_at := Vector2(320.0 - ICON_SIZE.x / 2.0, ICON_Y - ICON_SIZE.y / 2.0)
	if _icon != null:
		_canvas.draw_texture(_icon, icon_at * U)
	if t >= PRESS_AT:
		_box(icon_at.x + 15.0 * ICON_PIXEL, icon_at.y + 9.0 * ICON_PIXEL,
			4.0 * ICON_PIXEL, 4.0 * ICON_PIXEL, CASE_BONE)

	var count := _console_name.length()
	if count > 0 and t >= TYPE_AT:
		var each := TYPE_FOR / count
		var shown := mini(int((t - TYPE_AT) / each) + 1, count)
		# The newest letter lands one square low for a moment, then settles.
		var landing := t - TYPE_AT - (shown - 1) * each < minf(0.05, each * 0.7)
		var settled := shown - 1 if landing else shown
		var left := roundf(320.0 - _width(_big, BIG, _console_name) / 2.0)
		var x := left + _text(_big, BIG, _console_name.left(settled), left, NAME_BASELINE, CASE_BONE)
		if landing:
			_text(_big, BIG, _console_name[settled], x, NAME_BASELINE + 2.0, CASE_BONE)

	if grow > 0.0:
		var eased := grow * grow * grow
		# Starts as the part of the panel that is clear of the bezel: 20 x 20 icon pixels.
		var from := Rect2((icon_at + Vector2(7, 3) * ICON_PIXEL) * U,
			Vector2(20, 20) * ICON_PIXEL * U)
		var top_left := from.position.lerp(bleed.position, eased).snappedf(2.0 * U)
		var bottom_right := from.end.lerp(bleed.end, eased).snappedf(2.0 * U)
		# Palette steps, not a fade, from the icon's panel to the theme's background.
		var shade := minf(floorf(grow * 4.0), 3.0) / 3.0
		_canvas.draw_rect(Rect2(top_left, bottom_right - top_left), CASE_PANEL.lerp(FIELD, shade))


## Where the intro draws the icon, in screen pixels.
func _icon_rect() -> Rect2:
	var origin := ((_canvas.size - GRID * U) / 2.0).floor()
	var icon_at := Vector2(320.0 - ICON_SIZE.x / 2.0, ICON_Y - ICON_SIZE.y / 2.0)
	return Rect2(origin + icon_at * U, ICON_SIZE * U)


func _draw_band(bleed: Rect2, amount: float, top: float, height: float) -> void:
	var width := ceilf(bleed.size.x * amount / (2.0 * U)) * 2.0 * U
	var left := bleed.position.x
	_canvas.draw_rect(Rect2(left, top * U, width, height * U), SHELL)
	_canvas.draw_rect(Rect2(left, top * U, width, 3.0 * U), BEZEL)
	_canvas.draw_rect(Rect2(left, (top + height - 3.0) * U, width, 3.0 * U), BEZEL)


## The games list's words, over the shelf: the list's own buttons in the top left
## corner, and the chosen game's title and two lines under the shelf's floor.
func _draw_list() -> void:
	if _games.is_empty():
		_draw_no_games()
		return
	if _searching:
		_draw_search()
	else:
		_draw_tools()
	if _shown.is_empty() and not _library.narrowed() and not _searching:
		_draw_no_games()  # streaming services, and not one game
	elif _shown.is_empty():
		var words := _none_words()
		_text(_big, BIG, words[0], 320.0, TITLE_BASELINE, BONE, 0)
		_text(_small, SMALL, words[1], 320.0, TEXT_BASELINE, MIST, 0)
	else:
		_draw_details()


func _draw_details() -> void:
	var game := _games[_selected]
	var title: String = game.title
	# A favourite has its star before its title.
	var star := 15.0 if _library.is_favourite(game.id) else 0.0
	if _width(_big, BIG, title) > 580.0 - star:
		title = _ellipsis(_big, BIG, title, 580.0 - star)
	var width := _text(_big, BIG, title, 320.0 + star / 2.0, TITLE_BASELINE, BONE, 0)
	if star > 0.0:
		_draw_star(roundf(320.0 + star / 2.0 - width / 2.0) - star, TITLE_BASELINE - 13.0, BEZEL)

	if not game.problem.is_empty():
		var lines := _wrap(game.problem, TEXT_WIDTH, 2)
		for i in lines.size():
			_text(_small, SMALL, lines[i], 320.0, TEXT_BASELINE + i * 18.0, BEZEL, 0)
		return
	var words: String = game.description
	if _width(_small, SMALL, words) > TEXT_WIDTH:
		words = _ellipsis(_small, SMALL, words, TEXT_WIDTH)
	_text(_small, SMALL, words, 320.0, TEXT_BASELINE, BONE, 0)
	var need := _needs(game)
	var line: String = game.info if need.is_empty() else need
	if need.is_empty() and game.wanted:  # a program to fetch before it first starts
		line = "Needs %s: %s fetches it" % [_what_wanted(game), _button("accept")]
	_draw_info(game.input if game.input is Array else [], line, MIST if need.is_empty() else BEZEL)


## What an entry needs fetched, as its game.json calls it ("a web browser").
static func _what_wanted(game: Dictionary) -> String:
	var what: String = game.needs.get("what", "")
	return what if not what.is_empty() else "a program"


## The favourite's star, nine squares across, its top left corner at x, y.
func _draw_star(x: float, y: float, colour: Color) -> void:
	if _star_art == null:
		_star_art = _art(Cartridges.STAR_ROWS, {"#": Color.WHITE}, 1)
	_canvas.draw_texture(_star_art, Vector2(x, y) * U, colour)


## The list's own buttons, one under another: favourite, the console's apps only,
## search, the streaming services, and, for a game Get Games installed, its page there.
## Each says what it is set to.
func _draw_tools() -> void:
	var y := TOOLS_BASELINE + (TOOLS_LINE + 5.0 if not _notice.is_empty() else 0.0)
	var x := 24.0
	if not _shown.is_empty():
		var on: bool = _library.is_favourite(_games[_selected].id)
		x = _cap(24.0, _button("fav"), y) + 5.0
		_draw_star(x, y - 10.0, BEZEL if on else MIST)
		_text(_small, SMALL, "Favourite", x + 13.0, y, BONE)
		y += TOOLS_LINE
	x = _cap(24.0, _button("apps"), y) + 5.0
	if _library.apps_only:
		_set_word(x, y, "Apps only")
	elif _button("apps") != "Apps":  # a phone's own key says it already
		_text(_small, SMALL, "Apps", x, y, BONE)
	y += TOOLS_LINE
	x = _cap(24.0, _button("search"), y) + 5.0
	if _library.query.strip_edges().is_empty():
		_text(_small, SMALL, "Search", x, y, BONE)
	else:
		var typed: String = _library.query
		if _width(_small, SMALL, typed) > 150.0:
			typed = _ellipsis(_small, SMALL, typed, 150.0)
		_set_word(x, y, typed)
	y += TOOLS_LINE
	x = _cap(24.0, _button("stream"), y) + 5.0
	if _library.streaming:
		_set_word(x, y, "Streaming")
	elif _button("stream") == "Stream":  # a phone's own key says "Stream": the two read as one
		_text(_small, SMALL, "services", x, y, BONE)
	else:
		_text(_small, SMALL, "Streaming", x, y, BONE)
	if _has_store_page():
		y += TOOLS_LINE
		x = _cap(24.0, _button("store"), y) + 5.0
		# A phone's own key says "Store": the two read as one.
		_text(_small, SMALL, "page" if _button("store") == "Store" else "Store page", x, y, BONE)


## A word on the accent: what a button of the list is set to.
func _set_word(x: float, baseline: float, word: String) -> void:
	_box(x, baseline - 13.0, _width(_small, SMALL, word) + 8.0, 16.0, BEZEL)
	_text(_small, SMALL, word, x + 4.0, baseline, SHELL)


## A search being typed: what is typed so far, and what the keys do.
func _draw_search() -> void:
	var y := TOOLS_BASELINE + (TOOLS_LINE + 5.0 if not _notice.is_empty() else 0.0)
	var x := 24.0 + _text(_small, SMALL, "Search", 24.0, y, BONE) + 6.0
	var typed: String = _library.query
	while _width(_small, SMALL, typed) > 140.0:  # the end of a long one, where the typing is
		typed = typed.substr(1)
	var width := maxf(_width(_small, SMALL, typed) + 14.0, 64.0)
	_box(x, y - 13.0, width, 16.0, BONE)
	_text(_small, SMALL, typed, x + 4.0, y, SHELL)
	if _blink:
		_box(x + 5.0 + _width(_small, SMALL, typed), y - 11.0, 5.0, 12.0, BEZEL)
	y += TOOLS_LINE
	match _using:
		PAD:
			var next := _hint(24.0, [_button("accept")], "Type", y)
			_hint(next, [_button("apps")], "Erase", y)
			_hint(24.0, [_button("menu")], "Done", y + TOOLS_LINE)
		KEYS:
			_hint(24.0, ["Enter"], "Done", y)
			_hint(24.0, ["Esc"], "Stop", y + TOOLS_LINE)
		_:
			_text(_small, SMALL, "Type on the phone.", 24.0, y, MIST)


## The letters a gamepad types a search with, across the foot of the screen, the one it
## is on shown in reverse.
func _draw_letters() -> void:
	const CELL := 16.0
	var left := roundf(320.0 - LETTERS.length() * CELL / 2.0)
	for i in LETTERS.length():
		var letter := LETTERS[i] if LETTERS[i] != " " else "_"
		var middle := left + (i + 0.5) * CELL
		var colour := BONE
		if i == _letter:
			_box(left + i * CELL, FOOT_BASELINE - 13.0, CELL, 16.0, BONE)
			colour = SHELL
		_text(_small, SMALL, letter, middle, FOOT_BASELINE, colour, 0)


## The game's line under its words, with a picture before it for each way it is played,
## lit for the ways the console has now.
func _draw_info(ways: Array, line: String, colour: Color) -> void:
	const GAP := 4.0
	var pictures := 0.0
	for way: String in ways:
		pictures += _input_picture(way).get_width() / U + GAP
	# A line too long for the card ends in an ellipsis, not off both its sides: Get
	# Games' DOS games said twice the card's width (2026-11-29).
	if not line.is_empty() and pictures + 2.0 + _width(_small, SMALL, line) > TEXT_WIDTH:
		line = _ellipsis(_small, SMALL, line, TEXT_WIDTH - pictures - 2.0)
	var width := pictures + (_width(_small, SMALL, line) if not line.is_empty() else 0.0)
	if line.is_empty():
		width -= GAP
	else:
		width += 2.0
	var x := roundf(320.0 - width / 2.0)
	for way: String in ways:
		var picture := _input_picture(way)
		# Off: the band's dark, on any backdrop; in a light theme, the background darkened.
		var off := SHELL if _lighter(FIELD, SHELL) else FIELD.darkened(0.3)
		var tint := MIST if _have.get(way, false) else off
		_canvas.draw_texture(picture, Vector2(x, INFO_BASELINE - 11.0) * U, tint)
		x += picture.get_width() / U + GAP
	if not line.is_empty():
		_text(_small, SMALL, line, x + 2.0, INFO_BASELINE, colour)


func _input_picture(way: String) -> ImageTexture:
	if not _input_art.has(way):
		_input_art[way] = _art(INPUT_ROWS[way], {"#": Color.WHITE}, 1)
	return _input_art[way]


## What a game needs that is not here, in words ("Needs a keyboard"), or "" when the
## console has something it is played with, or its game.json does not say.
func _needs(game: Dictionary) -> String:
	if not game.input is Array or game.input.is_empty():
		return ""
	var wanting: Array[String] = []
	for way: String in game.input:
		if _have.get(way, false):
			return ""
		if INPUT_NEEDS.has(way):
			wanting.append(INPUT_NEEDS[way])
	return "Needs " + " or ".join(wanting) if not wanting.is_empty() else ""


## Looks at what the console has to play with now. True if that changed.
## CONSOLE_HAS=keyboard,hands says instead, for pictures and tests ("" for neither).
func _look_for_inputs() -> bool:
	var now := {"phones": true, "pad": true, "mouse": true}
	if OS.has_environment("CONSOLE_HAS"):
		var said := OS.get_environment("CONSOLE_HAS").split(",", false)
		now.keyboard = "keyboard" in said
		now.hands = "hands" in said
	else:
		now.keyboard = has_keyboard()
		now.hands = has_camera()
	if now == _have:
		return false
	_have = now
	return true


## The names a board's own codecs and image processors begin with, which are video
## devices and no cameras: a Raspberry Pi's, then a Rockchip board's (an Orange Pi 5).
## Get Games tells a camera the same way (NOT_CAMERAS in its backend/motion.py).
const NOT_CAMERAS := ["bcm2835-", "rpi-", "pispbe", "rockchip", "rkvdec", "rkisp", "rkcif", "hantro"]


## Whether `name`, a video device's, is a camera's and not one of the board's own.
static func is_camera(name: String) -> bool:
	if name.is_empty():
		return false
	for start: String in NOT_CAMERAS:
		if name.begins_with(start):
			return false
	return true


## Whether a camera is plugged in: a video device that is not one of the board's own
## codecs or image processors. True where there is no Linux list of them to read.
static func has_camera() -> bool:
	const FOLDER := "/sys/class/video4linux"
	if not DirAccess.dir_exists_absolute(FOLDER):
		return true
	for device in DirAccess.get_directories_at(FOLDER):
		# Read a line, not the whole file. The kernel says each of these files is a
		# page long (16 KB on a Pi 5, 4 KB on a Pi 4) whatever is in it. Godot's
		# get_file_as_string() makes room for that much, is given the name alone, and
		# hands back the name followed by whatever was in memory after it, with an
		# error in the log each time that is not text: two every two seconds on a Pi 5.
		var name := ""
		var file := FileAccess.open(FOLDER.path_join(device).path_join("name"), FileAccess.READ)
		if file != null:
			name = file.get_line().strip_edges()
		if is_camera(name):
			return true
	return false


func _draw_no_games() -> void:
	_text(_big, BIG, "No games yet", 320.0, TITLE_BASELINE, BONE, 0)
	var help := "Give each game its own folder in %s, with a game.json file inside." % _games_dir
	var lines := _wrap(help, TEXT_WIDTH, 2)
	for i in lines.size():
		_text(_small, SMALL, lines[i], 320.0, TEXT_BASELINE + i * 18.0, BONE, 0)


func _draw_footer() -> void:
	var accept := _button("accept")
	var x := 24.0
	if _menu_open:
		x = _hint(x, [UP, DOWN], "Choose")
		x = _hint(x, [accept], "Select")
		_hint(x, [_button("back")], "Back")
		return
	if _searching and _using == PAD:
		_draw_letters()
		return
	var some := not _shown.is_empty()
	if some and _games[_selected].problem.is_empty() and not _searching:
		x = _hint(x, [accept], "Play" if not _games[_selected].streaming else "Watch")
	if _shown.size() > 1:
		x = _hint(x, [LEFT, RIGHT], "Choose")
	if some:
		_text(_small, SMALL, "%d of %d" % [_shown.find(_selected) + 1, _shown.size()],
			616.0, FOOT_BASELINE, MIST, 1)
	if _searching:
		return
	if some and not _games[_selected].streaming:  # a streaming service stays on its tape
		x = _hint(x, [UP, DOWN], _design_words(_games[_selected].id))
	if _library.narrowed():
		var all := "All games"
		if _library.streaming:
			all = "Games" if _library.query.strip_edges().is_empty() else "All services"
		x = _hint(x, [_button("clear")], all)
	_hint(x, [_button("menu")], "Menu")


## Top right of the games list, always: the code that makes a phone a controller (the
## guide's own, _code_text), with what to do with it beside it, the address to type
## where there is no camera, and how many phones are in. A phone already in leaves the
## code up, for the next player's. While the console's own Wi-Fi is up with no phone on
## it, the code joins that first; with no network, or the port taken, an empty frame
## says so. A notice across the top moves it all down, as it does the list's buttons.
##
## The words end beside the code, over the row, in at most four lines: a fifth would
## be over the cartridges to the right. Each is kept shorter than LIST_CODE_WORDS, but
## for a long address.
func _draw_phone_code() -> void:
	var down := TOOLS_LINE + 5.0 if not _notice.is_empty() else 0.0
	var square := Rect2(LIST_CODE.position + Vector2(0.0, down), LIST_CODE.size)
	var what: String = _remote.code_kind()
	if what != "code" and what != "join":
		_canvas.draw_rect(Rect2(square.position * U, square.size * U), FIELD)  # the frame's own ground, over the row
	_draw_scan(what, square, "list")
	var hotspot: Dictionary = _remote.hotspot
	var phones: int = _remote.phones()
	var lines: Array = []  # the words, each with its colour
	match what:
		"code":
			var address: String = _remote.address().trim_prefix("http://")
			if not hotspot.is_empty():
				address = "%s:%d" % [hotspot.address, _remote.PORT]
			lines = [["Scan to play", BONE], ["with a phone", BONE], [address, MIST]]
			if phones > 0:
				lines.append(["%d connected" % phones, MIST])
		"join":  # its own Wi-Fi: a phone's camera offers to join it
			lines = [["Scan to join", BONE], [hotspot.ssid, BONE],
				["Password:", MIST], [hotspot.password, MIST]]
		"soon":  # the console's own Wi-Fi is coming up
			lines = [["Getting ready", BONE], ["for phones", BONE]]
		"no network":
			lines = [["Phones need", BONE], ["a network", BONE], ["Menu, Wi-Fi", MIST]]
		_:
			lines = [["Phones cannot", BONE], ["connect yet", BONE], ["Port %d" % _remote.PORT, MIST]]
	var right := square.position.x - LIST_CODE_GAP
	for i in lines.size():
		var baseline := TOOLS_BASELINE + down + i * TOOLS_LINE
		var wide := _width(_small, SMALL, lines[i][0])
		if wide > LIST_CODE_WORDS:
			_box(roundf(right - wide) - 3.0, baseline - 13.0, wide + 6.0, 17.0, FIELD)
		var width := _text(_small, SMALL, lines[i][0], right, baseline, lines[i][1], 1)
		if what == "code" and i == 3:  # a phone before the count, as on a game's own line
			var picture := _input_picture("phones")
			_canvas.draw_texture(picture,
				Vector2(roundf(right - width) - 4.0 - picture.get_width() / U, baseline - 11.0) * U, MIST)


func _draw_notice(bleed: Rect2) -> void:
	var top := bleed.position.y
	_canvas.draw_rect(Rect2(bleed.position.x, top, bleed.size.x, 24.0 * U - top), BEZEL)
	var text := _notice
	if _width(_small, SMALL, text) > 600.0:
		text = _ellipsis(_small, SMALL, text, 600.0)
	_text(_small, SMALL, text, 320.0, 16.0, SHELL, 0)


func _draw_menu(bleed: Rect2) -> void:
	_canvas.draw_rect(bleed, _veil())
	var shown := mini(_menu_rows.size(), MENU_SHOWN)
	var size := Vector2(MENU_WIDTH, shown * MENU_ROW + 14.0)
	var at := ((GRID - size) / 2.0).round()
	_box(at.x + 4.0, at.y + 4.0, size.x, size.y, Color(0, 0, 0, 0.35))
	_box(at.x, at.y, size.x, size.y, BEZEL)
	_box(at.x + 3.0, at.y + 3.0, size.x - 6.0, size.y - 6.0, SHELL)
	for i in shown:
		var index := _menu_top + i
		var row := _menu_rows[index]
		var top := at.y + 7.0 + i * MENU_ROW
		var colour := BONE
		if index == _menu_row:  # the chosen row is shown in reverse
			_box(at.x + 7.0, top, size.x - 14.0, MENU_ROW, BONE)
			colour = SHELL
		_text(_small, SMALL, row.name, at.x + 16.0, top + 17.0, colour)
		var value := _row_value(row)
		if not value.is_empty():
			_text(_small, SMALL, value, at.x + size.x - 16.0, top + 17.0,
				colour if index == _menu_row else MIST, 1)
	# More rows above or below: a tab on the frame, in the middle, saying how many. A
	# bare arrow there was missed: Restart and Factory reset were taken for not there.
	if _menu_top > 0:
		_frame_tab(at.x + size.x / 2.0, at.y, UP, _menu_top)
	if _menu_top + shown < _menu_rows.size():
		_frame_tab(at.x + size.x / 2.0, at.y + size.y, DOWN, _menu_rows.size() - _menu_top - shown)


## A tab on the menu's frame at `edge` (its top or its bottom), outside it: an arrow
## and how many rows are past that edge.
func _frame_tab(x: float, edge: float, way: int, count: int) -> void:
	var words := "%d more" % count
	var width := 6.0 + 7.0 + 4.0 + _width(_small, SMALL, words) + 6.0
	var height := 16.0
	var top := edge - 3.0 if way == DOWN else edge + 3.0 - height  # over the frame's border
	var left := roundf(x - width / 2.0)
	_box(left, top, width, height, BEZEL)
	var middle := left + 6.0 + 3.0  # of the arrow, seven squares wide at the back
	for k in 4:  # four bars, widest at the back
		_box(middle - k, top + 6.0 + (3 - k if way == DOWN else k), 2.0 * k + 1.0, 1.0, SHELL)
	_text(_small, SMALL, words, left + 6.0 + 7.0 + 4.0, top + 13.0, SHELL)


## A small triangle on the menu's frame, pointing to the rows past its edge.
func _frame_arrow(x: float, y: float, way: int) -> void:
	_box(x - 9.0, y - 3.0, 18.0, 9.0, BEZEL)
	for k in 4:  # four bars, widest at the back
		var length := 2.0 * k + 1.0
		var bar_y := y - 2.0 + k if way == UP else y + 4.0 - k
		_box(x - k - 0.5, bar_y, length, 1.0, SHELL)


# ------------------------------------------------------------- the controller guide

func _draw_guide(bleed: Rect2, band: float) -> void:
	_draw_band(bleed, band, GUIDE_BAND_TOP, GUIDE_BAND_HEIGHT)
	if band < 1.0:
		return
	_text(_big, BIG, _guide.title(), 320.0, GUIDE_TITLE_BASELINE, BONE, 0)
	_draw_guide_picture(_guide.picture())
	if _guide.page == Guide.PHONE:
		var second := _code_text("code")
		match _guide.setup_step():
			Guide.JOIN:  # the second code's squares, ahead: it is there the moment a phone joins
				_warm_code(second)
			Guide.OPEN:
				if _code_grids.has(second):  # not over the first code, in the moment before
					_draw_new_code(GUIDE_PICTURE)
	_draw_steps(_guide.steps(_button("accept")), _guide.note())
	_draw_status(_guide.status())

	var x := 24.0
	var last: bool = _guide.page == Guide.PAGES - 1
	var does: String = _guide.accept_does()
	var next: String = {"wifi": "Choose Wi-Fi", "games": "Open the games"}.get(does, "Next")
	x = _hint(x, [_button("accept")], "Done" if last else next)
	if _guide.page > 0:
		x = _hint(x, [LEFT], "Back")
	if not last and does != "games":  # there, OK is the way out already
		_hint(x, [_button("menu")], "Skip" if _guide.first_run else "Close")
	_text(_small, SMALL, "Page %d of %d" % [_guide.page + 1, Guide.PAGES], 616.0, FOOT_BASELINE, MIST, 1)


## Numbered steps and the smaller words under them, right of the guide's picture and as
## one block level with it, as the guide and the Make a game screen show them.
func _draw_steps(texts: Array, under: String) -> void:
	var text_left := GUIDE_TEXT_LEFT + 24.0
	var steps: Array = []
	for step: String in texts:
		steps.append(_wrap(step, GUIDE_TEXT_LEFT + GUIDE_TEXT_WIDTH - text_left, 2))
	var note := _wrap(under, GUIDE_TEXT_WIDTH, 4)
	var height := note.size() * TEXT_LINE
	for lines: Array in steps:
		height += lines.size() * TEXT_LINE + GUIDE_STEP_GAP
	if not steps.is_empty():
		height += GUIDE_NOTE_GAP - GUIDE_STEP_GAP
	var y := roundf(GUIDE_PICTURE.get_center().y - height / 2.0)
	for i in steps.size():
		_box(GUIDE_TEXT_LEFT, y + 1.0, 16.0, 16.0, BEZEL)
		_text(_small, SMALL, str(i + 1), GUIDE_TEXT_LEFT + 8.5, y + 14.0, SHELL, 0)
		for line: String in steps[i]:
			_text(_small, SMALL, line, text_left, y + 14.0, BONE)
			y += TEXT_LINE
		y += GUIDE_STEP_GAP
	if not steps.is_empty():
		y += GUIDE_NOTE_GAP - GUIDE_STEP_GAP
	for line in note:
		_text(_small, SMALL, line, GUIDE_TEXT_LEFT, y + 14.0, MIST)
		y += TEXT_LINE


## What has been seen so far, under the band, with a mark before it: a tick, a square
## that blinks while something is looked for, or a still one when something is wrong.
## `status` is the words, then Guide.WAIT, GOOD or BAD (wifi.gd uses the same values).
func _draw_status(status: Array) -> void:
	var words: String = status[0]
	if _width(_small, SMALL, words) > 560.0:
		words = _ellipsis(_small, SMALL, words, 560.0)
	var left := roundf(320.0 - (_width(_small, SMALL, words) + 16.0) / 2.0)
	var colour := BONE
	match status[1]:
		Guide.GOOD:
			for row in TICK_ROWS.size():
				for column in TICK_ROWS[row].length():
					if TICK_ROWS[row][column] == "#":
						_box(left - 2.0 + column, GUIDE_STATUS_BASELINE - 9.0 + row, 1.0, 1.0, PANEL)
		Guide.WAIT:
			colour = MIST
			if _blink:
				_box(left, GUIDE_STATUS_BASELINE - 8.0, 6.0, 6.0, MIST)
		_:
			colour = BEZEL
			_box(left, GUIDE_STATUS_BASELINE - 8.0, 6.0, 6.0, BEZEL)
	_text(_small, SMALL, words, left + 16.0, GUIDE_STATUS_BASELINE, colour)


## Marks the guide's code as its second: a tag over its top edge, and for the first
## seconds a frame round it that blinks. The two codes look alike, and the console's
## first owner did not see that one had taken the other's place (4 Dec 2026).
func _draw_new_code(square: Rect2) -> void:
	if Time.get_ticks_msec() / 1000.0 - _code_new_at < NEW_CODE_BLINKS and _blink:
		var frame := square.grow(5.0)
		_box(frame.position.x, frame.position.y, frame.size.x, 3.0, BEZEL)
		_box(frame.position.x, frame.end.y - 3.0, frame.size.x, 3.0, BEZEL)
		_box(frame.position.x, frame.position.y, 3.0, frame.size.y, BEZEL)
		_box(frame.end.x - 3.0, frame.position.y, 3.0, frame.size.y, BEZEL)
	var words := "NEW CODE"
	var wide := _width(_small, SMALL, words) + 14.0
	var left := roundf(square.get_center().x - wide / 2.0)
	_box(left, square.position.y - 11.0, wide, 18.0, BEZEL)
	_text(_small, SMALL, words, square.get_center().x, square.position.y + 3.0, SHELL, 0)


## The square beside the steps: the code to scan, or a picture.
func _draw_guide_picture(what: String) -> void:
	var square := GUIDE_PICTURE
	match what:
		"code", "join", "soon", "no network", "port in use":
			_draw_scan(what, square, "guide")
		"done":  # a tick where the codes were: nothing is left to scan
			var cell := 12.0
			var top: String = TICK_ROWS[0]
			var across := Vector2(top.length(), TICK_ROWS.size()) * cell
			var corner := (square.get_center() - across / 2.0).round()
			for row in TICK_ROWS.size():
				for column in TICK_ROWS[row].length():
					if TICK_ROWS[row][column] == "#":
						_box(corner.x + column * cell, corner.y + row * cell, cell, cell, PANEL)
		"pad":
			if _pad_art == null:
				_pad_art = _art(PAD_ROWS, {"B": BONE, "M": MIST.darkened(0.25), "K": SHELL, "C": BEZEL, "T": PANEL}, 6)
			_canvas.draw_texture(_pad_art, (square.get_center() - _pad_art.get_size() / U / 2.0).round() * U)
		"console":
			if _icon_art == null:
				var icon := Image.load_from_file(ProjectSettings.globalize_path("res://art/icon.png"))
				if icon != null:
					icon.resize(icon.get_width() * 5 * int(U), icon.get_height() * 5 * int(U), Image.INTERPOLATE_NEAREST)
					_icon_art = ImageTexture.create_from_image(icon)
			if _icon_art != null:
				_canvas.draw_texture(_icon_art, (square.get_center() - _icon_art.get_size() / U / 2.0).round() * U)


## A code for a phone to scan, in the middle of `square` and as big as fits it: the
## remote's address ("code") or the console's own Wi-Fi ("join"). With neither to show
## ("soon", "no network", "port in use"), an empty frame of dashes where the code will
## be, with why inside it. `where` names the place it is drawn, which keeps its code
## (_code_for).
func _draw_scan(what: String, square: Rect2, where: String) -> void:
	if what == "code" or what == "join":
		_draw_code_art(_code_for(where, _code_text(what), square.size.x), square)
		return
	var dash := Color(BONE, 0.3)
	for k in range(0, int(square.size.x), 12):
		var length := minf(6.0, square.size.x - k)
		_box(square.position.x + k, square.position.y, length, 3.0, dash)
		_box(square.position.x + k, square.end.y - 3.0, length, 3.0, dash)
		_box(square.position.x, square.position.y + k, 3.0, length, dash)
		_box(square.end.x - 3.0, square.position.y + k, 3.0, length, dash)
	var said: String = "Code coming" if what == "soon" else what[0].to_upper() + what.substr(1)
	var words := _wrap(said, square.size.x - 16.0, 2)
	var baseline := square.get_center().y + 5.0 - (words.size() - 1) * TEXT_LINE / 2.0
	for i in words.size():
		_text(_small, SMALL, words[i], square.get_center().x, baseline + i * TEXT_LINE, MIST, 0)


## A QR code made by _code_for, in the middle of `square`, with its shadow. Nothing
## while it is still being made.
func _draw_code_art(art: ImageTexture, square: Rect2) -> void:
	if art == null:
		return
	var side := art.get_width() / U
	var at := (square.get_center() - Vector2(side, side) / 2.0).round()
	# Its shadow, down and to the right: only the two strips that show past the code.
	_box(at.x + side, at.y + 4.0, 4.0, side, Color(0, 0, 0, 0.35))
	_box(at.x + 4.0, at.y + side, side - 4.0, 4.0, Color(0, 0, 0, 0.35))
	_canvas.draw_texture(art, at * U)


## What the TV's code says: the remote's address ("code"), on the console's own Wi-Fi
## while it is up, with the secret that trusts the phone that scans it; or what joins
## that Wi-Fi ("join"), which a phone's camera offers to do.
func _code_text(what: String) -> String:
	var hotspot: Dictionary = _remote.hotspot
	if what == "join":
		return "WIFI:T:WPA;S:%s;P:%s;;" % [_qr_escape(hotspot.ssid), _qr_escape(hotspot.password)]
	# With the secret that trusts the phone that scans it (remote.gd, pairing).
	if not hotspot.is_empty():
		return _remote.pair_address("http://%s:%d" % [hotspot.address, _remote.PORT])
	return _remote.pair_address()


static func _qr_escape(text: String) -> String:
	for mark in ["\\", ";", ",", ":", "\""]:
		text = text.replace(mark, "\\" + mark)
	return text


# ------------------------------------------------------------------ the setup hotspot

## Each frame: with no network for a few seconds, asks wifi.py to join a saved
## network or raise the console's own; with its own up and another network come (a
## cable), takes it down; and with its own up and no one on it, asks for a look for a
## saved network now and then.
func _watch_network(delta: float) -> void:
	if not _hotspot_job.is_empty():
		if OS.is_process_running(_hotspot_pid):
			return
		var answer: Variant = null
		if FileAccess.file_exists(_hotspot_out):
			answer = JSON.parse_string(FileAccess.get_file_as_string(_hotspot_out))
			DirAccess.remove_absolute(_hotspot_out)
		var job := _hotspot_job
		_hotspot_job = ""
		_offline = 0.0
		if job == "rejoin":
			_rejoined(answer)
			return
		if job != "setup":
			return
		var good: bool = answer is Dictionary and answer.get("ok", false) == true
		if good and answer.get("hotspot") is Dictionary and not answer.hotspot.is_empty():
			print("[menu] no network: the console's own Wi-Fi is up (%s)" % answer.hotspot.ssid)
			_remote.own_wifi_coming = true
			_hotspot_wait = _hotspot_after
			_set_hotspot(answer.hotspot)
			_rejoin_every = _rejoin_after
			_rejoin_wait = _rejoin_every
			if answer.get("why") == "raised":
				if _wifi != null:  # left open with no network, and nobody to press anything
					_close_wifi()
				if _children != null and _children.asking:
					# It came up by itself, and a console with no network and only phones
					# could not answer it: the guide joins a phone first, and asks it
					# again as it closes.
					_children = null
				if _guide == null and _nothing_open():
					if _resting:
						_wake()
					_open_guide(not Guide.seen())
					_guide_for_hotspot = true
		else:
			# Nothing raised. wifi.py says to wait (a cable or a saved network is coming
			# up), or it cannot raise one (no radio): then a cable is the only way, and the
			# guide says so. Either way, asked again in a while.
			print("[menu] no network: no hotspot raised (%s)" % (answer.get("why", "no answer") if answer is Dictionary else "no answer"))
			_hotspot_wait = maxf(_hotspot_after, HOTSPOT_AGAIN)
			var no_radio: bool = answer is Dictionary and answer.get("why") == "no wifi"
			if _remote.own_wifi_coming != good or _remote.no_radio != no_radio:
				_remote.own_wifi_coming = good
				_remote.no_radio = no_radio
				_tell_phones()
				_canvas.queue_redraw()
		return
	var address: String = _remote.address()
	if _remote.hotspot.is_empty() and address.begins_with("http://10.42.0.") and not _hotspot_asked:
		# On NetworkManager's shared network: the console's own Wi-Fi was up before this
		# menu started (it starts again after each game). Ask for its name and password.
		_hotspot_asked = true
		_start_hotspot_job("setup")
	elif _remote.hotspot.is_empty():
		# The Wi-Fi screen keeps the network to itself while it works, and for a while
		# after (a press there starts the wait again).
		var free: bool = _wifi == null or _wifi.idle()
		if address.is_empty() and _remote.listening() and free and _leaving < 0.0:
			_offline += delta
			if _offline >= (_hotspot_wait if _wifi == null else _hotspot_after_wifi):
				_start_hotspot_job("setup")
		else:
			_offline = 0.0
			if not address.is_empty():
				_hotspot_wait = _hotspot_after
	elif not address.is_empty() and address != "http://%s:%d" % [_remote.hotspot.address, _remote.PORT] \
			and _wifi == null:
		print("[menu] a network came (%s): the console's own Wi-Fi goes" % address)
		_set_hotspot({})
		_start_hotspot_job("hotspot-down")
	elif _rejoin_wait >= 0.0 and _wifi == null and _leaving < 0.0 and not _remote.hotspot_client:
		_rejoin_wait -= delta
		if _rejoin_wait <= 0.0:
			_rejoin_wait = -1.0  # the answer says whether another look is worth it
			_start_hotspot_job("rejoin")


## A look for a saved network is over (wifi.py rejoin). One joined: the console is as it
## would have been had its router been there when it started, with the guide, if only
## the hotspot opened it and nobody has pressed anything since, closed again.
func _rejoined(answer: Variant) -> void:
	if not (answer is Dictionary) or not answer.get("ok", false):
		# Whatever is up now, the next frames find out: as at a start.
		print("[menu] own Wi-Fi: the look for a saved network failed (%s)" % (
			answer.get("detail", answer.get("why", "")) if answer is Dictionary else "no answer"))
		_set_hotspot({})
		_hotspot_asked = false
		return
	var why := str(answer.get("why", ""))
	if why == "saved":
		print("[menu] own Wi-Fi: %s is in reach again, and joined: the console's own Wi-Fi goes" % answer.get("ssid", ""))
		_set_hotspot({})
		_hotspot_asked = true  # known to be down, though the address is the old one for a moment yet
		if _guide != null and _guide_for_hotspot:
			_guide = null
			_guide_for_hotspot = false
			_idle = 0.0
			_tell_phones()
			_canvas.queue_redraw()
		return
	if not answer.get("hotspot", false):  # "not up": something else took it down
		print("[menu] own Wi-Fi: gone before the look (%s)" % why)
		_set_hotspot({})
		_hotspot_asked = false
		return
	if why == "raised":  # the old one would not come back: a new name and password
		print("[menu] own Wi-Fi: a new one is up (%s)" % answer.hotspot.ssid)
		_set_hotspot(answer.hotspot)
	if answer.get("again", false):
		_rejoin_every = minf(_rejoin_every * 2.0, REJOIN_LONGEST)
		_rejoin_wait = _rejoin_every
		print("[menu] own Wi-Fi: no saved network joined (%s); the next look in %d s" % [why, int(_rejoin_every)])
	else:
		print("[menu] own Wi-Fi: no more looks for a saved network (%s)" % why)


func _start_hotspot_job(job: String) -> void:
	var folder := OS.get_environment("XDG_RUNTIME_DIR")
	if folder.is_empty():
		folder = OS.get_user_data_dir()
	_hotspot_out = folder.path_join("console-hotspot-%d.json" % Time.get_ticks_usec())
	var script := ProjectSettings.globalize_path("res://").path_join("../wifi.py").simplify_path()
	_hotspot_pid = OS.create_process("python3", PackedStringArray([script, job, "--out=" + _hotspot_out]))
	_hotspot_job = job if _hotspot_pid >= 0 else ""


func _set_hotspot(hotspot: Dictionary) -> void:
	_remote.hotspot = hotspot
	_remote.hotspot_client = false
	_tell_phones()
	_canvas.queue_redraw()


## Whether a phone has joined the console's own Wi-Fi: an address the kernel has heard
## from on its device, in the ARP table, which anyone may read. With CONSOLE_WIFI_FAKE,
## the stand-in's "clients".
func _hotspot_client() -> bool:
	var fake := OS.get_environment("CONSOLE_WIFI_FAKE")
	if not fake.is_empty():
		var state: Variant = JSON.parse_string(FileAccess.get_file_as_string(fake))
		return state is Dictionary and int(state.get("clients", 0)) > 0
	var file := FileAccess.open("/proc/net/arp", FileAccess.READ)
	if file == null:
		return false
	var device: String = _remote.hotspot.get("device", "wlan0")
	while not file.eof_reached():
		# IP address, HW type, Flags, HW address, Mask, Device. 0x2: an answer was heard.
		var parts := file.get_line().split(" ", false)
		if parts.size() >= 6 and parts[5] == device and parts[2] == "0x2":
			return true
	return false


## The QR code of `text` for the place named `where`, to fit a square `room` grid
## squares across. A place keeps its code until it asks for another text, or the
## colours it is drawn in change. In the theme's band and text colours, the darker as
## the squares, as a phone's camera wants; in the case's charcoal and bone when those
## two are too alike for every camera to read. Null if the text is too long for a code.
##
## A new text's squares are worked out on another thread (_take_code), as that takes
## this Pi long enough for the row to stutter. Until they are, the place shows the code
## it had: none the first time, and the last one after a phone has paired.
func _code_for(where: String, text: String, room: float) -> ImageTexture:
	var light := BONE if _lighter(BONE, SHELL) else SHELL
	var dark := SHELL if light == BONE else BONE
	if Colours.contrast(light, dark) < 7.0:
		light = CASE_BONE
		dark = Color("222326")
	var of := "%s %s %s %d" % [text, light.to_html(), dark.to_html(), int(room)]
	var kept: Dictionary = _codes.get(where, {})
	if kept.get("of", "") != of:
		if not _code_grids.has(text):
			if _code_job < 0:
				_code_job_text = text
				_code_job_made = []
				var made := _code_job_made
				_code_job = WorkerThreadPool.add_task(func() -> void: made.append(QrCode.modules(text)))
			return kept.get("art")
		kept = {"of": of, "art": _make_code(_code_grids[text], room, light, dark)}
		_codes[where] = kept
	return kept.art


## Has a text's squares worked out before a place asks for its code, if the other
## thread is free: the guide's second code, while its first still shows.
func _warm_code(text: String) -> void:
	if text.is_empty() or _code_grids.has(text) or _code_job >= 0:
		return
	_code_job_text = text
	_code_job_made = []
	var made := _code_job_made
	_code_job = WorkerThreadPool.add_task(func() -> void: made.append(QrCode.modules(text)))


## Each frame: takes the squares the other thread has worked out, and draws again so
## the code made of them shows.
func _take_code() -> void:
	if _code_job < 0 or not WorkerThreadPool.is_task_completed(_code_job):
		return
	WorkerThreadPool.wait_for_task_completion(_code_job)
	_code_job = -1
	if _code_grids.size() >= 4:  # each phone that pairs brings a new text
		_code_grids.clear()
	_code_grids[_code_job_text] = _code_job_made[0] if not _code_job_made.is_empty() else []
	_canvas.queue_redraw()
	if _card != null:
		_card.queue_redraw()


## A QR code of those squares as big as fits `room` grid squares, with each of its
## squares a whole number of grid squares.
func _make_code(grid: Array, room: float, light: Color, dark: Color) -> ImageTexture:
	if grid.is_empty():
		return null
	var across := grid.size() + CODE_QUIET * 2
	var scale := maxi(int(floorf(room / across)), 1) * int(U)
	var image := Image.create(across * scale, across * scale, false, Image.FORMAT_RGBA8)
	image.fill(light)
	for y in grid.size():
		for x in grid.size():
			if grid[y][x] == 1:
				image.fill_rect(Rect2i((x + CODE_QUIET) * scale, (y + CODE_QUIET) * scale, scale, scale), dark)
	return ImageTexture.create_from_image(image)


## Pixel art from rows of letters, each pixel `grow` grid squares across.
func _art(rows: Array, colours: Dictionary, grow: int) -> ImageTexture:
	var scale := grow * int(U)
	var image := Image.create(String(rows[0]).length() * scale, rows.size() * scale, false, Image.FORMAT_RGBA8)
	for y in rows.size():
		var row: String = rows[y]
		for x in row.length():
			if colours.has(row[x]):
				image.fill_rect(Rect2i(x * scale, y * scale, scale, scale), colours[row[x]])
	return ImageTexture.create_from_image(image)


# ------------------------------------------------------------------ the Wi-Fi screen

const WIFI_ROWS := 7  # networks shown at once
const WIFI_ROW := 24.0
const WIFI_LIST := Rect2(150, 81, 340, WIFI_ROWS * WIFI_ROW)
const LOCK_ROWS := [
	".###.",
	"#...#",
	"#...#",
	"#####",
	"##.##",
	"#####",
]


# ------------------------------------------------------------- the Bluetooth screen

func _draw_bluetooth(bleed: Rect2) -> void:
	_draw_band(bleed, 1.0, GUIDE_BAND_TOP, GUIDE_BAND_HEIGHT)
	_text(_big, BIG, "Bluetooth controllers", 320.0, GUIDE_TITLE_BASELINE, BONE, 0)
	var top := GUIDE_BAND_TOP + 30.0
	match _bluetooth.state:
		Bluetooth.LOOKING:
			_text(_small, SMALL, "Looking for controllers in pairing mode", 320.0, top + 30.0, BONE, 0)
			_text(_small, SMALL, "Put one in it now: often a button held until a light flashes.", 320.0,
				top + 30.0 + TEXT_LINE, MIST, 0)
		Bluetooth.WORKING:
			_text(_small, SMALL, "Working on %s" % _bluetooth.working_on, 320.0, top + 30.0, BONE, 0)
		Bluetooth.LIST:
			var rows: Array = _bluetooth.rows()
			var shown := mini(rows.size(), 6)
			var first := clampi(_bluetooth.row - shown + 1, 0, maxi(rows.size() - shown, 0))
			for i in shown:
				var index := first + i
				var y := top - 8.0 + i * MENU_ROW
				var colour := BONE
				if index == _bluetooth.row:
					_box(150.0, y, 340.0, MENU_ROW, BONE)
					colour = SHELL
				_text(_small, SMALL, rows[index][0], 162.0, y + 17.0, colour)
			if not _bluetooth.said.is_empty():
				var lines := _wrap(_bluetooth.said, 560.0, 2)
				for i in lines.size():
					_text(_small, SMALL, lines[i], 320.0, GUIDE_STATUS_BASELINE + i * TEXT_LINE, MIST, 0)
			var x := _hint(24.0, [UP, DOWN], "Choose")
			x = _hint(x, [_button("accept")], _bluetooth.action())
			_hint(x, [_button("back")], "Back")


## The Bluetooth screen closing: with nothing paired, the radio goes off again, since
## it shares the 2.4 GHz band with the Wi-Fi.
func _close_bluetooth() -> void:
	if _bluetooth.paired.is_empty():
		OS.create_process("sudo", ["-n", "/usr/local/sbin/console-bluetooth", "off"])
	_bluetooth = null


# ----------------------------------------------------------------- the Sound screen

## sound.json, as session.py reads it (read_sound there).
static func read_sound() -> Dictionary:
	var path := Guide.seen_file().get_base_dir().path_join("sound.json")
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(path)) if FileAccess.file_exists(path) else null
	var sound: Dictionary = data if data is Dictionary else {}
	if not sound.get("output") in SOUND_OUTPUTS:
		sound.output = "auto"
	sound.blips = sound.get("blips", true) != false
	return sound


## The three rows' words: where sound goes (and, for Auto, where that is now), the
## blips, the test.
func _sound_words() -> Array:
	var output: String = SOUND_NAMES[_sound_settings.output]
	if _sound_settings.output == "auto":
		output += " (%s)" % SOUND_CARDS.get(OS.get_environment("ALSA_CARD"), "the system's own")
	return ["Sound goes to: " + output, "Menu sounds: " + ("On" if _sound_settings.blips else "Off"),
		"Play a test sound"]


## Left and right change a row. A new output, or the blips turned on or off, takes the
## menu starting again (session.py chooses the card as it starts it), back on this
## screen with a test sound.
func _sound_press(what: String) -> void:
	match what:
		"up":
			_sound_row = wrapi(_sound_row - 1, 0, 3)
		"down":
			_sound_row = wrapi(_sound_row + 1, 0, 3)
		"left", "right":
			if _sound_row == 0:
				var at := SOUND_OUTPUTS.find(_sound_settings.output)
				_sound_settings.output = SOUND_OUTPUTS[wrapi(at + (1 if what == "right" else -1), 0, SOUND_OUTPUTS.size())]
			elif _sound_row == 1:
				_sound_settings.blips = not _sound_settings.blips
			else:
				return
			var path := Guide.seen_file().get_base_dir().path_join("sound.json")
			DirAccess.make_dir_recursive_absolute(path.get_base_dir())
			var file := FileAccess.open(path + ".part", FileAccess.WRITE)
			if file != null:
				file.store_string(JSON.stringify(_sound_settings) + "\n")
				file.close()
				DirAccess.rename_absolute(path + ".part", path)
			_leave({"action": "sound"})
		"accept":
			if _sound_row == 2 and _sound != null:
				_sound.play("menu", -6.0)
		"back", "menu":
			_sound_open = false


func _draw_sound(bleed: Rect2) -> void:
	_draw_band(bleed, 1.0, GUIDE_BAND_TOP, GUIDE_BAND_HEIGHT)
	_text(_big, BIG, "Sound", 320.0, GUIDE_TITLE_BASELINE, BONE, 0)
	var words := _sound_words()
	for i in words.size():
		var top := GUIDE_BAND_TOP + 40.0 + i * 30.0
		var colour := BONE
		if i == _sound_row:
			_box(150.0, top - 19.0, 340.0, 26.0, BONE)
			colour = SHELL
		_text(_small, SMALL, words[i], 166.0, top, colour)
	_text(_small, SMALL, "A change starts the menu again, with a test sound.", 320.0,
		GUIDE_BAND_TOP + 150.0, MIST, 0)
	var x := _hint(24.0, [UP, DOWN], "Choose")
	x = _hint(x, [LEFT, RIGHT], "Change")
	_hint(x, [_button("back")], "Done")


# ------------------------------------------------------------ the For children screen

## The question, Yes and No under it, and what the one chosen does. Asked by itself,
## it says where to change the answer later.
func _draw_children(bleed: Rect2, band: float) -> void:
	_draw_band(bleed, band, GUIDE_BAND_TOP, GUIDE_BAND_HEIGHT)
	if band < 1.0:
		return
	_text(_big, BIG, _children.title(), 320.0, GUIDE_TITLE_BASELINE, BONE, 0)
	for i in 2:
		var top := GUIDE_BAND_TOP + 40.0 + i * 30.0
		var colour := BONE
		if i == _children.row:
			_box(240.0, top - 19.0, 160.0, 26.0, BONE)
			colour = SHELL
		_text(_small, SMALL, "Yes" if i == ForChildren.YES else "No", 320.0, top, colour, 0)
	var lines := _wrap(_children.does(), 460.0, 3)
	for i in lines.size():
		_text(_small, SMALL, lines[i], 320.0, GUIDE_BAND_TOP + 116.0 + i * TEXT_LINE, MIST, 0)
	if _children.asking:
		_text(_small, SMALL, "Menu, then For children, changes it at any time.", 320.0,
			GUIDE_BAND_TOP + 186.0, BONE, 0)
	var x := _hint(24.0, [UP, DOWN], "Yes or no")
	x = _hint(x, [_button("accept")], "Done")
	if not _children.asking:
		_hint(x, [_button("back")], "Leave it as it was")


# ------------------------------------------------------------------ the Theme screen

# The theme and its five colours down the left, the copy of the games list on the right.
const THEME_LEFT := 36.0
const THEME_WIDTH := 330.0
const THEME_TOP := 84.0
const THEME_ROW := 26.0
const THEME_CARD := Rect2(390.0, 84.0, 640.0 / 3.0, 120.0)  # a third of the screen
const SWATCH := 20.0  # a square of the grid of colours, and the gap after it


## Draws in these colours (theme.gd's ten) from now on.
func _use_colours(colours: Dictionary) -> void:
	_colours = colours
	SHELL = colours.shell
	BEZEL = colours.bezel
	PANEL = colours.panel
	FIELD = colours.field
	FIELD_DARK = colours["field-dark"]
	FIELD_LIGHT = colours["field-light"]
	BONE = colours.bone
	MIST = colours.mist


## The theme changed: the menu, its background, the pictures made in the old colours,
## and the phones' remote take the new one.
func _set_colours(colours: Dictionary) -> void:
	_use_colours(colours)
	_pad_art = null
	_lock_art.clear()
	if not _resting:
		RenderingServer.set_default_clear_color(FIELD)
	_shelf.set_colours(colours)
	for game in _games:  # a label made for a game with no cover is in the theme's colours
		if not game.has("cover_path") and not game in _covers_left:
			game.cover = _blank_cover(game)
			_shelf.set_cover(game.id, game.cover)
			if _card_shelf != null:
				_card_shelf.set_cover(game.id, game.cover)
	_remote.set_theme(Colours.hex(colours))


## Whether `a` is lighter than `b`, as an eye sees it.
static func _lighter(a: Color, b: Color) -> bool:
	return a.srgb_to_linear().get_luminance() > b.srgb_to_linear().get_luminance()


## What covers the screen behind a box over it (the system menu, a code, a question):
## black, or white in a theme whose text is dark, so the hints drawn over it still read.
func _veil() -> Color:
	return Color(0, 0, 0, 0.6) if _lighter(BONE, FIELD) else Color(1, 1, 1, 0.6)


func _open_theme() -> void:
	_warm_letters()
	_theme = Colours.new(Colours.read())
	_card.visible = true
	# The copy's shelf: a second one that stands still, in a view of its own the size
	# of the copy, drawn again only when the colours on show change (_draw_card).
	_card_view = SubViewport.new()
	_card_view.own_world_3d = true
	_card_view.transparent_bg = true
	_card_view.render_target_update_mode = SubViewport.UPDATE_ONCE
	_card.add_child(_card_view)
	_card_shelf = _new_shelf()
	_card_shelf.still = true
	_card_view.add_child(_card_shelf)
	_card_made = ""
	_fill(_card_shelf)
	_place_card()


func _close_theme() -> void:
	_theme = null
	_card.visible = false
	_card_view.queue_free()
	_card_view = null
	_card_shelf = null


## Puts the copy of the games list where THEME_CARD is, inside the TV's margin as the
## rest is drawn (_draw_screen).
func _place_card() -> void:
	var scale := 1.0 - int(_screen.get("margin", 0)) * 0.02
	var origin := ((_canvas.size - GRID * U * scale) / 2.0).floor()
	_card.position = (origin + THEME_CARD.position * U * scale).round()
	_card.size = (THEME_CARD.size * U * scale).round()
	if _card_view != null:
		_card_view.size = Vector2i(_card.size)
		_card_view.render_target_update_mode = SubViewport.UPDATE_ONCE


func _draw_theme(bleed: Rect2) -> void:
	_draw_band(bleed, 1.0, GUIDE_BAND_TOP, GUIDE_BAND_HEIGHT)
	_text(_big, BIG, "Theme", 320.0, GUIDE_TITLE_BASELINE, BONE, 0)
	if _theme.picking:
		_draw_theme_grid()
	else:
		_draw_theme_rows()

	# The copy's frame and shadow, as the chosen cover has; _draw_card fills it.
	var card := THEME_CARD
	_box(card.position.x + 3.0, card.position.y + 3.0, card.size.x + 2.0, card.size.y + 2.0, Color(0, 0, 0, 0.35))
	_box(card.position.x - 1.0, card.position.y - 1.0, card.size.x + 2.0, card.size.y + 2.0, BONE)
	_text(_small, SMALL, "The games list", card.get_center().x, card.end.y + 24.0, MIST, 0)
	_card.queue_redraw()

	var words: String = _theme.about()
	if _width(_small, SMALL, words) > 600.0:
		words = _ellipsis(_small, SMALL, words, 600.0)
	_text(_small, SMALL, words, 320.0, GUIDE_STATUS_BASELINE,
		MIST if _theme.trouble().is_empty() else BEZEL, 0)

	var x := 24.0
	if _theme.picking:
		x = _hint(x, [LEFT, RIGHT, UP, DOWN], "Choose")
		x = _hint(x, [_button("accept")], "Use it")
		_hint(x, [_button("back")], "Cancel")
	else:
		x = _hint(x, [UP, DOWN], "Choose")
		x = _hint(x, [LEFT, RIGHT], "Change")
		if _theme.row > 0:
			x = _hint(x, [_button("accept")], "All colours")
		_hint(x, [_button("back")], "Done")


## The theme, then its five colours, each with its own square and code.
func _draw_theme_rows() -> void:
	var right := THEME_LEFT + THEME_WIDTH - 10.0
	for i in Colours.ROLES.size() + 1:
		var top := THEME_TOP + i * THEME_ROW
		var chosen: bool = i == _theme.row
		var colour := BONE
		if chosen:  # the chosen row is shown in reverse, as in the system menu
			_box(THEME_LEFT, top, THEME_WIDTH, THEME_ROW - 2.0, BONE)
			colour = SHELL
		if i == 0:
			_text(_small, SMALL, "Theme", THEME_LEFT + 10.0, top + 17.0, colour)
			_text(_small, SMALL, _theme.title(), right, top + 17.0, colour, 1)
			continue
		_text(_small, SMALL, Colours.ROLE_NAMES[Colours.ROLES[i - 1]], THEME_LEFT + 10.0, top + 17.0, colour)
		var shown: Color = _theme.colour(i)
		# A frame in the row's words' colour, so a square the band's colour still shows.
		_box(right - 26.0, top + 4.0, 26.0, 16.0, colour)
		_box(right - 24.0, top + 6.0, 22.0, 12.0, shown)
		_text(_small, SMALL, "#" + shown.to_html(false).to_upper(), right - 34.0, top + 17.0,
			colour if chosen else MIST, 1)


## The grid of colours for the row chosen, the square on show framed.
func _draw_theme_grid() -> void:
	var role: String = Colours.ROLES[_theme.row - 1]
	var shown: Color = _theme.colour(_theme.row)
	_text(_small, SMALL, "%s colour" % Colours.ROLE_NAMES[role], THEME_LEFT + 10.0, THEME_TOP + 17.0, BONE)
	_text(_small, SMALL, "#" + shown.to_html(false).to_upper(), THEME_LEFT + THEME_WIDTH - 10.0,
		THEME_TOP + 17.0, MIST, 1)
	var left := THEME_LEFT + roundf((THEME_WIDTH - Colours.COLUMNS * SWATCH + 3.0) / 2.0)
	var top := THEME_TOP + 28.0
	for y in Colours.SHADES.size():
		for x in Colours.COLUMNS:
			_box(left + x * SWATCH, top + y * SWATCH, SWATCH - 3.0, SWATCH - 3.0, Colours.swatch(Vector2i(x, y)))
	var at: Vector2i = _theme.at
	var corner := Vector2(left + at.x * SWATCH - 2.0, top + at.y * SWATCH - 2.0)
	var side := SWATCH + 1.0
	for edge: Rect2 in [Rect2(0, 0, side, 2), Rect2(0, side - 2.0, side, 2), Rect2(0, 0, 2, side), Rect2(side - 2.0, 0, 2, side)]:
		_box(corner.x + edge.position.x, corner.y + edge.position.y, edge.size.x, edge.size.y, BONE)


## The games list in the theme on show, a third of its size: the menu's own drawing,
## into the card (_canvas is the card meanwhile) in the theme's colours, over a shelf of
## its own in them.
func _draw_card() -> void:
	if _theme == null:
		return
	var colours: Dictionary = _theme.shown()
	var kept_canvas := _canvas
	var kept_colours := _colours
	_canvas = _card
	_use_colours(colours)
	var whole := Rect2(Vector2.ZERO, GRID * U)
	_card.draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE * _card.size.x / whole.size.x)
	_card.draw_rect(whole, FIELD)
	if _card_shelf != null:
		var made := str(colours)
		if made != _card_made:
			_card_made = made
			_card_shelf.set_colours(colours)
			_card_shelf.settle()
			_card_view.render_target_update_mode = SubViewport.UPDATE_ONCE
		_card.draw_texture_rect(_card_view.get_texture(), whole, false)
	_draw_list()
	_draw_phone_code()
	if not _notice.is_empty():
		_draw_notice(whole)
	_draw_footer()
	_use_colours(kept_colours)
	_canvas = kept_canvas


# -------------------------------------------------------------- the Licences screen

func _open_licences() -> void:
	_warm_letters()
	_licences = _wrap_plain(FileAccess.get_file_as_string("res://licences/LICENCES.md"))
	_licence_top = 0
	print("[menu] licences: %d lines" % _licences.size())


## Lines of at most LICENCE_CHARS characters, broken at spaces, in plain ASCII (the
## letters warmed are ASCII's: CLAUDE.md, "Render the letters before drawing them").
static func _wrap_plain(text: String) -> PackedStringArray:
	for pair: Array in [["**", ""], ["`", ""], ["\u00a9", "(c)"], ["\u00ae", "(R)"], ["\u2013", "-"],
			["\u2014", "-"], ["\u2018", "'"], ["\u2019", "'"], ["\u201c", "\""], ["\u201d", "\""],
			["\t", "    "], ["\r", ""]]:
		text = text.replace(pair[0], pair[1])
	# A paragraph's lines are joined first (the file breaks its own at its own width),
	# but not a list's items, numbered points, or a link, which keeps a line to itself.
	var lines := PackedStringArray()
	var joining := false
	for raw in text.split("\n"):
		var line := ""
		for i in raw.length():
			line += raw[i] if raw.unicode_at(i) < 127 else "?"
		line = line.trim_prefix("## ").trim_prefix("# ")
		var bare := line.strip_edges()
		var link := bare.begins_with("http")
		var starts := bare.is_empty() or link or bare[0] in ["-", "*", "/", "=", "("] or bare.left(1).is_valid_int()
		if joining and not starts and not lines.is_empty():
			lines[lines.size() - 1] += " " + bare
		else:
			lines.append(line)
		joining = not bare.is_empty() and not link and line.length() > 50
	var out := PackedStringArray()
	for line in lines:
		while line.length() > LICENCE_CHARS:
			var cut := line.rfind(" ", LICENCE_CHARS)
			if cut <= 0:
				cut = LICENCE_CHARS
			out.append(line.left(cut))
			line = line.substr(cut).strip_edges(true, false)
		out.append(line)
	return out


func _draw_licences(bleed: Rect2) -> void:
	_draw_band(bleed, 1.0, GUIDE_BAND_TOP, GUIDE_BAND_HEIGHT)
	_text(_big, BIG, "Licences", 320.0, GUIDE_TITLE_BASELINE, BONE, 0)
	for i in mini(LICENCE_SHOWN, _licences.size() - _licence_top):
		_text(_small, SMALL, _licences[_licence_top + i], 24.0,
			GUIDE_BAND_TOP + 20.0 + i * LICENCE_LINE, BONE)
	var x := _hint(24.0, [UP, DOWN], "Read on")
	x = _hint(x, [LEFT, RIGHT], "A page")
	_hint(x, [_button("back")], "Back")
	_text(_small, SMALL, "Line %d of %d" % [_licence_top + 1, _licences.size()], 616.0, FOOT_BASELINE, MIST, 1)


# ------------------------------------------------- setting up an unknown pad's buttons

## The layouts set up before (pads.txt), added for this run. session.py also hands them
## to the menu and to games in SDL_GAMECONTROLLERCONFIG.
func _load_pad_layouts() -> void:
	var path := Guide.seen_file().get_base_dir().path_join("pads.txt")
	if not FileAccess.file_exists(path):
		return
	for line in FileAccess.get_file_as_string(path).split("\n", false):
		Input.add_joy_mapping(line.strip_edges(), true)


## The first controller plugged in now that Godot has no layout for, or -1.
func _unknown_pad() -> int:
	for pad in Input.get_connected_joypads():
		if not Input.is_joy_known(pad):
			return pad
	return -1


## After each step of the pass; at the end, the layout is used and kept.
func _pad_setup_moved() -> void:
	if _pad_setup.done():
		var line: String = _pad_setup.line()
		var guid := line.get_slice(",", 0)
		Input.add_joy_mapping(line, true)
		var path := Guide.seen_file().get_base_dir().path_join("pads.txt")
		var kept := PackedStringArray()
		if FileAccess.file_exists(path):
			for old in FileAccess.get_file_as_string(path).split("\n", false):
				if old.get_slice(",", 0) != guid:
					kept.append(old)
		kept.append(line)
		DirAccess.make_dir_recursive_absolute(path.get_base_dir())
		var file := FileAccess.open(path + ".part", FileAccess.WRITE)
		if file != null:
			file.store_string("\n".join(kept) + "\n")
			file.close()
			DirAccess.rename_absolute(path + ".part", path)
		print("[menu] set up a controller's buttons: %s" % line)
		_pad_setup = null
	_tell_phones()
	_canvas.queue_redraw()


func _draw_pad_setup(bleed: Rect2) -> void:
	_draw_band(bleed, 1.0, GUIDE_BAND_TOP, GUIDE_BAND_HEIGHT)
	_text(_big, BIG, "Set up the buttons", 320.0, GUIDE_TITLE_BASELINE, BONE, 0)
	_text(_small, SMALL, Input.get_joy_name(_pad_setup.device), 320.0, GUIDE_BAND_TOP + 28.0, MIST, 0)
	_text(_big, BIG, _pad_setup.ask(), 320.0, GUIDE_BAND_TOP + 90.0, BONE, 0)
	_text(_small, SMALL, "%d of %d. Hold a button for two seconds to skip one it has not got." % [
		_pad_setup.step + 1, PadSetup.STEPS.size()], 320.0, GUIDE_BAND_TOP + 120.0, MIST, 0)
	if not _pad_setup.note.is_empty():
		_text(_small, SMALL, _pad_setup.note, 320.0, GUIDE_BAND_TOP + 145.0, BEZEL, 0)
	_hint(24.0, [_button("back")], "Stop")


# --------------------------------------------------------------------- the USB screen

func _draw_usb(bleed: Rect2) -> void:
	_draw_band(bleed, 1.0, GUIDE_BAND_TOP, GUIDE_BAND_HEIGHT)
	_text(_big, BIG, _usb.title(), 320.0, GUIDE_TITLE_BASELINE, BONE, 0)
	var top := GUIDE_BAND_TOP + 30.0
	match _usb.state:
		Usb.LOOKING:
			_text(_small, SMALL, "Looking at the stick", 320.0, top + 40.0, BONE, 0)
		Usb.WARN:
			var lines := [
				"A game is a program, and runs with everything this console can do.",
				"Install only games from someone you trust.",
				"Nothing is copied until you choose a game and press %s." % _button("accept"),
			]
			for i in lines.size():
				_text(_small, SMALL, lines[i], 320.0, top + 20.0 + i * TEXT_LINE, BONE, 0)
			_hint(_hint(24.0, [_button("accept")], "Go on"), [_button("back")], "Not now")
		Usb.WORKING:
			_text(_small, SMALL, "Working on %s" % _usb.working_on, 320.0, top + 40.0, BONE, 0)
		Usb.LIST:
			var rows: Array = _usb.rows()
			var shown := mini(rows.size(), 6)
			var first := clampi(_usb.row - shown + 1, 0, maxi(rows.size() - shown, 0))
			for i in shown:
				var index := first + i
				var y := top - 8.0 + i * MENU_ROW
				var colour := BONE
				if index == _usb.row:
					_box(150.0, y, 340.0, MENU_ROW, BONE)
					colour = SHELL
				_text(_small, SMALL, rows[index][0], 162.0, y + 17.0, colour)
			if not _usb.said.is_empty():
				_text(_small, SMALL, _usb.said, 320.0, GUIDE_STATUS_BASELINE, MIST, 0)
			var x := _hint(24.0, [UP, DOWN], "Choose")
			x = _hint(x, [_button("accept")], _usb.action())
			_hint(x, [_button("back")], "Back")


## The Camera screen: the cameras on the left, the highlighted one's picture on the right.
func _draw_camera(bleed: Rect2) -> void:
	_draw_band(bleed, 1.0, GUIDE_BAND_TOP, GUIDE_BAND_HEIGHT)
	_text(_big, BIG, "Camera for hand tracking", 320.0, GUIDE_TITLE_BASELINE, BONE, 0)
	var top := GUIDE_BAND_TOP + 24.0
	if _camera.state == Camera.LOOKING:
		_text(_small, SMALL, "Looking for cameras", 320.0, top + 60.0, BONE, 0)
		_hint(24.0, [_button("back")], "Back")
		return
	var rows: Array = _camera.rows()
	var shown := mini(rows.size(), 6)
	var first := clampi(_camera.row - shown + 1, 0, maxi(rows.size() - shown, 0))
	var left := 60.0
	var width := 300.0
	for i in shown:
		var index := first + i
		var y := top + i * MENU_ROW
		var colour := BONE
		if index == _camera.row:
			_box(left, y, width, MENU_ROW, BONE)
			colour = SHELL
		var words: String = rows[index][0]
		var tag := "In use" if rows[index][1] == _camera.chosen else ""
		var room := width - 24.0 - (_width(_small, SMALL, tag) + 10.0 if not tag.is_empty() else 0.0)
		if _width(_small, SMALL, words) > room:
			words = _ellipsis(_small, SMALL, words, room)
		_text(_small, SMALL, words, left + 12.0, y + 17.0, colour)
		if not tag.is_empty():
			_text(_small, SMALL, tag, left + width - 12.0, y + 17.0, colour if index == _camera.row else PANEL, 1)
	if first > 0:
		_cap(left + width + 8.0, UP, top + 16.0)
	if first + shown < rows.size():
		_cap(left + width + 8.0, DOWN, top + shown * MENU_ROW)

	# The picture, 160 by 120, as a person standing at the TV would see it in a mirror.
	var frame := Rect2(400.0, top, 160.0, 120.0)
	_box(frame.position.x - 2.0, frame.position.y - 2.0, frame.size.x + 4.0, frame.size.y + 4.0, SHELL)
	if _camera.picture != null:
		_canvas.draw_texture_rect(_camera.picture, Rect2(frame.position * U, frame.size * U), false)
	else:
		var words := "No picture" if _camera.no_picture else "Starting..."
		_text(_small, SMALL, words, frame.get_center().x, frame.get_center().y + 6.0, MIST, 0)
	var name: String = _camera.row_name()
	if _width(_small, SMALL, name) > frame.size.x + 40.0:
		name = _ellipsis(_small, SMALL, name, frame.size.x + 40.0)
	_text(_small, SMALL, name, frame.get_center().x, frame.end.y + 22.0, MIST, 0)

	var status: String = _camera.said
	if status.is_empty():
		status = "Games that follow your hands use the camera marked In use."
	_text(_small, SMALL, status, 320.0, GUIDE_STATUS_BASELINE, MIST, 0)
	var x := _hint(24.0, [UP, DOWN], "Choose")
	if not _camera.row_chosen():
		x = _hint(x, [_button("accept")], "Use this one")
	_hint(x, [_button("back")], "Back")


func _nothing_open() -> bool:
	return _guide == null and _wifi == null and _about == null and not _make_open and _update == null and not _screen_open \
		and _camera == null and _theme == null and _reset_step == 0 and _keep_left < 0.0 and _phone_code.is_empty() and not _menu_open \
		and not _searching and _intro < 0.0 and _leaving < 0.0 and not _fetch_open and _children == null


## The USB disks plugged in now (sda, sdb...), from the kernel's list.
static func _usb_disks_now() -> PackedStringArray:
	var disks := PackedStringArray()
	if DirAccess.dir_exists_absolute("/sys/block"):
		for disk in DirAccess.get_directories_at("/sys/block"):
			if disk.begins_with("sd"):
				disks.append(disk)
	return disks


## The games folder read again, after a game came from or went back to a stick: the
## chosen game stays chosen if it is still there.
func _reload_games() -> void:
	var chosen: String = _games[_selected].id if not _games.is_empty() else ""
	_games.clear()
	_covers_left.clear()
	_load_games()
	_selected = 0
	for i in _games.size():
		if _games[i].id == chosen:
			_selected = i
	_stock_shelf()


# ------------------------------------------------------------------- the fetch screen

const FETCH_BAR := Rect2(206.0, 0.0, 260.0, 10.0)  # a bar's left and size; its top is set as it is drawn

## What an entry needs before it can start, and the fetching of it (fetch.gd): the
## words are the screen's own. While it fetches there are two bars, the stage in hand
## and the whole, each with its words: a wait of minutes says what is being done and
## how far it is.
func _draw_fetch(bleed: Rect2) -> void:
	_draw_band(bleed, 1.0, GUIDE_BAND_TOP, GUIDE_BAND_HEIGHT)
	var words: Array = _fetch.words()
	var head: String = words[0]
	if _width(_big, BIG, head) > 600.0:
		head = _ellipsis(_big, BIG, head, 600.0)
	_text(_big, BIG, head, 320.0, GUIDE_TITLE_BASELINE, BONE, 0)
	var middle := GUIDE_BAND_TOP + GUIDE_BAND_HEIGHT / 2.0
	var failed: bool = _fetch.state == Fetch.FAILED
	var lines := _wrap(words[1], 480.0, 4)
	if _fetch.state != Fetch.WORKING or _fetch.stage == 0:
		var y := roundf(middle - lines.size() * TEXT_LINE / 2.0)
		for line in lines:
			_text(_small, SMALL, line, 320.0, y + 14.0, BEZEL if failed else BONE, 0)
			y += TEXT_LINE
	else:
		# The thing in hand, then the two bars.
		var y := roundf(middle - 52.0)
		_text(_small, SMALL, _fetch.step_words(), 320.0, y + 14.0, MIST, 0)
		y += TEXT_LINE
		var detail: String = words[1]
		if _width(_small, SMALL, detail) > 560.0:
			detail = _ellipsis(_small, SMALL, detail, 560.0)
		_text(_small, SMALL, detail, 320.0, y + 14.0, BONE, 0)
		y += TEXT_LINE + 10.0
		for bar: Array in [["This step", _fetch.part], ["In all", _fetch.overall]]:
			var done: float = bar[1]
			_text(_small, SMALL, bar[0], FETCH_BAR.position.x - 10.0, y + 10.0, MIST, 1)
			_box(FETCH_BAR.position.x, y, FETCH_BAR.size.x, FETCH_BAR.size.y, FIELD_DARK)
			if done >= 0.0:
				_box(FETCH_BAR.position.x, y, roundf(FETCH_BAR.size.x * clampf(done, 0.0, 1.0)), FETCH_BAR.size.y, BEZEL)
				_text(_small, SMALL, "%d%%" % roundi(done * 100.0), FETCH_BAR.end.x + 10.0, y + 10.0, BONE)
			y += FETCH_BAR.size.y + 14.0

	if not _phone_code.is_empty():  # a phone is typing the TV's code: that box has its own hint here
		return
	var x := 24.0
	match _fetch.state:
		Fetch.ASK:
			if _fetch.can_fetch():
				x = _hint(x, [_button("accept")], "Fetch it")
			_hint(x, [_button("back")], "Not now")
		Fetch.WORKING:
			_hint(x, [_button("back")], "Back to the games. It goes on")
		Fetch.READY:
			x = _hint(x, [_button("accept")], "Watch" if _fetch.game.streaming else "Play")
			_hint(x, [_button("back")], "Back")
		Fetch.FAILED:
			if _fetch.can_fetch():
				x = _hint(x, [_button("accept")], "Try again")
			_hint(x, [_button("back")], "Back")


# ------------------------------------------------------------------ the Update screen

## The words are update.gd's. Laid out as the controller guide is: the TV's code for
## phones in the square, what the screen has to say beside it, and under the band who
## is there to answer. The code is on every state of the screen, so that nothing moves
## as one follows another; the line under the band only while a version waits for an
## answer. A reason it failed is a sentence, too long for the big letters: it goes
## beside the code, under the screen's name.
func _draw_update(bleed: Rect2) -> void:
	_draw_band(bleed, 1.0, GUIDE_BAND_TOP, GUIDE_BAND_HEIGHT)
	var words: Array = _update.words()
	var failed: bool = _update.state == Update.FAILED
	var head: String = "Update" if failed else words[0]
	if _width(_big, BIG, head) > 600.0:
		head = _ellipsis(_big, BIG, head, 600.0)
	_text(_big, BIG, head, 320.0, GUIDE_TITLE_BASELINE, BONE, 0)
	var kind: String = _remote.code_kind()
	_draw_scan(kind, GUIDE_PICTURE, "update")

	# Beside the code, as one block level with it: each paragraph with its colour, and
	# a fetch's bar after the first.
	var paragraphs: Array = []
	if failed:
		paragraphs.append([_wrap(words[0], GUIDE_TEXT_WIDTH, 3), BEZEL])
	if not str(words[1]).is_empty():
		paragraphs.append([_wrap(words[1], GUIDE_TEXT_WIDTH, 3), MIST if failed else BONE])
	var note: String = _update.phone_note(kind)
	if not note.is_empty():
		paragraphs.append([_wrap(note, GUIDE_TEXT_WIDTH, 3), MIST])
	var done: float = _update.progress()
	var height := (paragraphs.size() - 1) * GUIDE_NOTE_GAP
	for paragraph: Array in paragraphs:
		height += paragraph[0].size() * TEXT_LINE
	if done >= 0.0:
		height += UPDATE_BAR_GAP + UPDATE_BAR.y
	var y := roundf(GUIDE_PICTURE.get_center().y - height / 2.0)
	for i in paragraphs.size():
		for line: String in paragraphs[i][0]:
			_text(_small, SMALL, line, GUIDE_TEXT_LEFT, y + 14.0, paragraphs[i][1])
			y += TEXT_LINE
		if i == 0 and done >= 0.0:
			y += UPDATE_BAR_GAP
			_box(GUIDE_TEXT_LEFT, y, UPDATE_BAR.x, UPDATE_BAR.y, FIELD_DARK)
			_box(GUIDE_TEXT_LEFT, y, roundf(UPDATE_BAR.x * done), UPDATE_BAR.y, BEZEL)
			y += UPDATE_BAR.y
		y += GUIDE_NOTE_GAP
	if _update.state == Update.READY:
		if kind == "port in use":
			_draw_status(["Something else on the console is using port %d" % _remote.PORT, Guide.BAD])
		else:
			_draw_status(Guide.connected(_remote.phones(), Input.get_connected_joypads().size()))

	if not _phone_code.is_empty():  # a phone is typing the TV's code: that box has its own hint here
		return
	var x := 24.0
	match _update.state:
		Update.READY:
			x = _hint(x, [_button("accept")], "Update" if _update.offered else "Fetch it")
		Update.FAILED:
			x = _hint(x, [_button("accept")], "Look again")
	if not _update.busy() or _update.state == Update.CHECKING:
		_hint(x, [_button("back")], "Not now" if _update.offered and _update.state == Update.READY else "Back")


## The look for a newer version as the console starts, once a start. It waits for a
## network, looks, and looks again a few times if the network was not up yet. A newer
## version is shown as a question once nothing else is on the screen, and Back leaves
## it until the next start. Whatever else it finds it keeps to itself: Update in the
## system menu says why. It does not ask about a version this console took back.
func _look_for_update(delta: float) -> void:
	if not _update_wanted or _leaving >= 0.0:
		return
	if _update_look == null:
		_update_wait -= delta
		if _update_wait > 0.0:
			return
		_update_wait = 1.0
		# The console's own Wi-Fi (the setup hotspot, 10.42.0.x) reaches nothing.
		var host := Remote.lan_address()
		if (host.is_empty() or host.begins_with("10.42.0.")) and not OS.has_environment("CONSOLE_UPDATE_FAKE"):
			return
		_update_looks += 1
		_update_look = Update.new()
		return
	if _update_look.state == Update.CHECKING:
		_update_look.poll(delta)
		return
	if _update_look.state == Update.FAILED and _update_look.why == "offline" and _update_looks < LOOK_TRIES:
		_update_look = null
		_update_wait = LOOK_AGAIN_AFTER
		return
	if _update_look.state != Update.READY or _update_look.taken_back or _update != null:
		var found := "up to date"
		if _update_look.state == Update.FAILED:
			found = "could not look (%s)" % _update_look.why
		elif _update_look.state == Update.READY:
			# With the Update screen open, the player has the answer in front of them.
			found = "%s was taken back here before" % _update_look.latest if _update_look.taken_back \
				else "%s, and Update is open" % _update_look.latest
		_update_looked(found)
		return
	# A newer version: asked about once the opening run, a screen, the system menu or a
	# rest is out of the way.
	if not _nothing_open() or _resting or _usb != null or _bluetooth != null or _sound_open \
			or not _licences.is_empty() or _pad_setup != null:
		return
	_update = _update_look
	_update.offer()
	_update_looked("%s, asked about" % _update.latest)
	_idle = 0.0
	_warm_letters()
	_tell_phones()
	_canvas.queue_redraw()


## This start's look is done: no later menu looks, until the console starts again.
func _update_looked(found: String) -> void:
	print("[menu] looked for an update: %s" % found)
	_update_wanted = false
	_update_look = null
	var folder := OS.get_environment("XDG_RUNTIME_DIR")
	if not folder.is_empty():
		var mark := FileAccess.open(folder.path_join(LOOKED_FILE), FileAccess.WRITE)
		if mark != null:
			mark.close()


## The first press in a menu just updated says it works: update-check.sh then has
## nothing to take back.
func _update_good() -> void:
	var pending := Guide.seen_file().get_base_dir().path_join("update-pending")
	if FileAccess.file_exists(pending):
		DirAccess.remove_absolute(pending)
		print("[menu] the update started and took a press: kept")


# ------------------------------------------------------------ the Factory reset screen

func _draw_reset(bleed: Rect2) -> void:
	_draw_band(bleed, 1.0, GUIDE_BAND_TOP, GUIDE_BAND_HEIGHT)
	_text(_big, BIG, "Erase this console?", 320.0, GUIDE_TITLE_BASELINE, BONE, 0)
	var lines := [
		"This deletes the saved Wi-Fi networks, every sign-in,",
		"the games installed from Get Games or a USB stick, every save,",
		"and this console's settings. The games it came with stay.",
		"It then starts again as a new console, with the controller guide.",
	]
	for i in lines.size():
		_text(_small, SMALL, lines[i], 320.0, GUIDE_BAND_TOP + 34.0 + i * TEXT_LINE, BONE, 0)
	var ask := "%s goes on." % _button("accept")
	if _reset_step == 2:
		ask = "Hold %s for three seconds to erase it all." % _button("accept")
	_text(_small, SMALL, ask, 320.0, GUIDE_BAND_TOP + 34.0 + 5.0 * TEXT_LINE, BEZEL, 0)
	if _reset_step == 2:
		var held := 0.0
		if _held_since >= 0.0:
			held = clampf((Time.get_ticks_msec() / 1000.0 - _held_since) / RESET_HOLD, 0.0, 1.0)
		var bar := Rect2(220.0, GUIDE_BAND_TOP + 160.0, 200.0, 12.0)
		_box(bar.position.x, bar.position.y, bar.size.x, bar.size.y, FIELD_DARK)
		_box(bar.position.x, bar.position.y, roundf(bar.size.x * held), bar.size.y, BEZEL)
	var x := _hint(24.0, [_button("accept")], "Hold to erase" if _reset_step == 2 else "Go on")
	_hint(x, [_button("back")], "Keep everything")


# ----------------------------------------------------------------- the Screen screen

## The size and margin, over a test picture: a red mark in each corner of the whole
## screen, which a TV that cuts the edges off hides, and a bone one in each corner of the
## margin, where the menu's words stay.
func _draw_screen_settings(bleed: Rect2) -> void:
	_draw_band(bleed, 1.0, GUIDE_BAND_TOP, GUIDE_BAND_HEIGHT)
	_corner_marks(Rect2(Vector2.ZERO, GRID), BONE)
	_corner_marks(Rect2(bleed.position / U, bleed.size / U), BEZEL)  # bleed is in pixels
	_text(_big, BIG, "Screen", 320.0, GUIDE_TITLE_BASELINE, BONE, 0)
	var rows := [["Size", SCREEN_NAMES[_screen_size] + ("" if _screen_size == _screen.mode else "  (OK tries it)")],
		["Margin", "%d%%" % _screen.margin], ["Screen saver", SAVER_NAMES[_screen.saver]],
		["Games list", LIST_NAMES[_screen.list]]]
	for i in rows.size():
		var top := GUIDE_BAND_TOP + 40.0 + i * 28.0
		var colour := BONE
		if i == _screen_row:
			_box(170.0, top - 19.0, 300.0, 26.0, BONE)
			colour = SHELL
		_text(_small, SMALL, rows[i][0], 186.0, top, colour)
		_text(_small, SMALL, rows[i][1], 454.0, top, colour, 1)
	var words := "Each red corner should show whole. If the TV cuts one off, raise the margin until the white corners do."
	if _screen_row == 2:
		words = "After five minutes with nothing pressed the menu rests, and shows this. Any button wakes it."
	elif _screen_row == 3:
		words = "How the games are shown: a row of cartridges, or a shop to walk into, each game a box on its shelf."
	var lines := _wrap(words, 420.0, 3)
	for i in lines.size():
		_text(_small, SMALL, lines[i], 320.0, GUIDE_BAND_TOP + 156.0 + i * TEXT_LINE, MIST, 0)
	var x := _hint(24.0, [UP, DOWN], "Choose")
	x = _hint(x, [LEFT, RIGHT], "Change")
	if _screen_row == 2:
		x = _hint(x, [_button("accept")], "Show it")
	_hint(x, [_button("back")], "Done")


func _corner_marks(rect: Rect2, colour: Color) -> void:
	const LONG := 16.0
	const THICK := 3.0
	for sx: float in [0.0, 1.0]:
		for sy: float in [0.0, 1.0]:
			var x := rect.position.x + sx * (rect.size.x - LONG)
			var y := rect.position.y + sy * (rect.size.y - THICK)
			_box(x, y, LONG, THICK, colour)
			x = rect.position.x + sx * (rect.size.x - THICK)
			y = rect.position.y + sy * (rect.size.y - LONG)
			_box(x, y, THICK, LONG, colour)


## Asking whether to keep a size just tried, over whatever shows, counting down.
func _draw_keep(bleed: Rect2) -> void:
	_canvas.draw_rect(bleed, _veil())
	var size := Vector2(380.0, 96.0)
	var at := ((GRID - size) / 2.0).round()
	_box(at.x, at.y, size.x, size.y, BEZEL)
	_box(at.x + 3.0, at.y + 3.0, size.x - 6.0, size.y - 6.0, SHELL)
	_text(_big, BIG, "Keep this size?", 320.0, at.y + 40.0, BONE, 0)
	_text(_small, SMALL, "%s: OK keeps it. Going back in %d." % [SCREEN_NAMES.get(_screen.mode, _screen.mode),
		ceili(_keep_left)], 320.0, at.y + 70.0, MIST, 0)
	_hint(24.0, [_button("accept")], "Keep")


# ------------------------------------------------------------------ the About screen

func _draw_about(bleed: Rect2, band: float) -> void:
	_draw_band(bleed, band, GUIDE_BAND_TOP, GUIDE_BAND_HEIGHT)
	if band < 1.0:
		return
	_text(_big, BIG, "About this console", 320.0, GUIDE_TITLE_BASELINE, BONE, 0)
	var rows: Array = _about.rows()
	var top := GUIDE_BAND_TOP + 24.0
	for i in rows.size():
		var baseline := top + i * 21.0
		_text(_small, SMALL, rows[i][0], 250.0, baseline, MIST, 1)
		var value: String = rows[i][1]
		var colour := BEZEL if rows[i][0] == "Power" and not _about.warning().is_empty() else BONE
		if _width(_small, SMALL, value) > 340.0:
			value = _ellipsis(_small, SMALL, value, 340.0)
		_text(_small, SMALL, value, 266.0, baseline, colour)
	var warning: String = _about.warning()
	if not warning.is_empty():
		_text(_small, SMALL, warning, 320.0, GUIDE_STATUS_BASELINE, BEZEL, 0)
	_hint(24.0, [_button("back")], "Back")


# --------------------------------------------------------------- the Make a game screen

## How to make a game for the console: a code for the page that says how (MAKE_ADDRESS),
## the steps, and the page's address in words, for a computer with no camera.
func _draw_make(bleed: Rect2, band: float) -> void:
	_draw_band(bleed, band, GUIDE_BAND_TOP, GUIDE_BAND_HEIGHT)
	if band < 1.0:
		return
	if _make_page == "computer":
		_draw_computer()
		return
	_text(_big, BIG, "Make a game", 320.0, GUIDE_TITLE_BASELINE, BONE, 0)
	_draw_code_art(_code_for("make", MAKE_ADDRESS, GUIDE_PICTURE.size.x), GUIDE_PICTURE)
	_draw_steps([
		"Scan the code with a phone, or type the address below on a computer.",
		"Give your AI coding agent the skill on that page, and tell it your game.",
		"Put the game it makes on a USB stick, and plug the stick in here.",
	], "It says how to make, pack, install and check a game.")
	_text(_small, SMALL, MAKE_ADDRESS.trim_prefix("https://"), 320.0, GUIDE_STATUS_BASELINE, BONE, 0)
	_hint(24.0, [_button("back")], "Back")


func _draw_wifi(bleed: Rect2, band: float) -> void:
	_draw_band(bleed, band, GUIDE_BAND_TOP, GUIDE_BAND_HEIGHT)
	if band < 1.0:
		return
	_text(_big, BIG, _wifi.title(), 320.0, GUIDE_TITLE_BASELINE, BONE, 0)
	match _wifi.state:
		Wifi.COUNTRY:
			_draw_wifi_country()
		Wifi.LIST:
			_draw_wifi_list()
		Wifi.PASSWORD:
			_draw_wifi_password()
		_:
			_draw_wifi_waiting()
	_draw_status(_wifi.status())

	var x := 24.0
	var back := _button("back")
	match _wifi.state:
		Wifi.COUNTRY:
			x = _hint(x, [LEFT, RIGHT], "Choose")
			x = _hint(x, [UP, DOWN], "By letter")
			x = _hint(x, [_button("accept")], "Set")
			_hint(x, [back], "Back")
		Wifi.LIST:
			x = _hint(x, [UP, DOWN], "Choose")
			if _wifi.row == _wifi.country_row_index():
				x = _hint(x, [_button("accept")], "Change")
			elif _wifi.row >= _wifi.networks.size():
				x = _hint(x, [_button("accept")], "Look again")
			elif not _wifi.networks[_wifi.row].in_use:
				x = _hint(x, [_button("accept")], "Join")
			_hint(x, [back], "Back")
		Wifi.PASSWORD:
			if _using == KEYS:
				x = _hint(x, ["Enter"], "Join")
				_hint(x, ["Esc"], "Cancel")
			else:
				_hint(x, [back], "Cancel")
		_:
			_hint(x, [back], "Close")


func _draw_wifi_list() -> void:
	var networks: Array = _wifi.networks
	var count := networks.size() + 2  # and "Look again", and the country
	var first := clampi(_wifi.row - WIFI_ROWS / 2, 0, maxi(count - WIFI_ROWS, 0))
	var left := WIFI_LIST.position.x
	var right := WIFI_LIST.end.x
	for i in range(first, mini(first + WIFI_ROWS, count)):
		var top := WIFI_LIST.position.y + (i - first) * WIFI_ROW
		var chosen: bool = i == _wifi.row
		var colour := BONE
		if chosen:  # the chosen row is shown in reverse, as in the system menu
			_box(left, top, WIFI_LIST.size.x, WIFI_ROW, BONE)
			colour = SHELL
		if i == _wifi.country_row_index():
			_text(_small, SMALL, "Country: %s" % _wifi.country_name(), left + 36.0, top + 17.0,
					colour if chosen else MIST)
			continue
		if i == networks.size():
			var words := "Looking..." if _wifi.looking() else "Look again"
			_text(_small, SMALL, words, left + 36.0, top + 17.0, colour if chosen else MIST)
			continue
		var network: Dictionary = networks[i]
		_draw_bars(left + 12.0, top + 18.0, int(network["signal"]), colour)
		var tag := ""
		var tag_colour := MIST
		if network.in_use:
			tag = "Connected"
			tag_colour = PANEL
		elif network.saved:
			tag = "Saved"
		var name_width := WIFI_LIST.size.x - 72.0
		if not tag.is_empty():
			name_width -= _width(_small, SMALL, tag) + 8.0
		var name: String = network.ssid
		if _width(_small, SMALL, name) > name_width:
			name = _ellipsis(_small, SMALL, name, name_width)
		_text(_small, SMALL, name, left + 36.0, top + 17.0, colour)
		if not tag.is_empty():
			_text(_small, SMALL, tag, right - 28.0, top + 17.0, colour if chosen else tag_colour, 1)
		if network.secure:
			_draw_lock(right - 19.0, top + 7.0, chosen)

	# Arrows at the side when there are more rows above or below.
	if first > 0:
		_cap(right + 8.0, UP, WIFI_LIST.position.y + 16.0)
	if first + WIFI_ROWS < count:
		_cap(right + 8.0, DOWN, WIFI_LIST.end.y)


## Four bars, as many lit as the signal is strong, standing on `bottom`.
func _draw_bars(x: float, bottom: float, signal_strength: int, colour: Color) -> void:
	var lit := 1 + int(signal_strength >= 30) + int(signal_strength >= 55) + int(signal_strength >= 75)
	for k in 4:
		var height := 4.0 + 3.0 * k
		_box(x + k * 4.0, bottom - height, 3.0, height, colour if k < lit else Color(colour, 0.25))


func _draw_lock(x: float, y: float, reversed: bool) -> void:
	if _lock_art.is_empty():
		_lock_art = [_art(LOCK_ROWS, {"#": MIST}, 1), _art(LOCK_ROWS, {"#": SHELL}, 1)]
	_canvas.draw_texture(_lock_art[1 if reversed else 0], Vector2(x, y) * U)


func _draw_wifi_country() -> void:
	var countries: Array = _wifi.countries
	_text(_small, SMALL, "Each country has its own rules for Wi-Fi.", 320.0, 104.0, MIST, 0)
	var name: String = countries[_wifi.country_row][1]
	if _width(_big, BIG, name) > 420.0:
		name = _ellipsis(_big, BIG, name, 420.0)
	var width := _text(_big, BIG, name, 320.0, 170.0, BONE, 0)
	_cap(roundf(320.0 - width / 2.0) - 28.0, LEFT, 160.0)
	_cap(roundf(320.0 + width / 2.0) + 16.0, RIGHT, 160.0)
	_text(_small, SMALL, "%d of %d" % [_wifi.country_row + 1, countries.size()], 320.0, 222.0, MIST, 0)


func _draw_wifi_password() -> void:
	var ssid: String = _wifi.chosen.get("ssid", "")
	if _width(_big, BIG, ssid) > 520.0:
		ssid = _ellipsis(_big, BIG, ssid, 520.0)
	_text(_small, SMALL, "Password for", 320.0, 96.0, MIST, 0)
	_text(_big, BIG, ssid, 320.0, 140.0, BONE, 0)

	# The box: a dot for each letter typed on a keyboard, and a blinking cursor.
	var box := Rect2(170, 156, 300, 30)
	_box(box.position.x, box.position.y, box.size.x, box.size.y, BONE)
	_box(box.position.x + 2.0, box.position.y + 2.0, box.size.x - 4.0, box.size.y - 4.0, SHELL)
	var dots := mini(_wifi.typed.length(), 30)
	var x := box.position.x + 10.0
	for k in dots:
		_box(x + k * 9.0, box.position.y + 12.0, 6.0, 6.0, BONE)
	if _blink:
		_box(x + dots * 9.0, box.position.y + 7.0, 2.0, 16.0, BEZEL)

	var how := "Type it on your phone, or on a keyboard."
	if _remote.phones() == 0:
		how = "Type it on a keyboard, or open the phone remote."
	_text(_small, SMALL, how, 320.0, 222.0, MIST, 0)
	if _using == PAD:
		_text(_small, SMALL, "A gamepad cannot type.", 320.0, 244.0, MIST, 0)


func _draw_wifi_waiting() -> void:
	var words: String = _wifi.waiting_words()
	if _width(_big, BIG, words) > 560.0:
		words = _ellipsis(_big, BIG, words, 560.0)
	_text(_big, BIG, words, 320.0, 160.0, BONE, 0)
	# Three squares lit one after another, as on the phone while it waits.
	var lit := int(Time.get_ticks_msec() / 450) % 3
	for k in 3:
		_box(304.0 + k * 12.0, 186.0, 8.0, 8.0, BEZEL if k == lit else BONE)


# -------------------------------------------------- drawing helpers (grid squares in)

func _box(x: float, y: float, w: float, h: float, colour: Color) -> void:
	_canvas.draw_rect(Rect2(x * U, y * U, w * U, h * U), colour)


func _width(font: Font, size: int, text: String) -> float:
	return font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x / U


## Draws text with its baseline at `baseline`. `align` is -1 to start at x, 0 to centre
## on x, 1 to end at x. Returns the text's width.
func _text(font: Font, size: int, text: String, x: float, baseline: float, colour: Color,
		align := -1) -> float:
	var width := _width(font, size, text)
	if align == 0:
		x -= width / 2.0
	elif align == 1:
		x -= width
	_canvas.draw_string(font, Vector2(roundf(x) * U, baseline * U), text,
		HORIZONTAL_ALIGNMENT_LEFT, -1, size, colour)
	return width


func _ellipsis(font: Font, size: int, text: String, width: float) -> String:
	var cut := text
	while cut.length() > 1 and _width(font, size, cut + "…") > width:
		cut = cut.left(cut.length() - 1).strip_edges(false, true)
	return cut + "…"


func _wrap(text: String, width: float, max_lines: int) -> Array[String]:
	var lines: Array[String] = []
	var line := ""
	for word in text.split(" ", false):
		var longer := word if line.is_empty() else line + " " + word
		if line.is_empty() or _width(_small, SMALL, longer) <= width:
			line = longer
		else:
			lines.append(line)
			line = word
	if not line.is_empty():
		lines.append(line)
	if lines.size() > max_lines:
		lines.resize(max_lines)
		lines[max_lines - 1] = _ellipsis(_small, SMALL, lines[max_lines - 1], width)
	return lines


## A key or button label, or an arrow (LEFT, RIGHT, UP, DOWN), on a keycap. Returns
## the x just past it.
func _cap(x: float, what: Variant, baseline := FOOT_BASELINE) -> float:
	var top := baseline - 13.0
	if what is String:
		var width := _width(_small, SMALL, what) + 6.0
		_box(x, top, width, 16.0, BONE)
		_text(_small, SMALL, what, x + 3.0, baseline, SHELL)
		return x + width
	_box(x, top, 12.0, 16.0, BONE)
	var middle := Vector2(x + 6.0, top + 8.0)
	for k in 4:  # a triangle built from four bars, widest at the back
		var length := 2.0 * k + 1.0
		match what:
			LEFT:
				_box(middle.x - 2.0 + k, middle.y - k - 1.0, 1.0, length, SHELL)
			RIGHT:
				_box(middle.x + 1.0 - k, middle.y - k - 1.0, 1.0, length, SHELL)
			UP:
				_box(middle.x - k - 1.0, middle.y - 3.0 + k, length, 1.0, SHELL)
			DOWN:
				_box(middle.x - k - 1.0, middle.y + 1.0 - k, length, 1.0, SHELL)
	return x + 12.0


func _hint(x: float, caps: Array, label: String, baseline := FOOT_BASELINE) -> float:
	for cap: Variant in caps:
		x = _cap(x, cap, baseline) + 2.0
	return x + 3.0 + _text(_small, SMALL, label, x + 3.0, baseline, BONE) + 16.0


# ------------------------------------------------- games sent from a computer

## The receiver for games sent from a computer said something new (computers.gd): a
## code to show, a game that came or went, a line to say, or how far the thing being
## put in now is. That last goes across the top as a notice does, so the phones on the
## remote are told it too. It takes the place of the receiver's own last line, and gives
## way to any other notice.
func _computers_changed() -> void:
	if _intro < 0.0 and _leaving < 0.0 and _computers.take_games():
		_reload_games()
	var said: String = _computers.take_notice()
	var doing: Dictionary = _computers.doing
	if not said.is_empty():
		_notice = said
		_computer_said = said
		_computer_progress = false
	elif not doing.is_empty():
		var words := "%s: %s" % [doing.title, doing.step]
		if doing.overall >= 0.0:
			words += " (%d%%)" % roundi(doing.overall * 100.0)
		if _notice.is_empty() or _notice == _computer_said:
			_notice = words
			_computer_said = words
			_computer_progress = true
	elif _computer_progress:
		if _notice == _computer_said:
			_notice = ""
		_computer_progress = false
	if not _computers.code.is_empty():
		_idle = 0.0  # a code that somebody is reading: the menu does not rest under it
		if _resting:
			_wake()
	_tell_phones()
	_canvas.queue_redraw()


## A computer asks to send games: the code its owner types there, once, over whatever
## the menu shows. It leaves when it is typed, after two minutes, or at Back.
func _draw_computer_code(bleed: Rect2) -> void:
	_canvas.draw_rect(bleed, _veil())
	var size := Vector2(440.0, 158.0)
	var at := ((GRID - size) / 2.0).round()
	_box(at.x, at.y, size.x, size.y, BEZEL)
	_box(at.x + 3.0, at.y + 3.0, size.x - 6.0, size.y - 6.0, SHELL)
	var who := "%s asks to send games here. Its code:" % _computers.code_for
	if _width(_small, SMALL, who) > size.x - 24.0:
		who = _ellipsis(_small, SMALL, who, size.x - 24.0)
	_text(_small, SMALL, who, 320.0, at.y + 24.0, MIST, 0)
	# In threes, as it is read aloud.
	var digits: String = _computers.code
	var half := digits.length() / 2
	_text(_big, BIG, "%s   %s" % [" ".join(digits.left(half).split("")), " ".join(digits.substr(half).split(""))],
		320.0, at.y + 70.0, BONE, 0)
	_text(_small, SMALL, "Type it at that computer. It is here for %d s more." % _computers.code_left,
		320.0, at.y + 96.0, MIST, 0)
	_text(_small, SMALL, "Not yours? Leave it: nothing is sent without it.", 320.0, at.y + 116.0, MIST, 0)
	# In the box, not where the screen below has its own hints.
	_hint(at.x + 16.0, [_button("back")], "Put it away", at.y + 144.0)


## The Send from a computer screen: where a computer's browser finds the console, as a
## code and in words, and what to do there. The band is _draw_make's.
func _draw_computer() -> void:
	_text(_big, BIG, "Send from a computer", 320.0, GUIDE_TITLE_BASELINE, BONE, 0)
	var address: String = _computers.address(_remote.address())
	if address.is_empty():
		_draw_steps([], "The console is on no network yet. Join one in Menu, then Wi-Fi, and a computer on the same network can send it games.")
	else:
		_draw_code_art(_code_for("computer", "http://" + address, GUIDE_PICTURE.size.x), GUIDE_PICTURE)
		_draw_steps([
			"On a computer on this network, open the address below in a browser.",
			"Type the code this TV then shows: once for each computer.",
			"Drop games on that page: ROMs, GOG installers, games made for the console.",
		], "They go into this menu as they arrive. A game on the TV is never interrupted: what is sent then waits for it to end.")
		_text(_small, SMALL, address, 320.0, GUIDE_STATUS_BASELINE, BONE, 0)
	_hint(24.0, [_button("back")], "Back")
