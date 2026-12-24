"""The opt-in debug log and the regenerated opening position.

The demo used to write ``pykrieg_debug.log`` into the installed package
directory on every start, and used to ship a KFEN file as its opening
position. Both are gone: the log is written under the system cache directory
only with ``--debug``, and the opening position is built from the engine's
``pykrieg.layout`` tables.
"""

import logging
from pathlib import Path
from typing import Iterator, List

import pytest

import pykrieg_console
from pykrieg import create_default_game
from pykrieg.fen import board_to_fen, fen_to_board
from pykrieg.constants import PLAYER_NORTH, PLAYER_SOUTH
from pykrieg_console.debug_log import LOGGER_NAME, cache_directory, enable_debug_log
from pykrieg_console.game import ConsoleGame

PACKAGE_DIR = Path(pykrieg_console.__file__).parent


@pytest.fixture
def console_logger() -> Iterator[logging.Logger]:
    """Hand out the console logger and put its handlers back afterwards."""
    logger = logging.getLogger(LOGGER_NAME)
    before: List[logging.Handler] = list(logger.handlers)
    level = logger.level
    yield logger
    for handler in list(logger.handlers):
        if handler not in before:
            logger.removeHandler(handler)
            handler.close()
    logger.setLevel(level)


class TestDebugLog:
    def test_nothing_is_written_unless_asked(self, tmp_path, monkeypatch, console_logger):
        """A game started without --debug attaches no handler and writes no file."""
        monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
        monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))

        game = ConsoleGame(display_mode="compatibility")

        assert game.log_path is None
        assert not list(tmp_path.rglob("*.log"))
        assert not any(isinstance(h, logging.FileHandler) for h in console_logger.handlers)

    def test_the_log_lands_in_the_cache_directory(self, tmp_path, console_logger):
        """Asking for the log writes console.log under the cache directory given."""
        path = enable_debug_log(tmp_path)

        assert path == tmp_path / "console.log"
        logging.getLogger(LOGGER_NAME).debug("written by the test")
        for handler in console_logger.handlers:
            handler.flush()
        assert "written by the test" in path.read_text()

    def test_the_log_never_sits_inside_the_package(self, tmp_path, monkeypatch):
        """The default location is the platform cache directory, not the install tree."""
        monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))

        directory = cache_directory()

        assert directory == tmp_path / "pykrieg-console"
        assert not directory.is_relative_to(PACKAGE_DIR)
        assert not (PACKAGE_DIR / "console.log").exists()

    def test_the_debug_flag_turns_the_log_on(self, tmp_path, monkeypatch, console_logger):
        """ConsoleGame(debug=True) reports the path and writes the first line there."""
        monkeypatch.setattr(
            "pykrieg_console.game.enable_debug_log", lambda: enable_debug_log(tmp_path)
        )

        game = ConsoleGame(display_mode="compatibility", debug=True)

        assert game.log_path == str(tmp_path / "console.log")
        for handler in console_logger.handlers:
            handler.flush()
        assert "Pykrieg game initialized" in (tmp_path / "console.log").read_text()


class TestOpeningPosition:
    def test_the_demo_opens_on_the_engines_default_game(self):
        """The opening position is pykrieg.layout's, with lines of communication on."""
        game = ConsoleGame(display_mode="compatibility")

        expected = create_default_game()
        assert Fen.board_to_fen(game.board) == Fen.board_to_fen(expected)
        assert game.board.ruleset == expected.ruleset
        assert game.board.turn == PLAYER_NORTH and game.board.turn_number == 1
        # Networks are on (the engine's default leaves them off): the classic
        # deployment keeps every unit of both sides in communication.
        assert game.board.get_offline_units(PLAYER_NORTH) == set()
        assert game.board.get_offline_units(PLAYER_SOUTH) == set()
        assert game.board.get_network_active_relays(PLAYER_NORTH) == {(3, 2), (5, 4)}

    def test_no_kfen_ships_with_the_console(self):
        """The demo regenerates its position; there is no save file to drift from."""
        assert list(PACKAGE_DIR.glob("*.kfen")) == []
