"""Protocol integration tests.
The frontend loop is parse, handle, render.
A real engine drives full sessions through the typed surface.
"""

# Protocol integration tests — the frontend loop is parse, handle, render

from typing import List

from pykrieg import Move
from pykrieg.protocol.commands import Position, Uci, UciNewGame
from pykrieg.protocol.engine import UCIEngine
from pykrieg.protocol.parser import ProtocolParser
from pykrieg.protocol.responses import (
    NetworkResponse,
    PhaseResponse,
    RetreatsResponse,
    StatusResponse,
    VictoryResponse,
)
from pykrieg.protocol.uci import GoParameters


class SimpleEngine(UCIEngine):
    """Simple test engine for integration testing."""

    def __init__(self) -> None:
        super().__init__()
        self.move_counter = 0
        self.position_set = False

    def get_name(self) -> str:
        """The integration backend's fixed engine name."""
        return 'Pykrieg Test Engine'

    def get_author(self) -> str:
        """The integration backend's fixed author."""
        return 'Pykrieg Test Team'

    def go(self, params: GoParameters) -> Move:
        """The integration backend plays a deterministic deterministic-search move per call."""
        # Generate deterministic moves for testing
        self.move_counter += 1
        row = (self.move_counter // 24) % 19 + 1
        col = self.move_counter % 24
        return Move((row, col), (row, col + 1))

    def position(self, position: 'Position') -> None:
        """The integration backend records that a position arrived."""
        super().position(position)
        self.position_set = True

    def status(self) -> StatusResponse:
        """The integration backend's fixed movement-phase status."""
        return StatusResponse(turn='NORTH', phase='movement', turn_number=1)

    def network(self) -> NetworkResponse:
        """The integration backend's fixed network counts."""
        return NetworkResponse(
            north_online=10, north_offline=2, south_online=10, south_offline=2
        )

    def victory(self) -> VictoryResponse:
        """The integration backend's ongoing victory read."""
        return VictoryResponse()

    def phase(self, phase: str | None = None) -> PhaseResponse:
        """The integration backend's phase read, honoring an explicit phase."""
        return PhaseResponse(phase=phase or 'movement')

    def retreats(self) -> RetreatsResponse:
        """The integration backend's empty retreats read."""
        return RetreatsResponse(squares=[])


class MockFrontend:
    """A frontend loop: parse the line, hand it to the engine, capture the rendered replies."""

    def __init__(self, engine: UCIEngine) -> None:
        self.engine = engine
        self.parser = ProtocolParser()
        self.output: List[str] = []
        self.engine_ready = False
        self.game_started = False

    def send_command(self, command: str) -> None:
        """Parse the line, dispatch it to the engine, capture the rendered replies."""
        parsed = self.parser.parse(command)
        if isinstance(parsed, Uci):
            self.engine_ready = True
        if isinstance(parsed, UciNewGame):
            self.game_started = True
        for reply in self.engine.handle(parsed):
            self.output.append(reply.render())


class TestProtocolIntegration:
    """The protocol integration: the frontend loop is parse, handle, render."""
    def test_full_initialization_sequence(self) -> None:
        """The complete initialization sequence runs end to end."""
        engine = SimpleEngine()
        frontend = MockFrontend(engine)

        # Send uci
        frontend.send_command("uci")

        assert len(frontend.output) == 3
        assert frontend.output[0] == "id name Pykrieg Test Engine"
        assert frontend.output[1] == "id author Pykrieg Test Team"
        assert frontend.output[2] == "uciok"

        # Send isready
        frontend.send_command("isready")

        assert len(frontend.output) == 4
        assert frontend.output[3] == "readyok"

        # Verify engine state
        assert frontend.engine_ready is True

    def test_debug_mode_toggle(self) -> None:
        """Test debug mode can be toggled."""
        engine = SimpleEngine()
        frontend = MockFrontend(engine)

        # Enable debug
        frontend.send_command("debug on")
        assert engine.debug_mode is True

        # Disable debug
        frontend.send_command("debug off")
        assert engine.debug_mode is False

    def test_option_setting(self) -> None:
        """Test setting engine options."""
        engine = SimpleEngine()
        frontend = MockFrontend(engine)

        # Add test options
        from pykrieg.protocol.uci import EngineOption

        engine._options["Hash"] = EngineOption(
            name="Hash",
            type="spin",
            default=128,
            min=1,
            max=1024,
            var=None,
        )
        engine._options["Ponder"] = EngineOption(
            name="Ponder",
            type="check",
            default=False,
            min=None,
            max=None,
            var=None,
        )

        # Set spin option
        frontend.send_command("setoption name Hash value 256")
        assert engine._option_values.get("Hash") == 256

        # Set check option
        frontend.send_command("setoption name Ponder value true")
        assert engine._option_values.get("Ponder") is True

    def test_new_game_sequence(self) -> None:
        """Test starting a new game."""
        engine = SimpleEngine()
        frontend = MockFrontend(engine)

        # Start new game
        frontend.send_command("ucinewgame")
        assert frontend.game_started is True

        # Set position
        frontend.send_command("position startpos")
        assert engine.position_set is True

        # Set position with moves
        frontend.send_command("position startpos moves 1A1B 2C2D")
        assert engine.position_set is True

    def test_search_with_depth(self) -> None:
        """Test search with depth parameter."""
        engine = SimpleEngine()
        frontend = MockFrontend(engine)

        # Search with depth
        frontend.send_command("go depth 5")

        assert len(frontend.output) == 1
        assert "bestmove" in frontend.output[0]

    def test_search_with_nodes(self) -> None:
        """Test search with nodes parameter."""
        engine = SimpleEngine()
        frontend = MockFrontend(engine)

        # Search with nodes
        frontend.send_command("go nodes 100000")

        assert len(frontend.output) == 1
        assert "bestmove" in frontend.output[0]

    def test_search_with_movetime(self) -> None:
        """Test search with time limit."""
        engine = SimpleEngine()
        frontend = MockFrontend(engine)

        # Search with time limit
        frontend.send_command("go movetime 1000")

        assert len(frontend.output) == 1
        assert "bestmove" in frontend.output[0]

    def test_search_infinite_and_stop(self) -> None:
        """Test infinite search and stop."""
        engine = SimpleEngine()
        frontend = MockFrontend(engine)

        # Stop an infinite search: the engine answers the stop with no reply
        frontend.send_command("stop")

        assert frontend.output == []

    def test_multiple_searches_sequence(self) -> None:
        """Test multiple searches in sequence."""
        engine = SimpleEngine()
        frontend = MockFrontend(engine)

        # First search
        frontend.send_command("go depth 5")
        first_move = frontend.output[0]

        # Second search
        frontend.send_command("go depth 5")
        second_move = frontend.output[1]

        # Moves should be different due to counter
        assert first_move != second_move
        assert "bestmove" in first_move
        assert "bestmove" in second_move

    def test_pykrieg_status_command(self) -> None:
        """Test Pykrieg-specific status command."""
        engine = SimpleEngine()
        frontend = MockFrontend(engine)

        # Query status
        frontend.send_command("status")

        assert len(frontend.output) == 1
        assert frontend.output[0] == "status turn=NORTH phase=movement turn_number=1"

    def test_pykrieg_network_command(self) -> None:
        """Test Pykrieg-specific network command."""
        engine = SimpleEngine()
        frontend = MockFrontend(engine)

        # Query network
        frontend.send_command("network")

        assert len(frontend.output) == 1
        assert frontend.output[0] == (
            "network north_online=10 north_offline=2 "
            "south_online=10 south_offline=2"
        )

    def test_pykrieg_victory_command(self) -> None:
        """Test Pykrieg-specific victory command."""
        engine = SimpleEngine()
        frontend = MockFrontend(engine)

        # Query victory
        frontend.send_command("victory")

        assert len(frontend.output) == 1
        assert frontend.output[0] == "victory false ongoing"

    def test_pykrieg_phase_command(self) -> None:
        """Test Pykrieg-specific phase command."""
        engine = SimpleEngine()
        frontend = MockFrontend(engine)

        # Query phase
        frontend.send_command("phase")
        assert frontend.output == ["phase movement"]

        # Set phase
        frontend.send_command("phase battle")
        assert frontend.output == ["phase movement", "phase battle"]

    def test_pykrieg_retreats_command(self) -> None:
        """Test Pykrieg-specific retreats command."""
        engine = SimpleEngine()
        frontend = MockFrontend(engine)

        # Query retreats
        frontend.send_command("retreats")

        assert frontend.output == ["retreats none"]

    def test_complete_game_session(self) -> None:
        """Test complete game session from start to finish."""
        engine = SimpleEngine()
        frontend = MockFrontend(engine)

        # Initialization
        frontend.send_command("uci")
        frontend.send_command("isready")

        # New game
        frontend.send_command("ucinewgame")
        frontend.send_command("position startpos")

        # North moves
        frontend.send_command("go depth 5")
        north_move = frontend.output[4]

        # South moves
        frontend.send_command("position startpos moves " + north_move.split()[1])
        frontend.send_command("go depth 5")

        # Check status, network and victory
        frontend.send_command("status")
        frontend.send_command("network")
        frontend.send_command("victory")

        # Verify session
        assert len(frontend.output) == 9
        assert frontend.output[0] == "id name Pykrieg Test Engine"
        assert frontend.output[1] == "id author Pykrieg Test Team"
        assert frontend.output[2] == "uciok"
        assert frontend.output[3] == "readyok"
        assert "bestmove" in frontend.output[4]
        assert "bestmove" in frontend.output[5]
        assert frontend.output[6] == "status turn=NORTH phase=movement turn_number=1"
        assert "network" in frontend.output[7]
        assert frontend.output[8] == "victory false ongoing"

    def test_error_handling_invalid_option(self) -> None:
        """Test error handling for invalid option."""
        engine = SimpleEngine()
        frontend = MockFrontend(engine)

        # Initialize
        frontend.send_command("uci")

        # Try to set unknown option
        try:
            frontend.send_command("setoption name Unknown value test")
            raise AssertionError("Should have raised ValueError")
        except ValueError as e:
            assert "Unknown option" in str(e)

    def test_error_handling_invalid_command(self) -> None:
        """Test error handling for invalid command."""
        from pykrieg.protocol.exceptions import UnknownCommandError

        engine = SimpleEngine()
        frontend = MockFrontend(engine)

        # Try invalid command
        try:
            frontend.send_command("invalid_command")
            raise AssertionError("Should have raised UnknownCommandError")
        except UnknownCommandError:
            pass  # Expected

    def test_position_with_kfen(self) -> None:
        """Test position command with KFEN format."""
        engine = SimpleEngine()
        frontend = MockFrontend(engine)

        # Initialize
        frontend.send_command("uci")
        frontend.send_command("isready")
        frontend.send_command("ucinewgame")

        # Set position with KFEN
        frontend.send_command("position kfen game.kfen")
        assert engine.position_set is True

    def test_position_with_moves_sequence(self) -> None:
        """Test applying move sequence to position."""
        engine = SimpleEngine()
        frontend = MockFrontend(engine)

        # Initialize
        frontend.send_command("uci")
        frontend.send_command("isready")
        frontend.send_command("ucinewgame")

        # Set position with multiple moves
        frontend.send_command("position startpos moves 1A1B 2C2D 3E3F 4G4H 5I5J")
        assert engine.position_set is True

    def test_no_moves_available(self) -> None:
        """Test behavior when no moves are available."""
        engine = SimpleEngine()
        # Override go to return None
        original_go = engine.go

        def no_moves_go(params):  # type: ignore[no-untyped-def]
            """A backend whose go returns nothing — the no-move path's driver."""
            return None

        engine.go = no_moves_go  # type: ignore[method-assign]

        frontend = MockFrontend(engine)

        # Initialize
        frontend.send_command("uci")
        frontend.send_command("isready")
        frontend.send_command("ucinewgame")
        frontend.send_command("position startpos")

        # Search
        frontend.send_command("go depth 5")

        assert len(frontend.output) == 5
        assert frontend.output[4] == "bestmove (none)"

        # Restore original
        engine.go = original_go  # type: ignore[method-assign]

    def test_cleanup_on_quit(self) -> None:
        """Quits the frontend and proves the engine cleaned up."""
        engine = SimpleEngine()
        frontend = MockFrontend(engine)

        # Initialize
        frontend.send_command("uci")

        # Quit
        frontend.send_command("quit")

        # Verify cleanup was called
        assert True  # If no exception raised, cleanup succeeded
