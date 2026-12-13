#!/usr/bin/env python3
"""Tests for wifi.py against a stand-in for nmcli, so they run on any computer.

    python3 dev/test_wifi.py

The stand-in answers the questions wifi.py asks with what NetworkManager 1.52 printed
on the Pi (Raspberry Pi OS trixie), and asks for a password again when it is given a
wrong one, as the real nmcli --ask does.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
WIFI = HERE.parent / "wifi.py"

FAKE_NMCLI = r'''#!/usr/bin/env python3
import json, sys, time, uuid
from pathlib import Path
state_path = Path(__file__).with_name("state.json")
state = json.loads(state_path.read_text())
args = sys.argv[1:]
def save(): state_path.write_text(json.dumps(state))
def out(text): sys.stdout.write(text); sys.stdout.flush()
state.setdefault("calls", []).append(args); save()
if args[:1] == ["--wait"]:
    args = args[2:]
HOTSPOT = "console-setup"
def profile_named(name): return next((p for p in state["profiles"] if p["name"] == name or p["uuid"] == name), None)
if args[:3] == ["-t", "-f", "DEVICE,TYPE"]:
    out("eth0:ethernet\nlo:loopback\n" if state.get("no_radio") else "eth0:ethernet\nwlan0:wifi\nlo:loopback\n")
elif args[:3] == ["-t", "-f", "DEVICE,TYPE,STATE"]:
    out("eth0:ethernet:%s\nwlan0:wifi:%s\nlo:loopback:connected (externally)\n"
        % (state.get("wired_state") or ("connected" if state.get("wired", True) else "unavailable"),
           "connected" if state["active"] else "disconnected"))
elif args[:4] == ["-t", "-g", "GENERAL.STATE", "device"]:
    out(state.get("device_state", "30 (disconnected)") + "\n")
elif args[:3] == ["-t", "-f", "WIFI"]:
    out("enabled\n")
elif args[:4] == ["-t", "-g", "GENERAL.CONNECTION", "device"]:
    out((state["active"] or "") + "\n")
elif args[:4] == ["-t", "-g", "IP4.ADDRESS", "device"]:
    wlan = "10.42.0.1/24" if state["active"] == HOTSPOT else "192.168.1.13/24" if state["active"] else ""
    out({"eth0": "192.168.1.3/24" if state.get("wired", True) else "", "wlan0": wlan}[args[5]] + "\n")
elif args[:3] == ["-t", "-f", "NAME,TYPE"]:
    out("".join("%s:802-11-wireless\n" % p["name"].replace(":", "\\:") for p in state["profiles"]) + "Wired connection 1:802-3-ethernet\n")
elif args[:3] == ["-t", "-f", "UUID,TYPE"]:
    out("".join("%s:802-11-wireless\n" % p["uuid"] for p in state["profiles"]))
elif args[:4] == ["-t", "-g", "802-11-wireless.ssid", "connection"]:
    found = [p["ssid"] for p in state["profiles"] if p["name"] == args[5]]
    if not found: sys.exit(10)
    out(found[0] + "\n")
elif args[:3] == ["-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY"]:
    if state["active"] == HOTSPOT:  # the radio serving phones lists nothing, as wizardbox's
        out(state.get("scan_in_ap", ""))
    elif state.get("scan_empty", 0) > 0:  # nor for some seconds after it stops serving
        state["scan_empty"] -= 1; save()
    else:
        out(state["scan"])
elif args[:2] == ["connection", "delete"]:
    gone = profile_named(args[2])
    if gone is None:
        out("Error: unknown connection '%s'.\n" % args[2]); sys.exit(10)
    state["profiles"].remove(gone)
    if state["active"] == gone["name"]: state["active"] = None
    save()
elif args[:3] == ["device", "wifi", "hotspot"]:
    name, ssid, psk = (args[args.index(k) + 1] for k in ("con-name", "ssid", "password"))
    state["profiles"].append({"name": name, "ssid": ssid, "uuid": str(uuid.uuid4()), "psk": psk})
    state["active"] = name; save()
    out("Device 'wlan0' successfully activated with '...'.\nHint: \"nmcli dev wifi show-password\" shows the Wi-Fi name and password.\n")
elif args[:2] == ["connection", "modify"]:
    pass
elif args[:2] == ["connection", "down"]:
    if state["active"] != args[2]:
        out("Error: '%s' is not an active connection.\n" % args[2]); sys.exit(10)
    state["active"] = None; save()
elif args[:2] == ["connection", "up"]:
    profile = profile_named(args[2])
    if profile is None:
        out("Error: unknown connection '%s'.\n" % args[2]); sys.exit(10)
    network = state["networks"].get(profile["ssid"])
    if profile["name"] == HOTSPOT and state.get("hotspot_stuck"):  # the radio will not serve again
        out("Error: Connection activation failed.\n"); sys.exit(4)
    if profile["name"] != HOTSPOT and (network is None or ":%s:" % profile["ssid"] not in state["scan"]
                                       or profile["psk"] != network.get("password", profile["psk"])):
        out("Error: Connection activation failed: Secrets were required, but not provided.\n"); sys.exit(4)
    state["active"] = profile["name"]; save()
elif args[:3] == ["radio", "wifi", "on"]:
    pass
elif "--ask" in args and "connect" in args:
    ssid = args[args.index("connect") + 1]
    network = state["networks"].get(ssid)
    if network is None:
        out("Error: No network with SSID '%s' found.\n" % ssid); sys.exit(10)
    profile = next((p for p in state["profiles"] if p["ssid"] == ssid), None)
    if profile is None:
        profile = {"name": ssid, "ssid": ssid, "uuid": str(uuid.uuid4()), "psk": ""}
        state["profiles"].append(profile); save()
    if "timeout_in" in network:  # nmcli's --wait ran out with the device in this state
        state["device_state"] = network["timeout_in"]; save()
        out("Error: Timeout 45 sec expired.\n"); sys.exit(3)
    if network.get("refuses"):  # it turns the console away: NetworkManager asks for the password again all the same
        out("Password (802-11-wireless-security.psk): ")
        sys.stdin.readline()
        out("\nPasswords or encryption keys are required to access the wireless network '%s'.\nPassword (802-11-wireless-security.psk): " % ssid)
        time.sleep(60)
    if network.get("password") and profile["psk"] != network["password"]:
        out("Push of the WPS button on the router or a password is required to access the wireless network '%s'.\nPassword (802-11-wireless-security.psk): " % ssid)
        given = sys.stdin.readline().rstrip("\n")
        while given != network["password"]:
            out("\nPasswords or encryption keys are required to access the wireless network '%s'.\nPassword (802-11-wireless-security.psk): " % ssid)
            given = sys.stdin.readline().rstrip("\n")
            if not given:
                time.sleep(60)  # the real one waits for --wait to run out
        profile["psk"] = given
    state["active"] = profile["name"]; save()
    out("Device 'wlan0' successfully activated with '%s'.\n" % profile["uuid"])
else:
    sys.stderr.write("fake nmcli: no answer for %r\n" % args); sys.exit(2)
'''

SCAN = (
    "*:Elmwood:65:WPA1 WPA2\n"
    " :GoodElmwood:69:WPA1 WPA2\n"
    " :GoodElmwood:40:WPA1 WPA2\n"
    " :Cafe\\: free:44:--\n"
    " ::39:WPA1 WPA2\n"
    " :Office:30:WPA2 802.1X\n"
)


class WifiTest(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp())
        nmcli = self.dir / "nmcli"
        nmcli.write_text(FAKE_NMCLI)
        nmcli.chmod(0o755)
        # The system's log of the radio, as wifi.py asks for it: what the state says.
        journal = self.dir / "journalctl"
        journal.write_text("#!%s\nimport json, sys\nfrom pathlib import Path\n"
                           "sys.stdout.write(json.loads((Path(__file__).parent / 'state.json').read_text()).get('journal', ''))\n"
                           % sys.executable)
        journal.chmod(0o755)
        self.state = {
            "active": "Elmwood", "scan": SCAN,
            "profiles": [{"name": "Elmwood", "ssid": "Elmwood", "uuid": "u-elmwood", "psk": "right1234"}],
            "networks": {"Elmwood": {"password": "right1234"}, "GoodElmwood": {"password": "letmein1"},
                         "Cafe: free": {},
                         "SlowDhcp": {"timeout_in": "70 (connecting (getting IP configuration))"},
                         "NoAnswer": {"timeout_in": "50 (connecting (configuring))"},
                         "JustInTime": {"timeout_in": "100 (connected)"}},
        }
        self.save()

    def save(self) -> None:
        (self.dir / "state.json").write_text(json.dumps(self.state))

    def load(self) -> dict:
        return json.loads((self.dir / "state.json").read_text())

    def run_wifi(self, *args: str, password: str = "", extra: dict | None = None) -> dict:
        env = dict(os.environ, NMCLI=str(self.dir / "nmcli"), XDG_RUNTIME_DIR=str(self.dir),
                   CONSOLE_WIFI_JOURNAL=str(self.dir / "journalctl"))
        env.pop("CONSOLE_WIFI_FAKE", None)
        if password:
            env["CONSOLE_WIFI_PASSWORD"] = password
        env.update(extra or {})
        out = self.dir / "answer.json"
        subprocess.run([sys.executable, str(WIFI), *args, f"--out={out}"], env=env, check=True, timeout=120)
        self.assertFalse(Path(str(out) + ".part").exists())
        return json.loads(out.read_text())

    def test_status(self) -> None:
        answer = self.run_wifi("status")
        self.assertEqual(answer["device"], "wlan0")
        self.assertTrue(answer["radio"])
        self.assertEqual(answer["ssid"], "Elmwood")
        self.assertEqual(answer["address"], "192.168.1.13")
        self.assertEqual(answer["wired"], "192.168.1.3")

    def test_scan_merges_names_and_drops_hidden_networks(self) -> None:
        networks = self.run_wifi("scan")["networks"]
        names = [n["ssid"] for n in networks]
        self.assertEqual(names, ["Elmwood", "GoodElmwood", "Cafe: free", "Office"])  # in use, then by signal
        by_name = {n["ssid"]: n for n in networks}
        self.assertEqual(by_name["GoodElmwood"]["signal"], 69)
        self.assertTrue(by_name["Elmwood"]["in_use"] and by_name["Elmwood"]["saved"])
        self.assertFalse(by_name["Cafe: free"]["secure"])
        self.assertTrue(by_name["Office"]["enterprise"])
        self.assertFalse(by_name["GoodElmwood"]["saved"])

    def test_join_with_the_right_password(self) -> None:
        answer = self.run_wifi("join", "GoodElmwood", password="letmein1")
        self.assertEqual(answer, {"ok": True, "ssid": "GoodElmwood", "address": "192.168.1.13"})
        state = self.load()
        self.assertEqual(state["active"], "GoodElmwood")
        # The password went in on standard input, never on a command line.
        self.assertFalse(any("letmein1" in " ".join(call) for call in state["calls"]))

    def test_a_network_that_turns_the_console_away_is_not_called_a_wrong_password(self) -> None:
        # NetworkManager asks for the password again when a join fails before the
        # password is tried, as it does for a wrong one: the radio's log tells them apart.
        rejected = ("wlan0: Trying to associate with 02:00:00:00:00:01 (SSID='Stubborn' freq=5200 MHz)\n"
                    "wlan0: CTRL-EVENT-ASSOC-REJECT bssid=00:00:00:00:00:00 status_code=16\n")
        self.state["networks"]["Stubborn"] = {"password": "right1234", "refuses": True}
        self.state["scan"] += " :Stubborn:60:WPA1 WPA2\n"
        self.state["journal"] = rejected * 3
        self.save()
        started = time.monotonic()
        answer = self.run_wifi("join", "Stubborn", password="right1234")
        self.assertLess(time.monotonic() - started, 10)
        self.assertEqual((answer["ok"], answer["why"]), (False, "refused"))
        self.assertEqual([p["ssid"] for p in self.load()["profiles"]], ["Elmwood"])
        # Let in and then failed at the key: a wrong password, whatever came before.
        self.state["journal"] = rejected + ("wlan0: Associated with 02:00:00:00:00:01\n"
                                            "wlan0: WPA: 4-Way Handshake failed - pre-shared key may be incorrect\n"
                                            "wlan0: CTRL-EVENT-SSID-TEMP-DISABLED id=0 ssid=\"Stubborn\" auth_failures=1 duration=10 reason=WRONG_KEY\n")
        self.save()
        self.assertEqual(self.run_wifi("join", "Stubborn", password="right1234")["why"], "password")
        # A log that cannot be read: a wrong password, as it was before the log was read.
        self.state["journal"] = rejected
        self.save()
        answer = self.run_wifi("join", "Stubborn", password="right1234",
                               extra={"CONSOLE_WIFI_JOURNAL": str(self.dir / "no-such-program")})
        self.assertEqual(answer["why"], "password")

    def test_a_wrong_password_is_known_at_once_and_leaves_nothing_behind(self) -> None:
        started = time.monotonic()
        answer = self.run_wifi("join", "GoodElmwood", password="wrongpass")
        self.assertLess(time.monotonic() - started, 10)
        self.assertEqual((answer["ok"], answer["why"]), (False, "password"))
        state = self.load()
        self.assertEqual([p["ssid"] for p in state["profiles"]], ["Elmwood"])
        self.assertEqual(state["active"], "Elmwood")

    def test_a_saved_network_joins_without_a_password(self) -> None:
        self.state["active"] = ""
        self.save()
        self.assertTrue(self.run_wifi("join", "Elmwood")["ok"])

    def test_an_open_network(self) -> None:
        self.assertTrue(self.run_wifi("join", "Cafe: free")["ok"])

    def test_out_of_time_waiting_for_an_address_keeps_the_password(self) -> None:
        answer = self.run_wifi("join", "SlowDhcp", password="right1234")
        self.assertEqual((answer["ok"], answer["why"]), (False, "address"))
        self.assertIn("SlowDhcp", [p["ssid"] for p in self.load()["profiles"]])

    def test_out_of_time_before_the_password_was_tried_keeps_nothing(self) -> None:
        answer = self.run_wifi("join", "NoAnswer", password="right1234")
        self.assertEqual((answer["ok"], answer["why"]), (False, "timeout"))
        self.assertNotIn("NoAnswer", [p["ssid"] for p in self.load()["profiles"]])

    def test_joined_just_after_the_time_ran_out(self) -> None:
        self.assertTrue(self.run_wifi("join", "JustInTime", password="right1234")["ok"])

    def test_a_network_out_of_reach(self) -> None:
        answer = self.run_wifi("join", "Gone", password="whatever1")
        self.assertEqual((answer["ok"], answer["why"]), (False, "missing"))

    def test_a_password_too_long_for_wifi(self) -> None:
        answer = self.run_wifi("join", "GoodElmwood", password="x" * 64)
        self.assertEqual(answer["why"], "password")

    def test_a_bad_country_code_never_reaches_sudo(self) -> None:
        for code in ["us", "USA", "U1", "../x"]:
            answer = self.run_wifi("country", code)
            self.assertEqual(answer["ok"], False, code)
            self.assertIn("not a country code", answer["detail"])

    def test_the_country_guess_follows_the_time_zone(self) -> None:
        # With no country set, the screen is offered the country of the time zone, which
        # the first phone sets (launcher.gd, timezone.sh).
        link = self.dir / "localtime"
        for zone, country in (("Europe/London", "GB"), ("America/Chicago", "US"), ("Asia/Tokyo", "JP")):
            link.unlink(missing_ok=True)
            link.symlink_to(f"/usr/share/zoneinfo/{zone}")
            answer = self.run_wifi("status", extra={"CONSOLE_LOCALTIME": str(link)})
            self.assertEqual(answer["country"], "")
            self.assertEqual(answer["guess"], country)

    def test_a_country_already_set_still_comes_with_the_list(self) -> None:
        # The image carries a country (os-image/build.sh --country), and the Wi-Fi list's
        # Country row changes it: the list of countries comes with it, as it does unset.
        cmdline = self.dir / "cmdline.txt"
        cmdline.write_text("console=tty3 root=PARTUUID=edae810e-02 quiet cfg80211.ieee80211_regdom=US\n")
        answer = self.run_wifi("status", extra={"CONSOLE_CMDLINE": str(cmdline)})
        self.assertEqual(answer["country"], "US")
        self.assertIn(["US", "United States"], answer["countries"])
        self.assertGreater(len(answer["countries"]), 200)

    def test_on_armbian_the_country_is_read_from_its_boot_settings(self) -> None:
        # An Orange Pi 5 has no cmdline.txt: Armbian makes the kernel's command line
        # from /boot/armbianEnv.txt, where wifi-country.sh keeps the country.
        settings = self.dir / "armbianEnv.txt"
        settings.write_text("verbosity=1\nbootlogo=true\n"
                            "extraargs=cma=256M cfg80211.ieee80211_regdom=GB console=tty3 quiet\n")
        answer = self.run_wifi("status", extra={"CONSOLE_CMDLINE": str(settings)})
        self.assertEqual(answer["country"], "GB")

    # ------------------------------------------------------------ the setup hotspot

    def no_network(self, **more) -> None:
        self.state.update(wired=False, active=None, **more)
        self.save()

    def test_setup_with_a_cable_in_raises_nothing(self) -> None:
        self.state["active"] = None
        self.save()
        answer = self.run_wifi("setup")
        self.assertEqual((answer["hotspot"], answer["why"]), ({}, "cable"))
        self.assertFalse(any(call[:3] == ["device", "wifi", "hotspot"] for call in self.load()["calls"]))

    def test_setup_joins_a_saved_network_in_reach_and_raises_nothing(self) -> None:
        self.no_network()
        answer = self.run_wifi("setup")
        self.assertEqual((answer["hotspot"], answer["why"], answer["ssid"]), ({}, "saved", "Elmwood"))
        self.assertEqual(self.load()["active"], "Elmwood")

    def test_setup_waits_while_networkmanager_is_joining(self) -> None:
        self.no_network(device_state="70 (connecting (getting IP configuration))")
        self.assertEqual(self.run_wifi("setup")["why"], "joining")

    def test_setup_on_a_console_with_no_radio_says_it_has_none(self) -> None:
        # An Orange Pi 5 has no Wi-Fi on the board. The guide then asks for a cable, and
        # says the console has no Wi-Fi of its own, not that it failed to start.
        self.no_network(no_radio=True)
        answer = self.run_wifi("setup")
        self.assertEqual((answer["ok"], answer["why"]), (False, "no wifi"))
        self.assertFalse(any(call[:3] == ["device", "wifi", "hotspot"] for call in self.load()["calls"]))

    def test_setup_with_no_network_raises_the_hotspot(self) -> None:
        self.no_network(profiles=[])
        answer = self.run_wifi("setup")
        hotspot = answer["hotspot"]
        self.assertEqual(answer["why"], "raised")
        self.assertRegex(hotspot["ssid"], r"^Console-[A-Z2-9]{4}$")
        self.assertRegex(hotspot["password"], r"^[a-z2-9]{8}$")
        self.assertEqual(hotspot["address"], "10.42.0.1")
        calls = self.load()["calls"]
        self.assertIn(["connection", "modify", "console-setup", "connection.autoconnect", "no"], calls)
        # A new name and password each time.
        self.run_wifi("hotspot-down")
        again = self.run_wifi("setup")["hotspot"]
        self.assertNotEqual((again["ssid"], again["password"]), (hotspot["ssid"], hotspot["password"]))
        # Asked again while it is up, the same one, not another.
        self.assertEqual(self.run_wifi("setup")["hotspot"]["ssid"], again["ssid"])

    def test_a_saved_network_that_will_not_join_then_the_hotspot(self) -> None:
        self.no_network(profiles=[{"name": "Elmwood", "ssid": "Elmwood", "uuid": "u-elmwood", "psk": "changed!"}])
        answer = self.run_wifi("setup")
        self.assertEqual(answer["why"], "raised")

    def test_with_the_hotspot_up_the_screen_still_has_networks(self) -> None:
        self.no_network(profiles=[])
        self.run_wifi("setup")
        status = self.run_wifi("status")
        self.assertEqual(status["ssid"], "")  # on its own network, not anyone else's
        self.assertEqual(status["hotspot"]["address"], "10.42.0.1")
        self.assertTrue(status["hotspot"]["ssid"].startswith("Console-"))
        # The radio serving phones scans nothing: the scan from before it went up.
        networks = self.run_wifi("scan")["networks"]
        names = [n["ssid"] for n in networks]
        self.assertEqual(set(names), {"Elmwood", "GoodElmwood", "Cafe: free", "Office"})
        self.assertFalse(any(n["in_use"] for n in networks))
        self.assertNotIn(status["hotspot"]["ssid"], names)

    def test_a_right_password_drops_the_hotspot_and_joins(self) -> None:
        self.no_network(profiles=[])
        self.run_wifi("setup")
        answer = self.run_wifi("join", "GoodElmwood", password="letmein1")
        self.assertTrue(answer["ok"])
        self.assertTrue(answer["hotspot_dropped"])
        self.assertEqual(answer["address"], "192.168.1.13")
        state = self.load()
        self.assertEqual(state["active"], "GoodElmwood")
        self.assertNotIn("console-setup", [p["name"] for p in state["profiles"]])
        self.assertFalse((self.dir / "console-hotspot.json").exists())

    def test_a_wrong_password_brings_the_hotspot_back(self) -> None:
        self.no_network(profiles=[])
        name = self.run_wifi("setup")["hotspot"]["ssid"]
        answer = self.run_wifi("join", "GoodElmwood", password="wrong123")
        self.assertEqual((answer["ok"], answer["why"], answer["hotspot"]), (False, "password", True))
        self.assertEqual(self.load()["active"], "console-setup")
        self.assertEqual(self.run_wifi("status")["hotspot"]["ssid"], name)  # the same, for the phone to find

    def test_a_network_out_of_reach_brings_the_hotspot_back(self) -> None:
        self.no_network(profiles=[])
        name = self.run_wifi("setup")["hotspot"]["ssid"]
        answer = self.run_wifi("join", "Nowhere", password="whatever1", extra={"CONSOLE_WIFI_LOOK_WAIT": "1"})
        self.assertEqual((answer["ok"], answer["why"], answer["hotspot"]), (False, "missing", True))
        self.assertNotIn("raised", answer)
        self.assertEqual(self.run_wifi("status")["hotspot"]["ssid"], name)

    def test_a_router_that_gives_no_address_brings_the_hotspot_back(self) -> None:
        """The password was right, so it is kept, but nobody can reach a console that
        waits for an address for ever: after a while its own Wi-Fi comes back."""
        self.no_network(profiles=[])
        name = self.run_wifi("setup")["hotspot"]["ssid"]
        started = time.monotonic()
        answer = self.run_wifi("join", "SlowDhcp", password="right1234", extra={"CONSOLE_WIFI_ADDRESS_WAIT": "2"})
        self.assertGreaterEqual(time.monotonic() - started, 2)
        self.assertEqual((answer["ok"], answer["why"], answer["hotspot"]), (False, "address", True))
        state = self.load()
        self.assertEqual(state["active"], "console-setup")
        self.assertIn("SlowDhcp", [p["ssid"] for p in state["profiles"]])  # kept, for a later look
        self.assertEqual(self.run_wifi("status")["hotspot"]["ssid"], name)

    def test_an_address_that_comes_late_still_joins(self) -> None:
        self.no_network(profiles=[])
        self.run_wifi("setup")
        self.state = self.load()
        self.state["networks"]["SlowDhcp"] = {"timeout_in": "70 (connecting (getting IP configuration))"}
        self.save()
        out = self.dir / "answer.json"
        env = dict(os.environ, NMCLI=str(self.dir / "nmcli"), XDG_RUNTIME_DIR=str(self.dir),
                   CONSOLE_WIFI_PASSWORD="right1234", CONSOLE_WIFI_ADDRESS_WAIT="20")
        env.pop("CONSOLE_WIFI_FAKE", None)
        process = subprocess.Popen([sys.executable, str(WIFI), "join", "SlowDhcp", f"--out={out}"], env=env)
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:  # once the join is waiting, the address comes
            state = self.load()
            if state.get("device_state", "").startswith("70"):
                state["device_state"] = "100 (connected)"
                state["active"] = "SlowDhcp"
                (self.dir / "state.json").write_text(json.dumps(state))
                break
            time.sleep(0.1)
        process.wait(timeout=60)
        answer = json.loads(out.read_text())
        self.assertEqual((answer["ok"], answer.get("hotspot_dropped")), (True, True))
        self.assertNotIn("console-setup", [p["name"] for p in self.load()["profiles"]])

    def test_a_hotspot_that_will_not_come_back_is_raised_anew(self) -> None:
        self.no_network(profiles=[])
        old = self.run_wifi("setup")["hotspot"]
        self.state = self.load()
        self.state["hotspot_stuck"] = True
        self.save()
        answer = self.run_wifi("join", "GoodElmwood", password="wrong123")
        self.assertEqual((answer["ok"], answer["why"], answer["hotspot"]), (False, "password", True))
        new = answer["raised"]
        self.assertNotEqual((new["ssid"], new["password"]), (old["ssid"], old["password"]))
        self.assertEqual(new["address"], "10.42.0.1")
        self.assertEqual(self.run_wifi("status")["hotspot"]["ssid"], new["ssid"])
        self.assertEqual(self.run_wifi("setup")["hotspot"]["password"], new["password"])  # what the TV's code is made from

    def test_a_join_from_the_hotspot_waits_for_the_radios_list(self) -> None:
        """The radio lists nothing for some seconds after it stops serving, and nmcli
        joins only a network in its list."""
        self.no_network(profiles=[])
        self.run_wifi("setup")
        self.state = self.load()
        self.state["scan_empty"] = 3
        self.state["calls"] = []
        self.save()
        answer = self.run_wifi("join", "GoodElmwood", password="letmein1")
        self.assertTrue(answer["ok"])
        calls = self.load()["calls"]
        asked = next(i for i, call in enumerate(calls) if "connect" in call and "--ask" in call)
        looks = [call for call in calls[:asked] if call[:3] == ["-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY"]]
        self.assertGreaterEqual(len(looks), 4)  # three empty lists, then the one with it in

    def test_setup_waits_for_a_cable_that_is_coming_up(self) -> None:
        self.no_network(profiles=[], wired_state="connecting (getting IP configuration)")
        answer = self.run_wifi("setup")
        self.assertEqual((answer["hotspot"], answer["why"]), ({}, "cable coming"))
        self.assertFalse(any(call[:3] == ["device", "wifi", "hotspot"] for call in self.load()["calls"]))

    def test_hotspot_down(self) -> None:
        self.no_network(profiles=[])
        self.run_wifi("setup")
        self.assertTrue(self.run_wifi("hotspot-down")["ok"])
        self.assertIsNone(self.load()["active"])
        self.assertEqual(self.run_wifi("status")["hotspot"], {})

    def test_the_hotspot_is_not_a_saved_network(self) -> None:
        self.no_network(profiles=[])
        self.run_wifi("setup")
        self.state = self.load()
        self.state["active"] = None  # down, its profile kept
        self.state["scan"] += " :%s:99:WPA2\n" % self.state["profiles"][0]["ssid"]
        self.save()
        saved = [n for n in self.run_wifi("scan")["networks"] if n["saved"]]
        self.assertEqual(saved, [])

    # --------------------------------- a look for a saved network, with the hotspot up

    # What the radio finds with the home router off.
    AWAY = " :Cafe\\: free:44:--\n :Office:30:WPA2 802.1X\n"

    def stranded(self, **more) -> dict:
        """The console on its own Wi-Fi with Elmwood saved and out of reach, as after a
        power cut that its router is slower to come back from. Returns the hotspot."""
        self.no_network(scan=self.AWAY, **more)
        answer = self.run_wifi("setup")
        self.assertEqual(answer["why"], "raised")
        self.state = self.load()
        return answer["hotspot"]

    def test_a_look_joins_the_saved_network_once_it_is_back(self) -> None:
        self.stranded()
        self.state.update(scan=SCAN, scan_empty=2)  # the router is back; the radio's list is empty at first
        self.save()
        answer = self.run_wifi("rejoin")
        self.assertEqual((answer["why"], answer["ssid"], answer["hotspot"], answer["again"]),
                         ("saved", "Elmwood", False, False))
        state = self.load()
        self.assertEqual(state["active"], "Elmwood")
        self.assertNotIn("console-setup", [p["name"] for p in state["profiles"]])
        self.assertFalse((self.dir / "console-hotspot.json").exists())
        self.assertEqual(self.run_wifi("status")["hotspot"], {})

    def test_a_look_that_finds_nothing_brings_the_same_hotspot_back(self) -> None:
        hotspot = self.stranded()
        self.state["scan"] = self.AWAY + " :Library:50:--\n"
        self.save()
        answer = self.run_wifi("rejoin")
        self.assertEqual((answer["why"], answer["hotspot"], answer["again"]), ("none in reach", True, True))
        state = self.load()
        self.assertIn(["connection", "down", "console-setup"], state["calls"])  # the radio cannot look while it serves
        self.assertEqual(state["active"], "console-setup")
        profile = next(p for p in state["profiles"] if p["name"] == "console-setup")
        self.assertEqual((profile["ssid"], profile["psk"]), (hotspot["ssid"], hotspot["password"]))
        up = self.run_wifi("setup")["hotspot"]  # what the TV's code is made from: as it was
        self.assertEqual((up["ssid"], up["password"]), (hotspot["ssid"], hotspot["password"]))
        # The Wi-Fi screen's list is the look's, newer than the one from before the hotspot.
        self.assertIn("Library", [n["ssid"] for n in self.run_wifi("scan")["networks"]])

    def test_a_look_with_no_network_saved_leaves_the_hotspot_alone(self) -> None:
        self.no_network(profiles=[])
        self.run_wifi("setup")
        answer = self.run_wifi("rejoin")
        self.assertEqual((answer["why"], answer["hotspot"], answer["again"]), ("none saved", True, False))
        state = self.load()
        self.assertNotIn(["connection", "down", "console-setup"], state["calls"])
        self.assertEqual(state["active"], "console-setup")

    def test_a_look_with_no_hotspot_up_does_nothing(self) -> None:
        self.no_network()
        answer = self.run_wifi("rejoin")
        self.assertEqual((answer["why"], answer["hotspot"], answer["again"]), ("not up", False, False))
        self.assertIsNone(self.load()["active"])

    def test_a_saved_network_that_keeps_refusing_is_left_alone(self) -> None:
        # In reach, and its password changed at the router. setup tries it once.
        self.no_network(profiles=[{"name": "Elmwood", "ssid": "Elmwood", "uuid": "u-elmwood", "psk": "changed!"}])
        self.assertEqual(self.run_wifi("setup")["why"], "raised")
        looks = [self.run_wifi("rejoin") for _ in range(3)]
        self.assertEqual([look["why"] for look in looks], ["would not join", "would not join", "given up"])
        self.assertEqual([look["again"] for look in looks], [True, False, False])
        self.assertTrue(all(look["hotspot"] for look in looks))
        state = self.load()
        tries = [call for call in state["calls"] if call[-3:] == ["connection", "up", "Elmwood"]]
        self.assertEqual(len(tries), 3)
        self.assertEqual(state["active"], "console-setup")
        self.assertEqual(state["calls"].count(["connection", "down", "console-setup"]), 2)  # not for the third look

    def test_the_made_up_look(self) -> None:
        fake = self.dir / "fake.json"
        state = {"country": "US", "radio": True, "delay": 0, "saved": ["Home"], "networks": []}
        fake.write_text(json.dumps(state))
        env = {"CONSOLE_WIFI_FAKE": str(fake)}
        self.assertEqual(self.run_wifi("setup", extra=env)["why"], "raised")
        look = self.run_wifi("rejoin", extra=env)
        self.assertEqual((look["why"], look["hotspot"], look["again"]), ("none in reach", True, True))
        state = json.loads(fake.read_text())
        state["networks"] = [{"ssid": "Home", "signal": 80, "password": "letmein1"}]
        fake.write_text(json.dumps(state))
        look = self.run_wifi("rejoin", extra=env)
        self.assertEqual((look["why"], look["ssid"], look["hotspot"]), ("saved", "Home", False))
        status = self.run_wifi("status", extra=env)
        self.assertEqual((status["ssid"], status["hotspot"]), ("Home", {}))

    def test_the_made_up_hotspot(self) -> None:
        fake = self.dir / "fake.json"
        fake.write_text(json.dumps({"country": "US", "radio": True, "delay": 0, "saved": [],
                                    "networks": [{"ssid": "Home", "signal": 80, "password": "letmein1"}]}))
        env = {"CONSOLE_WIFI_FAKE": str(fake)}
        self.assertEqual(self.run_wifi("setup", extra=env)["hotspot"]["ssid"], "Console-TEST")
        self.assertEqual(self.run_wifi("status", extra=env)["hotspot"]["address"], "10.42.0.1")
        wrong = self.run_wifi("join", "Home", password="nope", extra=env)
        self.assertEqual((wrong["why"], wrong["hotspot"]), ("password", True))
        right = self.run_wifi("join", "Home", password="letmein1", extra=env)
        self.assertTrue(right["hotspot_dropped"])
        self.assertEqual(self.run_wifi("status", extra=env)["hotspot"], {})
        self.assertEqual(self.run_wifi("setup", extra=env)["why"], "wifi")

    def test_the_made_up_wifi(self) -> None:
        fake = self.dir / "fake.json"
        fake.write_text(json.dumps({"country": "", "radio": False, "delay": 0, "guess": "GB",
                                    "networks": [{"ssid": "Home", "signal": 80, "password": "letmein1"}]}))
        env = {"CONSOLE_WIFI_FAKE": str(fake)}
        status = self.run_wifi("status", extra=env)
        self.assertEqual((status["country"], status["guess"]), ("", "GB"))
        self.assertTrue(self.run_wifi("country", "US", extra=env)["ok"])
        status = self.run_wifi("status", extra=env)
        self.assertEqual(status["country"], "US")
        self.assertIn(["GB", "Britain (UK)"], status["countries"])
        self.assertEqual(self.run_wifi("join", "Home", password="nope", extra=env)["why"], "password")
        self.assertTrue(self.run_wifi("join", "Home", password="letmein1", extra=env)["ok"])
        self.assertTrue(self.run_wifi("scan", extra=env)["networks"][0]["in_use"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
