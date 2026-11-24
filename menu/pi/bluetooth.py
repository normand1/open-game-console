#!/usr/bin/env python3
"""Bluetooth controllers, for the menu's Bluetooth screen (launcher/bluetooth.gd).

The menu starts one command at a time and reads its answer from a JSON file when it
ends, as it does wifi.py's:

    python3 bluetooth.py scan --out=FILE      the controllers in reach that say who they
                                              are (a pad in pairing mode), and the paired
    python3 bluetooth.py pair ADDRESS --out=FILE     pairs, trusts and connects one
    python3 bluetooth.py forget ADDRESS --out=FILE   forgets one
    python3 bluetooth.py list --out=FILE      the paired ones, and which are connected

Everything goes through bluez's bluetoothctl, which the console's user may use. The
radio is soft-blocked at first, and only root may unblock it: setup-pi.sh lends the
menu console-bluetooth (bluetooth-radio.sh) for that. A trusted pad connects again by
itself when its button is pressed after a restart.

BLUETOOTHCTL names a stand-in for bluetoothctl, for tests (dev/test_bluetooth.py).
"""
import json
import os
import re
import select
import subprocess
import sys
import time

BLUETOOTHCTL = os.environ.get("BLUETOOTHCTL", "bluetoothctl")
RADIO = "/usr/local/sbin/console-bluetooth"
SCAN_SECONDS = int(os.environ.get("CONSOLE_BT_SCAN", "10"))
ADDRESS = re.compile(r"([0-9A-F]{2}:){5}[0-9A-F]{2}")
# What bluez calls a device a controller can be (its Icon), best first.
INPUTS = ("input-gaming", "input-keyboard", "input-mouse", "input-tablet")


class Failed(Exception):
    def __init__(self, why: str, detail: str = "") -> None:
        super().__init__(detail or why)
        self.why = why
        self.detail = detail


def ctl(*args: str, timeout: int = 20) -> str:
    try:
        return subprocess.run([BLUETOOTHCTL, *args], capture_output=True, text=True, timeout=timeout).stdout
    except (OSError, subprocess.TimeoutExpired) as error:
        raise Failed("bluetooth", str(error))


def radio_on() -> None:
    subprocess.run(["sudo", "-n", RADIO, "on"], capture_output=True, timeout=10)
    # The adapter takes a moment to come up after its radio is unblocked.
    out = ""
    for _ in range(12):
        out = ctl("power", "on")
        if "succeeded" in out or "already" in out.lower():
            return
        time.sleep(0.5)
    raise Failed("off", out.strip().splitlines()[-1] if out.strip() else "the radio would not turn on")


def info(address: str) -> dict:
    text = ctl("info", address)
    fields = {}
    for line in text.splitlines():
        key, _, value = line.strip().partition(": ")
        if value and key in ("Name", "Alias", "Icon", "Paired", "Trusted", "Connected"):
            fields[key] = value.strip()
    return {
        "address": address,
        # A device that gives no name has its address, with dashes, for an alias.
        "name": fields.get("Name") or ("" if fields.get("Alias", "") in ("", address.replace(":", "-"))
                                        else fields["Alias"]),
        "icon": fields.get("Icon", ""),
        "paired": fields.get("Paired") == "yes",
        "connected": fields.get("Connected") == "yes",
    }


def known(paired_only: bool) -> list[dict]:
    listing = ctl("devices", "Paired") if paired_only else ctl("devices")
    found = []
    for line in listing.splitlines():
        match = ADDRESS.search(line)
        if line.startswith("Device ") and match:
            found.append(info(match.group(0)))
    return found


def scan() -> dict:
    radio_on()
    ctl("--timeout", str(SCAN_SECONDS), "scan", "on", timeout=SCAN_SECONDS + 15)
    found = [d for d in known(False) if not d["paired"] and d["name"] and d["icon"] in INPUTS]
    found.sort(key=lambda d: (INPUTS.index(d["icon"]), d["name"].lower()))
    return {"ok": True, "found": found, "paired": known(True)}


def pair(address: str) -> dict:
    if not ADDRESS.fullmatch(address):
        raise Failed("address")
    radio_on()
    # Pairing wants an agent; a pad has no keys or screen, so "NoInputNoOutput".
    talk = subprocess.Popen([BLUETOOTHCTL], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True)
    try:
        def say(line: str) -> None:
            talk.stdin.write(line + "\n")
            talk.stdin.flush()

        def wait(good: str, bad: tuple, seconds: float) -> str:
            seen = ""
            until = time.monotonic() + seconds
            while time.monotonic() < until:
                ready, _, _ = select.select([talk.stdout], [], [], 0.5)
                if not ready:
                    continue
                line = talk.stdout.readline()
                if not line:
                    break
                seen += line
                if good in line:
                    return "good"
                if any(word in line for word in bad):
                    return line.strip()
            return "no answer"

        say("agent NoInputNoOutput")
        say("default-agent")
        say(f"pair {address}")
        result = wait("Pairing successful", ("Failed to pair", "not available"), 40)
        if result != "good":
            raise Failed("pair", result)
        say(f"trust {address}")
        wait("trust succeeded", ("Failed",), 10)
        say(f"connect {address}")
        result = wait("Connection successful", ("Failed to connect",), 20)
        if result != "good":
            raise Failed("connect", result)
        say("quit")
    finally:
        try:
            talk.stdin.close()
        except OSError:
            pass
        try:
            talk.wait(timeout=5)
        except subprocess.TimeoutExpired:
            talk.kill()
    device = info(address)
    return {"ok": True, "address": address, "name": device["name"], "paired": known(True)}


def forget(address: str) -> dict:
    if not ADDRESS.fullmatch(address):
        raise Failed("address")
    out = ctl("remove", address)
    if "removed" not in out.lower():
        raise Failed("forget", out.strip())
    return {"ok": True, "paired": known(True)}


def main() -> None:
    out = ""
    args = []
    for arg in sys.argv[1:]:
        if arg.startswith("--out="):
            out = arg[len("--out="):]
        else:
            args.append(arg)
    try:
        if args == ["scan"]:
            answer = scan()
        elif args[:1] == ["pair"] and len(args) == 2:
            answer = pair(args[1])
        elif args[:1] == ["forget"] and len(args) == 2:
            answer = forget(args[1])
        elif args == ["list"]:
            answer = {"ok": True, "paired": known(True)}
        else:
            answer = {"ok": False, "why": "usage"}
    except Failed as failed:
        answer = {"ok": False, "why": failed.why, "detail": failed.detail}
    text = json.dumps(answer)
    if not out:
        print(text)
        return
    with open(out + ".part", "w") as file:
        file.write(text)
    os.replace(out + ".part", out)


if __name__ == "__main__":
    main()
