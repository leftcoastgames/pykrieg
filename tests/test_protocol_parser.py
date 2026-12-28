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
    def test_parse_uci_command(self) -> None:
        parser = ProtocolParser()
        assert parser.parse("uci") == Uci()

    def test_parse_uci_with_args_raises_error(self) -> None:
        parser = ProtocolParser()
        with pytest.raises(ParseError):
            parser.parse("uci extra args")

    def test_parse_debug_on(self) -> None:
        parser = ProtocolParser()
        assert parser.parse("debug on") == Debug(on=True)

    def test_parse_debug_off(self) -> None:
        parser = ProtocolParser()
        assert parser.parse("debug off") == Debug(on=False)

    def test_parse_debug_invalid_mode(self) -> None:
        parser = ProtocolParser()
        with pytest.raises(ParseError):
            parser.parse("debug maybe")

    def test_parse_isready(self) -> None:
        parser = ProtocolParser()
        assert parser.parse("isready") == IsReady()

    def test_parse_setoption(self) -> None:
        parser = ProtocolParser()
        assert parser.parse("setoption name Hash value 256") == SetOption(
            name="Hash", value="256"
        )

    def test_parse_setoption_with_spaces(self) -> None:
        parser = ProtocolParser()
        assert parser.parse("setoption name MultiPV value 3") == SetOption(
            name="MultiPV", value="3"
        )

    def test_parse_setoption_missing_value(self) -> None:
        parser = ProtocolParser()
        with pytest.raises(ParseError):
            parser.parse("setoption name Hash")

    def test_parse_ucinewgame(self) -> None:
        parser = ProtocolParser()
        assert parser.parse("ucinewgame") == UciNewGame()

    def test_parse_position_startpos(self) -> None:
        parser = ProtocolParser()
        assert parser.parse("position startpos") == Position(position="startpos")

    def test_parse_position_startpos_with_moves(self) -> None:
        parser = ProtocolParser()
        assert parser.parse("position startpos moves 1A1B 2C2D") == Position(
            position="startpos",
            moves=(Move.parse_notation("1A1B"), Move.parse_notation("2C2D")),
        )

    def test_parse_position_kfen(self) -> None:
        parser = ProtocolParser()
        assert parser.parse("position kfen game.kfen") == Position(
            position="kfen", kfen="game.kfen"
        )

    def test_parse_position_invalid_type(self) -> None:
        parser = ProtocolParser()
        with pytest.raises(ParseError):
            parser.parse("position invalid type")

    def test_parse_position_fen_not_supported(self) -> None:
        parser = ProtocolParser()
        with pytest.raises(ParseError):
            parser.parse("position fen I:...:N:M:B")

    def test_parse_position_invalid_move(self) -> None:
        parser = ProtocolParser()
        with pytest.raises(ParseError):
            parser.parse("position startpos moves notamove")

    def test_parse_go_depth(self) -> None:
        parser = ProtocolParser()
        assert parser.parse("go depth 10") == Go(
            params=GoParameters(depth=10, nodes=None, movetime=None)
        )

    def test_parse_go_nodes(self) -> None:
        parser = ProtocolParser()
        assert parser.parse("go nodes 1000000") == Go(params=GoParameters(nodes=1000000))

    def test_parse_go_movetime(self) -> None:
        parser = ProtocolParser()
        assert parser.parse("go movetime 1000") == Go(params=GoParameters(movetime=1000))

    def test_parse_go_infinite(self) -> None:
        parser = ProtocolParser()
        assert parser.parse("go infinite") == Go(params=GoParameters(infinite=True))

    def test_parse_go_multiple_params(self) -> None:
        parser = ProtocolParser()
        assert parser.parse("go depth 10 nodes 100000") == Go(
            params=GoParameters(depth=10, nodes=100000)
        )

    def test_parse_stop(self) -> None:
        parser = ProtocolParser()
        assert parser.parse("stop") == Stop()

    def test_parse_quit(self) -> None:
        parser = ProtocolParser()
        assert parser.parse("quit") == Quit()

    def test_parse_unknown_command(self) -> None:
        parser = ProtocolParser()
        with pytest.raises(UnknownCommandError):
            parser.parse("unknown")

    def test_parse_empty_command(self) -> None:
        parser = ProtocolParser()
        with pytest.raises(ParseError):
            parser.parse("")

    def test_parse_whitespace_only(self) -> None:
        parser = ProtocolParser()
        with pytest.raises(ParseError):
            parser.parse("   ")

    def test_parse_status(self) -> None:
        parser = ProtocolParser()
        assert parser.parse("status") == Status()

    def test_parse_network(self) -> None:
        parser = ProtocolParser()
        assert parser.parse("network") == Network()

    def test_parse_victory(self) -> None:
        parser = ProtocolParser()
        assert parser.parse("victory") == Victory()

    def test_parse_phase(self) -> None:
        parser = ProtocolParser()
        assert parser.parse("phase movement") == Phase(phase="movement")
        assert parser.parse("phase") == Phase()

    def test_parse_retreats(self) -> None:
        parser = ProtocolParser()
        assert parser.parse("retreats") == Retreats()
