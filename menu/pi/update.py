#!/usr/bin/env python3
"""Updates the console's software from a signed release, for the menu's Update screen.

The menu starts one command at a time and reads its answer from a JSON file when the
command ends, as it does wifi.py's:

    python3 update.py check --out=FILE     is there a newer version than ~/console/VERSION
                                           (and is it one this console took back)
    python3 update.py fetch --out=FILE [--progress=FILE]
                                           downloads it, checks it, and unpacks it beside
                                           the running copy, as ~/console.new
    python3 update.py apply --out=FILE     swaps the unpacked copy in, keeping the old one

A release is what ../release.sh makes: manifest.json, its signature, and an archive of
console/ (this folder) and get-games/ (the store). The console trusts the signature, not
the host: the manifest must be signed by a key in ~/console/release-signers, and the
archive must match the hash the manifest gives, before anything is unpacked.

The running copy is never changed in place. apply renames ~/console to ~/console.old
and ~/console.new to ~/console, and the same for ~/games/get-games, whose spare copies
are hidden (.get-games.new, .get-games.old) so the menu does not list them. A power cut
leaves each folder whole, old or new; run apply again to finish a swap it cut short.
The menu and session.py that are running are the old ones until the console restarts.

What fetch downloads is kept in ~/console.release (the same three files), and a download
that stops is taken up where it stopped. Nothing else is touched: not ~/store, not the
other folders in ~/games, not ~/.config.

The host's address is the first line of ~/console/update-url that is not a comment, or
CONSOLE_UPDATE_URL. CONSOLE_HOME stands in for the home folder, for tests
(dev/test_update.py).
"""
import errno
import fcntl
import hashlib
import http.client
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

HOME = Path(os.environ.get("CONSOLE_HOME") or Path.home())
GAMES = Path(os.environ.get("GAMES_DIR") or HOME / "games")
LIVE, NEW, OLD = HOME / "console", HOME / "console.new", HOME / "console.old"
# An update whose menu would not start, kept when it was taken back (update-check.sh).
BAD = HOME / "console.bad"
STORE_LIVE, STORE_NEW, STORE_OLD = GAMES / "get-games", GAMES / ".get-games.new", GAMES / ".get-games.old"
# What fetch keeps of the release it took: the manifest, its signature and the archive.
RELEASE = HOME / "console.release"
TOP = ("console", "get-games")

# As in release.sh: a signature made for another name or purpose is refused.
NAMESPACE = "open-game-console-release"
SIGNER = "release@open-game-console"
FORMAT = 1
TIMEOUT = 20
# The manifest and its signature are a few hundred bytes: a host that sends more is not
# sending a release.
SMALL = 64 * 1024
# Left free after a fetch, for the log, the games' saves and the store.
SPARE = 64 * 1024 * 1024
VERSION_FORM = re.compile(r"[0-9]+(\.[0-9]+)*")
ARCHIVE_FORM = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")


class Failed(Exception):
    """A step that went wrong, with what to tell the player in `why`."""

    def __init__(self, why: str, detail: str = "", **more) -> None:
        super().__init__(detail or why)
        self.why = why
        self.detail = detail
        self.more = more


# ---------------------------------------------------------------------- versions

def read_version(folder: Path) -> str:
    try:
        return (folder / "VERSION").read_text().strip()
    except OSError:
        return ""


def newer(version: str, than: str) -> bool:
    """Whether `version` comes after `than`, number by number: 0.10.0 after 0.9.0. A
    console with no version it can read takes any."""
    if not VERSION_FORM.fullmatch(than):
        return True
    return tuple(map(int, version.split("."))) > tuple(map(int, than.split(".")))


# -------------------------------------------------------------------------- host

def host() -> str:
    address = os.environ.get("CONSOLE_UPDATE_URL", "").strip()
    if not address:
        try:
            lines = (LIVE / "update-url").read_text().splitlines()
        except OSError:
            lines = []
        address = next((line.strip() for line in lines
                        if line.strip() and not line.lstrip().startswith("#")), "")
    if not address:
        raise Failed("no host", "no address to look for updates at")
    return address.rstrip("/") + "/"


