"""
FEN (Forsyth-Edwards Notation) for Pykrieg board serialization.

This module implements FEN serialization/deserialization for the board, its
terrain and the turn state.

The parser is strict. A string that is not exactly what the writer would have
produced for some position is rejected with a ``ValueError`` and nothing is
repaired or guessed: every row must cover exactly 25 squares whether or not it
contains terrain notation, every symbol must be known, and the turn state must
be well formed. The writer in turn refuses to serialize a unit standing on a
mountain instead of dropping it from the file.
"""

import re
from typing import TYPE_CHECKING, List, Optional, Tuple

from . import constants

if TYPE_CHECKING:
    from .board import Board
    from .ruleset import RuleSet

# One square of a row, as the parser tokenizes it.
_EMPTY_TERRAIN = {
    'm': constants.TERRAIN_MOUNTAIN,
    'p': constants.TERRAIN_MOUNTAIN_PASS,
    'f': constants.TERRAIN_FORTRESS,
}

# A spreadsheet coordinate as the turn state writes it: "10F" is column 10, row F.
_COORD = r'\d{1,2}[A-Z]'
_MOVE_PAIR = r'\((' + _COORD + r'),(' + _COORD + r')\)'
_MOVEMENT_ACTIONS = re.compile(r'\[(?:' + _MOVE_PAIR + r'(?:,' + _MOVE_PAIR + r')*)?\]')
_RETREAT_LIST = re.compile(r'\[(?:\d+,\d+(?:,\d+,\d+)*)?\]')


def _piece_symbol(piece: object) -> str:
    """Return the FEN letter of a piece, lowercase for South.

    Unit objects and the dict-style pieces of older versions are both accepted.

    Raises:
        ValueError: If the piece carries no unit type.
    """
    if hasattr(piece, 'unit_type'):
        unit_type = getattr(piece, 'unit_type', None)
        owner = getattr(piece, 'owner', None)
    elif isinstance(piece, dict):
        unit_type = piece.get('type')
        owner = piece.get('owner')
    else:
        unit_type = None
        owner = None

    if unit_type is None:
        raise ValueError("Piece has no unit_type attribute")
    symbol = constants.FEN_SYMBOLS[unit_type]
    return symbol.lower() if owner == constants.PLAYER_SOUTH else symbol


def _row_squares(row: int, row_data: str) -> List[str]:
    """Split one FEN row into one token per square.

    Raises:
        ValueError: If a bracket or brace is never closed.
    """
    squares: List[str] = []
    i = 0
    length = len(row_data)
    while i < length:
        char = row_data[i]
        if char in 'Aa' and row_data.startswith('{', i + 1):
            end = row_data.find('}', i + 2)
        elif char == '(':
            end = row_data.find(')', i + 1)
        elif char == '[':
            end = row_data.find(']', i + 1)
        else:
            end = i
        if end < 0:
            raise ValueError(f"Invalid FEN row {row}: unclosed '{char}' at column {len(squares)}")
        squares.append(row_data[i:end + 1])
        i = end + 1
    return squares


def _place_from_symbol(board: 'Board', row: int, col: int, symbol: str) -> None:
    """Create the unit written as ``symbol`` (either case) on a square.

    Raises:
        ValueError: If the symbol is not a unit type.
    """
    unit_type = constants.SYMBOL_TO_UNIT.get(symbol.upper())
    if unit_type is None:
        raise ValueError(f"Invalid piece symbol: {symbol}")
    owner = constants.PLAYER_SOUTH if symbol.islower() else constants.PLAYER_NORTH
    board.create_and_place_unit(row, col, unit_type, owner)


def _coordinate(board: 'Board', text: str, what: str) -> Tuple[int, int]:
    """Parse a spreadsheet coordinate that must lie on the board.

    Raises:
        ValueError: If the text is not a coordinate of this board.
    """
    try:
        row, col = board.spreadsheet_to_tuple(text)
    except ValueError as err:
        raise ValueError(f"Invalid {what}: {text}") from err
    if not board.is_valid_square(row, col):
        raise ValueError(f"Invalid {what}: {text} is not on the board")
    return row, col


