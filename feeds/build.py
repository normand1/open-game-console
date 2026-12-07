#!/usr/bin/env python3
"""Builds the console's own list of games, the feed Get Games' Motion Tracking reads,
from the files beside this one: motion-tracking.toml says what the list is, and each
file in motion-tracking/ is a game. README.md here has the format and the rules.

    python3 feeds/build.py                  writes store/index/motion-tracking.xml, the
                                            copy that ships with the store
    python3 feeds/build.py --check          fails if that file is not built from these
    python3 feeds/build.py --latest         asks GitHub for each game's latest release,
                                            and says which have a newer version than
                                            the list
    python3 feeds/build.py --latest --write   ...and puts each newer one in its game's
                                            file: downloaded, checked, its SHA-256 and
                                            size written down. Then build.

Each game file's [release] is one zip in a release of the game's own repo: its version
(the release's tag, without a "v"), the day, the address, the SHA-256 and the size. A
console offers an update when the list's version is higher than the one it has
installed (feeds/README.md, "Versions"). The list is published, signed, with
feeds/publish.sh.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import sys
import tempfile
import tomllib
import urllib.request
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "store" / "pi" / "backend"))

import catalogue  # noqa: E402
import feeds  # noqa: E402

LIST = HERE / "motion-tracking.toml"
GAMES = HERE / "motion-tracking"
OUT = REPO / "store" / "index" / "motion-tracking.xml"
FIELDS = {"title", "author", "repo", "page", "cover", "description", "controls", "input", "tracker",
          "release", "tested_on"}
RELEASE = {"version", "date", "url", "sha256", "size"}
AGENT = "open-game-console-feeds"


class Wrong(ValueError):
    pass


def https(value: object, what: str, needed: bool = True) -> str:
    if not value and not needed:
        return ""
    if not isinstance(value, str) or not feeds._address(value, http=False):
        raise Wrong(f"{what} must be an https address")
    return value


def read_game(path: Path) -> dict:
    """A game's file, checked as the store will check what is built from it."""
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    game_id = path.stem
    if not catalogue.GAME_ID.match(game_id):
        raise Wrong("its file's name is its id: lower-case letters, digits and dashes")
    unknown = set(data) - FIELDS
    if unknown:
        raise Wrong("unknown fields: " + ", ".join(sorted(unknown)))
    for key, limit in (("title", 80), ("author", 80), ("description", 400), ("controls", 80)):
        value = data.get(key, "")
        if not isinstance(value, str) or len(value) > limit or (key == "title" and not value.strip()):
            raise Wrong(f"{key} must be text of at most {limit} letters")
    ways = data.get("input", [])
    if not isinstance(ways, list) or not all(way in catalogue.INPUTS for way in ways):
        raise Wrong("input must be a list of: " + ", ".join(catalogue.INPUTS))
    tracker = data.get("tracker", "")
    if tracker:
        feeds.version_key(tracker)
    repo = data.get("repo", "")
    if repo and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9._-]+", repo):
        raise Wrong("repo must be OWNER/NAME on GitHub")
    release = data.get("release")
    if not isinstance(release, dict) or set(release) != RELEASE:
        raise Wrong("[release] must have " + ", ".join(sorted(RELEASE)))
    feeds.version_key(release["version"])
    if not isinstance(release["date"], datetime.date):
        raise Wrong("[release] date must be the day, unquoted: 2026-12-06")
    https(release["url"], "[release] url")
    if not isinstance(release["sha256"], str) or not feeds.SHA256.match(release["sha256"]):
        raise Wrong("[release] sha256 must be the zip's SHA-256, in lower-case hex")
    if not isinstance(release["size"], int) or release["size"] <= 0:
        raise Wrong("[release] size must be the zip's size in bytes")
    tests = []
    for record in data.get("tested_on", []):
        record = dict(record)
        if isinstance(record.get("date"), datetime.date):
            record["date"] = record["date"].isoformat()
        tests.append(record)
    catalogue._tested_on({"tested_on": tests})
    return {"id": game_id, "title": data["title"], "author": data.get("author", ""), "repo": repo,
            "page": https(data.get("page"), "page", needed=False), "cover": https(data.get("cover"), "cover", needed=False),
            "description": data.get("description", ""), "controls": data.get("controls", ""), "input": ways,
            "tracker": tracker, "release": release, "tested_on": tests}


