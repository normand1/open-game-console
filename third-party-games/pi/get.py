#!/usr/bin/env python3
"""Installs games through Get Games as a phone does, from the console's own shell: one
after another, saying each step. Get Games must be open on the screen.

    python3 get.py portmaster abuse barhop freedoom-phase-2
    python3 get.py --remove portmaster abuse

The first word is the source (portmaster, itch, archive ...), the rest are the games'
ids there: /api/shelf?source=SOURCE&section=all on port 8080 lists them.
"""
import json
import sys
import time
import urllib.request

BASE = "http://127.0.0.1:8080"
WAIT = 1800.0


def get(path: str) -> dict:
    with urllib.request.urlopen(BASE + path, timeout=20) as answer:
        return json.loads(answer.read())


def post(path: str, body: dict) -> tuple[int, str]:
    request = urllib.request.Request(BASE + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=20) as answer:
            return answer.status, answer.read().decode()[:200]
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()[:200]


def row(source: str, game_id: str) -> dict:
    for section in ("installed", "tested", "all"):
        for found in get(f"/api/shelf?source={source}&section={section}").get("rows", []):
            if found["id"] == game_id:
                return found
    return {}


args = sys.argv[1:]
remove = "--remove" in args
args = [a for a in args if a != "--remove"]
if len(args) < 2:
    print(__doc__)
    sys.exit(2)
source, ids = args[0], args[1:]
failed = 0
for game_id in ids:
    began = time.monotonic()
    status, said = post("/api/remove" if remove else "/api/install", {"source": source, "id": game_id})
    if status != 200:
        print(f"{game_id}: refused ({status}) {said}", flush=True)
        failed += 1
        continue
    last = None
    while time.monotonic() - began < WAIT:
        now = row(source, game_id)
        seen = (now.get("state"), now.get("step"), now.get("error"))
        if seen != last:
            print(f"{game_id}: {now.get('state')} {now.get('step') or ''} {now.get('error') or ''}".rstrip(), flush=True)
            last = seen
        if now.get("state") in ("installed", "get", "blocked") and not now.get("step"):
            break
        time.sleep(1.0)
    wanted = "get" if remove else "installed"
    if (last or ("",))[0] != wanted:
        failed += 1
    print(f"{game_id}: {'done' if (last or ('',))[0] == wanted else 'NOT ' + wanted} in {time.monotonic() - began:.0f} s",
          flush=True)
sys.exit(1 if failed else 0)
