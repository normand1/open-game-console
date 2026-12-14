#!/usr/bin/env python3
"""The console's Wi-Fi, for the menu's Wi-Fi screen (launcher/wifi.gd).

The menu starts one command at a time and reads its answer from a JSON file when the
command ends, so the menu never waits on the network:

    python3 wifi.py status --out=FILE        the radio, its country, what it is joined to
    python3 wifi.py scan --out=FILE          the networks in reach
    python3 wifi.py join SSID --out=FILE     joins one; its password, if it needs one, is
                                             in CONSOLE_WIFI_PASSWORD
    python3 wifi.py country CC --out=FILE    sets the country and turns the radio on
    python3 wifi.py setup --out=FILE         with no network: joins a saved one in reach,
                                             else raises the console's own Wi-Fi (the
                                             setup hotspot), for a phone to join; nothing
                                             while a cable is getting its address
    python3 wifi.py hotspot-down --out=FILE  takes the console's own Wi-Fi down
    python3 wifi.py rejoin --out=FILE        with the console's own Wi-Fi up: looks for a
                                             saved network, and joins one in reach;
                                             else the same hotspot comes back

The setup hotspot gets a new name and password each time, shown on the TV. Joining a
network while it is up takes it down first, and a join that fails brings it back,
whatever the reason (a wrong password, a network out of reach, a router that gives no
address), so the phone that asked can find the console again: its answer says
"hotspot": true, with "raised" when the old one would not come back and a new one,
with a new name and password, is up in its place. The radio cannot scan while it serves
(on wizardbox nmcli lists nothing, and iw says the device is busy), so what a scan
found before it went up is kept (HOTSPOT_FILE) for the Wi-Fi screen, and NetworkManager
never joins a saved network by itself while it is up: a router that starts after the
console would leave it on its own Wi-Fi for good. `rejoin` is the look that mends that,
and the menu asks for it now and then while no phone is on the hotspot.

Everything goes through NetworkManager's nmcli. setup-pi.sh lets the console's user
scan and join without a password (a polkit rule), and gives it the one root command it
needs, for the country (console-wifi-country, through sudo).

The password reaches nmcli on its standard input, not its command line, where any
program on the console could read it.

CONSOLE_WIFI_FAKE=FILE swaps the Pi's Wi-Fi for a made-up one kept in FILE (JSON), for
trying the menu on a computer. dev/test_wifi.py has its shape.
"""
import json
import os
import re
import select
import subprocess
import sys
import time
from pathlib import Path

NMCLI = os.environ.get("NMCLI", "nmcli")
# The system's log, read to tell a network that turned the console away from a wrong
# password. CONSOLE_WIFI_JOURNAL names another program, for tests.
JOURNAL = os.environ.get("CONSOLE_WIFI_JOURNAL", "journalctl")
COUNTRY_HELPER = "/usr/local/sbin/console-wifi-country"
# Where the kernel's command line is kept, which holds the Wi-Fi country: Raspberry Pi
# OS's cmdline.txt, or the boot settings Armbian makes its own from (an Orange Pi 5), or
# Orange Pi's own system, made from Armbian, does (an Orange Pi 4 Pro).
# wifi-country.sh writes whichever is there.
BOOT_FILES = ("/boot/firmware/cmdline.txt", "/boot/armbianEnv.txt", "/boot/orangepiEnv.txt")
CMDLINE = Path(os.environ.get("CONSOLE_CMDLINE")
               or next((name for name in BOOT_FILES if os.path.exists(name)), BOOT_FILES[0]))
