#!/usr/bin/env python3
"""Tests for bluetooth.py against a stand-in for bluetoothctl that prints what bluez
5.82's did on wizardbox, so they run on any computer:

    python3 dev/test_bluetooth.py
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
BLUETOOTH = HERE.parent / "bluetooth.py"

# The stand-in keeps its devices in state.json beside it: address -> fields.
FAKE = r'''#!/usr/bin/env python3
import json, sys
from pathlib import Path
state_file = Path(__file__).with_name("state.json")
state = json.loads(state_file.read_text())
def save(): state_file.write_text(json.dumps(state))
def info(a):
    d = state["devices"].get(a)
    if d is None:
        print(f"Device {a} not available"); return
    print(f"Device {a} (public)")
    if d.get("name"): print(f"\tName: {d['name']}")
    print(f"\tAlias: {d.get('name') or a.replace(':', '-')}")
    if d.get("icon"): print(f"\tIcon: {d['icon']}")
    for key in ("Paired", "Trusted", "Connected"):
        print(f"\t{key}: {'yes' if d.get(key.lower()) else 'no'}")
args = sys.argv[1:]
if args[:2] == ["power", "on"]:
    print("Changing power on succeeded" if state.get("radio", True) else "Failed to set power on: org.bluez.Error.Failed")
elif args[:2] == ["--timeout", args[1] if len(args) > 1 else ""] and args[2:] == ["scan", "on"]:
    for a in state.get("in_reach", []): state["devices"].setdefault(a, state["nearby"][a])
    save(); print("Discovery started")
elif args == ["devices"] or args == ["devices", "Paired"]:
    for a, d in state["devices"].items():
        if args == ["devices"] or d.get("paired"):
            print(f"Device {a} {d.get('name') or a.replace(':', '-')}")
elif args[:1] == ["info"]:
    info(args[1])
elif args[:1] == ["remove"]:
    if state["devices"].pop(args[1], None) is not None:
        save(); print(f"[DEL] Device {args[1]}"); print("Device has been removed")
    else:
        print(f"Device {args[1]} not available")
elif not args:  # the conversation pair() has with it
    for line in sys.stdin:
        word, _, a = line.strip().partition(" ")
        d = state["devices"].get(a, {})
        if word == "pair":
            if d.get("pairs", True) and d:
                d["paired"] = True; save(); print("Pairing successful", flush=True)
            else:
                print("Failed to pair: org.bluez.Error.AuthenticationFailed", flush=True)
        elif word == "trust":
            d["trusted"] = True; save(); print(f"Changing {a} trust succeeded", flush=True)
        elif word == "connect":
            if d.get("connects", True):
                d["connected"] = True; save(); print("Connection successful", flush=True)
            else:
                print("Failed to connect: org.bluez.Error.Failed", flush=True)
        elif word == "quit":
            break
'''

PAD = "E4:17:D8:00:00:01"
KEYS = "E4:17:D8:00:00:02"
PHONE = "30:C6:F7:00:00:03"
ANON = "4A:37:96:00:00:04"


class BluetoothTest(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp())
        fake = self.dir / "bluetoothctl"
        fake.write_text(FAKE)
        fake.chmod(0o755)
        self.state = {"radio": True, "devices": {}, "in_reach": [PAD, KEYS, PHONE, ANON], "nearby": {
            PAD: {"name": "8BitDo Pro 2", "icon": "input-gaming"},
            KEYS: {"name": "Mini Keyboard", "icon": "input-keyboard"},
            PHONE: {"name": "Someone's phone", "icon": "phone"},
            ANON: {},
        }}
        self.save()

    def save(self) -> None:
        (self.dir / "state.json").write_text(json.dumps(self.state))

    def load(self) -> dict:
        return json.loads((self.dir / "state.json").read_text())

    def run_bt(self, *args: str) -> dict:
        out = self.dir / "answer.json"
        env = dict(os.environ, BLUETOOTHCTL=str(self.dir / "bluetoothctl"), CONSOLE_BT_SCAN="1")
        subprocess.run([sys.executable, str(BLUETOOTH), *args, f"--out={out}"], env=env, check=True, timeout=120)
        return json.loads(out.read_text())

    def test_scan_lists_controllers_by_name_pads_first(self) -> None:
        answer = self.run_bt("scan")
        self.assertTrue(answer["ok"])
        self.assertEqual([(d["name"], d["address"]) for d in answer["found"]],
                         [("8BitDo Pro 2", PAD), ("Mini Keyboard", KEYS)])
        self.assertEqual(answer["paired"], [])

    def test_a_radio_that_will_not_turn_on(self) -> None:
        self.state["radio"] = False
        self.save()
        self.assertEqual(self.run_bt("scan")["why"], "off")

    def test_pair_trusts_and_connects_and_the_pad_is_listed(self) -> None:
        self.run_bt("scan")
        answer = self.run_bt("pair", PAD)
        self.assertTrue(answer["ok"], answer)
        self.assertEqual(answer["name"], "8BitDo Pro 2")
        device = self.load()["devices"][PAD]
        self.assertTrue(device["paired"] and device["trusted"] and device["connected"])
        listed = self.run_bt("list")["paired"]
        self.assertEqual([(d["address"], d["connected"]) for d in listed], [(PAD, True)])
        self.assertNotIn(PAD, [d["address"] for d in self.run_bt("scan")["found"]])

    def test_a_pad_that_will_not_pair_or_connect_says_which(self) -> None:
        self.state["nearby"][PAD]["pairs"] = False
        self.save()
        self.run_bt("scan")
        self.assertEqual(self.run_bt("pair", PAD)["why"], "pair")
        self.state = self.load()
        self.state["devices"][PAD].update(pairs=True, connects=False)
        self.save()
        self.assertEqual(self.run_bt("pair", PAD)["why"], "connect")

    def test_forget_removes_a_paired_pad(self) -> None:
        self.run_bt("scan")
        self.run_bt("pair", PAD)
        answer = self.run_bt("forget", PAD)
        self.assertTrue(answer["ok"])
        self.assertEqual(answer["paired"], [])
        self.assertEqual(self.run_bt("forget", PAD)["why"], "forget")

    def test_an_address_that_is_not_one_is_refused(self) -> None:
        self.assertEqual(self.run_bt("pair", "../etc")["why"], "address")
        self.assertEqual(self.run_bt("forget", "AA:BB")["why"], "address")


if __name__ == "__main__":
    unittest.main()
