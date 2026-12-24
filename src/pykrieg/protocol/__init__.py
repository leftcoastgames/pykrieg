"""The protocol package — the UCI-like command protocol between engines and frontends.
Re-exports the parser, the response generator, the engine base class, the records and the errors.
Frontends speak it per docs/protocol-specification.md; the engine tests exercise it end to end.
"""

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
from pykrieg.protocol.parser import ProtocolParser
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
    # Typed commands
    "Command",
    "Uci",
    "Debug",
    "IsReady",
    "SetOption",
    "UciNewGame",
    "Position",
    "Go",
    "Stop",
    "Quit",
    "Status",
    "Network",
    "Victory",
    "Phase",
    "Retreats",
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
    # Typed responses
    "IdResponse",
    "OptionResponse",
    "UciOkResponse",
    "ReadyOkResponse",
    "BestMoveResponse",
    "InfoResponse",
    "StatusResponse",
    "NetworkResponse",
    "VictoryResponse",
    "PhaseResponse",
    "RetreatsResponse",
    "ErrorResponse",
    # Engine
    "UCIEngine",
]
