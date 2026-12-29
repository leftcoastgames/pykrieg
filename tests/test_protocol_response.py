"""Response unit tests — the typed replies render the specification's wire lines.
Every response type renders exactly its line.
The identification pairs, the state reads, and the errors are all covered.
"""

# Response tests — the typed replies render the specification's wire lines

from pykrieg import Move
from pykrieg.protocol.responses import (
    BestMoveResponse,
    ErrorResponse,
    IdResponse,
    InfoResponse,
    NetworkResponse,
    OptionResponse,
    PhaseResponse,
    ReadyOkResponse,
    RetreatsResponse,
    StatusResponse,
    UciOkResponse,
    VictoryResponse,
)
from pykrieg.protocol.uci import EngineOption, InfoParameters, Score


class TestIdentificationAndReady:
    """The identification and readiness lines render exactly per the spec."""
    def test_id_name(self) -> None:
        """id name renders the engine's name."""
        assert IdResponse(kind='name', value='TestEngine').render() == (
            'id name TestEngine'
        )

    def test_id_author(self) -> None:
        """id author renders the author."""
        assert IdResponse(kind='author', value='TestAuthor').render() == (
            'id author TestAuthor'
        )

    def test_ready_ok(self) -> None:
        """readyok renders bare."""
        assert ReadyOkResponse().render() == 'readyok'

    def test_uci_ok(self) -> None:
        """uciok renders bare."""
        assert UciOkResponse().render() == 'uciok'


class TestBestMove:
    """The bestmove line: the move, the ponder hint, the none form, the attack target."""
    def test_simple(self) -> None:
        """bestmove renders the plain move."""
        response = BestMoveResponse(move=Move.parse_notation('1A1B'))
        assert response.render() == 'bestmove 1A1B'

    def test_with_ponder(self) -> None:
        """bestmove renders the move and its ponder hint."""
        response = BestMoveResponse(
            move=Move.parse_notation('1A1B'), ponder=Move.parse_notation('2C2D')
        )
        assert response.render() == 'bestmove 1A1B ponder 2C2D'

    def test_none(self) -> None:
        """No move renders as bestmove (none)."""
        assert BestMoveResponse().render() == 'bestmove (none)'

    def test_the_attack_form_repeats_its_target(self) -> None:
        """The attack form repeats its target square in bestmove."""
        response = BestMoveResponse(move=Move.attack('13F'))
        assert response.render() == 'bestmove 13F13F'


class TestInfo:
    """The info line: depth, centipawn and mate scores, lowerbound, and the full set."""
    def test_depth(self) -> None:
        """info renders the depth parameter."""
        response = InfoResponse(params=InfoParameters(depth=10))
        assert response.render() == 'info depth 10'

    def test_with_score_cp(self) -> None:
        """info renders a centipawn score."""
        score = Score(cp=150)
        response = InfoResponse(params=InfoParameters(depth=10, score=score))
        assert 'score cp 150' in response.render()

    def test_with_score_mate(self) -> None:
        """info renders a mate score."""
        score = Score(mate=5)
        response = InfoResponse(params=InfoParameters(depth=10, score=score))
        assert 'score mate 5' in response.render()

    def test_with_lowerbound(self) -> None:
        """info renders the lowerbound flag with its score."""
        score = Score(cp=100, lowerbound=True)
        response = InfoResponse(params=InfoParameters(depth=10, score=score))
        assert 'lowerbound' in response.render()

    def test_full(self) -> None:
        """info renders the full parameter set in one line."""
        score = Score(cp=150)
        params = InfoParameters(
            depth=10,
            seldepth=15,
            time=5000,
            nodes=100000,
            score=score,
            currmove='1A1B',
            currmovenumber=5,
            hashfull=1000,
            nps=20000,
        )
        rendered = InfoResponse(params=params).render()
        for fragment in (
            'depth 10', 'seldepth 15', 'time 5000', 'nodes 100000',
            'score cp 150', 'currmove 1A1B', 'currmovenumber 5',
            'hashfull 1000', 'nps 20000',
        ):
            assert fragment in rendered


class TestOption:
    """The option line: spin, combo, and check options render with their defaults."""
    def test_spin(self) -> None:
        """A spin option renders its range and default."""
        option = EngineOption(name='Hash', type='spin', default=128, min=1, max=1024)
        rendered = OptionResponse(option=option).render()
        assert 'option name Hash type spin default 128' in rendered
        assert 'min 1' in rendered
        assert 'max 1024' in rendered

    def test_combo(self) -> None:
        """A combo option renders its variants and default."""
        option = EngineOption(
            name='Style', type='combo', default='Balanced',
            var=['Aggressive', 'Balanced', 'Defensive'],
        )
        rendered = OptionResponse(option=option).render()
        assert 'option name Style type combo default Balanced' in rendered
        assert 'var Aggressive' in rendered
        assert 'var Defensive' in rendered

    def test_check(self) -> None:
        """A check option renders its boolean default."""
        option = EngineOption(name='Ponder', type='check', default=False)
        assert 'option name Ponder type check default false' in (
            OptionResponse(option=option).render()
        )

    def test_status(self) -> None:
        """status renders the turn, the phase, and the turn number."""
        response = StatusResponse(turn='NORTH', phase='movement', turn_number=1)
        assert response.render() == 'status turn=NORTH phase=movement turn_number=1'

    def test_network(self) -> None:
        """network renders the online and offline counts per side."""
        response = NetworkResponse(
            north_online=20, north_offline=5, south_online=18, south_offline=7
        )
        assert response.render() == (
            'network north_online=20 north_offline=5 '
            'south_online=18 south_offline=7'
        )

    def test_victory_ongoing(self) -> None:
        """An ongoing game renders victory false with ongoing."""
        assert VictoryResponse().render() == 'victory false ongoing'

    def test_victory_complete(self) -> None:
        """A decided game renders victory true with the winner and the condition."""
        response = VictoryResponse(winner='NORTH', condition='elimination')
        assert response.render() == 'victory true winner=NORTH condition=elimination'

    def test_phase(self) -> None:
        """phase renders the current phase."""
        assert PhaseResponse(phase='movement').render() == 'phase movement'

    def test_retreats_none(self) -> None:
        """An empty retreats read renders retreats none."""
        assert RetreatsResponse(squares=[]).render() == 'retreats none'

    def test_retreats_with_units(self) -> None:
        """retreats renders the square list comma-joined."""
        assert RetreatsResponse(squares=['1A', '5B', '10C']).render() == (
            'retreats 1A,5B,10C'
        )

    def test_error(self) -> None:
        """error renders its message after the keyword."""
        assert ErrorResponse(message='Something went wrong').render() == (
            'error Something went wrong'
        )