ZONES = Path("/usr/share/zoneinfo")
# The link that names the time zone. CONSOLE_LOCALTIME names another, for tests.
LOCALTIME = os.environ.get("CONSOLE_LOCALTIME", "/etc/localtime")
# How long a join may take before the console gives up on it. A wrong password is
# known sooner: NetworkManager asks for it again.
JOIN_WAIT = 45
WPA_LONGEST = 63
# The console's own network: NetworkManager's profile for it, the address NetworkManager
# gives a shared connection, and where its name, password and the scan before it are
# kept while it is up (the run-time folder: gone at the next start).
HOTSPOT = "console-setup"
HOTSPOT_ADDRESS = "10.42.0.1"
HOTSPOT_FILE = Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp") / "console-hotspot.json"
# A look for a saved network (rejoin): how long it waits for the radio's first list once
# the hotspot is down (wizardbox's had nothing for 5.4 s, then seven networks), and how
# many looks a saved network may refuse to join before it is left alone.
LOOK_WAIT = float(os.environ.get("CONSOLE_WIFI_LOOK_WAIT") or 9)
REFUSALS = 3
# A join from the console's own Wi-Fi that took the password and then got no address:
# how much longer it may wait for one before the console's own Wi-Fi comes back. Nobody
# can reach the console meanwhile.
ADDRESS_WAIT = float(os.environ.get("CONSOLE_WIFI_ADDRESS_WAIT") or 30)
# Letters a person can read off a TV and type without mistaking one for another.
PLAIN = "abcdefghjkmnpqrstuvwxyz23456789"


class Failed(Exception):
    """A step that went wrong, with what to tell the player in `why`."""

    def __init__(self, why: str, detail: str = "") -> None:
        super().__init__(detail or why)
        self.why = why
        self.detail = detail


# ------------------------------------------------------------------------ nmcli

def nmcli(*args: str, timeout: float = 20) -> str:
    done = subprocess.run([NMCLI, *args], capture_output=True, text=True, timeout=timeout)
    if done.returncode != 0:
        raise Failed("error", (done.stderr or done.stdout).strip())
    return done.stdout


def fields(line: str) -> list[str]:
    r"""One line of nmcli's terse output (-t) split into its fields. A ':' inside a
    field comes escaped as '\:', and a '\' as '\\'."""
    out, field, escaped = [], [], False
    for ch in line:
        if escaped:
            field.append(ch)
            escaped = False
        elif ch == "\\":
            escaped = True
        elif ch == ":":
            out.append("".join(field))
            field = []
        else:
            field.append(ch)
    out.append("".join(field))
    return out


def rows(text: str) -> list[list[str]]:
    return [fields(line) for line in text.splitlines() if line]


def wifi_device() -> str:
    for device, kind, *_ in rows(nmcli("-t", "-f", "DEVICE,TYPE", "device")):
        if kind == "wifi":
            return device
    return ""


def address_of(device: str) -> str:
    """The device's IPv4 address, without its /24."""
    try:
        text = nmcli("-t", "-g", "IP4.ADDRESS", "device", "show", device)
    except Failed:
        return ""
    first = text.split("|")[0].strip()
    return first.split("/")[0]


def saved_networks() -> dict[str, str]:
    """SSID -> the name of the profile NetworkManager keeps for it."""
    saved = {}
    for name, kind, *_ in rows(nmcli("-t", "-f", "NAME,TYPE", "connection", "show")):
        if kind != "802-11-wireless" or name == HOTSPOT:
            continue
        try:
            ssid = nmcli("-t", "-g", "802-11-wireless.ssid", "connection", "show", name).strip()
        except Failed:
            continue
        if ssid:
            saved.setdefault(ssid, name)
    return saved


def hotspot_info() -> dict:
    """The setup hotspot's name, password, address and the scan before it, if it is up."""
    try:
        info = json.loads(HOTSPOT_FILE.read_text())
    except (OSError, ValueError):
        return {}
    return info if isinstance(info, dict) else {}


def hotspot_up(device: str) -> bool:
    try:
        return nmcli("-t", "-g", "GENERAL.CONNECTION", "device", "show", device).strip() == HOTSPOT
    except Failed:
        return False


def wifi_profiles() -> set[str]:
    return {uuid for uuid, kind in
            (r[:2] for r in rows(nmcli("-t", "-f", "UUID,TYPE", "connection", "show")))
            if kind == "802-11-wireless"}


# ---------------------------------------------------------------------- country

def country() -> str:
    """The Wi-Fi country the console is set to, or "" if none is. Read from the boot
    command line, where raspi-config keeps it (and wifi-country.sh, on Armbian), so a
    country set since the last start counts too."""
    for source in (CMDLINE, Path("/proc/cmdline")):
        try:
            found = re.search(r"cfg80211\.ieee80211_regdom=(\w\w)\b", source.read_text())
        except OSError:
            continue
        if found and found.group(1) != "00":
            return found.group(1).upper()
        if source == CMDLINE and source.exists():
            return ""
    return ""