def get(url: str, headers: dict | None = None):
    request = urllib.request.Request(url, headers={
        "User-Agent": f"open-game-console/{read_version(LIVE) or 'unknown'}", **(headers or {})})
    try:
        return urllib.request.urlopen(request, timeout=TIMEOUT)
    except urllib.error.HTTPError as error:
        if error.code == 416:  # asked for bytes past the end: the caller sorts it out
            return error
        raise Failed("network", f"{url}: HTTP {error.code}")
    except urllib.error.URLError as error:
        raise offline_or_not(url, error.reason)
    except (OSError, http.client.HTTPException) as error:
        raise offline_or_not(url, error)


def offline_or_not(url: str, reason) -> Failed:
    """No network at all reads as a name that cannot be looked up or nowhere to send to;
    anything else is the host's or the line's."""
    if isinstance(reason, socket.gaierror) or getattr(reason, "errno", None) in (
            errno.ENETUNREACH, errno.EHOSTUNREACH, errno.ENETDOWN):
        return Failed("offline", f"{url}: {reason}")
    return Failed("network", f"{url}: {reason}")


def get_small(url: str) -> bytes:
    with get(url) as answer:
        try:
            data = answer.read(SMALL + 1)
        except (OSError, http.client.HTTPException) as error:
            raise Failed("network", f"{url}: {error}")
    if len(data) > SMALL:
        raise Failed("format", f"{url} is too big to be part of a release")
    return data


# ------------------------------------------------------------------ the manifest

def verified(manifest: bytes, signature: bytes) -> dict:
    """The manifest, once its signature is known to be good. Read from the very bytes
    that were checked."""
    signers = LIVE / "release-signers"
    if not signers.is_file():
        raise Failed("signature", f"{signers} is missing, so no signature can be trusted")
    with tempfile.NamedTemporaryFile(prefix="manifest-", suffix=".sig") as sig:
        sig.write(signature)
        sig.flush()
        try:
            done = subprocess.run(
                ["ssh-keygen", "-Y", "verify", "-f", str(signers), "-I", SIGNER, "-n", NAMESPACE,
                 "-s", sig.name], input=manifest, capture_output=True, timeout=30)
        except (OSError, subprocess.SubprocessError) as error:
            raise Failed("error", f"ssh-keygen could not check the signature: {error}")
    if done.returncode != 0:
        said = (done.stderr or done.stdout).decode(errors="replace").strip()
        raise Failed("signature", said or "the release is not signed by a key this console trusts")
    try:
        found = json.loads(manifest)
    except ValueError:
        raise Failed("format", "the manifest is not JSON")
    if not isinstance(found, dict) or found.get("format") != FORMAT:
        raise Failed("format", "the manifest is in a form this console does not know; "
                     "an update by hand is needed")

    def whole(key: str) -> bool:
        return isinstance(found.get(key), int) and not isinstance(found.get(key), bool) and found[key] >= 0

    if not (isinstance(found.get("version"), str) and VERSION_FORM.fullmatch(found["version"])
            and isinstance(found.get("archive"), str) and ARCHIVE_FORM.fullmatch(found["archive"])
            and isinstance(found.get("sha256"), str) and re.fullmatch(r"[0-9a-f]{64}", found["sha256"])
            and whole("size") and whole("unpacked")):
        raise Failed("format", "the manifest is missing something or has it wrong")
    return found


def latest() -> tuple[dict, bytes, bytes]:
    """The host's newest release: its manifest, checked, and the bytes it came from."""
    base = host()
    manifest = get_small(base + "manifest.json")
    signature = get_small(base + "manifest.json.sig")
    return verified(manifest, signature), manifest, signature


# ---------------------------------------------------------------------- download

class Progress:
    """Writes how far a fetch has got to a file the menu reads while it runs."""

    def __init__(self, path: str, version: str, size: int) -> None:
        self.path, self.version, self.size = path, version, size
        self.written = 0.0

    def say(self, step: str, done: int = 0, now: bool = False) -> None:
        if not self.path or (not now and time.monotonic() - self.written < 0.25):
            return
        self.written = time.monotonic()
        write_whole(self.path, {"step": step, "version": self.version, "done": done, "size": self.size})