def read_all() -> tuple[dict, list[dict]]:
    about = tomllib.loads(LIST.read_text(encoding="utf-8"))
    for key in ("title", "description", "link", "address"):
        if not isinstance(about.get(key), str) or not about[key]:
            raise Wrong(f"{LIST.name}: {key} is missing")
    games, wrong = [], []
    for path in sorted(GAMES.glob("*.toml")):
        try:
            games.append(read_game(path))
        except (Wrong, ValueError, catalogue.BadEntry, tomllib.TOMLDecodeError) as error:
            wrong.append(f"{path.relative_to(REPO)}: {error}")
    if wrong:
        raise Wrong("\n".join(wrong))
    return about, sorted(games, key=lambda game: (game["title"].casefold(), game["id"]))


def rfc822(day: datetime.date) -> str:
    return datetime.datetime(day.year, day.month, day.day, tzinfo=datetime.timezone.utc).strftime(
        "%a, %d %b %Y %H:%M:%S +0000")


def element(tag: str, text: str, indent: str = "      ") -> str:
    return f"{indent}<{tag}>{escape(text)}</{tag}>\n" if text else ""


def build(about: dict, games: list[dict]) -> str:
    """The feed, the same each time for the same files: nothing in it is the time it
    was built."""
    out = ['<?xml version="1.0" encoding="utf-8"?>\n',
           f'<rss version="2.0" xmlns:console="{feeds.NS}" xmlns:dc="{feeds.DC}" xmlns:media="{feeds.MEDIA}"'
           ' xmlns:atom="http://www.w3.org/2005/Atom">\n',
           "  <channel>\n",
           element("title", about["title"], "    "),
           element("link", about["link"], "    "),
           element("description", about["description"], "    "),
           f'    <atom:link href={quoteattr(about["address"])} rel="self" type="application/rss+xml"/>\n',
           "    <docs>https://github.com/normand1/open-game-console/blob/main/feeds/README.md</docs>\n"]
    if games:
        newest = max(game["release"]["date"] for game in games)
        out.append(element("lastBuildDate", rfc822(newest), "    "))
    for game in games:
        release = game["release"]
        out.append("    <item>\n")
        out.append(element("title", game["title"]))
        out.append(element("link", game["page"]))
        out.append(element("description", game["description"]))
        out.append(element("dc:creator", game["author"]))
        out.append(element("pubDate", rfc822(release["date"])))
        out.append(f'      <guid isPermaLink="false">{escape(game["id"])}@{escape(release["version"])}</guid>\n')
        out.append(f'      <enclosure url={quoteattr(release["url"])} length="{release["size"]}" type="application/zip"/>\n')
        if game["cover"]:
            out.append(f'      <media:thumbnail url={quoteattr(game["cover"])}/>\n')
        out.append(element("console:id", game["id"]))
        out.append(element("console:version", release["version"]))
        out.append(element("console:sha256", release["sha256"]))
        out.append(element("console:input", " ".join(game["input"])))
        out.append(element("console:controls", game["controls"]))
        out.append(element("console:tracker", game["tracker"]))
        for test in game["tested_on"]:
            attributes = " ".join(f"{key}={quoteattr(str(test[key]))}" for key in ("board", "memory", "os", "date", "by", "note")
                                  if test.get(key) not in (None, ""))
            out.append(f"      <console:tested {attributes}>{escape(test['result'])}</console:tested>\n")
        out.append("    </item>\n")
    out.append("  </channel>\n</rss>\n")
    return "".join(out)


def checked_by_the_store(text: str, games: list[dict]) -> None:
    """The feed as a console reads it: every game, none left out."""
    said: list[str] = []
    feed = feeds.parse(text.encode("utf-8"), said.append, official=True)
    if said or len(feed["games"]) != len(games):
        raise Wrong("the store would not read it whole:\n" + "\n".join(said))


# ------------------------------------------------------------------ GitHub's releases

