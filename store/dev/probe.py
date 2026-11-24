#!/usr/bin/env python3
"""Checks butler's daemon on this machine without an itch.io account.

    python3 probe.py [path/to/butler]      default: ~/store/butler/current/butler

It starts the real daemon on a throwaway database, signs nothing in, and prints what
the calls that need no account answer. Run it after get-butler.sh, or after moving to
a newer butler, to see that the store's client still fits it.
"""
import json
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pi", "backend"))
from butlerd import Butlerd, ButlerError, daemon_command  # noqa: E402


def main() -> int:
    butler = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/store/butler/current/butler")
    with tempfile.TemporaryDirectory() as scratch:
        daemon = Butlerd(daemon_command(butler, os.path.join(scratch, "butler.db"), "open-game-console-store/probe"))
        began = time.monotonic()
        daemon.start()
        print(f"daemon up and authenticated in {time.monotonic() - began:.2f} s")

        def show(method: str, params: dict) -> None:
            try:
                result = daemon.call(method, params, timeout=30)
                print(f"{method} -> {json.dumps(result)[:300]}")
            except ButlerError as error:
                print(f"{method} -> ERROR code={error.code} status={error.status} "
                      f"messages={error.messages} text={error}")

        show("Version.Get", {})
        show("Profile.List", {})
        show("Install.Locations.List", {})
        show("Install.Locations.Add", {"id": "probe", "path": os.path.join(scratch, "installs")})
        show("Install.Locations.List", {})
        show("Fetch.Caves", {})
        # With nobody signed in, these show how the daemon says "sign in first".
        show("Fetch.Game", {"gameId": 155813, "fresh": True})
        show("Fetch.GameUploads", {"gameId": 155813, "compatible": False, "fresh": True})
        show("No.Such.Method", {})
        daemon.close()
        time.sleep(0.3)
        print("daemon alive after close:", daemon.alive())
    return 0


if __name__ == "__main__":
    sys.exit(main())
