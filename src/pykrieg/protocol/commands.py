"""The typed commands — one frozen dataclass per protocol command, wire-faithful both ways.
ProtocolParser produces them; engines dispatch on their types; render() gives the wire line back.
The wire text is the specification's: compact squares, lower-case keywords, this order.
"""

from dataclasses import dataclass
from typing import Optional, Tuple, Union

from pykrieg.moves import Move
from pykrieg.protocol.uci import GoParameters, PositionType, ProtocolPhase


@dataclass(frozen=True)
class Uci:
    """The 'uci' command — initialize UCI mode and ask for identification."""

    def render(self) -> str:
        """Render the command as its wire line."""
        return 'uci'


@dataclass(frozen=True)
class Debug:
    """The 'debug' command — switch the engine's verbose mode on or off."""

    on: bool

    def render(self) -> str:
        """Render the command as its wire line."""
        return f'debug {"on" if self.on else "off"}'


@dataclass(frozen=True)
class IsReady:
    """The 'isready' command — synchronize with the engine."""

    def render(self) -> str:
        """Render the command as its wire line."""
        return 'isready'


@dataclass(frozen=True)
class SetOption:
    """The 'setoption' command — change an engine option's value."""

    name: str
    value: str

    def render(self) -> str:
        """Render the command as its wire line."""
        return f'setoption name {self.name} value {self.value}'


@dataclass(frozen=True)
class UciNewGame:
    """The 'ucinewgame' command — start a new game and clear the engine's caches."""

    def render(self) -> str:
        """Render the command as its wire line."""
        return 'ucinewgame'


@dataclass(frozen=True)
class Position:
    """The 'position' command — set the board the engine thinks about.

    startpos carries no square text; kfen carries the file the position
    loads from. The moves apply in order after the position loads, each in
    the protocol's compact square form.
    """

    position: PositionType
    kfen: Optional[str] = None
    moves: Tuple[Move, ...] = ()

    def render(self) -> str:
        """Render the command as its wire line."""
        parts = [f'position {self.position}']
        if self.kfen is not None:
            parts.append(self.kfen)
        if self.moves:
            parts.append('moves ' + ' '.join(move.compact() for move in self.moves))
        return ' '.join(parts)


@dataclass(frozen=True)
class Go:
    """The 'go' command — start searching for the best move."""

    params: GoParameters

    def render(self) -> str:
        """Render the command as its wire line."""
        parts = ['go']
        params = self.params
        if params.depth is not None:
            parts.append(f'depth {params.depth}')
        if params.nodes is not None:
            parts.append(f'nodes {params.nodes}')
        if params.movetime is not None:
            parts.append(f'movetime {params.movetime}')
        if params.infinite:
            parts.append('infinite')
        if params.ponder:
            parts.append('ponder')
        return ' '.join(parts)


@dataclass(frozen=True)
class Stop:
    """The 'stop' command — interrupt the search as soon as possible."""

    def render(self) -> str:
        """Render the command as its wire line."""
        return 'stop'


@dataclass(frozen=True)
class Quit:
    """The 'quit' command — the engine cleans up and exits."""

    def render(self) -> str:
        """Render the command as its wire line."""
        return 'quit'


@dataclass(frozen=True)
class Status:
    """The 'status' command — ask for the turn, the phase and the turn number."""

    def render(self) -> str:
        """Render the command as its wire line."""
        return 'status'


@dataclass(frozen=True)
class Network:
    """The 'network' command — ask for the online and offline unit counts."""

    def render(self) -> str:
        """Render the command as its wire line."""
        return 'network'


@dataclass(frozen=True)
class Victory:
    """The 'victory' command — ask whether the game is over, and for whom."""

    def render(self) -> str:
        """Render the command as its wire line."""
        return 'victory'


@dataclass(frozen=True)
class Phase:
    """The 'phase' command — ask for the phase, or set the phase of the turn."""

    phase: Optional[ProtocolPhase] = None

    def render(self) -> str:
        """Render the command as its wire line."""
        return f'phase {self.phase}' if self.phase else 'phase'


@dataclass(frozen=True)
class Retreats:
    """The 'retreats' command — ask for the squares that must retreat first."""

    def render(self) -> str:
        """Render the command as its wire line."""
        return 'retreats'


Command = Union[
    Uci, Debug, IsReady, SetOption, UciNewGame, Position, Go,
    Stop, Quit, Status, Network, Victory, Phase, Retreats,
]
