"""The typed responses — one frozen dataclass per wire reply, rendering to the specification's text.
The engine's half of the conversation speaks in these; render() gives the exact wire line back.
Frontends read the lines per the specification's session examples; a client helper arrives in 0.5.
"""

from dataclasses import dataclass, field
from typing import List, Optional

from pykrieg.moves import Move
from pykrieg.protocol.uci import EngineOption, InfoParameters, ProtocolPhase


@dataclass(frozen=True)
class IdResponse:
    """The 'id' reply — one line of engine identification."""

    kind: str
    value: str

    def render(self) -> str:
        """Render the reply as its wire line."""
        return f'id {self.kind} {self.value}'


@dataclass(frozen=True)
class OptionResponse:
    """The 'option' reply — one engine option's declaration."""

    option: EngineOption

    def render(self) -> str:
        """Render the reply as its wire line."""
        default = self.option.default
        if isinstance(default, bool):
            rendered_default = 'true' if default else 'false'
        elif default is None:
            rendered_default = '<empty>'
        else:
            rendered_default = str(default)
        parts = [
            f"option name {self.option.name} type {self.option.type}",
            f'default {rendered_default}',
        ]
        if self.option.min is not None:
            parts.append(f'min {self.option.min}')
        if self.option.max is not None:
            parts.append(f'max {self.option.max}')
        if self.option.var:
            for var in self.option.var:
                parts.append(f'var {var}')
        return ' '.join(parts)


@dataclass(frozen=True)
class UciOkResponse:
    """The 'uciok' reply — the engine is in UCI mode, options listed."""

    def render(self) -> str:
        """Render the reply as its wire line."""
        return 'uciok'


@dataclass(frozen=True)
class ReadyOkResponse:
    """The 'readyok' reply — the engine is ready."""

    def render(self) -> str:
        """Render the reply as its wire line."""
        return 'readyok'


@dataclass(frozen=True)
class BestMoveResponse:
    """The 'bestmove' reply — the action the engine chose, or none.

    The move renders in the protocol's compact square form; an attack
    repeats its target square.
    """

    move: Optional[Move] = None
    ponder: Optional[Move] = None

    def render(self) -> str:
        """Render the reply as its wire line."""
        if self.move is None:
            return 'bestmove (none)'
        parts = [f'bestmove {self.move.compact()}']
        if self.ponder is not None:
            parts.append(f'ponder {self.ponder.compact()}')
        return ' '.join(parts)


@dataclass(frozen=True)
class InfoResponse:
    """The 'info' reply — one line of search progress."""

    params: InfoParameters

    def render(self) -> str:
        """Render the reply as its wire line."""
        params = self.params
        parts = ['info']
        if params.depth is not None:
            parts.append(f'depth {params.depth}')
        if params.seldepth is not None:
            parts.append(f'seldepth {params.seldepth}')
        if params.time is not None:
            parts.append(f'time {params.time}')
        if params.nodes is not None:
            parts.append(f'nodes {params.nodes}')
        if params.score is not None:
            score = params.score
            if score.cp is not None:
                bound = ''
                if score.lowerbound:
                    bound = ' lowerbound'
                if score.upperbound:
                    bound = ' upperbound'
                parts.append(f'score cp {score.cp}{bound}')
            elif score.mate is not None:
                parts.append(f'score mate {score.mate}')
        if params.currmove is not None:
            parts.append(f'currmove {params.currmove}')
        if params.currmovenumber is not None:
            parts.append(f'currmovenumber {params.currmovenumber}')
        if params.hashfull is not None:
            parts.append(f'hashfull {params.hashfull}')
        if params.nps is not None:
            parts.append(f'nps {params.nps}')
        return ' '.join(parts)

@dataclass(frozen=True)
class StatusResponse:
    """The 'status' reply — the turn, the phase and the turn number."""

    turn: str
    phase: ProtocolPhase
    turn_number: int

    def render(self) -> str:
        """Render the reply as its wire line."""
        return (
            f'status turn={self.turn} phase={self.phase} turn_number={self.turn_number}'
        )


@dataclass(frozen=True)
class NetworkResponse:
    """The 'network' reply — the online and offline unit counts per side."""

    north_online: int
    north_offline: int
    south_online: int
    south_offline: int

    def render(self) -> str:
        """Render the reply as its wire line."""
        return (
            f'network north_online={self.north_online} '
            f'north_offline={self.north_offline} '
            f'south_online={self.south_online} '
            f'south_offline={self.south_offline}'
        )


@dataclass(frozen=True)
class VictoryResponse:
    """The 'victory' reply — whether the game is over, and for whom."""

    winner: Optional[str] = None
    condition: Optional[str] = None

    def render(self) -> str:
        """Render the reply as its wire line."""
        if self.winner is None:
            return 'victory false ongoing'
        parts = ['victory true', f'winner={self.winner}']
        if self.condition:
            parts.append(f'condition={self.condition}')
        return ' '.join(parts)


@dataclass(frozen=True)
class PhaseResponse:
    """The 'phase' reply — the phase of the turn."""

    phase: ProtocolPhase

    def render(self) -> str:
        """Render the reply as its wire line."""
        return f'phase {self.phase}'


@dataclass(frozen=True)
class RetreatsResponse:
    """The 'retreats' reply — the squares that must retreat first."""

    squares: List[str] = field(default_factory=list)

    def render(self) -> str:
        """Render the reply as its wire line."""
        if not self.squares:
            return 'retreats none'
        return f"retreats {','.join(self.squares)}"


@dataclass(frozen=True)
class ErrorResponse:
    """The 'error' reply — the engine refused something or failed to understand it."""

    message: str

    def render(self) -> str:
        """Render the reply as its wire line."""
        return f'error {self.message}'