def download(url: str, part: Path, size: int, progress: Progress) -> None:
    """Fetches `url` into `part`, taking up where an earlier try stopped. Returns once
    `part` holds `size` bytes; raises Failed("network") if the line drops first, keeping
    what came."""
    for _ in range(2):
        have = part.stat().st_size if part.exists() else 0
        if have > size:
            part.unlink()
            have = 0
        if have == size:
            return
        answer = get(url, {"Range": f"bytes={have}-"} if have else None)
        with answer:
            if answer.status == 416:  # the host has fewer bytes than the part: start over
                part.unlink(missing_ok=True)
                continue
            # A host that does not take Range sends it all again.
            sent_from = 0
            if answer.status == 206:
                found = re.match(r"bytes (\d+)-", answer.headers.get("Content-Range", ""))
                sent_from = int(found.group(1)) if found else -1
            if sent_from != have:
                if sent_from != 0:
                    raise Failed("network", f"{url}: the host sent another part than was asked for")
                have = 0
            with open(part, "ab" if have else "wb") as file:
                while True:
                    try:
                        chunk = answer.read(256 * 1024)
                    except (OSError, http.client.HTTPException) as error:  # a reset, a timeout
                        raise Failed("network", f"{url}: {error}")
                    if not chunk:
                        break
                    file.write(chunk)
                    have += len(chunk)
                    progress.say("download", have)
                    if have > size:
                        raise Failed("hash", "the archive is bigger than the manifest says")
        if have < size:
            raise Failed("network", f"the download stopped at {have} of {size} bytes")
        return
    raise Failed("network", f"{url} would not send the part that was missing")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def unpack(archive: Path, into: Path, version: str) -> None:
    """Unpacks the archive into `into`, refusing one that holds anything but console/
    and get-games/, or files that would land outside them."""
    with tarfile.open(archive, "r:gz") as tar:
        members = tar.getmembers()
        for member in members:
            if member.name.split("/")[0] not in TOP:
                raise Failed("format", f"the archive holds {member.name}, outside console/ and get-games/")
        # The "data" filter refuses links out of the folder, devices, and set-user bits.
        try:
            tar.extractall(into, members=members, filter="data")
        except tarfile.FilterError as error:
            raise Failed("format", f"the archive holds something unsafe: {error}")
    for top in TOP:
        if not (into / top).is_dir():
            raise Failed("format", f"the archive has no {top}/")
    if read_version(into / "console") != version:
        raise Failed("format", "the archive's VERSION is not the manifest's")


# ---------------------------------------------------------------------- commands

def check() -> dict:
    manifest, _, _ = latest()
    installed = read_version(LIVE)
    return {"ok": True, "installed": installed, "latest": manifest["version"],
            "newer": newer(manifest["version"], installed), "size": manifest["size"],
            "ready": read_version(NEW) if NEW.is_dir() else "",
            # The menu does not ask at a start for a version that already failed here.
            "taken_back": BAD.is_dir() and read_version(BAD) == manifest["version"]}


def fetch(progress_path: str) -> dict:
    manifest, manifest_bytes, signature = latest()
    version = manifest["version"]
    if not newer(version, read_version(LIVE)):
        raise Failed("up to date", f"the host has {version}, and this console has {read_version(LIVE)}")
    archive = RELEASE / manifest["archive"]
    if (NEW.is_dir() and read_version(NEW) == version and STORE_NEW.is_dir() and archive.is_file()
            and read_bytes(RELEASE / "manifest.json") == manifest_bytes):
        return {"ok": True, "version": version, "size": manifest["size"], "already": True}

    # What an earlier fetch left goes, except a part of this same archive, which is
    # carried on.
    part = RELEASE / f"download-{manifest['sha256']}.part"
    for leftover in (NEW, STORE_NEW):
        remove(leftover)
    for leftover in RELEASE.iterdir():
        if leftover.name not in ("lock", part.name):
            remove(leftover)

    have = part.stat().st_size if part.exists() else 0
    need = max(manifest["size"] - have, 0) + manifest["unpacked"] + SPARE
    free = shutil.disk_usage(HOME).free
    if free < need:
        raise Failed("room", f"{need // 2**20} MB is needed and {free // 2**20} MB is free",
                     need=need, free=free)

    progress = Progress(progress_path, version, manifest["size"])
    progress.say("download", have, now=True)
    try:
        download(host() + manifest["archive"], part, manifest["size"], progress)
        progress.say("check", manifest["size"], now=True)
        if sha256(part) != manifest["sha256"]:
            raise Failed("hash", "the archive is not the one the manifest was signed for")
        part.rename(archive)
        (RELEASE / "manifest.json").write_bytes(manifest_bytes)
        (RELEASE / "manifest.json.sig").write_bytes(signature)

        progress.say("unpack", manifest["size"], now=True)
        unpacked = RELEASE / "unpacked"
        unpack(archive, unpacked, version)
        # On the card before the folders are named as the new copy, so a power cut
        # cannot leave a ~/console.new with empty files in it.
        os.sync()
        STORE_NEW.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(unpacked / "get-games", STORE_NEW)
        os.rename(unpacked / "console", NEW)
        unpacked.rmdir()
        os.sync()
    except Failed as failure:
        if failure.why != "network":  # what came is kept, to be carried on
            clear_release()
        raise
    except Exception:
        clear_release()
        raise
    return {"ok": True, "version": version, "size": manifest["size"], "already": False}


