extends SceneTree
## Tests guide.gd's page for phones on a console with no network: the four steps from
## its own Wi-Fi to the home network, what each says, what the page says once they are
## done, and what a join that failed leaves on the TV. Needs no screen and no network: a stand-in for remote.gd says where the
## console is.
##
##   godot --headless --path pi/launcher -s "$PWD/pi/dev/test_guide.gd"

const Guide := preload("res://guide.gd")


## What guide.gd asks of remote.gd.
class Remote extends RefCounted:
	const PORT := 8080
	var hotspot := {}
	var hotspot_client := false
	var own_wifi_coming := true
	var no_radio := false
	var port_open := true
	var at := ""
	var count := 0

	func listening() -> bool:
		return port_open

	func address() -> String:
		return at

	func phones() -> int:
		return count

	func code_kind() -> String:
		if not port_open:
			return "port in use"
		if not hotspot.is_empty():
			return "code" if hotspot_client else "join"
		if at.is_empty():
			return "soon" if own_wifi_coming else "no network"
		return "code"


const OWN := {"ssid": "Console-TEST", "password": "testpass", "address": "10.42.0.1", "device": "wlan0"}

var _failed := 0
var _ran := 0


func _initialize() -> void:
	_a_new_console_with_no_cable()
	_a_join_that_failed()
	_a_console_with_a_network()
	_a_console_that_can_raise_none()
	_the_other_pages()
	print("%d of %d tests passed" % [_ran - _failed, _ran])
	quit(1 if _failed > 0 else 0)


func _check(what: String, ok: bool, detail := "") -> void:
	_ran += 1
	if not ok:
		_failed += 1
		print("FAILED: %s%s" % [what, "" if detail.is_empty() else " (%s)" % detail])


func _words(guide: RefCounted) -> String:
	return " | ".join(guide.steps("OK")) + " | " + guide.note()


## The whole way, as its first owner walked it: no cable, no saved network.
func _a_new_console_with_no_cable() -> void:
	var remote := Remote.new()
	var guide := Guide.new(remote)

	_check("at the start its own Wi-Fi is coming", guide.setup_step() == Guide.SOON)
	_check("and nothing sends the player for a cable", not "cable" in _words(guide).to_lower(), _words(guide))
	_check("the square says a code is coming", guide.picture() == "soon")
	_check("the title is the guide's own", guide.title() == "Your phone is the controller")
	_check("it is waiting", guide.status()[1] == Guide.WAIT)

	remote.hotspot = OWN
	remote.at = "http://10.42.0.1:8080"
	_check("its own Wi-Fi up: step 1, the code that joins it", guide.setup_step() == Guide.JOIN and guide.picture() == "join")
	_check("the title counts the steps", guide.title() == "Step 1 of 4: scan to join Wi-Fi", guide.title())
	_check("the steps name the network and say a second code follows",
		"Console-TEST" in _words(guide) and "second code" in _words(guide), _words(guide))
	_check("the password is there to type", "testpass" in guide.note())
	_check("OK is the next page, not the Wi-Fi screen", guide.accept_does() == "")

	remote.hotspot_client = true
	_check("a phone on it: step 2, the page's code", guide.setup_step() == Guide.OPEN and guide.picture() == "code")
	_check("the title says the code is new", guide.title() == "Step 2 of 4: scan the new code", guide.title())
	_check("so do the steps", "new" in guide.steps("OK")[0], guide.steps("OK")[0])
	_check("the status is a tick", guide.status()[1] == Guide.GOOD)

	remote.count = 1
	_check("the phone on the page: step 3", guide.setup_step() == Guide.CHOOSE)
	_check("its title", guide.title() == "Step 3 of 4: choose your Wi-Fi", guide.title())
	_check("OK opens the Wi-Fi screen", guide.accept_does() == "wifi")
	_check("the phone is told so", "OK" in guide.phone_words()[1] and "Step 3" in guide.phone_words()[0])
	_check("it says the phone is connected", guide.status() == ["1 phone connected", Guide.GOOD], str(guide.status()))

	# The join worked: the console's own Wi-Fi went, and its phone with it.
	remote.hotspot = {}
	remote.hotspot_client = false
	remote.count = 0
	remote.at = "http://192.168.1.13:8080"
	guide.joined = "Elmwood"
	_check("joined: step 4, the code on the home network", guide.setup_step() == Guide.FOLLOW and guide.picture() == "code")
	_check("its title", guide.title() == "Step 4 of 4: scan one last time", guide.title())
	_check("the steps name the network joined", "Elmwood" in guide.steps("OK")[0])
	_check("the status says where the console is", guide.status() == ["The console is on Elmwood", Guide.GOOD])

	remote.count = 1
	_check("the phone has followed: the page says it worked", guide.setup_step() == Guide.DONE)
	_check("its title counts no step", guide.title() == "You are connected", guide.title())
	_check("a tick is where the codes were", guide.picture() == "done")
	_check("the one thing left is OK, for the games", guide.steps("OK") == PackedStringArray(["Press OK to open the games"]), str(guide.steps("OK")))
	_check("the words name the network joined", "Elmwood" in guide.note() and "worked" in guide.note(), guide.note())
	_check("the status says who is connected, and where", guide.status() == ["1 phone connected, on Elmwood", Guide.GOOD], str(guide.status()))
	_check("the phone is told the same", guide.phone_words() == ["You are connected", "Press OK to open the games."], str(guide.phone_words()))
	_check("OK opens the games", guide.accept_does() == "games")

	remote.count = 0
	_check("a phone that locks is not sent to scan again", guide.setup_step() == Guide.DONE)
	_check("and the status still says where the console is", guide.status() == ["The console is on Elmwood", Guide.GOOD], str(guide.status()))
	_check("Right still turns to the rest of the guide", not guide.press("right") and guide.page == Guide.PAD)
	_check("where OK is the next page", guide.accept_does() == "")
	guide.press("left")
	_check("and back on the phone's page, OK ends the guide", guide.press("accept"))


