"""The engine base class — the abstract UCIEngine every pykrieg engine implements.
Declares the typed handlers for all fourteen commands and dispatches parsed commands to them.
handle() turns a parsed command into the replies the wire carries; subclasses supply the play.
"""

from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, List, Optional, Union

from pykrieg.moves import Move
from pykrieg.protocol.commands import (
    Command,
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
from pykrieg.protocol.uci import EngineOption, GoParameters, InfoParameters, ProtocolPhase


class UCIEngine(ABC):
    """Base class for UCI-compatible engines."""

    def __init__(self) -> None:
        self._options: Dict[str, EngineOption] = {}
        self._option_values: Dict[str, Union[str, int, bool]] = {}
        self.debug_mode: bool = False
        self.info_callback: Optional[Callable[[str], None]] = None

    @abstractmethod
    def get_name(self) -> str:
        """Return engine name.

        Returns:
            Engine name string.
        """

    @abstractmethod
    def get_author(self) -> str:
        """Return engine author.

        Returns:
            Engine author string.
        """

    def uci(self) -> None:
        """Initialize UCI mode."""
        self._initialize_options()
        self._debug('UCI mode initialized')

    def _debug(self, message: str) -> None:
        """Log a debug message when the verbose mode is on."""
        if self.debug_mode:
            print(f'debug: {message}')

    def isready(self) -> bool:
        """Check if engine is ready.

        Returns:
            True if engine is ready.
        """
        return True

    def setoption(self, option: SetOption) -> None:
        """Set an engine option from its command.

        Args:
            option: The setoption command naming the option and its value.

        Raises:
            ValueError: If option is unknown.
        """
        if option.name not in self._options:
            raise ValueError(f'Unknown option: {option.name}')

        engine_option = self._options[option.name]

        # Convert value based on option type
        parsed_value: Union[str, int, bool]
        if engine_option.type == 'check':
            parsed_value = option.value.lower() in ('true', 'yes', '1')
        elif engine_option.type == 'spin':
            parsed_value = int(option.value)
        else:
            parsed_value = option.value

        self._option_values[option.name] = parsed_value
        self._debug(f"Option '{option.name}' set to '{parsed_value}'")

    def ucinewgame(self) -> None:
        """Start a new game; subclasses override for game-specific initialization."""
        self._debug('New game started')

    def position(self, position: Position) -> None:
        """Set the board position from a position command.

        Args:
            position: The position command; its moves carry Move objects.
        """
        self._debug(f'Position set: {position.position}')
        if position.moves:
            self._debug(f'Applied {len(position.moves)} moves')

    @abstractmethod
    def go(self, params: GoParameters) -> Optional[Move]:
        """Start the search and return the best action, or None when none exists.

        Args:
            params: GoParameters object containing search parameters.

        Returns:
            The chosen Move, or None if no action is available.
        """

    def stop(self) -> None:
        """Stop the current search."""
        self._debug('Search stopped')

    def send_info(self, info: InfoParameters) -> None:
        """Send an info line via the callback when one is set."""
        if self.info_callback:
            self.info_callback(InfoResponse(info).render())

    def status(self) -> StatusResponse:
        """Answer the 'status' query with the turn, the phase and the turn number."""
        raise NotImplementedError('this engine does not answer the status query')

    def network(self) -> NetworkResponse:
        """Answer the 'network' query with the online and offline unit counts."""
        raise NotImplementedError('this engine does not answer the network query')

    def victory(self) -> VictoryResponse:
        """Answer the 'victory' query with whether the game is over, and for whom."""
        raise NotImplementedError('this engine does not answer the victory query')

    def phase(self, phase: Optional[ProtocolPhase] = None) -> PhaseResponse:
        """Answer the 'phase' query, or set the phase of the turn per the command."""
        raise NotImplementedError('this engine does not answer the phase query')

    def retreats(self) -> RetreatsResponse:
        """Answer the 'retreats' query with the squares that must retreat first."""
        raise NotImplementedError('this engine does not answer the retreats query')

    def handle(self, command: Command) -> List[Any]:
        """Dispatch a parsed command to its handler; return the replies the wire carries.

        Args:
            command: One of the typed command objects the parser yields

        Returns:
            The response objects to render, in order — empty for the commands
            the specification answers with no reply
        """
        if isinstance(command, Uci):
            self.uci()
            replies: List[Any] = [
                IdResponse('name', self.get_name()),
                IdResponse('author', self.get_author()),
            ]
            for option in self._options.values():
                replies.append(OptionResponse(option))
            replies.append(UciOkResponse())
            return replies
        if isinstance(command, Debug):
            self.debug_mode = command.on
            self._debug('Debug mode on' if command.on else 'Debug mode off')
            return []
        if isinstance(command, IsReady):
            self.isready()
            return [ReadyOkResponse()]
        if isinstance(command, SetOption):
            self.setoption(command)
            return []
        if isinstance(command, UciNewGame):
            self.ucinewgame()
            return []
        if isinstance(command, Position):
            self.position(command)
            return []
        if isinstance(command, Go):
            return [BestMoveResponse(self.go(command.params))]
        if isinstance(command, Stop):
            self.stop()
            return []
        if isinstance(command, Quit):
            self.cleanup()
            return []
        if isinstance(command, Status):
            return [self.status()]
        if isinstance(command, Network):
            return [self.network()]
        if isinstance(command, Victory):
            return [self.victory()]
        if isinstance(command, Phase):
            return [self.phase(command.phase)]
        if isinstance(command, Retreats):
            return [self.retreats()]
        return [ErrorResponse(f'Unknown command: {command!r}')]

    def _initialize_options(self) -> None:  # noqa: B027
        """Initialize default engine options.

        Subclasses can override to add engine-specific options.
        """

    def cleanup(self) -> None:
        """Cleanup resources."""
        self._debug('Engine cleanup complete')