def apply() -> dict:
    if not NEW.is_dir() and not STORE_NEW.is_dir():
        raise Failed("nothing fetched", "no release has been fetched to put in place")
    version = read_version(NEW) if NEW.is_dir() else read_version(LIVE)
    was = read_version(LIVE) if LIVE.is_dir() else read_version(OLD)
    # A newer copy put on by hand (deploy.sh) since the fetch is not undone.
    if NEW.is_dir() and LIVE.is_dir() and not newer(version, was):
        remove(NEW)
        remove(STORE_NEW)
        raise Failed("up to date", f"this console has {was} already, and {version} was fetched")
    swap(STORE_LIVE, STORE_NEW, STORE_OLD)
    swap(LIVE, NEW, OLD)
    os.sync()
    return {"ok": True, "version": version, "was": was}


def swap(live: Path, new: Path, old: Path) -> None:
    """Puts `new` in `live`'s place and keeps `live` as `old`. Cut short between the two
    renames, `live` is missing, and running it again finishes it."""
    if not new.is_dir():
        return
    if live.is_dir():
        remove(old)
        os.rename(live, old)
    os.rename(new, live)


# ------------------------------------------------------------------------ files

def read_bytes(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError:
        return b""


def remove(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def clear_release() -> None:
    """Leaves nothing of a refused release behind."""
    for leftover in (NEW, STORE_NEW):
        remove(leftover)
    if RELEASE.is_dir():
        for leftover in RELEASE.iterdir():
            if leftover.name != "lock":
                remove(leftover)


def write_whole(path: str, answer: dict) -> None:
    # Written whole, then moved into place, so the menu never reads half of it.
    part = path + ".part"
    with open(part, "w") as file:
        file.write(json.dumps(answer))
    os.replace(part, path)


# ------------------------------------------------------------------------- main

def run(args: list[str], progress: str) -> dict:
    command = args[0] if len(args) == 1 else ""
    try:
        if command == "check":
            return check()
        if command in ("fetch", "apply"):
            RELEASE.mkdir(parents=True, exist_ok=True)
            # One fetch or apply at a time: two would write the same files.
            with open(RELEASE / "lock", "w") as lock:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    raise Failed("busy", "another update is running")
                return fetch(progress) if command == "fetch" else apply()
        return {"ok": False, "why": "error", "detail": f"unknown command: {' '.join(args)}"}
    except Failed as failure:
        return {"ok": False, "why": failure.why, "detail": failure.detail, **failure.more}
    except (OSError, subprocess.SubprocessError, tarfile.TarError, EOFError) as error:
        return {"ok": False, "why": "error", "detail": str(error)}


def main() -> None:
    out = progress = ""
    args = []
    for arg in sys.argv[1:]:
        if arg.startswith("--out="):
            out = arg[len("--out="):]
        elif arg.startswith("--progress="):
            progress = arg[len("--progress="):]
        else:
            args.append(arg)
    answer = run(args, progress)
    if out:
        write_whole(out, answer)
    else:
        print(json.dumps(answer))


if __name__ == "__main__":
    main()