## A wrong password from the console's own Wi-Fi: that Wi-Fi is back, its phone is not.
func _a_join_that_failed() -> void:
	var remote := Remote.new()
	remote.hotspot = OWN
	remote.at = "http://10.42.0.1:8080"
	var guide := Guide.new(remote)
	guide.failed = "Wrong password for Elmwood"
	_check("back at step 1, with the code that joins", guide.setup_step() == Guide.JOIN and guide.picture() == "join")
	_check("the status says what went wrong, and what to do",
		guide.status() == ["Wrong password for Elmwood. Scan to try again", Guide.BAD], str(guide.status()))
	remote.hotspot_client = true
	_check("once a phone is back on it, the status is step 2's", guide.status()[1] == Guide.GOOD)


func _a_console_with_a_network() -> void:
	var remote := Remote.new()
	remote.at = "http://192.168.1.3:8080"
	var guide := Guide.new(remote)
	_check("no steps to count", guide.setup_step() == Guide.NONE and guide.title() == "Your phone is the controller")
	_check("the code is the page's", guide.picture() == "code")
	_check("it waits for a phone", guide.status() == ["Waiting for a phone", Guide.WAIT])
	_check("three steps, from the home Wi-Fi", guide.steps("OK").size() == 3 and "home Wi-Fi" in guide.steps("OK")[0])


## No radio, or one that will not serve: a cable is the only way, and it says so.
func _a_console_that_can_raise_none() -> void:
	var remote := Remote.new()
	remote.own_wifi_coming = false
	var guide := Guide.new(remote)
	_check("no steps to count", guide.setup_step() == Guide.NONE)
	_check("the cable is asked for", "cable" in guide.steps("OK")[0], str(guide.steps("OK")))
	_check("the square says there is no network", guide.picture() == "no network")
	_check("a radio that failed is said to have failed", "could not start" in guide.note(), guide.note())
	remote.no_radio = true
	_check("a console with no radio says it has none", "has no Wi-Fi of its own" in guide.note(), guide.note())
	remote.port_open = false
	_check("with the port taken, it says that instead", guide.picture() == "port in use" and guide.status()[1] == Guide.BAD)


func _the_other_pages() -> void:
	var remote := Remote.new()
	remote.hotspot = OWN
	remote.hotspot_client = true
	remote.count = 1
	var guide := Guide.new(remote)
	guide.press("accept")
	_check("the controller page has its own title, whatever the network", guide.title() == "Got a game controller?")
	_check("and OK there is the next page", guide.accept_does() == "")
