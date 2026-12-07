"""A file fetched from an address the console was given beforehand, and kept only if it
is the very file that was meant: its size and SHA-256 are given with the address. What
Get Games' Motion Tracking source fetches its games with, and the hand tracker they
need (motion.py, tracker.py).
"""
from __future__ import annotations

import hashlib
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable, Optional

from store import Refused

AGENT = "open-game-console-store"
CHUNK = 256 * 1024
TRIES = 3
SHA256 = re.compile(r"^[0-9a-f]{64}$")


def mirrored(url: str, mirror: str, name: str = "") -> str:
    """Where a pinned file is fetched from: its own address, or with a mirror
    (STORE_MOTION_MIRROR: for tests, and for trying a file before it is published) the
    mirror's file of the same name. Either way it is checked against its SHA-256."""
    if not mirror:
        return url
    return mirror.rstrip("/") + "/" + (name or url.rsplit("/", 1)[-1])


def fetch(url: str, target: Path, *, size: int, sha256: str, allowed: tuple[str, ...],
          log: Callable[[str], None], what: str, part: Optional[Callable[[float], None]] = None,
          stopped: Optional[Callable[[], bool]] = None, wait: float = 3.0) -> Path:
    """Downloads `url` to `target`, whole or not at all. `allowed` is how its address
    must begin, `what` the thing's name for the log, `part` is called with how far it
    is (0 to 1) at each hundredth, and `stopped` is asked between pieces whether to
    give up. Raises Refused, in words for the player's screen."""
    if not url.startswith(allowed) or any(ord(c) <= 32 for c in url):
        raise Refused("That download is not from where the list of games says it is.")
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    for attempt in range(1, TRIES + 1):
        digest, done = hashlib.sha256(), 0
        try:
            request = urllib.request.Request(url, headers={"User-Agent": AGENT})
            with urllib.request.urlopen(request, timeout=60) as answer, open(partial, "wb") as out:
                while True:
                    if stopped is not None and stopped():
                        raise Refused("Stopped.")
                    chunk = answer.read(CHUNK)
                    if not chunk:
                        break
                    done += len(chunk)
                    if done > size:
                        raise Refused("The download is bigger than the list of games says.")
                    digest.update(chunk)
                    out.write(chunk)
                    if part is not None and int(100 * done / size) != int(100 * (done - len(chunk)) / size):
                        part(min(1.0, done / size))
            break
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            partial.unlink(missing_ok=True)
            # An address that answers "not there" will say so again: only a network that
            # failed, or a server in trouble, is tried again.
            gone = isinstance(error, urllib.error.HTTPError) and 400 <= error.code < 500
            if gone:
                log(f"{what}: {url}: {error}")
                raise Refused(f"Could not download it: the file is not where the list of games says "
                              f"({error.code}).") from error
            if attempt == TRIES or (stopped is not None and stopped()):
                raise Refused(f"Could not download it: {getattr(error, 'reason', error)}") from error
            log(f"{what}: download: {error} (try {attempt} of {TRIES}); trying again")
            time.sleep(wait * attempt)
        except BaseException:
            partial.unlink(missing_ok=True)
            raise
    if done != size or digest.hexdigest() != sha256:
        partial.unlink(missing_ok=True)
        log(f"{what}: got {done} bytes, SHA-256 {digest.hexdigest()}; wanted {size}, {sha256}")
        raise Refused("The download is not the file the list of games names.")
    os.replace(partial, target)
    return target
