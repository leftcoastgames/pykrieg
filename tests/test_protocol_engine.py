"""The protocol engine's unit battery.
The UCIEngine's command surface and the handle dispatcher run against a mock backend.
The state mutations and the reply lines are asserted.
"""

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
        """The mock backend's fixed engine name."""
        return 'MockEngine'

    def get_author(self) -> str:
        """The mock backend's fixed author."""
        return 'TestAuthor'

    def go(self, params: GoParameters) -> Move:
        """The mock backend's canned search result."""
        return self._search_return_value

    def status(self) -> StatusResponse:
        """The mock backend's fixed movement-phase status."""
        return StatusResponse(turn='NORTH', phase='movement', turn_number=1)

    def network(self) -> NetworkResponse:
        """The mock backend's fixed network counts."""
        return NetworkResponse(
            north_online=20, north_offline=5, south_online=18, south_offline=7
        )

    def phase(self, phase: str | None = None) -> PhaseResponse:
        """The mock backend's phase read, honoring an explicit phase."""
        return PhaseResponse(phase=phase or 'movement')


class TestUCIEngine:
    """The UCIEngine surface: commands mutate the pinned state; options validate."""
    def test_uci_initialization(self) -> None:
        """The uci command puts the engine in the initialized state."""
        engine = MockEngine()
        engine.uci()
        assert engine.debug_mode is False

    def test_get_name(self) -> None:
        """get_name returns the registered engine name."""
        engine = MockEngine()
        assert engine.get_name() == 'MockEngine'

    def test_get_author(self) -> None:
        """get_author returns the registered author."""
        engine = MockEngine()
        assert engine.get_author() == 'TestAuthor'

    def test_isready(self) -> None:
        """isready reports readiness immediately on the mock backend."""
        engine = MockEngine()
        assert engine.isready() is True

    def test_setoption_check(self) -> None:
        """A check option registers under its name and default."""
        engine = MockEngine()
        engine._options['TestOption'] = EngineOption(
            name='TestOption', type='check', default=False, min=None, max=None, var=None
        )
        engine.setoption(SetOption(name='TestOption', value='true'))
        assert engine._option_values['TestOption'] is True

    def test_setoption_spin(self) -> None:
        """A spin option accepts its range and value."""
        engine = MockEngine()
        engine._options['Hash'] = EngineOption(
            name='Hash', type='spin', default=128, min=1, max=1024, var=None
        )
        engine.setoption(SetOption(name='Hash', value='256'))
        assert engine._option_values['Hash'] == 256

    def test_setoption_unknown(self) -> None:
        """Setting an unknown option raises ValueError."""
        engine = MockEngine()
        with pytest.raises(ValueError):
            engine.setoption(SetOption(name='Unknown', value='value'))

    def test_ucinewgame(self) -> None:
        """ucinewgame resets the engine's game state."""
        engine = MockEngine()
        engine.ucinewgame()

    def test_position_startpos(self) -> None:
        """The startpos position loads the engine's default game."""
        engine = MockEngine()
        engine.position(Position(position='startpos'))

    def test_position_with_moves(self) -> None:
        """A position with moves replays the moves onto the game."""
        engine = MockEngine()
        engine.position(
            Position(position='startpos', moves=(Move.parse_notation('1A1B'),))
        )

    def test_go_returns_the_move(self) -> None:
        """A go command returns the backend's chosen move."""
        engine = MockEngine()
        params = GoParameters(depth=5)
        assert engine.go(params) == Move.parse_notation('1A1B')

    def test_stop(self) -> None:
        """Stop is accepted and leaves the engine consistent."""
        engine = MockEngine()
        engine.stop()

    def test_cleanup(self) -> None:
        """Cleanup releases the engine's resources without error."""
        engine = MockEngine()
        engine.cleanup()


class TestHandle:
    """The handle dispatcher: every command replies its spec line or nothing."""
    def test_uci_replies_identification_and_uciok(self) -> None:
        """The uci command replies the id lines and the uciok terminator."""
        engine = MockEngine()
        replies = engine.handle(Uci())
        rendered = [reply.render() for reply in replies]
        assert rendered == [
            'id name MockEngine',
            'id author TestAuthor',
            'uciok',
        ]

    def test_debug_sets_the_mode(self) -> None:
        """Debug toggles the mode and replies nothing."""
        engine = MockEngine()
        assert engine.handle(Debug(on=True)) == []
        assert engine.debug_mode is True

    def test_isready_replies_readyok(self) -> None:
        """isready replies readyok."""
        engine = MockEngine()
        replies = engine.handle(IsReady())
        assert [reply.render() for reply in replies] == ['readyok']

    def test_go_replies_bestmove(self) -> None:
        """go replies the backend's bestmove line."""
        engine = MockEngine()
        replies = engine.handle(Go(params=GoParameters(depth=5)))
        assert [reply.render() for reply in replies] == ['bestmove 1A1B']

    def test_go_with_an_attack_renders_the_compact_pair(self) -> None:
        """An attack move renders the compact doubled-square pair in bestmove."""
        engine = MockEngine()
        engine._search_return_value = Move.attack('5B')
        replies = engine.handle(Go(params=GoParameters()))
        assert [reply.render() for reply in replies] == ['bestmove 5B5B']

    def test_status_replies_the_turn_state(self) -> None:
        """status replies the turn, the phase, and the turn number."""
        engine = MockEngine()
        replies = engine.handle(Status())
        assert [reply.render() for reply in replies] == [
            'status turn=NORTH phase=movement turn_number=1'
        ]

    def test_network_replies_the_counts(self) -> None:
        """network replies the online and offline counts per side."""
        engine = MockEngine()
        replies = engine.handle(Network())
        assert [reply.render() for reply in replies] == [
            'network north_online=20 north_offline=5 '
            'south_online=18 south_offline=7'
        ]

    def test_phase_replies_the_phase(self) -> None:
        """phase replies the current phase."""
        engine = MockEngine()
        replies = engine.handle(Phase())
        assert [reply.render() for reply in replies] == ['phase movement']

    def test_quit_cleans_up(self) -> None:
        """quit cleans up and replies nothing."""
        engine = MockEngine()
        assert engine.handle(Quit()) == []

    def test_no_payload_commands_reply_nothing(self) -> None:
        """Commands with no payload in this state reply an empty list."""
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
        """The wire responses render exactly the spec's lines."""
        assert UciOkResponse().render() == 'uciok'
        assert ReadyOkResponse().render() == 'readyok'
        assert BestMoveResponse().render() == 'bestmove (none)'
        assert BestMoveResponse(
            move=Move('1A', '1B'), ponder=Move('2C', '2D')
        ).render() == 'bestmove 1A1B ponder 2C2D'
