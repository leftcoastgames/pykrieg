"""Parser unit tests — the typed command objects the parser yields.
Every UCI wire command parses into its typed object.
Malformed lines raise the parser's own errors.
"""

# Parser unit tests — the typed command objects the parser yields

import pytest

from pykrieg import Move
from pykrieg.protocol.commands import (
    Debug,
    Go,
    IsReady,
    Network,
    Phase,
    Position,
    Quit,
    Retreats,
    SetOption,
    Status,
    Stop,
    Uci,
    UciNewGame,
    Victory,
)
from pykrieg.protocol.exceptions import ParseError, UnknownCommandError
from pykrieg.protocol.parser import ProtocolParser
from pykrieg.protocol.uci import GoParameters


class TestProtocolParser:
    """The parser battery: every UCI wire command parses into its typed object."""
    def test_parse_uci_command(self) -> None:
        """The bare uci command parses to Uci()."""
        parser = ProtocolParser()
        assert parser.parse("uci") == Uci()

    def test_parse_uci_with_args_raises_error(self) -> None:
        """Arguments after uci raise ParseError."""
        parser = ProtocolParser()
        with pytest.raises(ParseError):
            parser.parse("uci extra args")

    def test_parse_debug_on(self) -> None:
        """"debug on" parses to Debug(on=True)."""
        parser = ProtocolParser()
        assert parser.parse("debug on") == Debug(on=True)

    def test_parse_debug_off(self) -> None:
        """"debug off" parses to Debug(on=False)."""
        parser = ProtocolParser()
        assert parser.parse("debug off") == Debug(on=False)

    def test_parse_debug_invalid_mode(self) -> None:
        """An invalid debug mode raises ParseError."""
        parser = ProtocolParser()
        with pytest.raises(ParseError):
            parser.parse("debug maybe")

    def test_parse_isready(self) -> None:
        """isready parses to IsReady()."""
        parser = ProtocolParser()
        assert parser.parse("isready") == IsReady()

    def test_parse_setoption(self) -> None:
        """A setoption line parses with its name and value."""
        parser = ProtocolParser()
        assert parser.parse("setoption name Hash value 256") == SetOption(
            name="Hash", value="256"
        )

    def test_parse_setoption_with_spaces(self) -> None:
        """A setoption value keeps its internal spaces."""
        parser = ProtocolParser()
        assert parser.parse("setoption name MultiPV value 3") == SetOption(
            name="MultiPV", value="3"
        )

    def test_parse_setoption_missing_value(self) -> None:
        """A setoption without a value raises ParseError."""
        parser = ProtocolParser()
        with pytest.raises(ParseError):
            parser.parse("setoption name Hash")

    def test_parse_ucinewgame(self) -> None:
        """ucinewgame parses to UciNewGame()."""
        parser = ProtocolParser()
        assert parser.parse("ucinewgame") == UciNewGame()

    def test_parse_position_startpos(self) -> None:
        """The startpos position parses to Position(startpos)."""
        parser = ProtocolParser()
        assert parser.parse("position startpos") == Position(position="startpos")

    def test_parse_position_startpos_with_moves(self) -> None:
        """A startpos position with moves carries the move list."""
        parser = ProtocolParser()
        assert parser.parse("position startpos moves 1A1B 2C2D") == Position(
            position="startpos",
            moves=(Move.parse_notation("1A1B"), Move.parse_notation("2C2D")),
        )

    def test_parse_position_kfen(self) -> None:
        """A kfen position parses with its file path."""
        parser = ProtocolParser()
        assert parser.parse("position kfen game.kfen") == Position(
            position="kfen", kfen="game.kfen"
        )

    def test_parse_position_invalid_type(self) -> None:
        """An unknown position type raises ParseError."""
        parser = ProtocolParser()
        with pytest.raises(ParseError):
            parser.parse("position invalid type")

    def test_parse_position_fen_not_supported(self) -> None:
        """A raw FEN position raises ParseError (KFEN only)."""
        parser = ProtocolParser()
        with pytest.raises(ParseError):
            parser.parse("position fen I:...:N:M:B")

    def test_parse_position_invalid_move(self) -> None:
        """An invalid move notation raises ParseError."""
        parser = ProtocolParser()
        with pytest.raises(ParseError):
            parser.parse("position startpos moves notamove")

    def test_parse_go_depth(self) -> None:
        """go depth parses into GoParameters."""
        parser = ProtocolParser()
        assert parser.parse("go depth 10") == Go(
            params=GoParameters(depth=10, nodes=None, movetime=None)
        )

    def test_parse_go_nodes(self) -> None:
        """go nodes parses into GoParameters."""
        parser = ProtocolParser()
        assert parser.parse("go nodes 1000000") == Go(params=GoParameters(nodes=1000000))

    def test_parse_go_movetime(self) -> None:
        """go movetime parses into GoParameters."""
        parser = ProtocolParser()
        assert parser.parse("go movetime 1000") == Go(params=GoParameters(movetime=1000))

    def test_parse_go_infinite(self) -> None:
        """go infinite parses with the infinite flag."""
        parser = ProtocolParser()
        assert parser.parse("go infinite") == Go(params=GoParameters(infinite=True))

    def test_parse_go_multiple_params(self) -> None:
        """go parses several parameters in one line."""
        parser = ProtocolParser()
        assert parser.parse("go depth 10 nodes 100000") == Go(
            params=GoParameters(depth=10, nodes=100000)
        )

    def test_parse_stop(self) -> None:
        """stop parses to Stop()."""
        parser = ProtocolParser()
        assert parser.parse("stop") == Stop()

    def test_parse_quit(self) -> None:
        """quit parses to Quit()."""
        parser = ProtocolParser()
        assert parser.parse("quit") == Quit()

    def test_parse_unknown_command(self) -> None:
        """An unknown command raises UnknownCommandError."""
        parser = ProtocolParser()
        with pytest.raises(UnknownCommandError):
            parser.parse("unknown")

    def test_parse_empty_command(self) -> None:
        """An empty command raises ParseError."""
        parser = ProtocolParser()
        with pytest.raises(ParseError):
            parser.parse("")

    def test_parse_whitespace_only(self) -> None:
        """A whitespace-only command raises ParseError."""
        parser = ProtocolParser()
        with pytest.raises(ParseError):
            parser.parse("   ")

    def test_parse_status(self) -> None:
        """status parses to Status()."""
        parser = ProtocolParser()
        assert parser.parse("status") == Status()

    def test_parse_network(self) -> None:
        """network parses to Network()."""
        parser = ProtocolParser()
        assert parser.parse("network") == Network()

    def test_parse_victory(self) -> None:
        """victory parses to Victory()."""
        parser = ProtocolParser()
        assert parser.parse("victory") == Victory()

    def test_parse_phase(self) -> None:
        """phase parses with its phase argument."""
        parser = ProtocolParser()
        assert parser.parse("phase movement") == Phase(phase="movement")
        assert parser.parse("phase") == Phase()

    def test_parse_retreats(self) -> None:
        """retreats parses to Retreats()."""
        parser = ProtocolParser()
        assert parser.parse("retreats") == Retreats()
