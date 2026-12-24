"""The command parser — protocol text lines into the typed command objects.
Knows all fourteen commands; unknown words raise UnknownCommandError, malformed ones ParseError.
Engines dispatch on the command types; docs/protocol-specification.md defines the grammar.
"""

from typing import Callable, Dict, List, Optional, cast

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
from pykrieg.protocol.exceptions import (
    ParseError,
    UnknownCommandError,
)
from pykrieg.protocol.uci import GoParameters, PositionType


class ProtocolParser:
    """Parse UCI-like protocol commands into the typed command objects."""

    def __init__(self) -> None:
        self._command_map: Dict[str, Callable[[List[str]], Command]] = {
            "uci": self._parse_uci,
            "debug": self._parse_debug,
            "isready": self._parse_isready,
            "setoption": self._parse_setoption,
            "ucinewgame": self._parse_ucinewgame,
            "position": self._parse_position,
            "go": self._parse_go,
            "stop": self._parse_stop,
            "quit": self._parse_quit,
            "status": self._parse_status,
            "network": self._parse_network,
            "victory": self._parse_victory,
            "phase": self._parse_phase,
            "retreats": self._parse_retreats,
        }

    def parse(self, command_string: str) -> Command:
        """Parse a command string into one of the typed command objects.

        Args:
            command_string: The raw command string to parse.

        Returns:
            The typed command the line describes.

        Raises:
            ParseError: If the command string is empty or invalid.
            UnknownCommandError: If the command is not recognized.
        """
        # Strip whitespace, skip empty lines
        command_string = command_string.strip()
        if not command_string:
            raise ParseError(command_string, "Empty command")

        # Split into parts
        parts = command_string.split()
        if not parts:
            raise ParseError(command_string, "No command found")

        command_name = parts[0].lower()

        # Lookup parser for command
        if command_name not in self._command_map:
            raise UnknownCommandError(command_name)

        # Parse command with its specific parser
        parser_func = self._command_map[command_name]
        return parser_func(parts[1:])

    def _parse_uci(self, args: List[str]) -> Uci:
        """Parse 'uci' command (no arguments)."""
        if args:
            raise ParseError("uci", f"Unexpected arguments: {' '.join(args)}")
        return Uci()

    def _parse_debug(self, args: List[str]) -> Debug:
        """Parse 'debug [on|off]' command."""
        if len(args) != 1:
            raise ParseError("debug", "Expected 'on' or 'off'")
        mode = args[0].lower()
        if mode not in ("on", "off"):
            raise ParseError("debug", f"Invalid mode '{mode}', expected 'on' or 'off'")
        return Debug(on=mode == "on")

    def _parse_isready(self, args: List[str]) -> IsReady:
        """Parse 'isready' command (no arguments)."""
        if args:
            raise ParseError("isready", f"Unexpected arguments: {' '.join(args)}")
        return IsReady()

    def _parse_setoption(self, args: List[str]) -> SetOption:
        """Parse 'setoption name <name> value <value>' command."""
        # Expected format: setoption name <name> value <value>
        if len(args) < 4:
            raise ParseError("setoption", "Expected format: setoption name <name> value <value>")

        # Find 'name' and 'value' keywords
        try:
            name_idx = args.index("name")
            value_idx = args.index("value")
        except ValueError as e:
            raise ParseError("setoption", f"Missing keyword: {e}") from None

        if name_idx >= value_idx:
            raise ParseError("setoption", "'name' must come before 'value'")

        # Extract name (between 'name' and 'value')
        name_parts = args[name_idx + 1 : value_idx]
        if not name_parts:
            raise ParseError("setoption", "Missing option name")
        name = " ".join(name_parts)

        # Extract value (after 'value')
        value_parts = args[value_idx + 1 :]
        if not value_parts:
            raise ParseError("setoption", "Missing option value")
        value = " ".join(value_parts)

        return SetOption(name=name, value=value)

    def _parse_ucinewgame(self, args: List[str]) -> UciNewGame:
        """Parse 'ucinewgame' command (no arguments)."""
        if args:
            raise ParseError("ucinewgame", f"Unexpected arguments: {' '.join(args)}")
        return UciNewGame()

    def _parse_position(self, args: List[str]) -> Position:
        """Parse position command.

        Formats:
        - position startpos [moves <move1> <move2> ...]
        - position kfen <filename> [moves <move1> <move2> ...]

        The moves are the protocol's compact square pairs ('1A1B', '11F11G').

        Raises:
            ParseError: If position type is invalid or arguments are missing.
        """
        if not args:
            raise ParseError("position", "Expected position type (startpos or kfen)")

        # Determine position type
        position_type = args[0].lower()
        if position_type not in ("startpos", "kfen"):
            raise ParseError(
                "position",
                f"Invalid position type '{position_type}', expected 'startpos' or 'kfen'",
            )

        kfen: Optional[str] = None

        # Parse position value (if not startpos)
        if position_type != "startpos":
            if len(args) < 2:
                raise ParseError(
                    "position", f"Expected {position_type} string after '{position_type}'"
                )
            kfen = args[1]
            remaining_args = args[2:]
        else:
            remaining_args = args[1:]

        # Parse move sequence if present
        moves: List[Move] = []
        if remaining_args and remaining_args[0].lower() == "moves":
            if len(remaining_args) < 2:
                raise ParseError("position", "Expected moves after 'moves'")
            for token in remaining_args[1:]:
                try:
                    moves.append(Move.parse_notation(token))
                except ValueError as e:
                    raise ParseError("position", f"Invalid move '{token}': {e}") from None

        return Position(
            position=cast(PositionType, position_type), kfen=kfen, moves=tuple(moves)
        )

    def _parse_go(self, args: List[str]) -> Go:
        """Parse 'go' command with various parameters."""
        go_params = GoParameters(
            depth=None, nodes=None, movetime=None, infinite=False, ponder=False
        )

        i = 0
        while i < len(args):
            arg = args[i].lower()

            if arg == "depth":
                i += 1
                if i >= len(args):
                    raise ParseError("go", "Expected value after 'depth'")
                try:
                    go_params.depth = int(args[i])
                except ValueError:
                    raise ParseError(
                        "go", f"Invalid depth value '{args[i]}', expected integer"
                    ) from None

            elif arg == "nodes":
                i += 1
                if i >= len(args):
                    raise ParseError("go", "Expected value after 'nodes'")
                try:
                    go_params.nodes = int(args[i])
                except ValueError:
                    raise ParseError(
                        "go", f"Invalid nodes value '{args[i]}', expected integer"
                    ) from None

            elif arg == "movetime":
                i += 1
                if i >= len(args):
                    raise ParseError("go", "Expected value after 'movetime'")
                try:
                    go_params.movetime = int(args[i])
                except ValueError:
                    raise ParseError(
                        "go", f"Invalid movetime value '{args[i]}', expected integer"
                    ) from None

            elif arg == "infinite":
                go_params.infinite = True

            elif arg == "ponder":
                go_params.ponder = True

            else:
                raise ParseError("go", f"Unknown parameter '{arg}'")

            i += 1

        return Go(params=go_params)

    def _parse_stop(self, args: List[str]) -> Stop:
        """Parse 'stop' command (no arguments)."""
        if args:
            raise ParseError("stop", f"Unexpected arguments: {' '.join(args)}")
        return Stop()

    def _parse_quit(self, args: List[str]) -> Quit:
        """Parse 'quit' command (no arguments)."""
        if args:
            raise ParseError("quit", f"Unexpected arguments: {' '.join(args)}")
        return Quit()

    def _parse_status(self, args: List[str]) -> Status:
        """Parse 'status' command (no arguments)."""
        if args:
            raise ParseError("status", f"Unexpected arguments: {' '.join(args)}")
        return Status()

    def _parse_network(self, args: List[str]) -> Network:
        """Parse 'network' command (no arguments)."""
        if args:
            raise ParseError("network", f"Unexpected arguments: {' '.join(args)}")
        return Network()

    def _parse_victory(self, args: List[str]) -> Victory:
        """Parse 'victory' command (no arguments)."""
        if args:
            raise ParseError("victory", f"Unexpected arguments: {' '.join(args)}")
        return Victory()

    def _parse_phase(self, args: List[str]) -> Phase:
        """Parse 'phase [movement|battle]' command."""
        if args:
            phase = args[0].lower()
            if phase not in ("movement", "battle"):
                raise ParseError(
                    "phase", f"Invalid phase '{phase}', expected 'movement' or 'battle'"
                )
            return Phase(phase=phase)  # type: ignore[arg-type]
        return Phase()

    def _parse_retreats(self, args: List[str]) -> Retreats:
        """Parse 'retreats' command (no arguments)."""
        if args:
            raise ParseError("retreats", f"Unexpected arguments: {' '.join(args)}")
        return Retreats()
