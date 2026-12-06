#!/usr/bin/env python3
"""Tests how session.py starts the game a game that just ended named to start next
(console-play-next.json), as Get Games does for Play, and how it starts Get Games for
one game's page there (the menu's "show"). Runs on the Mac or the Pi:

    python3 dev/test_play_next.py
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
os.environ.setdefault("CONSOLE_STATE_DIR", tempfile.mkdtemp())
import session  # noqa: E402

STORE = {"action": "game", "id": "get-games", "title": "Get Games", "dir": "/nowhere",
         "command": "python3 backend/main.py", "input": ["phones", "pad", "keyboard"], "keys": None}


class PlayNextTest(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="play-next-"))
        self.addCleanup(lambda: shutil.rmtree(self.root, ignore_errors=True))
        self.games = self.root / "games"
        self.games.mkdir()
        for name, value in (("GAMES_DIR", str(self.games)), ("PLAY_NEXT", self.root / "console-play-next.json")):
            was = getattr(session, name)
            self.addCleanup(lambda name=name, was=was: setattr(session, name, was))
            setattr(session, name, value)

    def entry(self, folder: str, data) -> None:
        (self.games / folder).mkdir()
        text = data if isinstance(data, str) else json.dumps(data)
        (self.games / folder / "game.json").write_text(text)

    def name_next(self, game_id: str) -> None:
        session.PLAY_NEXT.write_text(json.dumps({"id": game_id}))

    # ------------------------------------------------------------ the menu's rules

    def test_an_entry_is_read_as_the_menu_hands_it_over(self) -> None:
        self.entry("itch-cave-game", {"title": "Cave Game", "command": "sh run.sh", "input": ["pad"],
                                      "keys": {"a": "space"}, "description": "not handed over"})
        game, wrong = session.read_entry("itch-cave-game")
        self.assertEqual(wrong, "")
        self.assertEqual(game, {"action": "game", "id": "itch-cave-game", "title": "Cave Game",
                                "dir": str(self.games / "itch-cave-game"), "command": "sh run.sh",
                                "input": ["pad"], "keys": {"a": "space"}})

    def test_an_entry_that_says_nothing_of_input_gets_none(self) -> None:
        self.entry("plain", {"command": "./go"})
        game, _ = session.read_entry("plain")
        self.assertEqual((game["title"], game["input"], game["keys"]), ("plain", None, None))

    def test_entries_the_menu_would_not_start_are_refused_with_words(self) -> None:
        self.entry("no-command", {"title": "X"})
        self.entry("bad-input", {"command": "x", "input": ["joystick"]})
        self.entry("not-json", "{")
        for game_id, words in (("no-command", "nothing to start"), ("bad-input", '"input" must be'),
                               ("not-json", "not valid JSON"), ("gone", "not in the games folder"),
                               ("../games/no-command", "not in the games folder"), (".hidden", "not in"),
                               ("", "not in")):
            game, wrong = session.read_entry(game_id)
            self.assertIsNone(game, game_id)
            self.assertIn(words, wrong, game_id)

    def test_the_file_is_taken_once(self) -> None:
        self.entry("itch-cave-game", {"title": "Cave Game", "command": "sh run.sh"})
        self.name_next("itch-cave-game")
        game, _ = session.take_play_next()
        self.assertEqual(game["id"], "itch-cave-game")
        self.assertFalse(session.PLAY_NEXT.exists())
        self.assertEqual(session.take_play_next(), (None, ""))

    def test_a_file_that_names_no_game_is_dropped_quietly(self) -> None:
        session.PLAY_NEXT.write_text("[1, 2]")
        self.assertEqual(session.take_play_next(), (None, ""))
        self.assertFalse(session.PLAY_NEXT.exists())

    # ------------------------------------------------------------ the session's loop

    def run_session(self, menus: list, games: dict, quick_end: float = 0.0) -> tuple[list, list]:
        """main() with the menu and the games played by stand-ins. `menus`: what each
        menu chooses, in turn. `games`: what each game, by id, does: (exit code,
        stopped, a game to name next). The stand-ins end at once, so a game counts as
        ending too soon only when `quick_end` is above 0. Returns the games started and
        each menu's (selected, notice)."""
        started, opened = [], []
        menus = list(menus)

        def run_menu(intro, selected, notice, keep_screen=False, sound_screen=False):
            opened.append((selected, notice))
            return menus.pop(0)

        def run_game(choice, *_args):
            started.append(choice)
            code, stopped, then = games[choice["id"]]
            if then:
                self.name_next(then)
            return code, stopped

        for name, value in (("run_menu", run_menu), ("run_game", run_game),
                            ("set_display_mode", lambda _mode: None), ("note_played", lambda _id: None),
                            ("watch_screens", lambda **_: None),
                            ("read_screen", lambda: {"mode": "1920x1080", "margin": 0}),
                            ("QUICK_END", quick_end)):
            was = getattr(session, name)
            self.addCleanup(lambda name=name, was=was: setattr(session, name, was))
            setattr(session, name, value)
        was = session.tv_remote.start
        self.addCleanup(lambda: setattr(session.tv_remote, "start", was))
        session.tv_remote.start = lambda *_args: None
        session.main()
        return started, opened

    def test_play_starts_the_game_with_no_menu_between(self) -> None:
        self.entry("itch-cave-game", {"title": "Cave Game", "command": "sh run.sh", "input": ["pad"]})
        started, opened = self.run_session(
            [STORE, {"action": "exit"}],
            {"get-games": (0, False, "itch-cave-game"), "itch-cave-game": (0, False, None)})
        self.assertEqual([g["id"] for g in started], ["get-games", "itch-cave-game"])
        self.assertEqual(started[1]["input"], ["pad"], "phones get the gamepad, as from the menu")
        self.assertEqual(opened, [("", ""), ("itch-cave-game", "")],
                         "one menu after both, on the game just played")

    def test_a_game_stopped_from_home_starts_nothing_after_it(self) -> None:
        self.entry("itch-cave-game", {"title": "Cave Game", "command": "sh run.sh"})
        started, opened = self.run_session(
            [STORE, {"action": "exit"}], {"get-games": (0, True, "itch-cave-game")})
        self.assertEqual([g["id"] for g in started], ["get-games"])
        self.assertFalse(session.PLAY_NEXT.exists())
        self.assertEqual(len(opened), 2)

    def test_a_game_that_cannot_start_is_said_so_in_the_menu(self) -> None:
        self.entry("itch-cave-game", {"title": "Cave Game"})
        started, opened = self.run_session(
            [STORE, {"action": "exit"}], {"get-games": (0, False, "itch-cave-game")})
        self.assertEqual([g["id"] for g in started], ["get-games"])
        self.assertIn("nothing to start", opened[1][1])

    def test_a_file_left_from_before_does_not_start_a_game(self) -> None:
        self.entry("itch-cave-game", {"title": "Cave Game", "command": "sh run.sh"})
        self.name_next("itch-cave-game")  # left by a store that was cut off, say
        started, _ = self.run_session([STORE, {"action": "exit"}], {"get-games": (0, False, None)})
        self.assertEqual([g["id"] for g in started], ["get-games"])


    def test_a_game_that_ends_as_soon_as_it_starts_is_said_so_whatever_its_code(self) -> None:
        for code in (0, 1):
            started, opened = self.run_session(
                [{**STORE, "id": "dosbox-game", "title": "Tomb Raider"}, {"action": "exit"}],
                {"dosbox-game": (code, False, None)}, quick_end=60.0)
            self.assertIn("Tomb Raider stopped as soon as it started", opened[1][1])

    def test_ending_soon_is_no_fault_when_left_from_home_or_naming_the_next(self) -> None:
        self.entry("itch-cave-game", {"title": "Cave Game", "command": "sh run.sh"})
        _, opened = self.run_session([STORE, {"action": "exit"}], {"get-games": (0, True, None)}, quick_end=60.0)
        self.assertEqual(opened[1][1], "")
        _, opened = self.run_session([STORE, {"action": "exit"}],
                                     {"get-games": (0, False, "itch-cave-game"), "itch-cave-game": (0, False, None)},
                                     quick_end=60.0)
        self.assertEqual(len(opened), 2)
        self.assertIn("Cave Game stopped", opened[1][1], "the store's handing over was no fault; the game's end was")

    # ------------------------------------------------------------ a game's page in Get Games

    def test_get_games_is_told_the_game_to_open_on(self) -> None:
        was = os.environ.get("CONSOLE_SHOW")
        self.addCleanup(lambda: os.environ.pop("CONSOLE_SHOW", None) if was is None
                        else os.environ.__setitem__("CONSOLE_SHOW", was))
        os.environ["CONSOLE_SHOW"] = "left-over"  # the session's own is never passed on
        self.assertEqual(session.game_env({**STORE, "show": "gog-keen"})["CONSOLE_SHOW"], "gog-keen")
        self.assertNotIn("CONSOLE_SHOW", session.game_env(STORE))
        for wrong in ("../gog-keen", ".hidden", "", 7, None, ["gog-keen"], "x" * 200):
            self.assertNotIn("CONSOLE_SHOW", session.game_env({**STORE, "show": wrong}), wrong)

    def test_the_menu_after_a_games_page_opens_on_that_game(self) -> None:
        self.entry("gog-keen", {"title": "Commander Keen", "command": "sh run.sh"})
        started, opened = self.run_session(
            [{**STORE, "show": "gog-keen"}, {"action": "exit"}], {"get-games": (0, False, None)})
        self.assertEqual([(g["id"], g.get("show")) for g in started], [("get-games", "gog-keen")])
        self.assertEqual(opened[1], ("gog-keen", ""), "back on the game whose page it was")

    def test_play_on_a_games_page_starts_it_and_the_menu_opens_on_it(self) -> None:
        self.entry("gog-keen", {"title": "Commander Keen", "command": "sh run.sh"})
        self.entry("gog-other", {"title": "Another", "command": "sh run.sh"})
        started, opened = self.run_session(
            [{**STORE, "show": "gog-keen"}, {"action": "exit"}],
            {"get-games": (0, False, "gog-other"), "gog-other": (0, False, None)})
        self.assertEqual([g["id"] for g in started], ["get-games", "gog-other"])
        self.assertNotIn("show", started[1], "the game played is started as from the menu")
        self.assertEqual(opened[1], ("gog-other", ""), "on the game played last")


if __name__ == "__main__":
    unittest.main()
