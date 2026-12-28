# Engine interface tests — the typed handlers and the dispatcher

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
    SetOption,
    Status,
    Stop,
    Uci,
    UciNewGame,
)
from pykrieg.protocol.engine import UCIEngine
from pykrieg.protocol.responses import (
    BestMoveResponse,
    NetworkResponse,
    PhaseResponse,
    ReadyOkResponse,
    StatusResponse,
    UciOkResponse,
)
from pykrieg.protocol.uci import EngineOption, GoParameters


class MockEngine(UCIEngine):
    """Mock engine for testing — every query answers from a canned state."""

    def __init__(self) -> None:
        super().__init__()
        self._search_return_value: Move = Move.parse_notation('1A1B')

    def get_name(self) -> str:
        return 'MockEngine'

    def get_author(self) -> str:
        return 'TestAuthor'

    def go(self, params: GoParameters) -> Move:
        return self._search_return_value

    def status(self) -> StatusResponse:
        return StatusResponse(turn='NORTH', phase='movement', turn_number=1)

    def network(self) -> NetworkResponse:
        return NetworkResponse(
            north_online=20, north_offline=5, south_online=18, south_offline=7
        )

    def phase(self, phase: str | None = None) -> PhaseResponse:
        return PhaseResponse(phase=phase or 'movement')


class TestUCIEngine:
    def test_uci_initialization(self) -> None:
        engine = MockEngine()
        engine.uci()
        assert engine.debug_mode is False

    def test_get_name(self) -> None:
        engine = MockEngine()
        assert engine.get_name() == 'MockEngine'

    def test_get_author(self) -> None:
        engine = MockEngine()
        assert engine.get_author() == 'TestAuthor'

    def test_isready(self) -> None:
        engine = MockEngine()
        assert engine.isready() is True

    def test_setoption_check(self) -> None:
        engine = MockEngine()
        engine._options['TestOption'] = EngineOption(
            name='TestOption', type='check', default=False, min=None, max=None, var=None
        )
        engine.setoption(SetOption(name='TestOption', value='true'))
        assert engine._option_values['TestOption'] is True

    def test_setoption_spin(self) -> None:
        engine = MockEngine()
        engine._options['Hash'] = EngineOption(
            name='Hash', type='spin', default=128, min=1, max=1024, var=None
        )
        engine.setoption(SetOption(name='Hash', value='256'))
        assert engine._option_values['Hash'] == 256

    def test_setoption_unknown(self) -> None:
        engine = MockEngine()
        with pytest.raises(ValueError):
            engine.setoption(SetOption(name='Unknown', value='value'))

    def test_ucinewgame(self) -> None:
        engine = MockEngine()
        engine.ucinewgame()

    def test_position_startpos(self) -> None:
        engine = MockEngine()
        engine.position(Position(position='startpos'))

    def test_position_with_moves(self) -> None:
        engine = MockEngine()
        engine.position(
            Position(position='startpos', moves=(Move.parse_notation('1A1B'),))
        )

    def test_go_returns_the_move(self) -> None:
        engine = MockEngine()
        params = GoParameters(depth=5)
        assert engine.go(params) == Move.parse_notation('1A1B')

    def test_stop(self) -> None:
        engine = MockEngine()
        engine.stop()

    def test_cleanup(self) -> None:
        engine = MockEngine()
        engine.cleanup()


class TestHandle:
    def test_uci_replies_identification_and_uciok(self) -> None:
        engine = MockEngine()
        replies = engine.handle(Uci())
        rendered = [reply.render() for reply in replies]
        assert rendered == [
            'id name MockEngine',
            'id author TestAuthor',
            'uciok',
        ]

    def test_debug_sets_the_mode(self) -> None:
        engine = MockEngine()
        assert engine.handle(Debug(on=True)) == []
        assert engine.debug_mode is True

    def test_isready_replies_readyok(self) -> None:
        engine = MockEngine()
        replies = engine.handle(IsReady())
        assert [reply.render() for reply in replies] == ['readyok']

    def test_go_replies_bestmove(self) -> None:
        engine = MockEngine()
        replies = engine.handle(Go(params=GoParameters(depth=5)))
        assert [reply.render() for reply in replies] == ['bestmove 1A1B']

    def test_go_with_an_attack_renders_the_compact_pair(self) -> None:
        engine = MockEngine()
        engine._search_return_value = Move.attack('5B')
        replies = engine.handle(Go(params=GoParameters()))
        assert [reply.render() for reply in replies] == ['bestmove 5B5B']

    def test_status_replies_the_turn_state(self) -> None:
        engine = MockEngine()
        replies = engine.handle(Status())
        assert [reply.render() for reply in replies] == [
            'status turn=NORTH phase=movement turn_number=1'
        ]

    def test_network_replies_the_counts(self) -> None:
        engine = MockEngine()
        replies = engine.handle(Network())
        assert [reply.render() for reply in replies] == [
            'network north_online=20 north_offline=5 '
            'south_online=18 south_offline=7'
        ]

    def test_phase_replies_the_phase(self) -> None:
        engine = MockEngine()
        replies = engine.handle(Phase())
        assert [reply.render() for reply in replies] == ['phase movement']

    def test_quit_cleans_up(self) -> None:
        engine = MockEngine()
        assert engine.handle(Quit()) == []

    def test_no_payload_commands_reply_nothing(self) -> None:
        engine = MockEngine()
        engine._options['Hash'] = EngineOption(
            name='Hash', type='spin', default=128, min=1, max=1024, var=None
        )
        assert engine.handle(Stop()) == []
        assert engine.handle(SetOption(name='Hash', value='256')) == []
        assert engine.handle(UciNewGame()) == []
        assert engine.handle(
            Position(position='startpos', moves=(Move.parse_notation('1A1B'),))
        ) == []

    def test_the_wire_types_render_their_lines(self) -> None:
        assert UciOkResponse().render() == 'uciok'
        assert ReadyOkResponse().render() == 'readyok'
        assert BestMoveResponse().render() == 'bestmove (none)'
        assert BestMoveResponse(
            move=Move('1A', '1B'), ponder=Move('2C', '2D')
        ).render() == 'bestmove 1A1B ponder 2C2D'
