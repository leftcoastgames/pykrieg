"""The protocol package — the UCI-like command protocol between engines and frontends.
Re-exports the parser, the response generator, the engine base class, the records and the errors.
Frontends speak it per docs/protocol-specification.md; the engine tests exercise it end to end.
"""

from pykrieg.protocol.engine import UCIEngine
from pykrieg.protocol.exceptions import (
    EngineNotReadyError,
    InvalidMoveError,
    InvalidPositionError,
    ParseError,
    ProtocolError,
    SearchError,
    UnknownCommandError,
)
from pykrieg.protocol.parser import ParsedCommand, ProtocolParser
from pykrieg.protocol.response import ResponseGenerator
from pykrieg.protocol.uci import (
    PYKRIEG_PROTOCOL_VERSION,
    EngineOption,
    GoParameters,
    InfoParameters,
    OptionType,
    PositionType,
    ProtocolPhase,
    Score,
    UCICommand,
)

__all__ = [
    # Constants
    "UCICommand",
    "PositionType",
    "GoParameters",
    "InfoParameters",
    "Score",
    "OptionType",
    "EngineOption",
    "ProtocolPhase",
    "PYKRIEG_PROTOCOL_VERSION",
    # Exceptions
    "ProtocolError",
    "UnknownCommandError",
    "ParseError",
    "InvalidPositionError",
    "InvalidMoveError",
    "EngineNotReadyError",
    "SearchError",
    # Parser
    "ProtocolParser",
    "ParsedCommand",
    # Response
    "ResponseGenerator",
    # Engine
    "UCIEngine",
]