def countries() -> list[list[str]]:
    """[code, name] for every country, by name."""
    found = []
    try:
        for line in (ZONES / "iso3166.tab").read_text().splitlines():
            if line and not line.startswith("#") and "\t" in line:
                code, name = line.split("\t", 1)
                found.append([code.strip(), name.strip()])
    except OSError:
        pass
    return sorted(found, key=lambda c: c[1])


def country_from_timezone() -> str:
    """The console's own guess at where it is: the country of its time zone."""
    zone = ""
    try:
        zone = os.readlink(LOCALTIME).split("zoneinfo/", 1)[-1]
    except OSError:
        try:
            zone = Path("/etc/timezone").read_text().strip()
        except OSError:
            return ""
    try:
        for line in (ZONES / "zone.tab").read_text().splitlines():
            parts = line.split("\t")
            if len(parts) >= 3 and parts[2] == zone:
                return parts[0]
    except OSError:
        pass
    return ""


# --------------------------------------------------------------------- commands

def status() -> dict:
    device = wifi_device()
    radio = "enabled" in nmcli("-t", "-f", "WIFI", "radio")
    ssid = ""
    address = ""
    hotspot = {}
    if device:
        connection = nmcli("-t", "-g", "GENERAL.CONNECTION", "device", "show", device).strip()
        if connection == HOTSPOT:  # the console's own network: on no one else's
            info = hotspot_info()
            hotspot = {"ssid": info.get("ssid", ""), "address": address_of(device) or HOTSPOT_ADDRESS}
        elif connection:
            try:
                ssid = nmcli("-t", "-g", "802-11-wireless.ssid", "connection", "show", connection).strip()
            except Failed:
                ssid = connection
            address = address_of(device)
    wired = ""
    for name, kind, state, *_ in rows(nmcli("-t", "-f", "DEVICE,TYPE,STATE", "device")):
        if kind == "ethernet" and state == "connected":
            wired = address_of(name) or wired
    here = country()
    answer = {"device": device, "radio": radio, "country": here, "ssid": ssid,
              "address": address, "wired": wired, "hotspot": hotspot}
    if device:  # to ask for one, or to change it from the list (the image carries one)
        answer["countries"] = countries()
        answer["guess"] = country_from_timezone()
    return answer