class Fen:
    """FEN (Forsyth-Edwards Notation) for Pykrieg board serialization.

    FEN Format (0.2.1 - With Terrain and Turn State):
    <board_data>/<turn>/<phase>/<actions>/<turn_number>/<retreats>

    Where:
    - board_data: Row-by-row representation of the board (20 rows separated by '/')
    - turn: Current player ('N' or 'S')
    - phase: Turn phase ('M' for movement, 'B' for battle)
    - actions: The moves made this turn, the attack target, or 'pass'
    - turn_number: Current turn number (1, 2, 3, ...)
    - retreats: Positions of units that must retreat [row1,col1,row2,col2,...]

    Two shorter forms are accepted: the board alone (20 parts) and the 0.1.0
    form that stops after the actions (23 parts), with turn number 1 and no
    retreats.

    Board Data Format:
    - Each row separated by '/'; every row covers exactly 25 squares
    - Units: 'I' infantry, 'C' cavalry, 'K' cannon, 'R' relay, 'W' swift cannon,
      'X' swift relay; uppercase for North, lowercase for South
    - Empty squares: '_'
    - Empty terrain: 'm' mountain, 'p' mountain pass, 'f' fortress,
      'A' North arsenal, 'a' South arsenal
    - A unit on a pass is bracketed '(I)', in a fortress '[i]', on an arsenal 'A{C}'

    Example FEN:
    _________________________/.../N/M/[]/1/[]

    Limitations:
    The format records the moves of the current turn only in the movement
    phase, and it has no mark for "the attack of this turn was the taking of
    an arsenal". A position saved after such a capture therefore reloads
    without the attack being counted as made. The KFEN format, which keeps the
    move history, does not have this gap.

    A unit that retreated this turn adds no attack power for the rest of the
    turn, and the format has no mark for that either. Such a position is
    refused rather than saved incomplete: save it as KFEN.
    """

    # Use piece symbols from constants
    PIECE_SYMBOLS = constants.FEN_SYMBOLS
    SYMBOL_TO_PIECE = constants.SYMBOL_TO_UNIT

    @staticmethod
    def board_to_fen(board: 'Board', include_turn_state: bool = True) -> str:
        """Convert a board to its FEN string (0.2.1 with terrain).

        Args:
            board: Board object
            include_turn_state: If False, omit turn/phase/actions/turn number and
                retreats (for KFEN embedding)

        Returns:
            FEN string representation

        Raises:
            ValueError: If a unit stands on a mountain, an arsenal has no
                owner, a square has an unknown terrain, or a piece has no unit
                type. Such a board is not serialized; nothing is dropped
                silently.

        Example:
            Empty board: "_________________________/.../N/M/[]/1/[]"
            With terrain: "_____________________(I)______________/.../N/M/[]/1/[]"
        """
        # Build board data section with terrain and units
        rows_fen = []
        for row in range(board.rows):
            row_fen = []
            for col in range(board.cols):
                piece = board.get_unit(row, col)
                terrain = board.get_terrain(row, col)

                if terrain == constants.TERRAIN_MOUNTAIN:
                    # Mountains are impassable: a unit on one is not a position
                    # the engine can reach, so it is refused rather than hidden
                    if piece is not None:
                        raise ValueError(
                            f"Cannot write FEN: unit on the mountain square ({row}, {col})"
                        )
                    row_fen.append('m')
                elif terrain in (constants.TERRAIN_MOUNTAIN_PASS, constants.TERRAIN_FORTRESS):
                    if piece is None:
                        row_fen.append('p' if terrain == constants.TERRAIN_MOUNTAIN_PASS else 'f')
                    else:
                        brackets = '()' if terrain == constants.TERRAIN_MOUNTAIN_PASS else '[]'
                        row_fen.append(f'{brackets[0]}{_piece_symbol(piece)}{brackets[1]}')
                elif terrain == constants.TERRAIN_ARSENAL:
                    # Arsenal terrain: 'A' (North), 'a' (South), 'A{I}' (with unit)
                    owner = board.get_arsenal_owner(row, col)
                    if owner not in (constants.PLAYER_NORTH, constants.PLAYER_SOUTH):
                        raise ValueError(
                            f"Cannot write FEN: arsenal at ({row}, {col}) has no owner"
                        )
                    letter = 'A' if owner == constants.PLAYER_NORTH else 'a'
                    if piece is None:
                        row_fen.append(letter)
                    else:
                        row_fen.append(f'{letter}{{{_piece_symbol(piece)}}}')
                elif terrain is None:
                    row_fen.append('_' if piece is None else _piece_symbol(piece))
                else:
                    raise ValueError(
                        f"Cannot write FEN: unknown terrain {terrain!r} on ({row}, {col})"
                    )
            rows_fen.append(''.join(row_fen))

        board_data = '/'.join(rows_fen)

        # If not including turn state (for KFEN embedding), return just board data
        if not include_turn_state:
            return board_data

        # Build turn info
        turn_char = 'N' if board.turn == constants.PLAYER_NORTH else 'S'
        phase = board.current_phase
        turn_number = str(board.turn_number)

        # Build actions based on current phase
        if phase == constants.PHASE_MOVEMENT:
            # Movement phase: [(from,to),(from,to),...] from _moves_made
            moves = [
                (board.tuple_to_spreadsheet(from_row, from_col),
                 board.tuple_to_spreadsheet(to_row, to_col))
                for from_row, from_col, to_row, to_col in board._moves_made
            ]
            actions_str = '[' + ','.join(f'({frm},{to})' for frm, to in moves) + ']'
        elif phase == constants.PHASE_BATTLE:
            # Battle phase: <target> or 'pass'
            attack_target = board.get_attack_target()
            if attack_target is not None:
                actions_str = board.tuple_to_spreadsheet(attack_target[0], attack_target[1])
            else:
                actions_str = 'pass'
        else:
            raise ValueError(f"Cannot write FEN: unknown phase {phase!r}")

        # Build retreats list: [row1,col1,row2,col2,...]
        # A unit of the side to move that still owes its retreat is in the
        # file too, not only the units waiting for their own turn.
        retreat_list: List[str] = []
        for row, col in board.get_retreats_owed():
            retreat_list.extend([str(row), str(col)])
        retreats_str = f"[{','.join(retreat_list)}]"

        # A unit that retreated this turn adds no attack power for the rest
        # of the turn, and the format has no mark for it: a retreat move is
        # written like any move, and a unit that stays in place made no move
        # at all. Loaded, the unit would add attack power again this turn.
        retreated = board.get_units_retreated_this_turn()
        if retreated:
            row, col = retreated[0]
            raise ValueError(
                f"Cannot write FEN: the unit at ({row}, {col}) retreated this turn "
                "and adds no attack power, which the FEN format cannot record; "
                "save the game as KFEN"
            )

        return f"{board_data}/{turn_char}/{phase}/{actions_str}/{turn_number}/{retreats_str}"

    @staticmethod
    def fen_to_board(fen_string: str, ruleset: Optional['RuleSet'] = None) -> 'Board':
        """Convert a FEN string to a board (0.2.1 with terrain).

        The parser is strict: anything it does not understand, or that does
        not fit this board, raises ``ValueError``. It never repairs the input.

        Accepted forms:
        - 25 parts: board, turn, phase, actions, turn number, retreats
        - 23 parts: the 0.1.0 form without turn number and retreats
        - 20 parts: the board alone, North to move, turn 1

        After the squares and the turn state are loaded, the pending retreats
        of the side to move are settled exactly as at the start of a turn: a
        dislodged unit with a square to go to must retreat before its side
        does anything else.

        Args:
            fen_string: FEN string
            ruleset: The rule options the position is played under. None means
                the defaults.

        Returns:
            Board object

        Raises:
            TypeError: If the input is not a string
            ValueError: If the FEN is malformed, has a row that does not cover
                exactly 25 squares, names an unknown symbol or coordinate,
                lists a move that does not end on a unit of the side to move,
                or has an ill-formed turn state

        Example:
            "_________________________/.../N/M/[]/1/[]" -> Board
            "_____________________(I)______________/.../N/M/[]/1/[]" -> Board with terrain
            "_________________________/.../..." -> Board (20 parts, board data only)
        """
        if not isinstance(fen_string, str):
            raise TypeError(f"FEN must be string, got {type(fen_string)}")

        # Remove newlines to handle user formatting, but NOT other whitespace
        # (test_fen_whitespace_handling expects leading/trailing spaces to fail)
        fen_string = fen_string.replace('\n', '')

        # Also remove whitespace that appears after "/" characters
        # This handles KFEN files with formatted FEN strings (e.g., newlines + indentation)
        # Format like: "row1/\n        row2/" becomes "row1/row2/"
        fen_string = re.sub(r'/\s+', '/', fen_string)

        # Fail on leading/trailing whitespace (for test compatibility)
        if fen_string != fen_string.strip():
            raise ValueError("Invalid FEN: has leading/trailing whitespace")

        parts = fen_string.split('/')
        if len(parts) not in (20, 23, 25):
            raise ValueError(f"Invalid FEN: expected 20, 23, or 25 parts, got {len(parts)}")

        from .board import Board
        board = Board(ruleset=ruleset)

        # The turn state is read first, so that a malformed header is reported
        # whatever the squares look like.
        if len(parts) == 20:
            turn_char, phase, actions, turn_number, retreats_str = 'N', 'M', '[]', '1', '[]'
        else:
            turn_char, phase, actions = parts[20], parts[21], parts[22]
            if len(parts) == 23:
                turn_number, retreats_str = '1', '[]'
            else:
                turn_number, retreats_str = parts[23], parts[24]

        if turn_char not in ('N', 'S'):
            raise ValueError(f"Invalid turn character: {turn_char}")
        if phase not in (constants.PHASE_MOVEMENT, constants.PHASE_BATTLE):
            raise ValueError(f"Invalid phase: {phase}")
        if not re.fullmatch(r'\d+', turn_number) or int(turn_number) < 1:
            raise ValueError(f"Invalid turn number: {turn_number}")
        if not _RETREAT_LIST.fullmatch(retreats_str):
            raise ValueError(f"Invalid retreats format: {retreats_str}")

        board._turn = constants.PLAYER_NORTH if turn_char == 'N' else constants.PLAYER_SOUTH
        board._current_phase = phase
        board._turn_number = int(turn_number)

        # Parse the 20 rows
        for row, row_data in enumerate(parts[:20]):
            squares = _row_squares(row, row_data)
            if len(squares) != board.cols:
                raise ValueError(
                    f"Invalid FEN row {row}: expected {board.cols} squares, got {len(squares)}"
                )
            for col, token in enumerate(squares):
                if len(token) == 1:
                    if token == '_':
                        board.clear_square(row, col)
                    elif token in _EMPTY_TERRAIN:
                        board.clear_square(row, col)
                        board.set_terrain(row, col, _EMPTY_TERRAIN[token])
                    elif token in ('A', 'a'):
                        board.clear_square(row, col)
                        board.set_arsenal(row, col, _arsenal_owner(token))
                    else:
                        _place_from_symbol(board, row, col, token)
                    continue

                kind, inner, closing = token[0], token[1:-1], token[-1]
                if kind in ('(', '[') and not (len(inner) == 1 and closing in (')', ']')):
                    raise ValueError(f"Invalid FEN row {row}: malformed square '{token}'")
                if kind in 'Aa' and not (len(inner) == 2 and inner[0] == '{' and closing == '}'):
                    raise ValueError(f"Invalid FEN row {row}: malformed square '{token}'")

                if kind == '(':
                    _place_from_symbol(board, row, col, inner)
                    board.set_terrain(row, col, constants.TERRAIN_MOUNTAIN_PASS)
                elif kind == '[':
                    _place_from_symbol(board, row, col, inner)
                    board.set_terrain(row, col, constants.TERRAIN_FORTRESS)
                else:
                    board.clear_square(row, col)
                    board.set_arsenal(row, col, _arsenal_owner(kind))
                    _place_from_symbol(board, row, col, inner[1:])

        # Parse actions
        if phase == constants.PHASE_MOVEMENT:
            # Movement phase: [(from,to),(from,to),...]
            if not _MOVEMENT_ACTIONS.fullmatch(actions):
                raise ValueError(f"Invalid movement actions format: {actions}")
            pairs = re.findall(_MOVE_PAIR, actions)
            if len(pairs) > constants.MAX_MOVES_PER_TURN:
                raise ValueError(
                    f"Invalid FEN: {len(pairs)} moves listed, at most "
                    f"{constants.MAX_MOVES_PER_TURN} are allowed in a turn"
                )
            for frm, to in pairs:
                from_pos = _coordinate(board, frm, "move origin")
                to_pos = _coordinate(board, to, "move destination")
                if from_pos == to_pos:
                    raise ValueError(f"Invalid move format: ({frm},{to}) goes nowhere")
                moved = board.get_unit(*to_pos)
                if getattr(moved, 'owner', None) != board.turn:
                    raise ValueError(
                        f"Invalid move format: no unit of the side to move on {to}"
                    )
                board._moved_units.add(from_pos)
                board._moved_unit_ids.add(id(moved))
                board._moves_made.append((from_pos[0], from_pos[1], to_pos[0], to_pos[1]))
        else:
            # Battle phase: <target> or 'pass'
            if actions == 'pass':
                # Pass recorded in FEN - track via attack state
                board._attacks_this_turn = 1
                board._attack_target = None  # Pass = no target
            else:
                target = _coordinate(board, actions, "attack target")
                board._attacks_this_turn = 1
                board._attack_target = target

        # Parse retreats: [row1,col1,row2,col2,...]
        if retreats_str != '[]':
            numbers = [int(text) for text in retreats_str[1:-1].split(',')]
            for index in range(0, len(numbers), 2):
                row, col = numbers[index], numbers[index + 1]
                if not board.is_valid_square(row, col):
                    raise ValueError(f"Invalid retreat position: ({row}, {col})")
                board.add_pending_retreat(row, col)

        # A dislodged unit of the side to move retreats before anything else.
        # A unit with nowhere to retreat to would have been destroyed at the
        # start of the turn, so a file that still shows one is not a position
        # play can reach: it is refused rather than quietly changed.
        destroyed = board.resolve_retreats()
        if destroyed:
            row, col = destroyed[0][0], destroyed[0][1]
            raise ValueError(
                f"Invalid retreat position: the unit at ({row}, {col}) has no square to retreat to"
            )

        # Network recalculation is now lazy - networks will be calculated on-demand
        # when needed via _ensure_network_calculated()
        return board


def _arsenal_owner(token: str) -> str:
    """Return the owner written by an arsenal letter ('A' North, 'a' South)."""
    return constants.PLAYER_NORTH if token == 'A' else constants.PLAYER_SOUTH