def ask_github(repo: str) -> dict:
    request = urllib.request.Request(f"https://api.github.com/repos/{repo}/releases/latest",
                                     headers={"User-Agent": AGENT, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=20) as answer:
        return json.loads(answer.read())


def latest(game: dict) -> dict | None:
    """The game's latest release on GitHub, as the list would name it: {"version",
    "date", "url", "size", "name"}. None for a game with no repo."""
    if not game["repo"]:
        return None
    found = ask_github(game["repo"])
    tag = str(found.get("tag_name") or "")
    version = tag[1:] if tag[:1] in ("v", "V") else tag
    try:
        feeds.version_key(version)
    except ValueError as error:
        raise Wrong(f"{game['id']}: its latest release's tag, {tag!r}, is not v and a version") from error
    zips = [asset for asset in found.get("assets", []) if str(asset.get("name", "")).endswith(".zip")]
    named = [asset for asset in zips if asset["name"] == f"{game['id']}-{version}.zip"]
    if len(named) != 1 and len(zips) != 1:
        raise Wrong(f"{game['id']}: its latest release ({tag}) has {len(zips)} zips: name the game's "
                    f"{game['id']}-{version}.zip")
    asset = (named or zips)[0]
    day = datetime.date.fromisoformat(str(found.get("published_at") or "")[:10])
    return {"version": version, "date": day, "url": asset["browser_download_url"], "size": int(asset["size"]),
            "name": asset["name"]}


def fetch_and_check(game: dict, found: dict) -> str:
    """Downloads a release's zip and checks it is a game for the console, of the version
    its tag says. Returns its SHA-256."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / found["name"]
        request = urllib.request.Request(found["url"], headers={"User-Agent": AGENT})
        digest = hashlib.sha256()
        with urllib.request.urlopen(request, timeout=120) as answer, open(path, "wb") as out:
            while chunk := answer.read(1 << 20):
                digest.update(chunk)
                out.write(chunk)
        if path.stat().st_size != found["size"]:
            raise Wrong(f"{game['id']}: the download is {path.stat().st_size} bytes, and GitHub says {found['size']}")
        with zipfile.ZipFile(path) as archive:
            names = [name for name in archive.namelist() if "__MACOSX" not in name]
            listing_name = next((name for name in names if name == "game.json" or
                                 (name.count("/") == 1 and name.endswith("/game.json"))), None)
            if listing_name is None:
                raise Wrong(f"{game['id']}: {found['name']} has no game.json at its top, or in its one folder")
            listing = json.loads(archive.read(listing_name))
        if not isinstance(listing, dict) or not listing.get("command"):
            raise Wrong(f"{game['id']}: {found['name']}'s game.json has no command")
        said = listing.get("version")
        if said is not None and not feeds.same(str(said), found["version"]):
            raise Wrong(f"{game['id']}: its game.json says version {said}, and its release {found['version']}")
    return digest.hexdigest()


def write_release(game: dict, found: dict, sha256: str) -> None:
    path = GAMES / f"{game['id']}.toml"
    text = path.read_text(encoding="utf-8")
    block = (f'[release]\nversion = "{found["version"]}"\ndate = {found["date"].isoformat()}\n'
             f'url = "{found["url"]}"\nsha256 = "{sha256}"\nsize = {found["size"]}\n')
    new, count = re.subn(r"(?ms)^\[release\]\n.*?(?=^\[|\Z)", block + "\n", text)
    if count != 1:
        raise Wrong(f"{path.name}: its [release] could not be found to write over")
    path.write_text(new.rstrip("\n") + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--latest", action="store_true")
    parser.add_argument("--write", action="store_true")
    options = parser.parse_args()
    try:
        about, games = read_all()
        if options.latest:
            newer = 0
            for game in games:
                found = latest(game)
                have = game["release"]["version"]
                if found is None:
                    print(f"{game['id']}: no repo, so not asked")
                elif feeds.newer(found["version"], have):
                    newer += 1
                    print(f"{game['id']}: {have} in the list, {found['version']} released on {found['date']}")
                    if options.write:
                        write_release(game, found, fetch_and_check(game, found))
                        print(f"  {found['name']} checked and written into {game['id']}.toml")
                elif feeds.newer(have, found["version"]):
                    print(f"{game['id']}: {have} in the list, and the latest release is {found['version']}, older")
                else:
                    print(f"{game['id']}: {have}, up to date")
            if newer and not options.write:
                print("--write puts them in the list's files.")
            if newer and options.write:
                about, games = read_all()
            else:
                return 0
        text = build(about, games)
        checked_by_the_store(text, games)
        if options.check:
            if not OUT.is_file() or OUT.read_text(encoding="utf-8") != text:
                print(f"feeds: {OUT.relative_to(REPO)} is not built from feeds/: python3 feeds/build.py")
                return 1
            print(f"feeds: {OUT.relative_to(REPO)} is up to date ({len(games)} games)")
            return 0
        OUT.write_text(text, encoding="utf-8")
        print(f"feeds: {len(games)} games in {OUT.relative_to(REPO)}")
        return 0
    except (Wrong, ValueError, OSError) as error:
        print(f"feeds: {error}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