def scan() -> dict:
    device = wifi_device()
    if not device:
        raise Failed("no wifi")
    listing = ["-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "device", "wifi", "list", "ifname", device]
    try:
        text = nmcli(*listing, "--rescan", "yes", timeout=30)
    except Failed:
        # "Scanning not allowed immediately following previous scan": use that one.
        text = nmcli(*listing, "--rescan", "no")
    saved = saved_networks()
    best: dict[str, dict] = {}
    for in_use, ssid, signal, security, *_ in rows(text):
        if not ssid:  # a hidden network: it has to be named to be joined
            continue
        security = "" if security in ("", "--") else security
        network = {
            "ssid": ssid,
            "signal": int(signal or 0),
            "secure": bool(security),
            "enterprise": "802.1X" in security,
            "saved": ssid in saved,
            "in_use": in_use.strip() == "*",
        }
        # The same name from several radios (both bands, or a mesh): keep the
        # strongest, and that it is the one in use if any of them is.
        old = best.get(ssid)
        if old is None or network["signal"] > old["signal"]:
            network["in_use"] = network["in_use"] or bool(old and old["in_use"])
            best[ssid] = network
        elif network["in_use"]:
            old["in_use"] = True
    networks = sorted(best.values(), key=lambda n: (not n["in_use"], -n["signal"], n["ssid"].lower()))
    if not networks and hotspot_up(device):
        # The radio serving phones may not scan: what it found before it went up.
        networks = [dict(n, in_use=False) for n in hotspot_info().get("networks", [])]
    return {"networks": networks}


def cable_coming() -> bool:
    """Whether a cable is in and NetworkManager is partway through bringing it up: its
    address is seconds away, and the console's own Wi-Fi would only come and go."""
    for _name, kind, state, *_ in rows(nmcli("-t", "-f", "DEVICE,TYPE,STATE", "device")):
        if kind == "ethernet" and state.startswith("connecting"):
            return True
    return False


def setup() -> dict:
    """With no network: nothing if a cable or Wi-Fi is on one, or NetworkManager is
    joining one or bringing a cable up; a saved network in reach is joined; else the
    setup hotspot goes up. The menu asks a few seconds after it starts, so that a new
    console shows the code for a phone at once, and again every so often while the
    answer is to wait."""
    device = wifi_device()
    if not device:
        raise Failed("no wifi")
    now = status()
    if now["wired"]:
        return {"ok": True, "hotspot": {}, "why": "cable"}
    if now["hotspot"]:
        info = hotspot_info()
        return {"ok": True, "hotspot": {**now["hotspot"], "password": info.get("password", ""),
                                        "device": device}, "why": "up"}
    if now["ssid"]:
        return {"ok": True, "hotspot": {}, "why": "wifi"}
    if cable_coming():
        return {"ok": True, "hotspot": {}, "why": "cable coming"}
    try:
        state = int(nmcli("-t", "-g", "GENERAL.STATE", "device", "show", device).split(" ")[0])
    except (Failed, ValueError):
        state = 0
    if 40 <= state < 100:  # NetworkManager is partway through joining a network
        return {"ok": True, "hotspot": {}, "why": "joining"}
    if not now["radio"]:
        nmcli("radio", "wifi", "on")
        time.sleep(3)
    networks = scan()["networks"]
    joined, refused = join_saved(networks, saved_networks(), {})
    if joined:
        return {"ok": True, "hotspot": {}, "why": "saved", "ssid": joined}
    return raise_hotspot(device, networks, refused)


def join_saved(networks: list, saved: dict[str, str], refused: dict[str, int]) -> tuple[str, dict[str, int]]:
    """Joins the strongest saved network among `networks` (strongest first, as scan()
    gives them), leaving out those that have refused REFUSALS times. Returns its name,
    or "" if none joined, and `refused` with each that would not join counted once
    more. A count is not for good: a router just started may not answer yet."""
    refused = dict(refused)
    for network in networks:
        ssid = network["ssid"]
        if not network.get("saved") or ssid not in saved or refused.get(ssid, 0) >= REFUSALS:
            continue
        try:
            done = subprocess.run([NMCLI, "--wait", "30", "connection", "up", saved[ssid]],
                                  capture_output=True, text=True, timeout=60)
            if done.returncode == 0:
                return ssid, refused
        except subprocess.TimeoutExpired:
            pass
        refused[ssid] = refused.get(ssid, 0) + 1
    return "", refused


def write_hotspot_info(info: dict) -> None:
    part = HOTSPOT_FILE.with_suffix(".part")
    part.write_text(json.dumps(info))
    part.chmod(0o600)
    os.replace(part, HOTSPOT_FILE)


def raise_hotspot(device: str, networks: list, refused: dict[str, int] | None = None) -> dict:
    """The console's own network, with a new name and password: a WPA2 network on its
    radio, NetworkManager handing out addresses (10.42.0.x) and the console at
    10.42.0.1. Not joined again by itself at the next start. `refused` is the saved
    networks that would not join, for the looks that follow (rejoin)."""
    import secrets
    subprocess.run([NMCLI, "connection", "delete", HOTSPOT], capture_output=True)  # an old one
    ssid = "Console-" + "".join(secrets.choice(PLAIN) for _ in range(4)).upper()
    password = "".join(secrets.choice(PLAIN) for _ in range(8))
    # The password is on nmcli's command line for a moment; it is on the TV anyway.
    nmcli("device", "wifi", "hotspot", "ifname", device, "con-name", HOTSPOT, "ssid", ssid,
          "password", password, timeout=60)
    nmcli("connection", "modify", HOTSPOT, "connection.autoconnect", "no")
    info = {"ssid": ssid, "password": password, "address": address_of(device) or HOTSPOT_ADDRESS,
            "device": device, "networks": networks, "refused": refused or {}}
    write_hotspot_info(info)
    return {"ok": True, "hotspot": {k: v for k, v in info.items() if k not in ("networks", "refused")},
            "why": "raised"}


def hotspot_down() -> dict:
    subprocess.run([NMCLI, "connection", "delete", HOTSPOT], capture_output=True, timeout=60)
    HOTSPOT_FILE.unlink(missing_ok=True)
    return {"ok": True}


def rejoin() -> dict:
    """With the setup hotspot up: a look for a saved network, joined if one is in reach.
    The hotspot goes down for the look, as the radio cannot scan while it serves, and
    the same one comes back, name and password, unless a network was joined: about
    seven seconds on wizardbox either way. "again" says
    whether a later look could find anything: not with no network saved, or with every
    saved one having refused REFUSALS times."""
    device = wifi_device()
    if not device or not hotspot_up(device):
        return {"ok": True, "why": "not up", "hotspot": False, "again": False}
    saved = saved_networks()
    info = hotspot_info()
    kept = info.get("refused")
    refused = {ssid: int(count) for ssid, count in kept.items()
               if isinstance(count, int)} if isinstance(kept, dict) else {}
    if not any(refused.get(ssid, 0) < REFUSALS for ssid in saved):
        return {"ok": True, "why": "given up" if saved else "none saved", "hotspot": True, "again": False}
    nmcli("connection", "down", HOTSPOT, timeout=60)
    networks, joined, before = [], "", dict(refused)
    try:
        # The radio's list is empty for some seconds after it stops serving.
        deadline = time.monotonic() + LOOK_WAIT
        while True:
            networks = scan()["networks"]
            if networks or time.monotonic() >= deadline:
                break
            time.sleep(1)
        joined, refused = join_saved(networks, saved, refused)
    except (Failed, OSError, subprocess.SubprocessError):
        pass  # whatever went wrong, the hotspot comes back below
    if joined:
        hotspot_down()
        return {"ok": True, "why": "saved", "ssid": joined, "hotspot": False, "again": False}
    again = any(refused.get(ssid, 0) < REFUSALS for ssid in saved)
    raised = hotspot_back(device, info, networks, refused)
    if raised is not None:
        return {**raised, "again": again}
    return {"ok": True, "why": "would not join" if refused != before else "none in reach",
            "hotspot": True, "again": again}


def hotspot_back(device: str, info: dict, networks: list, refused: dict[str, int]) -> dict | None:
    """Brings the setup hotspot back after it went down for a look or a join. The same
    one, name and password, so the code on the TV stays good: then None, with `networks`
    (a newer list than the one from before it went up) and `refused` kept for the Wi-Fi
    screen and the next look. If it will not come back, or its name and password are
    lost, a new one is raised, and this returns raise_hotspot's answer."""
    try:
        back = subprocess.run([NMCLI, "--wait", "30", "connection", "up", HOTSPOT],
                              capture_output=True, text=True, timeout=60)
        came = back.returncode == 0 and bool(info.get("ssid")) and hotspot_up(device)
    except subprocess.TimeoutExpired:
        came = False
    if not came:
        return raise_hotspot(device, networks or info.get("networks", []), refused)
    info = dict(info, refused=refused)
    if networks:
        info["networks"] = networks
    write_hotspot_info(info)
    return None


def join(ssid: str, password: str) -> dict:
    """Joins a network. With the setup hotspot up, it goes down first (one radio). It
    stays down if the join worked. If the join failed, whatever the reason, it comes
    back, for the phone that asked to find the console again: nothing else can reach a
    console with no cable. The answer then says "hotspot": true, and "raised" (its new
    name, password and address) if the old one would not come back."""
    device = wifi_device()
    if not device or not hotspot_up(device):
        return join_network(ssid, password)
    info = hotspot_info()
    kept = info.get("refused")
    refused = {name: count for name, count in kept.items()
               if isinstance(count, int)} if isinstance(kept, dict) else {}
    nmcli("connection", "down", HOTSPOT, timeout=60)
    networks: list = []
    try:
        # The radio's list is empty for some seconds after it stops serving (5.4 s on
        # wizardbox), and nmcli joins only a network that is in it.
        deadline = time.monotonic() + LOOK_WAIT
        while True:
            networks = scan()["networks"]
            if any(network["ssid"] == ssid for network in networks) or time.monotonic() >= deadline:
                break
            time.sleep(1)
        answer = join_network(ssid, password)
        if answer.get("why") == "address" and wait_for_address(device):
            answer = {"ok": True, "ssid": ssid, "address": address_of(device)}
    except Failed as failure:
        answer = {"ok": False, "ssid": ssid, "why": failure.why, "detail": failure.detail}
    except (OSError, subprocess.SubprocessError) as error:
        answer = {"ok": False, "ssid": ssid, "why": "error", "detail": str(error)}
    if answer.get("ok"):
        hotspot_down()
        answer["hotspot_dropped"] = True
        return answer
    try:
        raised = hotspot_back(device, info, networks, refused)
    except (Failed, OSError, subprocess.SubprocessError):
        answer["hotspot"] = False  # the menu raises one itself, as at a start with no network
        return answer
    answer["hotspot"] = True
    if raised is not None:
        answer["raised"] = raised["hotspot"]
    return answer


def wait_for_address(device: str) -> bool:
    """After a join that took the password: whether the router gives the console an
    address within ADDRESS_WAIT. False as soon as NetworkManager gives the join up."""
    deadline = time.monotonic() + ADDRESS_WAIT
    while time.monotonic() < deadline:
        try:
            reached = nmcli("-t", "-g", "GENERAL.STATE", "device", "show", device).split(" ")[0].strip()
        except Failed:
            reached = ""
        if reached == "100":
            return True
        if reached not in ("70", "80", "90"):
            return False
        time.sleep(1)
    return False


def turned_away(since: float) -> bool:
    """Whether a join begun at `since` (seconds since 1970) failed before the password
    was ever tried: the network turned the console away, or did not answer it. The
    radio's own program says "Associated with" once a network has let the console in,
    and only then is the password put to it. NetworkManager cannot tell the two apart:
    it asks for the password again either way, which read as a wrong password to a
    player who had typed the right one (seen on a Pi 5, 5 Dec 2026: five tries at one
    network, each refused in under a second). False when the log cannot be read, so
    the answer is then a wrong password, as before."""
    try:
        done = subprocess.run([JOURNAL, "-u", "wpa_supplicant", "--since", "@%d" % since, "-o", "cat", "--no-pager"],
                              capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return False
    said = done.stdout
    if done.returncode != 0 or "Associated with" in said or "WRONG_KEY" in said or "4-Way Handshake failed" in said:
        return False
    return "CTRL-EVENT-ASSOC-REJECT" in said


def join_network(ssid: str, password: str) -> dict:
    device = wifi_device()
    if not device:
        raise Failed("no wifi")
    if len(password) > WPA_LONGEST:
        raise Failed("password", "longer than a Wi-Fi password can be")
    before = wifi_profiles()
    began = time.time() - 1
    # --ask makes nmcli ask for a password on its standard input when NetworkManager
    # needs one: for a new network, or a saved one whose password has changed. Asked a
    # second time, the one it was given was wrong.
    process = subprocess.Popen(
        [NMCLI, "--ask", "--wait", str(JOIN_WAIT), "device", "wifi", "connect", ssid, "ifname", device],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    process.stdin.write((password + "\n").encode())
    process.stdin.close()
    said = b""
    deadline = time.monotonic() + JOIN_WAIT + 10
    wrong = False
    while True:
        if time.monotonic() > deadline:
            process.kill()
            break
        ready = select.select([process.stdout], [], [], 0.5)[0]
        if ready:
            chunk = os.read(process.stdout.fileno(), 4096)
            if not chunk:
                break
            said += chunk
            if said.count(b"Password (") >= 2:
                wrong = True
                process.kill()
                break
    process.wait()
    text = said.decode(errors="replace")
    if process.returncode == 0 and not wrong:
        return {"ok": True, "ssid": ssid, "address": address_of(device)}

    # Out of time, NetworkManager may be past the password and waiting for the router
    # to give an address, which a poor signal can make slow (seen on the Pi behind a
    # TV). Then the password was right: keep it, and NetworkManager keeps trying.
    reached = ""
    if not wrong:
        try:
            reached = nmcli("-t", "-g", "GENERAL.STATE", "device", "show", device).split(" ")[0].strip()
        except Failed:
            pass
    if reached == "100":  # it finished just after nmcli stopped waiting
        return {"ok": True, "ssid": ssid, "address": address_of(device)}
    if reached in ("70", "80", "90"):  # getting an address, checking it, finishing
        return {"ok": False, "ssid": ssid, "why": "address", "detail": ""}

    # A profile made for this try and left behind would hold the wrong password.
    for uuid in wifi_profiles() - before:
        subprocess.run([NMCLI, "connection", "delete", uuid], capture_output=True)
    detail = text.split("Error:", 1)[-1].strip() if "Error:" in text else ""
    if wrong or "Secrets were required" in text or "802-1x" in text.lower():
        # Asked for the password again: it was wrong, or it was never tried.
        why = "refused" if turned_away(began) else "password"
    elif "No network with SSID" in text:
        why = "missing"
    elif "Timeout" in text:
        why = "timeout"
    else:
        why = "error"
    return {"ok": False, "ssid": ssid, "why": why, "detail": detail}


def set_country(code: str) -> dict:
    if not re.fullmatch(r"[A-Z]{2}", code):
        raise Failed("error", f"not a country code: {code}")
    done = subprocess.run(["sudo", "-n", COUNTRY_HELPER, code], capture_output=True, text=True, timeout=60)
    if done.returncode != 0:
        raise Failed("error", (done.stderr or done.stdout).strip() or "the country could not be set")
    return {"ok": True, "country": code}


# ---------------------------------------------------------------- the fake Wi-Fi

class Fake:
    """A made-up Wi-Fi in a JSON file, for trying the menu on a computer:
    {"country": "", "radio": false, "ssid": "", "delay": 1.0, "guess": "US",
     "networks": [{"ssid": "Home", "signal": 80, "password": "letmein"}, ...],
     "saved": ["Home"], "wired": "", "hotspot": {}, "clients": 0}
    A network with no "password" is open; "enterprise": true makes one that needs a
    sign-in. Joining with the right password joins; any other is wrong. "wired" is the
    cable's address, if one is in; "hotspot" is the setup hotspot while it is up, and
    "clients" how many phones are on it (the launcher reads that, as it reads the ARP
    table on a Pi). "hotspot_stuck": true makes a hotspot that will not come back after
    a join that failed, so that a new one is raised."""

    def __init__(self, path: str) -> None:
        self.path = Path(path)
        self.state = json.loads(self.path.read_text())

    def save(self) -> None:
        self.path.write_text(json.dumps(self.state, indent=1))

    def wait(self) -> None:
        time.sleep(float(self.state.get("delay", 1.0)))

    def status(self) -> dict:
        s = self.state
        ssid = s.get("ssid", "")
        hotspot = s.get("hotspot") or {}
        answer = {"device": "wlan0", "radio": bool(s.get("radio")), "country": s.get("country", ""),
                  "ssid": ssid, "address": "192.168.1.13" if ssid else "", "wired": s.get("wired", ""),
                  "hotspot": {"ssid": hotspot["ssid"], "address": hotspot["address"]} if hotspot else {}}
        # As the real one: always, to ask for a country or to change it.
        answer["countries"] = [["AU", "Australia"], ["CA", "Canada"], ["DE", "Germany"],
                               ["FR", "France"], ["GB", "Britain (UK)"], ["US", "United States"]]
        answer["guess"] = s.get("guess", "")
        return answer

    def scan(self) -> dict:
        self.wait()
        if not self.state.get("radio"):
            raise Failed("error", "the radio is off")
        saved = set(self.state.get("saved", []))
        networks = [{"ssid": n["ssid"], "signal": n["signal"], "secure": "password" in n or n.get("enterprise", False),
                     "enterprise": n.get("enterprise", False), "saved": n["ssid"] in saved,
                     "in_use": n["ssid"] == self.state.get("ssid")} for n in self.state.get("networks", [])]
        networks.sort(key=lambda n: (not n["in_use"], -n["signal"]))
        return {"networks": networks}

    def setup(self) -> dict:
        self.wait()
        s = self.state
        if s.get("wired"):
            return {"ok": True, "hotspot": {}, "why": "cable"}
        if s.get("hotspot"):
            return {"ok": True, "hotspot": s["hotspot"], "why": "up"}
        if s.get("ssid"):
            return {"ok": True, "hotspot": {}, "why": "wifi"}
        for network in sorted(s.get("networks", []), key=lambda n: -n["signal"]):
            if network["ssid"] in s.get("saved", []):
                s["ssid"] = network["ssid"]
                self.save()
                return {"ok": True, "hotspot": {}, "why": "saved", "ssid": network["ssid"]}
        s["hotspot"] = {"ssid": "Console-TEST", "password": "testpass", "address": "10.42.0.1", "device": "wlan0"}
        self.save()
        return {"ok": True, "hotspot": s["hotspot"], "why": "raised"}

    def hotspot_down(self) -> dict:
        self.state["hotspot"] = {}
        self.state["clients"] = 0
        self.save()
        return {"ok": True}

    def rejoin(self) -> dict:
        self.wait()
        s = self.state
        if not s.get("hotspot"):
            return {"ok": True, "why": "not up", "hotspot": False, "again": False}
        if not s.get("saved"):
            return {"ok": True, "why": "none saved", "hotspot": True, "again": False}
        for network in sorted(s.get("networks", []), key=lambda n: -n["signal"]):
            if network["ssid"] in s["saved"]:
                s["ssid"] = network["ssid"]
                self.hotspot_down()
                return {"ok": True, "why": "saved", "ssid": network["ssid"], "hotspot": False, "again": False}
        return {"ok": True, "why": "none in reach", "hotspot": True, "again": True}

    def join(self, ssid: str, password: str) -> dict:
        hotspot = self.state.get("hotspot")
        answer = self.join_network(ssid, password)
        if hotspot and answer.get("ok"):
            self.hotspot_down()
            answer["hotspot_dropped"] = True
        elif hotspot:  # it went down for the try, and its phones went with it
            self.state["clients"] = 0
            answer["hotspot"] = True
            if self.state.get("hotspot_stuck"):  # it would not come back: a new one
                self.state["hotspot"] = dict(hotspot, ssid="Console-ANEW", password="newpass2")
                answer["raised"] = self.state["hotspot"]
            self.save()
        return answer

    def join_network(self, ssid: str, password: str) -> dict:
        self.wait()
        network = next((n for n in self.state.get("networks", []) if n["ssid"] == ssid), None)
        if network is None:
            return {"ok": False, "ssid": ssid, "why": "missing", "detail": ""}
        saved = ssid in self.state.get("saved", [])
        if "password" in network and not (saved and not password) and password != network["password"]:
            return {"ok": False, "ssid": ssid, "why": "password", "detail": ""}
        if network.get("refuses"):  # it turns the console away before any password is tried
            return {"ok": False, "ssid": ssid, "why": "refused", "detail": ""}
        if network.get("timeout"):
            return {"ok": False, "ssid": ssid, "why": "timeout", "detail": ""}
        self.state["ssid"] = ssid
        self.state.setdefault("saved", [])
        if ssid not in self.state["saved"]:
            self.state["saved"].append(ssid)
        self.save()
        return {"ok": True, "ssid": ssid, "address": "192.168.1.13"}

    def set_country(self, code: str) -> dict:
        self.wait()
        self.state["country"] = code
        self.state["radio"] = True
        self.save()
        return {"ok": True, "country": code}


# ------------------------------------------------------------------------- main

def run(args: list[str]) -> dict:
    command = args[0] if args else ""
    fake = os.environ.get("CONSOLE_WIFI_FAKE")
    wifi = Fake(fake) if fake else sys.modules[__name__]
    password = os.environ.pop("CONSOLE_WIFI_PASSWORD", "")
    try:
        if command == "status":
            return wifi.status()
        if command == "scan":
            return wifi.scan()
        if command == "join" and len(args) == 2:
            return wifi.join(args[1], password)
        if command == "country" and len(args) == 2:
            return wifi.set_country(args[1])
        if command == "setup":
            return wifi.setup()
        if command == "hotspot-down":
            return wifi.hotspot_down()
        if command == "rejoin":
            return wifi.rejoin()
        return {"ok": False, "why": "error", "detail": f"unknown command: {' '.join(args)}"}
    except Failed as failure:
        return {"ok": False, "why": failure.why, "detail": failure.detail}
    except (OSError, subprocess.SubprocessError) as error:
        return {"ok": False, "why": "error", "detail": str(error)}


def main() -> None:
    out = ""
    args = []
    for arg in sys.argv[1:]:
        if arg.startswith("--out="):
            out = arg[len("--out="):]
        else:
            args.append(arg)
    answer = json.dumps(run(args))
    if not out:
        print(answer)
        return
    # Written whole, then moved into place, so the menu never reads half of it.
    part = out + ".part"
    with open(part, "w") as file:
        file.write(answer)
    os.replace(part, out)


if __name__ == "__main__":
    main()
