#!/usr/bin/env python3
"""Builds the console's list of tested games from the files in this folder.

    python3 tested-games/build.py           write store/index/games.json
    python3 tested-games/build.py --check   only say whether it is up to date (for tests
                                            and for a pull request's review)

Each NAME.toml here is one game, NAME its id (README.md has the fields): a game on
itch.io ([itch]), a port from PortMaster ([portmaster]) or a game from the Internet
Archive ([archive]). Every file is
checked as a console checks the list it is sent (store/pi/backend/catalogue.py), and
for fields a console would quietly pass over, such as a misspelt one: a file that fails
stops the build, saying why. The games are listed by title.

store/index/games.json is what consoles read: the store ships with it, and
store/publish-index.sh signs and publishes it. Commit it with the files it was built
from.
"""
from __future__ import annotations

import datetime
import json
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "store" / "index" / "games.json"
sys.path.insert(0, str(HERE.parent / "store" / "pi" / "backend"))
import catalogue  # noqa: E402

NAME = "Open Game Console: tested games"
FIELDS = {
    "": {"title", "author", "page", "cover", "free", "description", "controls", "input", "saves", "itch", "run",
         "tested_on", "portmaster", "archive"},
    "itch": {"game", "file", "size", "upload"},
    "portmaster": {"port", "url", "md5", "size"},
    "archive": {"id"},
    "run": {"program", "with", "needs", "env", "keys", "seed", "dir", "args"},
    "run.seed": {"file", "text"},
    "tested_on": {"board", "memory", "os", "date", "result", "note", "by"},
}
# A game from the Internet Archive: the source starts it and describes it, so the
# file says only which item it is and how it was tested.
ARCHIVE_FIELDS = {"title", "controls", "archive", "tested_on"}


class Failed(Exception):
    pass


def _only(where: str, data: object, allowed: set) -> None:
    if isinstance(data, dict):
        extra = sorted(set(data) - allowed)
        if extra:
            raise Failed(f"{where or 'the file'} has fields a console does not read: {', '.join(extra)}")


def _plain(value: object) -> object:
    """TOML's dates as the list writes them: 2026-11-20."""
    if isinstance(value, (datetime.date, datetime.datetime)):
        return value.isoformat()[:10]
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_plain(item) for item in value]
    return value


def entry(file: Path) -> dict:
    try:
        data = tomllib.loads(file.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise Failed(f"cannot be read: {error}") from error
    if "id" in data:
        raise Failed("has an \"id\": the file's name is the game's id")
    _only("", data, FIELDS[""])
    _only("[itch]", data.get("itch"), FIELDS["itch"])
    _only("[portmaster]", data.get("portmaster"), FIELDS["portmaster"])
    _only("[archive]", data.get("archive"), FIELDS["archive"])
    archive = "archive" in data
    if archive:
        _only("a game from the Internet Archive", data, ARCHIVE_FIELDS)
    _only("[run]", data.get("run"), FIELDS["run"])
    port = "portmaster" in data
    if port and ("itch" in data or "free" in data):
        raise Failed("is from PortMaster: no [itch], and no \"free\" (every port is free to download)")
    for field in ("dir", "args"):
        if not port and field in (data.get("run") or {}):
            raise Failed(f"has run.{field}, which only a port from PortMaster has")
    for seed in (data.get("run") or {}).get("seed") or []:
        _only("[[run.seed]]", seed, FIELDS["run.seed"])
    for record in data.get("tested_on") or []:
        _only("[[tested_on]]", record, FIELDS["tested_on"])
    if not data.get("tested_on"):
        raise Failed("has no [[tested_on]]: a game is on the list once it has been tested")
    if not port and not archive and not isinstance(data.get("free"), bool):
        raise Failed("must say whether it is free on itch.io: free = true, or free = false")
    game = {"id": file.stem, **_plain(data)}
    # A console that predates "tested_on" shows this line instead.
    game["tested"] = game["tested_on"][0].get("result", "")
    try:
        checked = catalogue.checked(game)
    except catalogue.BadEntry as error:
        raise Failed(str(error)) from error
    if len(checked["tested_on"]) != len(game["tested_on"]):
        raise Failed("a test in it was not read")
    return game


def build() -> str:
    files = sorted(HERE.glob("*.toml"))
    games, problems = [], []
    for file in files:
        try:
            games.append(entry(file))
        except Failed as error:
            problems.append(f"{file.name}: {error}")
    numbers: dict[int, str] = {}
    for game in games:
        if "itch" not in game:
            continue
        other = numbers.setdefault(game["itch"]["game"], game["id"])
        if other != game["id"]:
            problems.append(f"{game['id']}.toml: itch.io game {game['itch']['game']} is {other}.toml too")
    if problems:
        raise Failed("\n".join(problems))
    games.sort(key=lambda game: (game["title"].casefold(), game["id"]))
    updated = max((record["date"] for game in games for record in game["tested_on"]), default="")
    index = {"format": catalogue.FORMAT, "name": NAME, "updated": updated, "games": games}
    # Read back as a console reads it: every game must survive.
    kept = catalogue.parse(json.dumps(index), lambda line: problems.append(line))
    if len(kept) != len(games) or problems:
        raise Failed("\n".join(problems) or "a game was left out")
    return json.dumps(index, indent=2, ensure_ascii=False) + "\n"


def main() -> int:
    check = sys.argv[1:] == ["--check"]
    if sys.argv[1:] not in ([], ["--check"]):
        print(__doc__.strip().splitlines()[2], file=sys.stderr)
        return 2
    try:
        text = build()
    except Failed as error:
        print(f"tested-games: not built:\n{error}", file=sys.stderr)
        return 1
    now = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
    if check:
        if now != text:
            print(f"tested-games: {OUT} is not up to date: run python3 tested-games/build.py", file=sys.stderr)
            return 1
        print(f"tested-games: {OUT.name} is up to date ({len(json.loads(text)['games'])} games)")
        return 0
    if now != text:
        part = OUT.with_name(OUT.name + ".part")
        part.write_text(text, encoding="utf-8")
        part.replace(OUT)
    games = json.loads(text)["games"]
    print(f"tested-games: {len(games)} games in {OUT}: " + ", ".join(game["id"] for game in games))
    return 0


if __name__ == "__main__":
    sys.exit(main())
