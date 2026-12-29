"""The Board — the 20x25 field with territories, terrain, units, and the network.
Owns coordinate checks, placement, move and attack validation, turn state, and the undo hooks.
Rule modules read it; the console, the protocol, and the saves serialize it.
"""

import warnings
from typing import TYPE_CHECKING, Any, Callable, Dict, List, Optional, Set, Tuple, cast

from . import constants
from .fen import board_to_fen, fen_to_board
from .moves import LegalMoveGenerator, Move
from .pieces import Unit
from .ruleset import RuleSet
from .squares import (
    SQUARES,
    IntoSquare,
    Square,
    coerce_square,
    square,
    square_col,
    square_mirror,
    square_row,
)
from .validation import (
    IllegalActionError,
    RejectionReason,
    Status,
    describe_rejection,
)

if TYPE_CHECKING:
    from .victory import Outcome


_IMMUTABLE = frozenset({str, int, float, bool, type(None), tuple})
"""The builtin kinds a copy shares as they are."""


def _cloned(value: Any) -> Any:
    """Return a copy's own container for a nested value; an immutable value is shared.

    Units and moves are immutable by contract and shared too. Anything else is
    deep-copied, so a frontend's own object in the metadata still arrives whole.
    """
    kind = type(value)
    if kind in _IMMUTABLE or isinstance(value, (Unit, Move)):
        return value
    if kind is list:
        return [_cloned(item) for item in value]
    if kind is set:
        return {_cloned(item) for item in value}
    if kind is dict:
        return {key: _cloned(item) for key, item in value.items()}
    import copy
    return copy.deepcopy(value)


def _square_pair(move: Move) -> Tuple[Square, Square]:
    """Return the from and to squares of a Move in a square form; an order names none."""
    if move.from_square is None or move.to_square is None:
        raise IllegalActionError(
            move.kind, RejectionReason.ILLEGAL_MOVE, message=f"{move!r} names no square"
        )
    return move.from_square, move.to_square


def _is_relay_type(unit_type: Optional[str]) -> bool:
    """Check whether a unit type is a communications unit."""
    return unit_type in (constants.UNIT_RELAY, constants.UNIT_SWIFT_RELAY)


class Board:
    """Represents 20x25 game board with territory divisions.

    The board has:
    - 20 rows (0-19)
    - 25 columns (0-24)
    - Total 500 squares
    - Territory division at row 10 (North: 0-9, South: 10-19)
    """

    TERRITORY_BOUNDARY = constants.TERRITORY_BOUNDARY  # Row 10 is the boundary

    def __init__(self, enable_adjacency_relay_propagation: Optional[bool] = None,
                 ruleset: Optional[RuleSet] = None) -> None:
        """Initialize empty board with territory boundaries.

        Args:
            enable_adjacency_relay_propagation: Overrides the
                ``adjacency_relay_propagation`` rule option. When True, relays
                activated by proximity to an online unit propagate their LOC
                rays. When False, relays only propagate via arsenal rays and
                other relay rays (the classic reading, which is the default).
                Leave as None to take the value from ``ruleset``.
            ruleset: The set of rule options (see
                :class:`~pykrieg.ruleset.RuleSet`). None means every option at
                its default.

        Raises:
            ValueError: If ``ruleset`` is not a :class:`RuleSet`.
            TypeError: If ``enable_adjacency_relay_propagation`` is not a bool
                or None.

        Note:
            Before 0.4.0 the first argument was positional and defaulted to
                True. Passing it positionally keeps working; the default now
                comes from the rule set, where the optional relay rule is off.
        """
        from .undo_redo import UndoRedoManager

        if ruleset is None:
            ruleset = RuleSet()
        elif not isinstance(ruleset, RuleSet):
            raise ValueError(
                f"ruleset must be a RuleSet, got {type(ruleset).__name__}"
            )
        if enable_adjacency_relay_propagation is not None:
            if not isinstance(enable_adjacency_relay_propagation, bool):
                raise TypeError(
                    "enable_adjacency_relay_propagation must be True, False or None, "
                    f"got {type(enable_adjacency_relay_propagation).__name__}"
                )
            ruleset = ruleset.with_changes(
                adjacency_relay_propagation=enable_adjacency_relay_propagation
            )
        self._ruleset: RuleSet = ruleset

        self._rows = constants.BOARD_ROWS
        self._cols = constants.BOARD_COLS
        self._undo_redo_manager = UndoRedoManager()  # Undo/redo support, unlimited by default
        # The moves pushed through push(), oldest first (the python-chess stack)
        self._move_stack: List[Move] = []
        # The sequence number of each pushed move's own undo record, beside the stack
        self._move_seqs: List[int] = []
        # The side to move's moves, generated once per position and kept under its
        # Zobrist key: (key, moves) for the legal and the pseudo-legal list
        self._legal_moves: Optional[Tuple[int, List[Move]]] = None
        self._pseudo_moves: Optional[Tuple[int, List[Move]]] = None
        # Use Any to handle both None and Unit objects due to circular imports
        self._board: List[List[Any]] = [[None for _ in range(self._cols)]
                                        for _ in range(self._rows)]
        self._turn = constants.PLAYER_NORTH  # Starting player
        self._turn_number = 1  # Track turn number
        self._current_phase = constants.PHASE_MOVEMENT  # Track current phase
        # Track pending retreats (persisted in FEN)
        self._pending_retreats: List[Tuple[int, int]] = []

        # New for 0.1.5: Retreat enforcement
        self._units_must_retreat: Set[Tuple[int, int]] = set()  # Units forced to retreat this turn

        # New for 0.1.4: Per-turn tracking
        self._moved_units: Set[Tuple[int, int]] = set()  # Positions units moved FROM this turn
        self._moved_unit_ids: Set[int] = set()  # IDs of units that moved this turn
        # Complete moves: [(from_row, from_col, to_row, to_col), ...]
        self._moves_made: List[Tuple[int, int, int, int]] = []
        self._attacks_this_turn: int = 0  # Attacks made this turn
        self._attack_target: Optional[Tuple[int, int]] = None  # Target square attacked this turn
        # Units that retreated earlier in this turn: they add no attack (rule 3)
        self._retreated_unit_ids: Set[int] = set()

        # New for 0.2.0: Lines of Communication (LOC) network tracking
        self._terrain: List[List[Optional[str]]] = [[None for _ in range(self._cols)]
                                                     for _ in range(self._rows)]
        self._active_north: Set[Tuple[int, int]] = set()  # Active units for North
        self._active_south: Set[Tuple[int, int]] = set()  # Active units for South
        # New for 0.2.1: Arsenals are terrain, not units
        self._arsenal_owners: Dict[Tuple[int, int], str] = {}  # Maps (row, col) -> player
        self._relay_online_status: Dict[Tuple[int, int], bool] = {}  # Track relay online status
        self._proximity_checked: Set[
            Tuple[int, int]
        ] = set()  # Relays that have already cast their rays this cycle
        self._adjacency_checked: Set[Tuple[int, int]] = set()  # Neighbours examined
        self._network_coverage_north: Set[
            Tuple[int, int]
        ] = set()  # All squares covered by North's network (rays + proximity)
        self._network_coverage_south: Set[
            Tuple[int, int]
        ] = set()  # All squares covered by South's network (rays + proximity)
        self._ray_coverage_north: Set[
            Tuple[int, int]
        ] = set()  # Squares covered by North's arsenal/relay rays only (for display)
        self._ray_coverage_south: Set[
            Tuple[int, int]
        ] = set()  # Squares covered by South's arsenal/relay rays only (for display)
        self._network_calculated: bool = False  # Flag if calculate_network() was called
        self._network_dirty: bool = True  # Flag for lazy recalculation - network needs update

        # Arsenals removed from the board so far, with their former owner.
        # The arsenal victory is judged from this, so it works whether or not
        # the network system has ever been enabled.
        self._destroyed_arsenal_owners: Dict[Tuple[int, int], str] = {}
        # Units destroyed at the last turn boundary for want of a retreat square
        self._last_retreat_captures: List[Tuple[int, int, object, str]] = []

        # New for 0.2.2: Game state tracking
        self._game_state: str = "ONGOING"  # Track game state
        self._victory_result: Optional[Dict[str, object]] = None  # Store victory details

        # KFEN metadata storage
        self._kfen_metadata: Optional[Dict[str, object]] = None

    @property
    def rows(self) -> int:
        """Return number of rows."""
        return self._rows

    @property
    def cols(self) -> int:
        """Return number of columns."""
        return self._cols

    # Rule options

    @property
    def ruleset(self) -> RuleSet:
        """Return the rule options in force (see :mod:`pykrieg.ruleset`)."""
        return self._ruleset

    def set_rule(self, name: str, value: bool) -> None:
        """Change one rule option, keeping every other option as it is.

        The lines of communication are recalculated the next time they are
        needed, so options that change them take effect at once.

        Args:
            name: An option name from :meth:`RuleSet.option_names()
            value: True or False

        Raises:
            ValueError: If the name is unknown or the value is not a bool.

        Example:
            >>> board = Board()
            >>> board.set_rule("adjacency_relay_propagation", True)
            >>> board._get_adjacency_relay_propagation()
            True
        """
        self._ruleset = self._ruleset.with_changes(**{name: value})
        self._network_dirty = True

    # KFEN metadata methods

    def get_kfen_metadata(self) -> Optional[Dict[str, object]]:
        """Get KFEN metadata for this board.

        Returns:
            Dictionary with KFEN metadata or None if not set

        Note:
            This is used when saving games to include metadata like
            game name, player names, event, etc.
        """
        return self._kfen_metadata

    def set_kfen_metadata(self, metadata: Dict[str, object]) -> None:
        """Set KFEN metadata for this board.

        Args:
            metadata: Dictionary with KFEN metadata fields

        Example:
            >>> board = Board()
            >>> board.set_kfen_metadata({
            ...     "game_name": "Tournament Final",
            ...     "players": {"north": "Alice", "south": "Bob"},
            ...     "event": "World Championship 2026"
            ... })
        """
        self._kfen_metadata = metadata

    @property
    def turn(self) -> str:
        """Return current player."""
        return self._turn

    def _turn_side(self) -> str:
        """Return current turn side (NORTH/SOUTH)."""
        return self._turn

    @property
    def territory_boundary(self) -> int:
        """Return row number that separates territories."""
        return self.TERRITORY_BOUNDARY

    def is_valid_square(self, row: int, col: int) -> bool:
        """Check if coordinates are within board bounds."""
        return (0 <= row < self._rows) and (0 <= col < self._cols)

    def clear_square(self, row: int, col: int) -> None:
        """Remove piece from square."""
        if not self.is_valid_square(row, col):
            raise ValueError(f"Invalid coordinates: ({row}, {col})")
        self._board[row][col] = None
        self._network_dirty = True  # Mark network as needing recalculation

    # Unit placement methods

    def place_unit(self, row: IntoSquare, col: Optional[object] = None,
                   unit: Optional[object] = None) -> None:
        """Place a unit — place_unit(square, unit) or place_unit(row, col, unit).

        Args:
            row: The square (any accepted form), or the row coordinate (0-19)
            col: The unit, in the square form; the column coordinate (0-24) in the row form
            unit: The unit, in the row form

        Raises:
            ValueError: If coordinates are invalid
            TypeError: If the argument forms are mixed
        """
        if unit is None:
            if col is None:
                raise TypeError('place_unit takes (square, unit) or (row, col, unit)')
            square_value = coerce_square(row)
            self._place_unit_at(square_row(square_value), square_col(square_value), col)
            return
        if not isinstance(row, int) or not isinstance(col, int):
            raise TypeError('place_unit takes (square, unit) or (row, col, unit)')
        self._place_unit_at(row, col, unit)

    def _place_unit_at(self, row: int, col: int, unit: object) -> None:
        """Set the board cell once the public forms have resolved their coordinates."""
        if not self.is_valid_square(row, col):
            raise ValueError(f"Invalid coordinates: ({row}, {col})")
        self._board[row][col] = unit
        self._network_dirty = True  # Mark network as needing recalculation

    def create_and_place_unit(self, row: int, col: int,
                             unit_type: str, owner: str) -> object:
        """Create and place a unit on board in one step.

        Args:
            row: Row coordinate (0-19)
            col: Column coordinate (0-24)
            unit_type: Unit type string
            owner: 'NORTH' or 'SOUTH'

        Returns:
            The created Unit object

        Raises:
            ValueError: If coordinates, unit_type, or owner are invalid
        """
        from .pieces import create_piece
        unit = create_piece(unit_type, owner)
        self._place_unit_at(row, col, unit)
        return unit

    # Unit query methods

    def _get_unit(self, row: int, col: int) -> Optional[object]:
        """Get Unit object at given coordinates.

        Args:
            row: Row coordinate (0-19)
            col: Column coordinate (0-24)

        Returns:
            Unit object or None if square is empty

        Raises:
            ValueError: If coordinates are invalid
        """
        if not self.is_valid_square(row, col):
            raise ValueError(f"Invalid coordinates: ({row}, {col})")
        return self._board[row][col]  # type: ignore[no-any-return]

    def _get_unit_type(self, row: int, col: int) -> Optional[str]:
        """Get unit type string at given coordinates.

        Returns unit type string or None if square is empty.
        """
        unit = self._get_unit(row, col)
        if unit is None:
            return None
        # Use getattr to avoid circular imports with Unit type
        return getattr(unit, 'unit_type', None)

    def _get_unit_owner(self, row: int, col: int) -> Optional[str]:
        """Get unit owner at given coordinates.

        Returns 'NORTH', 'SOUTH', or None if square is empty.
        """
        unit = self._get_unit(row, col)
        if unit is None:
            return None
        # Use getattr to avoid circular imports with Unit type
        return getattr(unit, 'owner', None)

    def count_units(self, unit_type: Optional[str] = None,
                   owner: Optional[str] = None) -> int:
        """Count units on the board with optional filters.

        Args:
            unit_type: Unit type to count, or None for all types
            owner: Owner to count, or None for all owners

        Returns:
            Number of matching units
        """
        count = 0
        for row in range(self._rows):
            for col in range(self._cols):
                unit = self._board[row][col]
                if unit:
                    if unit_type is None or unit.unit_type == unit_type:
                        if owner is None or unit.owner == owner:
                            count += 1
        return count

    def _get_units_by_type(self, unit_type: str) -> List[Tuple[int, int]]:
        """Get all coordinates containing a specific unit type.

        Args:
            unit_type: Unit type string

        Returns:
            List of (row, col) tuples containing unit type
        """
        units: List[Tuple[int, int]] = []
        for row in range(self._rows):
            for col in range(self._cols):
                unit = self._board[row][col]
                if unit and unit.unit_type == unit_type:
                    units.append((row, col))
        return units

    def _get_units_by_owner(self, owner: str) -> List[Tuple[int, int]]:
        """Get all coordinates containing units owned by a player.

        Args:
            owner: 'NORTH' or 'SOUTH'

        Returns:
            List of (row, col) tuples containing player's units
        """
        units: List[Tuple[int, int]] = []
        for row in range(self._rows):
            for col in range(self._cols):
                unit = self._board[row][col]
                if unit and unit.owner == owner:
                    units.append((row, col))
        return units

    def _get_all_units(self) -> Dict[Tuple[int, int], object]:
        """Get all units on the board.

        Returns:
            Dictionary mapping (row, col) tuples to Unit objects
        """
        units: Dict[Tuple[int, int], object] = {}
        for row in range(self._rows):
            for col in range(self._cols):
                unit = self._board[row][col]
                if unit:
                    units[(row, col)] = unit
        return units

    # Validation methods

    def is_valid_unit_type(self, unit_type: str) -> bool:
        """Check if unit type is valid.

        Returns True if unit_type is in ALL_UNIT_TYPES.
        """
        return unit_type in constants.ALL_UNIT_TYPES

    def is_valid_owner(self, owner: str) -> bool:
        """Check if owner is valid.

        Returns True if owner is NORTH or SOUTH.
        """
        return owner in (constants.PLAYER_NORTH, constants.PLAYER_SOUTH)

    def get_territory(self, row: int, col: int) -> str:
        """Determine which territory a square belongs to.

        Returns:
            'NORTH' if row < TERRITORY_BOUNDARY
            'SOUTH' if row >= TERRITORY_BOUNDARY
        """
        if not self.is_valid_square(row, col):
            raise ValueError(f"Invalid coordinates: ({row}, {col})")

        return constants.PLAYER_NORTH if row < self.TERRITORY_BOUNDARY else constants.PLAYER_SOUTH

    def is_north_territory(self, row: int, col: int) -> bool:
        """Check if square is in North territory."""
        return self.get_territory(row, col) == constants.PLAYER_NORTH

    def is_south_territory(self, row: int, col: int) -> bool:
        """Check if square is in South territory."""
        return self.get_territory(row, col) == constants.PLAYER_SOUTH

    def get_territory_squares(self, territory: str) -> List[Tuple[int, int]]:
        """Get all squares belonging to a territory.

        Args:
            territory: 'NORTH' or 'SOUTH'

        Returns:
            List of (row, col) tuples
        """
        if territory not in [constants.PLAYER_NORTH, constants.PLAYER_SOUTH]:
            raise ValueError(f"Invalid territory: {territory}")

        squares = []
        for row in range(self._rows):
            for col in range(self._cols):
                if self.get_territory(row, col) == territory:
                    squares.append((row, col))
        return squares

    @staticmethod
    def _spreadsheet_to_tuple(coord: str) -> Tuple[int, int]:
        """Convert spreadsheet-style coordinate to internal (row, col) tuple.

        Args:
            coord: String in spreadsheet format (e.g., "1A", "10AA", "25Y")

        Returns:
            Tuple (row, col) where:
            - row: 0-based from top
            - col: 0-based from left

        Note: Coordinate origin is top-left (1A = top-left corner)
              Format: NUMBERS (column) + LETTERS (row)
              Debord's original convention: columns as numbers, rows as letters

        Example:
            "1A" -> (0, 0)      (top-left corner)
            "25T" -> (19, 24)   (bottom-right on 25-col board)
            "10AA" -> (26, 9)    (27th column, 10th row)
            "27A" -> (0, 26)     (top row, 28th column)
        """
        if not isinstance(coord, str):
            raise TypeError(f"Coord must be string, got {type(coord)}")

        # Check for empty or whitespace-only string
        if not coord or coord.isspace():
            raise ValueError(f"Invalid coord format: {coord}")

        # Check for spaces in string
        if ' ' in coord:
            raise ValueError(f"Invalid coord format: {coord}")

        # Separate numbers (column) and letters (row) - NUMBERS FIRST
        i = 0
        while i < len(coord) and coord[i].isdigit():
            i += 1

        col_number = coord[:i]
        row_letters = coord[i:]

        if not col_number or not row_letters:
            raise ValueError(f"Invalid coord format: {coord}")

        # Parse column (direct conversion from number)
        col_index = int(col_number) - 1  # Convert 1-based to 0-based

        # Validate column index (must be >= 0 after conversion)
        if col_index < 0:
            raise ValueError(f"Invalid coord format: {coord} (column must be >= 1)")

        # Parse row (A=0, Z=25, AA=26, AZ=51, BA=52, etc.)
        row_index = 0
        for char in row_letters:
            row_index = row_index * 26 + (ord(char.upper()) - ord('A') + 1)
        row_index -= 1  # Convert to 0-based

        return (row_index, col_index)

    @staticmethod
    def _tuple_to_spreadsheet(row: int, col: int) -> str:
        """Convert internal (row, col) tuple to spreadsheet-style coordinate.

        Args:
            row: Row number (0-19, 0-based from top)
            col: Column number (0-24, 0-based from left)

        Returns:
            String in spreadsheet format (e.g., "1A", "10AA", "25Y")

        Note: Coordinate origin is top-left (1A = top-left corner)
              Format: NUMBERS (column) + LETTERS (row)
              Debord's original convention: columns as numbers, rows as letters

        Example:
            (0, 0) -> "1A"      (top-left corner)
            (19, 24) -> "25T"   (bottom-right on 25-col board)
            (9, 26) -> "27J"    (10th row, 27th column)
            (0, 27) -> "28A"     (top row, 28th column)
        """
        if not isinstance(row, int) or not isinstance(col, int):
            raise TypeError("Row and col must be integers")

        # Format column (direct number conversion)
        col_number = col + 1  # Convert to 1-based

        # Format row (0=A, 1=B, 19=T, 20=U, etc.)
        row_index = row + 1  # Convert to 1-based
        row_letters: List[str] = []
        while row_index > 0:
            row_index -= 1
            row_letters.insert(0, chr(ord('A') + row_index % 26))
            row_index //= 26

        return f"{col_number}{''.join(row_letters)}"

    @staticmethod
    def tuple_to_index(row: int, col: int, board_cols: int = 25) -> int:
        """Convert row, col to square index (row-major order).

        Args:
            row: Row number (0-19)
            col: Column number (0-24)
            board_cols: Number of columns (default 25)

        Returns:
            Integer index (0-499)

        Example:
            (0, 0) -> 0
            (0, 1) -> 1
            (1, 0) -> 25
        """
        if row < 0 or col < 0:
            raise ValueError(f"Invalid coordinates: ({row}, {col})")

        return row * board_cols + col

    @staticmethod
    def index_to_tuple(index: int, board_cols: int = 25, board_rows: int = 20) -> Tuple[int, int]:
        """Convert square index to row, col tuple.

        Args:
            index: Integer index (0-499)
            board_cols: Number of columns (default 25)
            board_rows: Number of rows (default 20)

        Returns:
            Tuple (row, col)

        Example:
            0 -> (0, 0)
            1 -> (0, 1)
            25 -> (1, 0)
        """
        if not isinstance(index, int):
            raise TypeError(f"Index must be integer, got {type(index)}")

        max_index = board_cols * board_rows - 1
        if not (0 <= index <= max_index):
            raise ValueError(f"Invalid index: {index} (max: {max_index})")

        row = index // board_cols
        col = index % board_cols
        return (row, col)

    # Movement convenience methods

    def _get_legal_moves(self, row: int, col: int) -> List[Tuple[int, int]]:
        """Get all legal moves for unit at given position.

        Convenience method that wraps movement.generate_moves.

        Args:
            row: Row of unit (0-19)
            col: Column of unit (0-24)

        Returns:
            List of (to_row, to_col) tuples

        Raises:
            ValueError: If no unit at position
        """
        from .movement import generate_moves
        return generate_moves(self, row, col)

    def _is_legal_move(self, from_row: int, from_col: int,
                      to_row: int, to_col: int) -> bool:
        """Check if a move is legal.

        Convenience method that wraps movement.is_valid_move.

        Args:
            from_row: Source row (0-19)
            from_col: Source column (0-24)
            to_row: Target row (0-19)
            to_col: Target column (0-24)

        Returns:
            True if move is legal, False otherwise
        """
        from .movement import is_valid_move
        unit = self._get_unit(from_row, from_col)
        if unit is None:
            return False
        player = getattr(unit, 'owner', None)
        if player is None:
            return False
        return is_valid_move(self, from_row, from_col, to_row, to_col, player)

    def _make_move(self, from_row: int, from_col: int,
                  to_row: int, to_col: int) -> object:
        """Make a move on the board.

        Convenience method that wraps movement.execute_move.

        Args:
            from_row: Source row (0-19)
            from_col: Source column (0-24)
            to_row: Target row (0-19)
            to_col: Target column (0-24)

        Returns:
            The Unit object that was moved

        Raises:
            ValueError: If move is invalid
        """
        from .movement import execute_move
        return execute_move(self, from_row, from_col, to_row, to_col)

    # Combat convenience methods

    def _calculate_combat(self, target_row: int, target_col: int,
                        attacker: str, defender: str) -> Dict[str, object]:
        """Calculate complete combat scenario.

        Convenience method that wraps combat.calculate_combat.

        Args:
            target_row: Target row (0-19)
            target_col: Target column (0-24)
            attacker: 'NORTH' or 'SOUTH'
            defender: 'NORTH' or 'SOUTH'

        Returns:
            Dictionary with combat results
        """
        from .combat import calculate_combat
        return calculate_combat(self, target_row, target_col, attacker, defender)

    def _execute_capture(self, target_row: int, target_col: int) -> object:
        """Execute a capture (remove target unit from board).

        Convenience method that wraps combat.execute_capture.

        Args:
            target_row: Target row (0-19)
            target_col: Target column (0-24)

        Returns:
            The captured Unit object
        """
        from .combat import execute_capture
        return execute_capture(self, target_row, target_col)

    # Retreat tracking methods

    def _add_pending_retreat(self, row: int, col: int) -> None:
        """Add unit to pending retreats.

        This is called when combat resolves to RETREAT outcome.
        The actual retreat execution happens at the start of the defender's
        next turn (enforced by turn management in 0.1.4).

        A saved game carries the pending retreats and the units that must
        retreat (``get_retreats_owed``), so the obligation survives loading.
        They are resolved each turn by turn management system.

        Args:
            row: Row of unit that must retreat
            col: Column of unit that must retreat

        Raises:
            ValueError: If no unit at position
        """
        if not self.is_valid_square(row, col):
            raise ValueError(f"Invalid coordinates: ({row}, {col})")

        unit = self._get_unit(row, col)
        if unit is None:
            raise ValueError(f"No unit at ({row}, {col}) to mark for retreat")

        # Check if already in retreat list to avoid duplicates
        if (row, col) not in self._pending_retreats:
            self._pending_retreats.append((row, col))

    def _get_pending_retreats(self) -> List[Tuple[int, int]]:
        """Get all pending retreats.

        These are the units dislodged by an attack that are still waiting for
        their own side's turn. When that turn begins they stop being pending
        and are units that must retreat first instead (see
        ``get_units_must_retreat``).

        Returns:
            List of (row, col) tuples for units that must retreat
        """
        return list(self._pending_retreats)

    def _get_retreats_owed(self) -> List[Tuple[int, int]]:
        """Get every retreat still owed, whichever list holds it.

        A dislodged unit waits for its own turn on the pending list; once that
        turn has begun it is among the units that must retreat first. A saved
        game has to carry both, or the side to move would load without the
        retreat it owes.

        Returns:
            List of (row, col) tuples: the pending retreats, then the units
            that must retreat this turn
        """
        pending = list(self._pending_retreats)
        owed = set(self._units_must_retreat) - set(pending)
        return pending + sorted(owed)

    def _clear_pending_retreats(self) -> None:
        """Clear all pending retreats after resolution.

        This should be called after all retreats have been processed
        at the start of a turn.
        """
        self._pending_retreats.clear()

    def _has_pending_retreat(self, row: int, col: int) -> bool:
        """Check if unit at position must retreat.

        Args:
            row: Row of unit to check
            col: Column of unit to check

        Returns:
            True if unit at (row, col) must retreat, False otherwise
        """
        return (row, col) in self._pending_retreats

    # Retreat enforcement methods for 0.1.5

    def _get_units_must_retreat(self) -> List[Tuple[int, int]]:
        """Get all units that must retreat this turn.

        Returns:
            List of (row, col) tuples for units that must retreat
            before making other moves
        """
        return list(self._units_must_retreat)

    def _is_unit_in_retreat(self, row: int, col: int) -> bool:
        """Check if unit is currently in retreat mode.

        Args:
            row: Row of unit to check
            col: Column of unit to check

        Returns:
            True if unit at (row, col) is in retreat mode, False otherwise
        """
        return (row, col) in self._units_must_retreat

    def _get_valid_retreat_positions(self, row: int, col: int) -> List[Tuple[int, int]]:
        """Get valid retreat positions for a unit.

        A retreat is an ordinary move, so it follows the same path rule and
        needs the unit to be in communication.

        Args:
            row: Row of unit to check
            col: Column of unit to check

        Returns:
            List of (to_row, to_col) tuples representing valid retreat destinations
        """
        return self._legal_retreat_squares(row, col)

    def _legal_retreat_squares(self, row: int, col: int) -> List[Tuple[int, int]]:
        """List the squares the unit on (row, col) may retreat to right now.

        The move is checked with :meth:`move_rejection`, so a retreat is legal
        exactly when the same move would be accepted as the unit's move.
        """
        from .movement import generate_moves
        return [
            (to_row, to_col)
            for to_row, to_col in generate_moves(self, row, col)
            if self.move_rejection(row, col, to_row, to_col) is None
        ]

    def _is_unit_retreated(self, row: int, col: int) -> bool:
        """Check whether the unit on a square retreated earlier in this turn.

        Such a unit adds no attack power during this turn (rule 3).

        Args:
            row: Row of unit to check
            col: Column of unit to check

        Returns:
            True if the unit retreated this turn, False otherwise
        """
        unit = self._get_unit(row, col)
        return unit is not None and id(unit) in self._retreated_unit_ids

    def _get_units_retreated_this_turn(self) -> List[Tuple[int, int]]:
        """Get the units that retreated earlier in this turn, by move or by staying.

        Such a unit adds no attack power for the rest of the turn (rule 3).
        The KFEN format keeps the mark for both kinds: a retreat move is
        recorded as one, and a unit that stayed is listed under
        ``dislodged_units``. The FEN format has no mark for it.

        Returns:
            List of (row, col) tuples, row by row
        """
        return [
            (row, col)
            for row in range(self.rows)
            for col in range(self.cols)
            if self._is_unit_retreated(row, col)
        ]

    def _get_dislodged_units(self) -> List[Tuple[int, int]]:
        """Get the units dislodged this turn that stay where they are.

        Such a unit had no square to retreat to when its side's turn began,
        and the rule option ``dislodged_offline_unit_destroyed`` is switched
        off, so it was not destroyed. Like a unit that retreated, it adds no
        attack power for the rest of the turn. A unit that made its retreat
        move is not among them: it has moved.

        Returns:
            List of (row, col) tuples, row by row
        """
        return [
            (row, col)
            for row, col in self._get_units_retreated_this_turn()
            if id(self._get_unit(row, col)) not in self._moved_unit_ids
        ]

    def _mark_dislodged(self, row: int, col: int) -> None:
        """Mark the unit on a square as dislodged this turn, staying in place.

        A loaded game calls this for every unit ``get_dislodged_units``
        reported when it was saved. The square has to hold a unit of the
        current player that has neither moved nor has to retreat this turn:
        anything else is not a position play can reach.

        Args:
            row: Row of the unit
            col: Column of the unit

        Raises:
            ValueError: If the square holds no such unit
        """
        if not self.is_valid_square(row, col):
            raise ValueError(f"Invalid coordinates: ({row}, {col})")

        unit = self._get_unit(row, col)
        if unit is None or getattr(unit, 'owner', None) != self._turn:
            raise ValueError(
                f"No unit of the side to move at ({row}, {col}) to mark as dislodged"
            )
        if (row, col) in self._units_must_retreat:
            raise ValueError(
                f"The unit at ({row}, {col}) has to retreat first: it cannot "
                "be dislodged and stay"
            )
        if id(unit) in self._moved_unit_ids:
            raise ValueError(
                f"The unit at ({row}, {col}) has moved this turn: it cannot "
                "be dislodged and stay"
            )
        self._retreated_unit_ids.add(id(unit))

    def _unit_in_communication(self, row: int, col: int, unit: object) -> bool:
        """Check whether a unit may act, as far as communication goes.

        Communications units may always move. For every other unit the square
        must be part of the owner's network once networks are enabled; before
        that every unit counts as in communication.
        """
        if not self._network_calculated:
            return True
        if _is_relay_type(getattr(unit, 'unit_type', None)):
            return True
        return self._is_unit_active(row, col, str(getattr(unit, 'owner', '')))

    def _opponent(self, player: str) -> str:
        """Return the other player."""
        return (
            constants.PLAYER_SOUTH
            if player == constants.PLAYER_NORTH
            else constants.PLAYER_NORTH
        )

    # Turn management methods for 0.1.4

    def _has_moved_this_turn(self, row: int, col: int) -> bool:
        """Check if a move originated from this position this turn.

        Args:
            row: Row of position to check
            col: Column of position to check

        Returns:
            True if a unit moved FROM this position this turn, False otherwise
        """
        return (row, col) in self._moved_units

    def _get_moves_this_turn(self) -> int:
        """Get number of units moved this turn.

        Returns:
            Number of units moved (0-5)
        """
        return len(self._moved_units)

    def _can_move_more(self) -> bool:
        """Check if player can move more units this turn.

        Returns:
            True if fewer than 5 units have been moved, False otherwise
        """
        return len(self._moved_units) < constants.MAX_MOVES_PER_TURN

    def _get_attacks_this_turn(self) -> int:
        """Get number of attacks made this turn.

        Returns:
            Number of attacks made (0 or 1)
        """
        return self._attacks_this_turn

    def _get_attack_target(self) -> Optional[Tuple[int, int]]:
        """Get attack target square for current turn.

        Returns:
            Tuple (row, col) of target, or None if no attack/pass yet
        """
        return self._attack_target

    def _can_attack_more(self) -> bool:
        """Check if player can attack more this turn.

        Returns:
            True if 0 attacks have been made, False otherwise
        """
        return self._attacks_this_turn < constants.MAX_ATTACKS_PER_TURN

    def move_rejection(self, from_row: int, from_col: int,
                       to_row: int, to_col: int) -> Optional[RejectionReason]:
        """Return why a move cannot be made now, or None when it can.

        Checks, in this order:
        1. Game is not over
        2. It's the movement phase
        3. The source square holds a unit of the current player
        4. The unit hasn't moved yet this turn
        5. If a unit must retreat, only that unit may move
        6. The player hasn't moved 5 units yet
        7. The unit is in communication (communications units excepted)
        8. The move is legal: within range, to an empty square, by a clear path
        9. A communications unit enters an enemy arsenal only when the rule
           option ``relay_may_enter_enemy_arsenal`` allows it

        Args:
            from_row: Source row (0-19)
            from_col: Source column (0-24)
            to_row: Target row (0-19)
            to_col: Target column (0-24)

        Returns:
            A :class:`~pykrieg.validation.RejectionReason`, or None if the move
            is legal according to the rules

        Raises:
            ValueError: If the source coordinates are off the board
        """
        # Check if game is over
        if self.is_game_over():
            return RejectionReason.GAME_OVER

        # Ensure network is up-to-date before checking movement
        self._ensure_network_calculated()

        # Check phase
        if self._current_phase != constants.PHASE_MOVEMENT:
            return RejectionReason.NOT_MOVEMENT_PHASE

        # Check that a unit of the current player stands on the source square
        unit = self._get_unit(from_row, from_col)
        if unit is None:
            return RejectionReason.NO_UNIT_AT_SOURCE
        owner = getattr(unit, 'owner', None)
        if owner != self._turn:
            return RejectionReason.NOT_YOUR_UNIT

        # Check if unit already moved (by checking unit ID)
        unit_id = id(unit)
        if unit_id in self._moved_unit_ids:
            return RejectionReason.UNIT_ALREADY_MOVED

        # If units must retreat, only allow those to move
        if self._units_must_retreat:
            if (from_row, from_col) not in self._units_must_retreat:
                return RejectionReason.ANOTHER_UNIT_MUST_RETREAT

        # Check move limit
        if len(self._moved_units) >= constants.MAX_MOVES_PER_TURN:
            return RejectionReason.MOVE_LIMIT_REACHED

        # A unit out of communication can neither move nor fight (rule 4)
        if not self._unit_in_communication(from_row, from_col, unit):
            return RejectionReason.UNIT_OUT_OF_COMMUNICATION

        # Check move legality
        from .movement import is_valid_move
        if not is_valid_move(self, from_row, from_col, to_row, to_col, str(owner)):
            return RejectionReason.ILLEGAL_MOVE

        # Only fighting units eliminate an arsenal; whether a communications
        # unit may even enter the square is a rule option
        if (
            self.get_arsenal_owner(to_row, to_col) not in (None, self._turn)
            and _is_relay_type(getattr(unit, 'unit_type', None))
            and not self._ruleset.relay_may_enter_enemy_arsenal
        ):
            return RejectionReason.RELAY_CANNOT_ENTER_ARSENAL

        return None

    def _validate_move(self, from_row: int, from_col: int,
                     to_row: int, to_col: int) -> bool:
        """Validate a move according to turn rules.

        Args:
            from_row: Source row (0-19)
            from_col: Source column (0-24)
            to_row: Target row (0-19)
            to_col: Target column (0-24)

        Returns:
            True if move is valid according to the rules, False otherwise.
            Use :meth:`move_rejection` to learn why a move is refused.
        """
        return self.move_rejection(from_row, from_col, to_row, to_col) is None

    def _make_turn_move(self, from_row: int, from_col: int,
                       to_row: int, to_col: int) -> Tuple[object, bool]:
        """Make a move with turn validation and tracking.

        This method:
        1. Validates the move according to turn rules
        2. Executes the move
        3. If a fighting unit now occupies an enemy arsenal, eliminates the
           arsenal; this is the attack of the turn (rule 5)
        4. Tracks that the unit has moved this turn
        5. Clears the retreat flag if this was a retreat move, and marks the
           unit as having retreated this turn
        6. Checks the victory conditions

        A communications unit that enters an enemy arsenal does not eliminate
        it. Whether it may enter at all is the rule option
        ``relay_may_enter_enemy_arsenal``.

        Args:
            from_row: Source row (0-19)
            from_col: Source column (0-24)
            to_row: Target row (0-19)
            to_col: Target column (0-24)

        Returns:
            Tuple of (unit that moved, arsenal_destroyed flag)

        Raises:
            IllegalActionError: If the move breaks a rule; ``err.reason`` says
                which one. A subclass of ValueError.
        """
        # Validate move
        reason = self.move_rejection(from_row, from_col, to_row, to_col)
        if reason is not None:
            raise IllegalActionError(
                "move",
                reason,
                message=(
                    f"Invalid turn move from ({from_row}, {from_col}) "
                    f"to ({to_row}, {to_col}): {describe_rejection(reason)}"
                ),
            )

        # Get unit before move to track its ID
        unit = self._get_unit(from_row, from_col)
        unit_id = id(unit)

        # Execute move
        from .movement import execute_move
        moved_unit = execute_move(self, from_row, from_col, to_row, to_col)

        # Track move - both position and unit ID, plus complete move tuple
        self._moved_units.add((from_row, from_col))
        self._moved_unit_ids.add(unit_id)
        self._moves_made.append((from_row, from_col, to_row, to_col))

        # Clear retreat flag if this was a retreat move. The unit has now
        # retreated this turn and adds no attack power until the turn ends.
        was_retreat = (from_row, from_col) in self._units_must_retreat
        if was_retreat:
            self._units_must_retreat.discard((from_row, from_col))
            self._retreated_unit_ids.add(unit_id)
            # The retreat has been made, so the unit is no longer pending
            self._pending_retreats = [
                pos for pos in self._pending_retreats if pos != (from_row, from_col)
            ]

        # An enemy arsenal is eliminated by virtue of being occupied by a
        # fighting unit, and that elimination is the attack of this turn.
        arsenal_destroyed = False
        destroyed_arsenal_info: Optional[Tuple[int, int, str]] = None
        arsenal_owner = self.get_arsenal_owner(to_row, to_col)
        if (
            arsenal_owner is not None
            and arsenal_owner != self._turn
            and not _is_relay_type(getattr(moved_unit, 'unit_type', None))
        ):
            destroyed_arsenal_info = (to_row, to_col, arsenal_owner)
            self._destroy_arsenal(to_row, to_col)
            arsenal_destroyed = True
            self._attacks_this_turn = max(self._attacks_this_turn, 1)
            self._attack_target = None

        # Record the move action
        self._record_move_action(
            from_pos=(from_row, from_col),
            to_pos=(to_row, to_col),
            unit_id=unit_id,
            unit_type=moved_unit.unit_type,  # type: ignore[attr-defined]
            owner=moved_unit.owner,  # type: ignore[attr-defined]
            was_retreat=was_retreat,
            destroyed_arsenal=destroyed_arsenal_info
        )

        # The second arsenal may have just been taken: the game ends there
        self._check_victory()

        return (moved_unit, arsenal_destroyed)

    def attack_rejection(self, target_row: int, target_col: int) -> Optional[RejectionReason]:
        """Return why the current player cannot attack a square now, or None.

        Checks, in this order:
        1. Game is not over
        2. The target square is on the board
        3. It's the battle phase
        4. The current player hasn't attacked yet
        5. No unit of the current player must retreat
        6. The target square holds an enemy unit, and at least one unit of
           the attacker is in communication, within range and able to fire on it

        Args:
            target_row: Target row (0-19)
            target_col: Target column (0-24)

        Returns:
            A :class:`~pykrieg.validation.RejectionReason`, or None if the
            attack may be declared
        """
        # Check if game is over
        if self.is_game_over():
            return RejectionReason.GAME_OVER

        if not self.is_valid_square(target_row, target_col):
            return RejectionReason.NO_TARGET

        # Ensure network is up-to-date before checking attack
        self._ensure_network_calculated()

        # Check phase
        if self._current_phase != constants.PHASE_BATTLE:
            return RejectionReason.NOT_BATTLE_PHASE

        # Check attack limit
        if self._attacks_this_turn >= constants.MAX_ATTACKS_PER_TURN:
            return RejectionReason.ATTACK_ALREADY_MADE

        # A dislodged unit retreats before its side attacks
        if self._units_must_retreat:
            return RejectionReason.UNIT_MUST_RETREAT

        return self.attack_unit_rejection(target_row, target_col, self._turn)

    def attack_unit_rejection(self, target_row: int, target_col: int,
                              attacker: str) -> Optional[RejectionReason]:
        """Check the target of an attack, apart from whose turn and phase it is.

        An attack must be declared on an enemy unit, and at least one unit of
        the attacker must be in communication, within range and able to fire on
        that square (rule 1). A rejected attack consumes nothing.

        Args:
            target_row: Target row (0-19)
            target_col: Target column (0-24)
            attacker: 'NORTH' or 'SOUTH' - player making the attack

        Returns:
            A :class:`~pykrieg.validation.RejectionReason`, or None
        """
        if not self.is_valid_square(target_row, target_col):
            return RejectionReason.NO_TARGET

        target_unit = self._get_unit(target_row, target_col)
        if target_unit is None:
            return RejectionReason.NO_TARGET
        if getattr(target_unit, 'owner', None) == attacker:
            return RejectionReason.FRIENDLY_TARGET

        from .combat import calculate_attack_power
        if calculate_attack_power(self, target_row, target_col, attacker) <= 0:
            return RejectionReason.NO_UNIT_IN_RANGE

        return None

    def _validate_attack(self, target_row: int, target_col: int) -> bool:
        """Validate an attack according to turn rules.

        Args:
            target_row: Target row (0-19)
            target_col: Target column (0-24)

        Returns:
            True if an attack on the square may be declared now, False
            otherwise. Use :meth:`attack_rejection` to learn why.
        """
        return self.attack_rejection(target_row, target_col) is None

    def _make_turn_attack(self, target_row: int, target_col: int) -> Dict[str, object]:
        """Make an attack with turn validation and tracking.

        This method:
        1. Validates the attack according to turn rules
        2. Calculates the combat result
        3. Executes capture if applicable
        4. Marks defender for retreat if applicable
        5. Tracks that an attack has been made
        6. Checks the victory conditions

        Args:
            target_row: Target row (0-19)
            target_col: Target column (0-24)

        Returns:
            Dictionary with combat results

        Raises:
            IllegalActionError: If the attack breaks a rule; ``err.reason``
                says which one. Nothing is consumed. A subclass of ValueError.
        """
        # Validate attack
        reason = self.attack_rejection(target_row, target_col)
        if reason is not None:
            raise IllegalActionError(
                "attack",
                reason,
                message=(
                    f"Invalid turn attack at ({target_row}, {target_col}): "
                    f"{describe_rejection(reason)}"
                ),
            )

        # Calculate combat
        defender = (
            constants.PLAYER_SOUTH
            if self._turn == constants.PLAYER_NORTH
            else constants.PLAYER_NORTH
        )
        result = self._calculate_combat(target_row, target_col, self._turn, defender)

        # Handle outcome
        from .combat import CombatOutcome
        outcome = result['outcome']
        captured_unit_info = None
        captured_unit_object = None
        retreat_positions_to_record = []

        if outcome == CombatOutcome.CAPTURE:
            # Get captured unit info before executing capture
            target_unit = self._get_unit(target_row, target_col)
            if target_unit:
                captured_unit_info = {
                    'unit_type': target_unit.unit_type,  # type: ignore[attr-defined]
                    'owner': target_unit.owner  # type: ignore[attr-defined]
                }
                captured_unit_object = target_unit
            # Execute capture
            self._execute_capture(target_row, target_col)
        elif outcome == CombatOutcome.RETREAT:
            # Mark defender for retreat
            self._add_pending_retreat(target_row, target_col)
            # Track which units must retreat due to this attack
            # This includes the target and any nearby units in retreat mode
            retreat_positions_to_record = list(self._units_must_retreat)

        # Track attack and target
        self._attacks_this_turn += 1
        self._attack_target = (target_row, target_col)

        # Record attack action for undo/redo
        self._record_attack_action(
            target_pos=(target_row, target_col),
            outcome=str(outcome.value) if hasattr(outcome, 'value') else str(outcome),
            attacker=self._turn,
            captured_unit=captured_unit_info,
            retreat_positions=retreat_positions_to_record,
            captured_unit_object=captured_unit_object,
        )

        # The capture may have been the last enemy unit: the game ends there
        self._check_victory()

        return result

    def pass_rejection(self) -> Optional[RejectionReason]:
        """Return why the attack cannot be passed now, or None when it can.

        The attack may be passed in the battle phase, once, when no unit of
        the current player has to retreat first.

        Returns:
            A :class:`~pykrieg.validation.RejectionReason`, or None
        """
        if self.is_game_over():
            return RejectionReason.GAME_OVER

        if self._current_phase != constants.PHASE_BATTLE:
            return RejectionReason.NOT_BATTLE_PHASE

        if self._attacks_this_turn >= constants.MAX_ATTACKS_PER_TURN:
            return RejectionReason.ATTACK_ALREADY_MADE

        if self._units_must_retreat:
            return RejectionReason.UNIT_MUST_RETREAT

        return None

    def _validate_pass(self) -> bool:
        """Check whether the attack may be passed right now."""
        return self.pass_rejection() is None

    def pass_attack(self) -> None:
        """Pass attack phase.

        This method:
        1. Validates it's battle phase and that no attack was declared yet
        2. Marks that an attack has been made (pass counts)
        3. Records pass state for KFEN serialization (attack_target = None)
        4. Checks the victory conditions, like every accepted action
        5. Records the pass for undo/redo, so that an undo gives the attack back

        Raises:
            IllegalActionError: If not in battle phase or already attacked.
                A subclass of ValueError.
        """
        reason = self.pass_rejection()
        if reason is not None:
            messages = {
                RejectionReason.NOT_BATTLE_PHASE: "Cannot pass attack: not in battle phase",
                RejectionReason.ATTACK_ALREADY_MADE: "Cannot pass attack: already attacked",
            }
            raise IllegalActionError(
                "pass the attack", reason, message=messages.get(reason)
            )

        self._attacks_this_turn += 1
        self._attack_target = None  # Pass = no target

        self._record_pass_action()

        self._check_victory()

    def end_turn_rejection(self) -> Optional[RejectionReason]:
        """Return why the turn cannot be ended now, or None when it can.

        A turn may be ended at any point of the movement phase, with fewer
        than five moves or none. It may not be ended while one of the current
        player's units still has to retreat, nor in the battle phase before an
        attack has been declared or passed (rule 1 and rule 3).

        Returns:
            A :class:`~pykrieg.validation.RejectionReason`, or None
        """
        if self.is_game_over():
            return RejectionReason.GAME_OVER

        if self._units_must_retreat:
            return RejectionReason.UNIT_MUST_RETREAT

        if (
            self._current_phase == constants.PHASE_BATTLE
            and self._attacks_this_turn < constants.MAX_ATTACKS_PER_TURN
        ):
            return RejectionReason.ATTACK_OR_PASS_REQUIRED

        return None

    def _validate_end_turn(self) -> bool:
        """Check whether the turn may be ended right now."""
        return self.end_turn_rejection() is None

    def phase_switch_rejection(self) -> Optional[RejectionReason]:
        """Return why the turn cannot switch to its battle phase now, or None when it can.

        The switch is the movement phase declared done. It may be made at any
        point of the movement phase, with fewer than five moves or none, but not
        while one of the current player's units still has to retreat (rule 3),
        nor once the battle phase has begun.

        Returns:
            A :class:`~pykrieg.validation.RejectionReason`, or None
        """
        if self.is_game_over():
            return RejectionReason.GAME_OVER
        if self._current_phase != constants.PHASE_MOVEMENT:
            return RejectionReason.NOT_MOVEMENT_PHASE
        if self._units_must_retreat:
            return RejectionReason.UNIT_MUST_RETREAT
        return None

    def switch_to_battle_phase(self) -> None:
        """Switch from movement phase to battle phase.

        The switch is recorded, so that an undo returns the turn to its
        movement phase. :meth:`phase_switch_rejection` says why it may be refused.

        Raises:
            IllegalActionError: If the game is over, the turn is not in the
                movement phase, or a unit of the current player still has to
                retreat. A subclass of ValueError.
        """
        reason = self.phase_switch_rejection()
        if reason is not None:
            messages = {
                RejectionReason.NOT_MOVEMENT_PHASE:
                    "Cannot switch to battle phase: not in movement phase",
                RejectionReason.UNIT_MUST_RETREAT:
                    "Cannot switch to battle phase: units must retreat first",
            }
            raise IllegalActionError("switch to the battle phase", reason,
                                     message=messages.get(reason))

        self._current_phase = constants.PHASE_BATTLE
        self._record_phase_change(constants.PHASE_MOVEMENT, constants.PHASE_BATTLE)

    def _resolve_retreats(self) -> List[Tuple[int, int, object, str]]:
        """Resolve pending retreats at the start of a turn.

        This method checks for pending retreats and enforces rule 3:
        1. For each unit of the current player that was dislodged, list the
           squares it may retreat to. A retreat is an ordinary move: same
           path rule, and the unit must be in communication.
        2. If such a square exists, the unit is marked "must retreat" and the
           player chooses the destination as the first move of the turn.
        3. If none exists, the unit is destroyed where it stands. By default
           this includes a unit that is out of communication and so cannot
           move at all; with the rule option ``dislodged_offline_unit_destroyed``
           switched off, such a unit stays where it is.

        No unit is removed silently: every destruction is returned and recorded
        with the turn boundary, so undo restores it.

        Returns:
            List of tuples (row, col, unit, reason) for captured units:
            - row, col: Position where unit was captured
            - unit: The captured unit object
            - reason: String explaining why unit was captured ("no valid retreat")

        Note:
            - This is called at the start of the defender's turn
            - A unit marked "must retreat" moves before any other unit may
            - Units that must retreat are tracked in _units_must_retreat
        """
        captured_units: List[Tuple[int, int, object, str]] = []
        retreat_positions = list(self._pending_retreats)
        resolved: Set[Tuple[int, int]] = set()
        self._ensure_network_calculated()

        # Units found dislodged so far must not gate the search for a retreat
        # square of the next one: while a unit is being resolved it is, for
        # that search, the only unit that has to retreat.
        marked_before = self._units_must_retreat
        self._units_must_retreat = set()
        try:
            for row, col in retreat_positions:
                unit = self._get_unit(row, col)
                if unit is None:
                    # Unit already captured, skip
                    resolved.add((row, col))
                    continue

                # Only resolve retreats for current player
                if getattr(unit, 'owner', None) != self._turn:
                    continue
                resolved.add((row, col))

                valid_moves = self._legal_retreat_squares(row, col)

                if valid_moves:
                    # Mark unit as must retreat (player must choose destination)
                    marked_before.add((row, col))
                    continue

                # No square to retreat to. A unit out of communication cannot
                # move at all; whether that destroys it is a rule option.
                if (self._unit_in_communication(row, col, unit)
                        or self._ruleset.dislodged_offline_unit_destroyed):
                    captured_unit = self._execute_capture(row, col)
                    captured_units.append((row, col, captured_unit, "no valid retreat"))
                else:
                    # The unit stays; it has still been dislodged this turn and
                    # adds no attack power.
                    self._retreated_unit_ids.add(id(unit))
        finally:
            self._units_must_retreat = marked_before

        # The pending retreats of the current player are now resolved: each
        # unit either must retreat this turn or has been dealt with here.
        self._pending_retreats = [
            pos for pos in self._pending_retreats
            if pos not in resolved
        ]
        self._last_retreat_captures = list(captured_units)

        return captured_units

    def end_turn(self) -> List[Tuple[int, int, object, str]]:
        """End current turn and switch to next player.

        This method:
        1. Validates that the turn may be ended (see :meth:`end_turn_rejection`)
        2. Clears moved unit tracking and the attack counter
        3. Switches to the other player, resets the phase to movement and
           increments the turn number
        4. Resolves the new player's pending retreats
        5. Recalculates networks so that victory checks see the current state
        6. Checks victory conditions

        Returns:
            List of tuples (row, col, unit, reason) for units destroyed during
            retreat resolution because they had no square to retreat to

        Raises:
            IllegalActionError: If a unit of the current player still has to
                retreat, or the turn is in the battle phase and the attack
                has been neither declared nor passed. A subclass of ValueError.

        Note:
            - Retreat resolution happens at the start of the new player's turn
            - Turn number increments on each player switch
        """
        reason = self.end_turn_rejection()
        if reason is not None:
            raise IllegalActionError("end turn", reason)

        # Store old state before turn changes
        old_turn = (self._turn, self._turn_number)
        old_phase = self._current_phase
        old_moves_made = list(self._moves_made)
        old_attacks_this_turn = self._attacks_this_turn
        old_attack_target = self._attack_target
        old_units_must_retreat = set(self._units_must_retreat)
        old_pending_retreats = list(self._pending_retreats)
        old_moved_unit_ids = set(self._moved_unit_ids)
        old_retreated_unit_ids = set(self._retreated_unit_ids)

        # Switch player and increment turn
        self._increment_turn()

        # Clear per-turn state for new player
        self._moved_units.clear()
        self._moved_unit_ids.clear()
        self._moves_made.clear()  # Clear complete move history
        self._attacks_this_turn = 0
        self._attack_target = None  # Clear attack target
        self._retreated_unit_ids.clear()
        # A turn can only be ended once its retreats are made, so this is
        # normally already empty; clearing keeps a loaded state well-defined.
        self._units_must_retreat.clear()

        # Resolve retreats for new player and capture any that have no valid retreat
        captured = self._resolve_retreats()

        # Recalculate networks before checking victory conditions
        # This ensures network collapse victory is detected after arsenal destruction
        if self._network_calculated:
            self._recalculate_networks()

        # Check victory conditions after the turn
        self._check_victory()

        # Record turn boundary action for undo/redo
        new_turn = (self._turn, self._turn_number)
        self._record_turn_boundary(
            old_turn=old_turn,
            new_turn=new_turn,
            old_phase=old_phase,
            old_moves_made=old_moves_made,
            old_attacks_this_turn=old_attacks_this_turn,
            old_attack_target=old_attack_target,
            old_units_must_retreat=old_units_must_retreat,
            old_pending_retreats=old_pending_retreats,
            old_moved_unit_ids=old_moved_unit_ids,
            old_retreated_unit_ids=old_retreated_unit_ids,
            captured_units=captured,
        )

        return captured

    def _reset_turn_state(self) -> None:
        """Reset turn state without changing turn number or player.

        This method is useful for:
        - Undo functionality
        - Testing scenarios
        - Loading from FEN

        Resets:
        - Moved units tracking
        - Attack counter
        - Current phase (to movement)

        Does NOT reset:
        - Turn number
        - Current player
        - Pending retreats
        - Board position
        """
        self._moved_units.clear()
        self._moved_unit_ids.clear()
        self._moves_made.clear()  # Clear complete move history
        self._attacks_this_turn = 0
        self._attack_target = None  # Clear attack target
        self._retreated_unit_ids.clear()
        self._current_phase = constants.PHASE_MOVEMENT

    # Turn tracking methods

    @property
    def turn_number(self) -> int:
        """Return current turn number."""
        return self._turn_number

    def _increment_turn(self) -> None:
        """Increment turn number and switch player."""
        self._turn_number += 1
        self._turn = (
            constants.PLAYER_SOUTH
            if self._turn == constants.PLAYER_NORTH
            else constants.PLAYER_NORTH
        )
        self._current_phase = constants.PHASE_MOVEMENT  # Reset to movement phase

    # =====================================================================
    # Undo/Redo Support
    # =====================================================================

    def can_undo(self) -> bool:
        """Check if undo is available.

        Returns:
            True if undo is available, False otherwise
        """
        return self._undo_redo_manager.can_undo()

    def can_redo(self) -> bool:
        """Check if redo is available.

        Returns:
            True if redo is available, False otherwise
        """
        return self._undo_redo_manager.can_redo()

    def undo(self, count: int = 1) -> None:
        """Undo one or more actions.

        Args:
            count: Number of actions to undo (default: 1)

        Raises:
            ValueError: If count exceeds available actions
        """
        if count == 1:
            self._undo_redo_manager.undo(self)
        else:
            self._undo_redo_manager.undo_multiple(self, count)

    def redo(self, count: int = 1) -> None:
        """Redo one or more actions.

        Args:
            count: Number of actions to redo (default: 1)

        Raises:
            ValueError: If count exceeds available actions
        """
        if count == 1:
            self._undo_redo_manager.redo(self)
        else:
            self._undo_redo_manager.redo_multiple(self, count)

    def set_max_undo_history(self, max_size: int) -> None:
        """Set maximum undo history size.

        Args:
            max_size: Maximum number of actions to keep. Set to 0 for unlimited.
        """
        self._undo_redo_manager.set_max_history(max_size)

    def _record_move_action(
        self,
        from_pos: Tuple[int, int],
        to_pos: Tuple[int, int],
        unit_id: int,
        unit_type: str,
        owner: str,
        was_retreat: bool,
        destroyed_arsenal: Optional[Tuple[int, int, str]] = None,
    ) -> None:
        """Record a move action for undo/redo.

        Args:
            from_pos: Source position (row, col)
            to_pos: Destination position (row, col)
            unit_id: Python ID of the unit
            unit_type: Type of unit (e.g., 'INFANTRY')
            owner: 'NORTH' or 'SOUTH'
            was_retreat: True if this was a retreat move
            destroyed_arsenal: Optional (row, col, owner) if arsenal was destroyed
        """
        from .undo_redo import MoveAction
        action = MoveAction(
            from_pos=from_pos,
            to_pos=to_pos,
            unit_id=unit_id,
            unit_type=unit_type,
            owner=owner,
            was_retreat=was_retreat,
            destroyed_arsenal=destroyed_arsenal
        )
        self._undo_redo_manager.record_action(action)

    def _record_attack_action(self, target_pos: Tuple[int, int], outcome: str,
                           attacker: str, captured_unit: Optional[Dict[str, Any]] = None,
                           retreat_positions: Optional[List[Tuple[int, int]]] = None,
                           captured_unit_object: Optional[object] = None) -> None:
        """Record an attack action for undo/redo.

        Args:
            target_pos: Target position (row, col)
            outcome: 'CAPTURE', 'RETREAT', or 'FAIL'
            attacker: 'NORTH' or 'SOUTH'
            captured_unit: Optional dict with 'unit_type' and 'owner' if captured
            retreat_positions: Optional list of positions marked for retreat
            captured_unit_object: The captured unit itself, so that an undo
                puts the same object back
        """
        from .undo_redo import AttackAction
        action = AttackAction(
            target_pos=target_pos,
            outcome=outcome,
            attacker=attacker,
            captured_unit=captured_unit,
            retreat_positions=retreat_positions if retreat_positions is not None else [],
            captured_unit_object=captured_unit_object,
        )
        self._undo_redo_manager.record_action(action)

    def _record_turn_boundary(self, old_turn: Tuple[str, int], new_turn: Tuple[str, int],
                           old_phase: str, old_moves_made: List[Tuple[int, int, int, int]],
                           old_attacks_this_turn: int, old_attack_target: Optional[Tuple[int, int]],
                           old_units_must_retreat: Set[Tuple[int, int]],
                           old_pending_retreats: Optional[List[Tuple[int, int]]] = None,
                           old_moved_unit_ids: Optional[Set[int]] = None,
                           old_retreated_unit_ids: Optional[Set[int]] = None,
                           captured_units: Optional[List[Tuple[int, int, object, str]]] = None,
                           ) -> None:
        """Record a turn boundary action for undo/redo.

        Everything the turn change altered is stored, so that undo puts the
        previous player back exactly where they were, units destroyed for want
        of a retreat square included.

        Args:
            old_turn: (player, turn_number) before turn end
            new_turn: (player, turn_number) after turn end
            old_phase: Phase before turn end
            old_moves_made: List of moves made before turn end
            old_attacks_this_turn: Attack count before turn end
            old_attack_target: Attack target before turn end
            old_units_must_retreat: Set of units that must retreat before turn end
            old_pending_retreats: Pending retreats before turn end
            old_moved_unit_ids: IDs of the units that had moved before turn end
            old_retreated_unit_ids: IDs of the units that had retreated this turn
            captured_units: Units destroyed at this boundary (row, col, unit, reason)
        """
        from .undo_redo import TurnBoundary
        captured: List[Dict[str, object]] = []
        captured_objects: List[object] = []
        for row, col, unit, reason in (captured_units or []):
            captured.append({
                'row': row,
                'col': col,
                'unit_type': getattr(unit, 'unit_type', None),
                'owner': getattr(unit, 'owner', None),
                'reason': reason,
            })
            captured_objects.append(unit)
        action = TurnBoundary(
            from_turn=old_turn,
            to_turn=new_turn,
            from_phase=old_phase,
            from_moves_made=old_moves_made,
            from_attacks_this_turn=old_attacks_this_turn,
            from_attack_target=old_attack_target,
            from_units_must_retreat=old_units_must_retreat,
            from_pending_retreats=old_pending_retreats or [],
            from_moved_unit_ids=old_moved_unit_ids or set(),
            from_retreated_unit_ids=old_retreated_unit_ids or set(),
            captured_units=captured,
            captured_unit_objects=captured_objects,
        )
        self._undo_redo_manager.record_action(action)

    def _record_phase_change(self, from_phase: str, to_phase: str) -> None:
        """Record a switch of phase for undo/redo.

        Args:
            from_phase: Phase before the switch
            to_phase: Phase after the switch
        """
        from .undo_redo import PhaseChange
        action = PhaseChange(from_phase=from_phase, to_phase=to_phase)
        self._undo_redo_manager.record_action(action)

    def _record_pass_action(self) -> None:
        """Record a passed attack for undo/redo."""
        from .undo_redo import PassAction
        action = PassAction(attacker=self._turn)
        self._undo_redo_manager.record_action(action)

    # =====================================================================
    # 0.2.0: Lines of Communication (LOC) Network System
    # =====================================================================

    # Terrain management methods

    def set_terrain(self, row: int, col: int, terrain: Optional[str]) -> None:
        """Set terrain type for a square.

        Args:
            row: Row coordinate (0-19)
            col: Column coordinate (0-24)
            terrain: Terrain type (None, 'MOUNTAIN', 'MOUNTAIN_PASS', 'FORTRESS', 'ARSENAL')

        Raises:
            ValueError: If coordinates are invalid or terrain type is invalid
        """
        if not self.is_valid_square(row, col):
            raise ValueError(f"Invalid coordinates: ({row}, {col})")

        if terrain is not None and terrain not in constants.ALL_TERRAIN_TYPES:
            raise ValueError(f"Invalid terrain type: {terrain}")

        self._terrain[row][col] = terrain
        self._network_dirty = True  # Terrain can open or close lines

    def _get_terrain(self, row: int, col: int) -> Optional[str]:
        """Get terrain type for a square.

        Args:
            row: Row coordinate (0-19)
            col: Column coordinate (0-24)

        Returns:
            Terrain type or None if no terrain

        Raises:
            ValueError: If coordinates are invalid
        """
        if not self.is_valid_square(row, col):
            raise ValueError(f"Invalid coordinates: ({row}, {col})")

        return self._terrain[row][col]

    # Network state helper methods

    def _mark_square_covered(self, row: int, col: int, player: str) -> None:
        """Mark a square as covered by a player's network.

        Args:
            row: Row coordinate (0-19)
            col: Column coordinate (0-24)
            player: 'NORTH' or 'SOUTH'
        """
        if player == constants.PLAYER_NORTH:
            self._network_coverage_north.add((row, col))
        else:
            self._network_coverage_south.add((row, col))

    def _mark_unit_active(self, row: int, col: int, player: str) -> None:
        """Mark a unit as active in the network.

        Args:
            row: Row coordinate (0-19)
            col: Column coordinate (0-24)
            player: 'NORTH' or 'SOUTH'
        """
        if player == constants.PLAYER_NORTH:
            self._active_north.add((row, col))
        else:
            self._active_south.add((row, col))

        # Also mark the square as covered by the network
        self._mark_square_covered(row, col, player)

        # For relays/swift relays, also track online status
        unit = self._get_unit(row, col)
        if unit:
            unit_type = getattr(unit, 'unit_type', None)
            if unit_type in (constants.UNIT_RELAY, constants.UNIT_SWIFT_RELAY):
                if (row, col) not in self._relay_online_status:
                    self._relay_online_status[(row, col)] = True
            else:
                # For combat units, also track in relay_online_status for consistency
                # This ensures is_unit_online works correctly for all units
                if (row, col) not in self._relay_online_status:
                    self._relay_online_status[(row, col)] = True

    def _is_unit_active(self, row: int, col: int, player: str) -> bool:
        """Check if a unit is active in the network.

        Args:
            row: Row coordinate (0-19)
            col: Column coordinate (0-24)
            player: 'NORTH' or 'SOUTH'

        Returns:
            True if unit is active, False otherwise
        """
        if player == constants.PLAYER_NORTH:
            return (row, col) in self._active_north
        else:
            return (row, col) in self._active_south

    def _is_relay_online(self, row: int, col: int) -> bool:
        """Check if a relay/swift relay is online.

        Args:
            row: Row coordinate (0-19)
            col: Column coordinate (0-24)

        Returns:
            True if relay is online, False otherwise
        """
        return self._relay_online_status.get((row, col), False)

    def _set_relay_online(self, row: int, col: int, online: bool) -> None:
        """Set a relay/swift relay's online status.

        Args:
            row: Row coordinate (0-19)
            col: Column coordinate (0-24)
            online: True if online, False otherwise
        """
        self._relay_online_status[(row, col)] = online

    def _get_active_units(self, player: str) -> Set[Tuple[int, int]]:
        """Get all active units for a player.

        Args:
            player: 'NORTH' or 'SOUTH'

        Returns:
            Set of (row, col) tuples
        """
        if player == constants.PLAYER_NORTH:
            return self._active_north.copy()
        else:
            return self._active_south.copy()

    def _get_arsenals(self, player: str) -> List[Tuple[int, int]]:
        """Get all arsenal squares for a player.

        Args:
            player: 'NORTH' or 'SOUTH'

        Returns:
            List of (row, col) tuples
        """
        arsenals = []
        for (row, col), owner in self._arsenal_owners.items():
            if owner == player:
                arsenals.append((row, col))
        return arsenals

    def set_arsenal(self, row: int, col: int, owner: str) -> None:
        """Set arsenal terrain with owner.

        Args:
            row: Row coordinate (0-19)
            col: Column coordinate (0-24)
            owner: 'NORTH' or 'SOUTH'

        Raises:
            ValueError: If coordinates are invalid or owner is invalid
        """
        if not self.is_valid_square(row, col):
            raise ValueError(f"Invalid coordinates: ({row}, {col})")

        if owner not in (constants.PLAYER_NORTH, constants.PLAYER_SOUTH):
            raise ValueError(f"Invalid owner: {owner}")

        self._terrain[row][col] = constants.TERRAIN_ARSENAL
        self._arsenal_owners[(row, col)] = owner
        self._network_dirty = True  # Mark network as needing recalculation

    def get_arsenal_owner(self, row: int, col: int) -> Optional[str]:
        """Get owner of arsenal at given coordinates.

        Args:
            row: Row coordinate (0-19)
            col: Column coordinate (0-24)

        Returns:
            'NORTH', 'SOUTH', or None if no arsenal

        Raises:
            ValueError: If coordinates are invalid
        """
        if not self.is_valid_square(row, col):
            raise ValueError(f"Invalid coordinates: ({row}, {col})")

        terrain = self._terrain[row][col]
        if terrain == constants.TERRAIN_ARSENAL:
            return self._arsenal_owners.get((row, col))
        return None

    def remove_arsenal(self, row: int, col: int) -> None:
        """Remove arsenal from square.

        Args:
            row: Row coordinate (0-19)
            col: Column coordinate (0-24)

        Raises:
            ValueError: If coordinates are invalid
        """
        if not self.is_valid_square(row, col):
            raise ValueError(f"Invalid coordinates: ({row}, {col})")

        self._terrain[row][col] = None
        if (row, col) in self._arsenal_owners:
            del self._arsenal_owners[(row, col)]
        self._network_dirty = True  # Mark network as needing recalculation

    def _get_unpropagated_relays(self, player: str) -> List[Tuple[int, int]]:
        """Get all online relays/swift relays that haven't propagated yet.

        Args:
            player: 'NORTH' or 'SOUTH'

        Returns:
            List of (row, col) tuples
        """
        relays = []
        active_units = self._get_active_units(player)

        for row, col in active_units:
            unit = self._get_unit(row, col)
            if unit:
                unit_type = getattr(unit, 'unit_type', None)
                if unit_type in (constants.UNIT_RELAY, constants.UNIT_SWIFT_RELAY):
                    # Only return relays that are online AND haven't propagated yet
                    if (
                        self._is_relay_online(row, col)
                        and (row, col) not in self._proximity_checked
                    ):
                        relays.append((row, col))

        return relays

    def _get_newly_activated_relays(self, player: str) -> List[Tuple[int, int]]:
        """Get relays/swift relays activated in the most recent proximity check.

        Args:
            player: 'NORTH' or 'SOUTH'

        Returns:
            List of (row, col) tuples
        """
        relays = []
        active_units = self._get_active_units(player)

        for row, col in active_units:
            # If it's a relay/swift relay that's online but hasn't propagated yet
            unit = self._get_unit(row, col)
            if unit:
                unit_type = getattr(unit, 'unit_type', None)
                if unit_type in (constants.UNIT_RELAY, constants.UNIT_SWIFT_RELAY):
                    if (
                        self._is_relay_online(row, col)
                        and (row, col) not in self._proximity_checked
                    ):
                        relays.append((row, col))

        return relays

    def _reset_network_state(self, player: str) -> None:
        """Reset tracking state for a new network calculation.

        Args:
            player: 'NORTH' or 'SOUTH'
        """
        if player == constants.PLAYER_NORTH:
            self._active_north.clear()
            self._network_coverage_north.clear()
            self._ray_coverage_north.clear()
        else:
            self._active_south.clear()
            self._network_coverage_south.clear()
            self._ray_coverage_south.clear()

        # "_proximity_checked" lists the relays that have already cast their
        # rays this cycle; it is kept for the relay steps. The adjacency step
        # keeps its own bookkeeping in _adjacency_checked.
        self._proximity_checked.clear()
        self._adjacency_checked.clear()

    # Ray-casting algorithm

    def _cast_ray(self, origin_row: int, origin_col: int, dx: int, dy: int,
                  player: str, source_is_arsenal: bool) -> bool:
        """Cast a ray from origin in direction (dx, dy) until hitting a blocking obstacle.

        Args:
            origin_row: Starting row (0-19)
            origin_col: Starting column (0-24)
            dx, dy: Direction vector
            player: The player whose network we're calculating
            source_is_arsenal: True if ray originates from an arsenal, False if from relay

        Returns:
            True if any relay/swift relay was activated along this ray
        """
        x, y = origin_col, origin_row
        relay_activated = False

        # Extend ray to board edge
        while True:
            x += dx
            y += dy

            # Check board bounds
            if not self.is_valid_square(y, x):
                break

            current_unit = self._get_unit(y, x)
            current_terrain = self._terrain[y][x]

            # Case 1: Empty square - continue ray
            if current_unit is None:
                # Check terrain at empty square
                if current_terrain == constants.TERRAIN_MOUNTAIN:
                    break  # Mountains block the ray
                # Mountain passes and fortresses don't block
                # Mark empty square as covered by network
                self._mark_square_covered(y, x, player)
                # Also mark in ray coverage for display purposes
                if player == constants.PLAYER_NORTH:
                    self._ray_coverage_north.add((y, x))
                else:
                    self._ray_coverage_south.add((y, x))
                continue

            # Case 2: Friendly unit - activate and continue (except relays may stop)
            current_owner = getattr(current_unit, 'owner', None)
            current_type = getattr(current_unit, 'unit_type', None)

            if current_owner == player:
                self._mark_unit_active(y, x, player)

                # Also mark the square as ray-covered for display purposes
                # This ensures occupied terrain squares (fortresses, passes) show correct colors
                if player == constants.PLAYER_NORTH:
                    self._ray_coverage_north.add((y, x))
                else:
                    self._ray_coverage_south.add((y, x))

                # If it's a relay/swift relay, activate it and continue
                if current_type in (constants.UNIT_RELAY, constants.UNIT_SWIFT_RELAY):
                    if not self._is_relay_online(y, x):
                        self._set_relay_online(y, x, True)
                        relay_activated = True

                # Friendly non-relay units don't block the ray (they're transparent)
                continue

            # Case 3: Enemy unit
            # All enemy units block the ray (including relays)
            break

        return relay_activated

    # Network calculation steps

    def _step1_arsenal_propagation(self, player: str) -> None:
        """Step 1: Ray-based propagation from arsenals.

        Arsenals radiate lines of communication in all 8 directions to the board edge.

        Args:
            player: 'NORTH' or 'SOUTH'
        """
        arsenals = self._get_arsenals(player)

        for arsenal_row, arsenal_col in arsenals:
            # Mark arsenal as active
            self._mark_unit_active(arsenal_row, arsenal_col, player)

            # Ray-cast in all 8 directions
            for dx, dy in constants.DIRECTIONS:
                self._cast_ray(arsenal_row, arsenal_col, dx, dy, player, source_is_arsenal=True)

    def _step2_relay_propagation(self, player: str) -> None:
        """Step 2: Ray-based propagation from activated relays/swift relays.

        This step repeats until no more valid relays are activated.

        Args:
            player: 'NORTH' or 'SOUTH'
        """
        while True:
            new_relays_activated = False

            # Get all online relays/swift relays that haven't propagated yet
            active_relays = self._get_unpropagated_relays(player)

            for relay_row, relay_col in active_relays:
                # Ray-cast in all 8 directions
                for dx, dy in constants.DIRECTIONS:
                    did_activate = self._cast_ray(
                        relay_row, relay_col, dx, dy, player, source_is_arsenal=False
                    )
                    if did_activate:
                        new_relays_activated = True

                # Mark this relay as propagated
                self._proximity_checked.add((relay_row, relay_col))

            # If no new relays were activated AND all relays have propagated, we're done
            if not new_relays_activated and not self._get_unpropagated_relays(player):
                break

    def _step3_proximity_propagation(self, player: str) -> bool:
        """Step 3: Proximity-based propagation from units in communication.

        One pass: every unit of the player that is in communication and whose
        neighbours have not been examined yet activates the friendly units on
        the eight adjacent squares. :meth:`_run_adjacency_to_fixed_point`
        repeats the pass, so that communication runs on from unit to unit
        ("Communication extends in this fashion to all units of the same army
        that are in physical contact").

        A communications unit does not pass communication on unless the rule
        option ``adjacency_through_relays`` is on. It is still activated when
        it stands next to a unit in communication.

        Args:
            player: 'NORTH' or 'SOUTH'

        Returns:
            True if new units were activated, False otherwise
        """
        new_units_activated = False
        through_relays = self._ruleset.adjacency_through_relays
        units_to_check = list(
            self._get_active_units(player)
        )  # Copy to avoid modification during iteration

        for unit_row, unit_col in units_to_check:
            if (unit_row, unit_col) in self._adjacency_checked:
                continue

            # Mark this unit as examined, whether or not it conducts
            self._adjacency_checked.add((unit_row, unit_col))

            if not through_relays and self._is_relay_at(unit_row, unit_col):
                continue

            # Check all 8 adjacent squares
            for dx, dy in constants.DIRECTIONS:
                adj_row = unit_row + dy
                adj_col = unit_col + dx

                if not self.is_valid_square(adj_row, adj_col):
                    continue

                adj_unit = self._get_unit(adj_row, adj_col)

                # Case 1: Empty square - mark as covered by network
                # This allows units with movement range 2+ to move through empty squares
                # adjacent to friendly units (fixes path validation bug)
                # BUT mountains block proximity propagation too
                if adj_unit is None:
                    # Check terrain before marking as covered
                    adj_terrain = self._terrain[adj_row][adj_col]
                    if adj_terrain == constants.TERRAIN_MOUNTAIN:
                        # Mountain terrain - not covered by proximity
                        continue
                    # Passable terrain (None, MOUNTAIN_PASS, FORTRESS, ARSENAL)
                    self._mark_square_covered(adj_row, adj_col, player)
                    continue

                # Case 2: Square has a unit
                adj_owner = getattr(adj_unit, 'owner', None)
                if adj_owner != player:
                    # Enemy unit - skip
                    continue

                if self._is_unit_active(adj_row, adj_col, player):
                    # Already active - skip
                    continue

                # Activate adjacent friendly unit
                self._mark_unit_active(adj_row, adj_col, player)
                new_units_activated = True

        return new_units_activated

    def _is_relay_at(self, row: int, col: int) -> bool:
        """Check whether a communications unit stands on a square."""
        unit = self._get_unit(row, col)
        return unit is not None and _is_relay_type(getattr(unit, 'unit_type', None))

    def _run_adjacency_to_fixed_point(self, player: str) -> None:
        """Repeat the proximity step until it activates no further unit."""
        while self._step3_proximity_propagation(player):
            pass

    def _step4_relay_propagation_from_proximity(self, player: str) -> bool:
        """Step 4: Ray-based propagation from relays/swift relays activated by proximity.

        This is the optional adjacency-relay rule, off by default; it is
        controlled by the rule option ``adjacency_relay_propagation``.

        Args:
            player: 'NORTH' or 'SOUTH'

        Returns:
            True if rays were cast from at least one relay, False if there was
            nothing left to do
        """
        # Get relays that were just activated by proximity but haven't propagated yet
        newly_activated_relays = self._get_newly_activated_relays(player)
        propagated = False

        for relay_row, relay_col in newly_activated_relays:
            # Mark as propagated
            if (relay_row, relay_col) not in self._proximity_checked:
                self._proximity_checked.add((relay_row, relay_col))
                propagated = True

                # Ray-cast in all 8 directions
                for dx, dy in constants.DIRECTIONS:
                    self._cast_ray(relay_row, relay_col, dx, dy, player, source_is_arsenal=False)

        return propagated

    # Main network calculation method

    def _calculate_network(self, player: str, enable_step4: Optional[bool] = None) -> None:
        """Calculate lines of communication network for specified player.

        This must be called after any board state change.

        Args:
            player: The player to calculate network for ('NORTH' or 'SOUTH')
            enable_step4: Whether relays activated by proximity propagate
                their rays. None (the default) takes the value of the rule
                option ``adjacency_relay_propagation``.
        """
        if enable_step4 is None:
            enable_step4 = self._ruleset.adjacency_relay_propagation

        # Note: _network_calculated is NOT set here. It is set by enable_networks()
        # to maintain backward compatibility - networks are disabled by default.

        # Reset state for this calculation cycle
        self._reset_network_state(player)

        # Step 1: Initial ray-based propagation from arsenals
        self._step1_arsenal_propagation(player)

        # Step 2: Ray-based propagation from activated relays/swift relays
        # Repeat until no more relays are activated
        self._step2_relay_propagation(player)

        # Step 3: Proximity-based propagation from all units in communication,
        # repeated until communication reaches every unit in physical contact
        self._run_adjacency_to_fixed_point(player)

        # Step 4: Optional ray-based propagation from proximity-activated relays
        if enable_step4:
            while self._step4_relay_propagation_from_proximity(player):
                self._run_adjacency_to_fixed_point(player)

    # Helper for lazy network calculation

    def _recalculate_networks(self) -> None:
        """Recalculate both networks, honouring the rule options in force."""
        self._relay_online_status.clear()
        step4 = self._ruleset.adjacency_relay_propagation
        self._calculate_network(constants.PLAYER_NORTH, enable_step4=step4)
        self._calculate_network(constants.PLAYER_SOUTH, enable_step4=step4)
        self._network_dirty = False

    def _ensure_network_calculated(self) -> None:
        """Ensure network is up-to-date before querying network state.

        This lazy calculation approach recalculates networks only when needed,
        avoiding unnecessary recalculations during batch operations like
        test setup or FEN loading.
        """
        # Only recalculate if network has been calculated before and is now dirty
        # This ensures backward compatibility: if network has never been calculated,
        # we don't force calculation (optimistic default applies)
        if self._network_calculated and self._network_dirty:
            # Recalculate when dirty (ensures online/offline status is correct)
            self._recalculate_networks()

    # Network configuration methods

    def _set_adjacency_relay_propagation(self, enable: bool) -> None:
        """Enable/disable adjacency-based relay propagation (Step 4).

        Same as ``set_rule("adjacency_relay_propagation", enable)``.

        When enabled: Relays activated by proximity to an online unit
        will propagate their own LOC rays in all 8 directions.

        When disabled (the default): Relays only propagate LOC rays when
        activated via arsenal rays or other relay rays, and a relay that merely
        stands next to a unit in communication does not redirect lines.

        Args:
            enable: True to enable, False to disable
        """
        self.set_rule("adjacency_relay_propagation", enable)

    def _get_adjacency_relay_propagation(self) -> bool:
        """Check if adjacency-based relay propagation is enabled.

        Returns:
            True if Step 4 is enabled, False otherwise
        """
        return self._ruleset.adjacency_relay_propagation

    # Public API for network queries

    def enable_networks(self) -> None:
        """Enable network rules for both players.

        This method activates Lines of Communication system, after which
        units must be connected to arsenals through to network to function.

        Once enabled, network system enforces:
        - Units not connected to network have 0 attack/defense/range (except relays)
        - Units not connected to network cannot move (except relays/swift relays)

        Note: This should be called explicitly when network rules are desired.
        The default behavior is that networks are disabled (all units online).

        The optional Step 4 (adjacency-based relay propagation) follows the
        rule option ``adjacency_relay_propagation``, which is off by default.

        Example:
            >>> from pykrieg import Board
            >>> board = Board()
            >>> board.set_arsenal(5, 10, 'NORTH')
            >>> board.create_and_place_unit(5, 12, 'INFANTRY', 'NORTH')
            Infantry('NORTH')
            >>> board.enable_networks()
            >>> board._get_adjacency_relay_propagation()  # the optional rule is off
            False
        """
        self._network_calculated = True
        self._recalculate_networks()

    def is_unit_online(self, row: int, col: int, player: str) -> bool:
        """Check if a square is covered by network for a player.

        This checks if the square is within network coverage,
        which includes both units and empty squares covered by rays.

        Args:
            row: Row coordinate (0-19)
            col: Column coordinate (0-24)
            player: 'NORTH' or 'SOUTH'

        Returns:
            True if square is covered by network, False otherwise

        Note:
            If network has never been calculated (_network_calculated == False),
            returns True for all squares (optimistic default). This ensures backward
            compatibility and allows normal movement before network system is invoked.
        """
        # Optimistic default: assume online if network hasn't been calculated
        if not self._network_calculated:
            return True

        self._ensure_network_calculated()  # Lazy recalculation if needed
        if player == constants.PLAYER_NORTH:
            return (row, col) in self._network_coverage_north
        else:
            return (row, col) in self._network_coverage_south

    def is_relay_online(self, row: int, col: int) -> bool:
        """Check if a relay/swift relay is online.

        Args:
            row: Row coordinate (0-19)
            col: Column coordinate (0-24)

        Returns:
            True if relay is online, False otherwise

        Note:
            If network has never been calculated (_network_calculated == False),
            returns True for all relays (optimistic default). This ensures backward
            compatibility and allows normal movement before network system is invoked.
        """
        # Optimistic default: assume online if network hasn't been calculated
        if not self._network_calculated:
            return True

        self._ensure_network_calculated()  # Lazy recalculation if needed
        unit = self._get_unit(row, col)
        if unit:
            unit_type = getattr(unit, 'unit_type', None)
            if unit_type in (constants.UNIT_RELAY, constants.UNIT_SWIFT_RELAY):
                return self._is_relay_online(row, col)
        return False

    def get_online_units(self, player: str) -> Set[Tuple[int, int]]:
        """Get all online units for a player.

        Args:
            player: 'NORTH' or 'SOUTH'

        Returns:
            Set of (row, col) tuples

        Note:
            If network has never been calculated (_network_calculated == False),
            returns all units for the player (optimistic default). This ensures
            backward compatibility and allows normal movement before network system is invoked.
        """
        # Optimistic default: return all units if network hasn't been calculated
        if not self._network_calculated:
            return set(self._get_units_by_owner(player))

        self._ensure_network_calculated()  # Lazy recalculation if needed
        return self._get_active_units(player)

    def get_offline_units(self, player: str) -> Set[Tuple[int, int]]:
        """Get all offline units for a player.

        Args:
            player: 'NORTH' or 'SOUTH'

        Returns:
            Set of (row, col) tuples

        Note:
            If network has never been calculated (_network_calculated == False),
            returns empty set (optimistic default - no units are offline).
        """
        # Optimistic default: no offline units if network hasn't been calculated
        if not self._network_calculated:
            return set()

        self._ensure_network_calculated()  # Lazy recalculation if needed
        all_units = set(self._get_units_by_owner(player))
        online_units = self.get_online_units(player)
        return all_units - online_units

    def get_network_active_relays(self, player: str) -> Set[Tuple[int, int]]:
        """Get all relays/swift relays that are online and can propagate.

        Args:
            player: 'NORTH' or 'SOUTH'

        Returns:
            Set of (row, col) tuples
        """
        self._ensure_network_calculated()  # Lazy recalculation if needed
        online_units = self.get_online_units(player)
        active_relays = set()

        for row, col in online_units:
            unit = self._get_unit(row, col)
            if unit:
                unit_type = getattr(unit, 'unit_type', None)
                if unit_type in (constants.UNIT_RELAY, constants.UNIT_SWIFT_RELAY):
                    if self._is_relay_online(row, col):
                        active_relays.add((row, col))

        return active_relays

    def is_ray_covered(self, row: int, col: int, player: str) -> bool:
        """Check if a square is covered by arsenal/relay rays only (for display).

        This method is used by display code to determine which squares should be
        shown as green (online via rays) vs grey (online only via proximity).

        Args:
            row: Row coordinate (0-19)
            col: Column coordinate (0-24)
            player: 'NORTH' or 'SOUTH'

        Returns:
            True if square is covered by arsenal/relay rays, False otherwise

        Note:
            - This is purely for visual representation purposes
            - Does not affect game mechanics (movement, combat, etc.)
            - Use is_unit_online() for game mechanic queries
            - Returns True for squares covered by ray propagation (steps 1 and 2)
            - Returns False for squares only covered by proximity propagation (step 3)

        Example:
            >>> board = Board()
            >>> board.set_arsenal(10, 10, 'NORTH')
            >>> board.enable_networks()
            >>> board.is_ray_covered(10, 15, 'NORTH')  # on the arsenal ray
            True
            >>> board.is_ray_covered(11, 14, 'NORTH')  # on no ray
            False
            >>> board.is_unit_online(10, 15, 'NORTH')  # a ray-covered square is online
            True
        """
        self._ensure_network_calculated()  # Lazy recalculation if needed
        if player == constants.PLAYER_NORTH:
            return (row, col) in self._ray_coverage_north
        else:
            return (row, col) in self._ray_coverage_south

    # =====================================================================
    # 0.2.2: Victory Condition Detection
    # =====================================================================

    def is_game_over(self) -> bool:
        """Check if game has ended.

        Returns:
            True if game is over (winner determined or draw), False otherwise
        """
        return self._game_state != "ONGOING"

    def _check_victory(self) -> Dict[str, object]:
        """Check victory conditions and update game state.

        The board calls this after every accepted action (a move, an attack,
        the end of a turn, the elimination of an arsenal) and after undo and
        redo, so the game state always follows from the position. A game that
        is won is won at that moment; undoing the winning action reopens it.

        A surrender is the one exception: it is final and is not recomputed.

        Returns:
            Dictionary with victory details:
            - 'game_state': Current game state
            - 'winner': Winning player or None
            - 'victory_condition': Specific condition met or None
            - 'details': Human-readable explanation
        """
        from .victory import check_victory_conditions

        if (
            self._victory_result is not None
            and self._victory_result.get('victory_condition') == 'SURRENDER'
        ):
            return self._victory_result

        result = check_victory_conditions(self)
        self._game_state = result.game_state.value
        self._victory_result = {
            'game_state': result.game_state.value,
            'winner': result.winner,
            'victory_condition': (
                result.victory_condition.value
                if result.victory_condition
                else None
            ),
            'details': result.details
        }

        return self._victory_result

    def handle_surrender(self, player: str) -> None:
        """Handle a player's surrender.

        This method sets the game state to indicate the surrendering player has lost.

        Args:
            player: 'NORTH' or 'SOUTH' - the player who is surrendering

        Raises:
            ValueError: If game is already over or player is invalid
        """
        # Check if game is already over
        if self.is_game_over():
            raise ValueError("Cannot surrender: game is already over")

        # Validate player
        if player not in (constants.PLAYER_NORTH, constants.PLAYER_SOUTH):
            raise ValueError(f"Invalid player: {player}")

        # Determine winner (opponent of surrendering player)
        winner = (
            constants.PLAYER_SOUTH
            if player == constants.PLAYER_NORTH
            else constants.PLAYER_NORTH
        )

        # Update game state
        self._game_state = f"{winner}_WINS"
        self._victory_result = {
            'game_state': self._game_state,
            'winner': winner,
            'victory_condition': 'SURRENDER',
            'details': f"{winner} wins: {player} has surrendered"
        }

    def _has_lost_all_arsenals(self, player: str) -> bool:
        """Check whether a player has lost every arsenal they had.

        True when the player holds no arsenal and at least one of their
        arsenals has been eliminated. A player who never had an arsenal on
        this board has not "lost" one.

        Args:
            player: 'NORTH' or 'SOUTH'

        Returns:
            True if every arsenal of the player has been eliminated
        """
        if self._get_arsenals(player):
            return False
        return any(owner == player for owner in self._destroyed_arsenal_owners.values())

    def _destroy_arsenal(self, row: int, col: int) -> None:
        """Destroy an arsenal at the specified position.

        This is called when a fighting unit moves onto an enemy arsenal.
        The arsenal is removed from the board and the terrain becomes empty.

        Rule 1: a side wins "by the capture of both enemy arsenals, an arsenal
        being neutralised the moment it is occupied". The victory conditions
        are therefore checked here, at once.

        Args:
            row: Row coordinate (0-19)
            col: Column coordinate (0-24)

        Raises:
            ValueError: If position doesn't contain an arsenal
        """
        if self._terrain[row][col] != constants.TERRAIN_ARSENAL:
            raise ValueError(f"No arsenal at position ({row}, {col})")

        # Remember whose arsenal it was, for the victory check and for undo
        owner = self._arsenal_owners.get((row, col))
        if owner is not None:
            self._destroyed_arsenal_owners[(row, col)] = owner

        # Remove arsenal terrain (set to None for empty terrain)
        self._terrain[row][col] = None

        # Remove from arsenal owners dict
        if (row, col) in self._arsenal_owners:
            del self._arsenal_owners[(row, col)]

        # Mark network as dirty for recalculation
        self._network_dirty = True

        # The second arsenal may have just been taken
        self._check_victory()

    def _restore_arsenal(self, row: int, col: int, owner: str) -> None:
        """Put back an eliminated arsenal, as undo of its capture requires.

        Args:
            row: Row coordinate (0-19)
            col: Column coordinate (0-24)
            owner: 'NORTH' or 'SOUTH' - the arsenal's owner
        """
        self.set_arsenal(row, col, owner)
        self._destroyed_arsenal_owners.pop((row, col), None)
        # A game won by this arsenal is not won any more
        self._check_victory()

    # =====================================================================
    # 0.4.0 phase 3.2: the python-chess surface
    # =====================================================================

    @property
    def phase(self) -> str:
        """Return the current phase — 'M' (movement) or 'B' (battle)."""
        return self._current_phase

    @property
    def moves_left(self) -> int:
        """Return how many units the side to move may still move this turn."""
        return constants.MAX_MOVES_PER_TURN - len(self._moved_unit_ids)

    @property
    def attacks_left(self) -> int:
        """Return how many attacks the side to move still has this turn."""
        return constants.MAX_ATTACKS_PER_TURN - self._attacks_this_turn

    @property
    def pending_retreats(self) -> List[Tuple[int, int]]:
        """Return the squares of the units that must retreat before anything else moves."""
        return self._get_retreats_owed()

    @property
    def move_stack(self) -> List[Move]:
        """Return the moves pushed so far, oldest first."""
        return self._move_stack

    def _cached_moves(self, pseudo: bool) -> List[Move]:
        """Return the side to move's moves, generated once per position and kept under its key.

        The key is the position's Zobrist key, which covers every field the rules
        read, so any change to the position — a push, an undo, a unit placed —
        misses the cache by construction, and no mutator has to remember it.

        Args:
            pseudo: True for the turn-law-free list, False for the legal one

        Returns:
            The moves, in the generator's order; the list is the board's, not a copy
        """
        from .zobrist import zobrist_hash

        key = zobrist_hash(self)
        slot = self._pseudo_moves if pseudo else self._legal_moves
        if slot is None or slot[0] != key:
            slot = (key, LegalMoveGenerator(self, pseudo)._generate())
            if pseudo:
                self._pseudo_moves = slot
            else:
                self._legal_moves = slot
        return slot[1]

    @property
    def legal_moves(self) -> LegalMoveGenerator:
        """Return every action the side to move may play now.

        In the movement phase that is one Move per unit-and-destination the
        turn law allows, then the switch to the battle phase and the turn's
        end; in the battle phase one attack Move per target the side may fire
        on, then the pass and the turn's end. The orders come last, so the
        first move listed is always a unit's action. Only a finished game
        yields none: a side that can neither move nor fire may still pass.
        """
        return LegalMoveGenerator(self)

    @property
    def pseudo_legal_moves(self) -> LegalMoveGenerator:
        """Return every action that is sound apart from the turn law.

        Geometry, paths and lines of communication hold; the five-unit limit,
        the moved-this-turn marks and the retreat-first duty are ignored. The
        turn's orders are listed whenever the phase allows one and the game
        is not over, their conditions being turn law entire.
        """
        return LegalMoveGenerator(self, pseudo=True)

    def rejection_for(self, move: Move) -> Optional[RejectionReason]:
        """Return why the side to move may not play this move now, or None when it may.

        One door to the typed refusals for every Move form: the pass, the turn
        end and the phase switch go to their own refusals, a step and an attack
        to theirs.

        Args:
            move: The Move to judge, in any form

        Returns:
            A :class:`~pykrieg.validation.RejectionReason`, or None
        """
        if move.is_pass:
            return self.pass_rejection()
        if move.is_end_turn:
            return self.end_turn_rejection()
        if move.is_phase_change:
            return self.phase_switch_rejection()
        from_square, to_square = _square_pair(move)
        if move.is_attack:
            return self.attack_rejection(square_row(to_square), square_col(to_square))
        return self.move_rejection(
            square_row(from_square), square_col(from_square),
            square_row(to_square), square_col(to_square),
        )

    def is_legal(self, move: Move) -> bool:
        """Return whether the side to move may play this move now."""
        return self.rejection_for(move) is None

    def is_pseudo_legal(self, move: Move) -> bool:
        """Return whether the move is sound for the side to move, turn law aside."""
        if move.is_pass:
            return not self.is_game_over() and self._current_phase == constants.PHASE_BATTLE
        if move.is_phase_change:
            return not self.is_game_over() and self._current_phase == constants.PHASE_MOVEMENT
        if move.is_end_turn:
            return not self.is_game_over()
        from_square, to_square = _square_pair(move)
        from_row, from_col = square_row(from_square), square_col(from_square)
        to_row, to_col = square_row(to_square), square_col(to_square)
        if move.is_attack:
            return self.attack_unit_rejection(to_row, to_col, self._turn) is None
        unit = self._get_unit(from_row, from_col)
        if unit is None or getattr(unit, 'owner', None) != self._turn:
            return False
        return (to_row, to_col) in self._get_legal_moves(from_row, from_col)

    def push(self, move: Move) -> Any:
        """Play a move now, in whichever form it comes.

        A movement-form Move moves a unit in the movement phase, an attack-form
        Move fires in the battle phase; a mismatch raises. The turn's orders
        play the same way: :meth:`Move.pass_attack` declines the attack,
        :meth:`Move.to_battle_phase` switches the phase and
        :meth:`Move.end_turn` ends the turn, so a whole game runs through
        push() and pop() alone. A rejected action raises
        :class:`~pykrieg.validation.IllegalActionError` and consumes nothing.

        Args:
            move: The Move to play, in any form

        Returns:
            The moved Unit (movement form) or the combat-result dictionary (attack form);
            None for the three orders

        Raises:
            IllegalActionError: If the rules reject the action
        """
        if move.is_pass:
            self.pass_attack()
            self._record_push(move)
            return None
        if move.is_end_turn:
            self.end_turn()
            self._record_push(move)
            return None
        if move.is_phase_change:
            self.switch_to_battle_phase()
            self._record_push(move)
            return None
        from_square, to_square = _square_pair(move)
        if move.is_attack:
            if self._current_phase != constants.PHASE_BATTLE:
                raise IllegalActionError('attack', RejectionReason.NOT_BATTLE_PHASE)
            result = self._make_turn_attack(square_row(to_square), square_col(to_square))
            self._record_push(move)
            return result
        if self._current_phase != constants.PHASE_MOVEMENT:
            raise IllegalActionError('move', RejectionReason.NOT_MOVEMENT_PHASE)
        self._make_turn_move(
            square_row(from_square), square_col(from_square),
            square_row(to_square), square_col(to_square),
        )
        self._record_push(move)
        return self._get_unit(square_row(to_square), square_col(to_square))

    def _record_push(self, move: Move) -> None:
        """Put a just-played move on the move stack with the stamp of its own undo record."""
        self._move_stack.append(move)
        self._move_seqs.append(self._undo_redo_manager.current_seq())

    def pop(self) -> Move:
        """Unplay the last pushed move and return it.

        The board returns to the state it had when the move was pushed: every
        action recorded since — a phase switch, a turn end, another pushed move —
        is rewound first, then the move's own record. Actions recorded before the
        push stay. The record is found by its sequence number, so an attack, whose
        record is not a movement, unwinds exactly as a movement does.

        Returns:
            The Move that was pushed last

        Raises:
            IndexError: If no move is on the stack. Also when the move's record has
                already left the undo stack — undone through :meth:`undo`, or trimmed
                by a capped history; the board is then left as it is, and the stack
                entry is consumed.
        """
        if not self._move_stack:
            raise IndexError('pop from an empty move stack')
        move = self._move_stack.pop()
        target = self._move_seqs.pop()
        manager = self._undo_redo_manager
        if manager.current_seq() < target:
            raise IndexError('the undo record for that move has left the history')
        while manager.current_seq() >= target:
            manager.undo(self)
        return move

    def peek(self) -> Move:
        """Return the last pushed move without unplaying it.

        Raises:
            IndexError: If no move is on the stack
        """
        return self._move_stack[-1]

    def outcome(self) -> Optional['Outcome']:
        """Return how the game ended, or None while it is ongoing.

        A defeat by network collapse is reported as
        :attr:`Termination.ARSENALS_CAPTURED` when the loser has lost both
        arsenals, and as :attr:`Termination.NETWORK_COLLAPSE` for the house
        rule of an army with no unit in communication.
        """
        from .victory import Outcome, Termination

        if not self.is_game_over():
            return None
        details = self._victory_result or {}
        winner = cast(Optional[str], details.get('winner'))
        condition = details.get('victory_condition')
        termination: Optional[Termination] = None
        if condition == 'TOTAL_ANNIHILATION':
            termination = Termination.ANNIHILATION
        elif condition == 'NETWORK_COLLAPSE':
            loser = (
                constants.PLAYER_SOUTH
                if winner == constants.PLAYER_NORTH
                else constants.PLAYER_NORTH
            )
            if self._has_lost_all_arsenals(loser):
                termination = Termination.ARSENALS_CAPTURED
            else:
                termination = Termination.NETWORK_COLLAPSE
        elif condition == 'SURRENDER':
            termination = Termination.SURRENDER
        return Outcome(termination, winner)

    def result(self) -> str:
        """Return the traditional score string — '1-0', '0-1', '1/2-1/2' — or '*' while ongoing."""
        outcome = self.outcome()
        if outcome is None:
            return '*'
        return outcome.result()

    def is_repetition(self, count: int = 3) -> bool:
        """Return whether the position has occurred `count` times in this game, now included.

        The game has no repetition rule; this is the engine's predicate, the way
        python-chess's is_repetition() is, for a search that wants to see a
        shuffle. Two positions are the same when their Zobrist keys are (see
        :func:`pykrieg.zobrist.zobrist_hash`): the turn number does not count.

        The whole undo history is walked back and replayed, so the cost grows
        with the game, and a history trimmed by a cap cannot show what it no
        longer holds. The board is exactly as it was afterwards, a pending redo
        stack included. A search that asks at every node keeps its own keys.

        Args:
            count: How many occurrences, the current one included, make a repetition

        Returns:
            True when the position has occurred at least ``count`` times
        """
        from .zobrist import zobrist_hash

        current = zobrist_hash(self)
        manager = self._undo_redo_manager
        seen = 1
        walked = 0
        try:
            while seen < count and manager.can_undo():
                manager.undo(self)
                walked += 1
                if zobrist_hash(self) == current:
                    seen += 1
        finally:
            for _ in range(walked):
                manager.redo(self)
        return seen >= count

    def status(self) -> Status:
        """Return the position's validity flags — checking instead of raising.

        Flags: a unit standing on a mountain, an arsenal without an owner,
        a retreat that is owed with no unit on the square to make it.
        """
        status = Status.VALID
        for row, col in self._get_all_units():
            if self._terrain[row][col] == constants.TERRAIN_MOUNTAIN:
                status |= Status.UNIT_ON_MOUNTAIN
        for owner in self._arsenal_owners.values():
            if owner is None:
                status |= Status.ARSENAL_WITHOUT_OWNER
        for row, col in list(self._units_must_retreat) + list(self._pending_retreats):
            if self._get_unit(row, col) is None:
                status |= Status.INCONSISTENT_RETREAT
        return status

    def unit_at(self, square: IntoSquare) -> Optional[object]:
        """Return the unit on a square given in any accepted form, or None."""
        square_value = coerce_square(square)
        return self._get_unit(square_row(square_value), square_col(square_value))

    def remove_unit(self, square: IntoSquare) -> Optional[object]:
        """Remove and return the unit on a square given in any accepted form, or None."""
        square_value = coerce_square(square)
        row, col = square_row(square_value), square_col(square_value)
        unit = self._get_unit(row, col)
        self.clear_square(row, col)
        return unit

    def unit_map(self) -> Dict[Square, object]:
        """Return every unit on the board, keyed by its Square."""
        return {
            square(row, col): unit
            for (row, col), unit in self._get_all_units().items()
        }

    def terrain_at(self, square: IntoSquare) -> Optional[str]:
        """Return the terrain of a square given in any accepted form, or None."""
        square_value = coerce_square(square)
        return self._get_terrain(square_row(square_value), square_col(square_value))

    def copy(self, stack: bool = True) -> 'Board':
        """Return an independent copy of the board.

        Units, moves and recorded actions are immutable and shared; every
        container is the copy's own, so neither board's moves reach the other.
        With ``stack=False`` the history stays behind — nothing to undo, redo or
        pop — for a search that copies at a root and pushes below the copy, the
        way python-chess's ``copy(stack=False)`` serves one.

        Args:
            stack: Whether the undo history and the move stack travel with the copy

        Returns:
            A new Board holding the same position, turn state and rules
        """
        from .undo_redo import UndoRedoManager

        clone = Board.__new__(Board)
        for name, value in self.__dict__.items():
            if name in ('_board', '_terrain'):
                # The two grids hold units, terrain names or None: a row of references is a copy
                cloned: Any = [list(row) for row in value]
            elif isinstance(value, UndoRedoManager):
                cloned = value.copy()
            else:
                cloned = _cloned(value)
            clone.__dict__[name] = cloned
        if not stack:
            clone._undo_redo_manager = UndoRedoManager(
                max_history=self._undo_redo_manager.max_history
            )
            clone._move_stack = []
            clone._move_seqs = []
        return clone

    def transform(self, function: Callable[[Square], Square]) -> 'Board':
        """Remap every square through function, in place — units, terrain and arsenals travel.

        Owners travel with their squares and the side to move keeps the move.
        Retreats that are owed stay owed, remapped to the new squares; the
        identity-keyed bookkeeping (units already moved, the undo history)
        resets.

        Args:
            function: A one-to-one mapping from Square to Square

        Returns:
            This board, transformed

        Raises:
            ValueError: If two squares map onto one
        """
        mapped = {sq: function(sq) for sq in SQUARES}
        if len(set(mapped.values())) != len(mapped):
            raise ValueError('the square mapping must be one-to-one')
        from .undo_redo import UndoRedoManager

        def remap(pos: Tuple[int, int]) -> Tuple[int, int]:
            """Remaps one coordinate pair through the mirror's square table."""
            target = mapped[square(pos[0], pos[1])]
            return (square_row(target), square_col(target))

        new_grid: List[List[Any]] = [[None] * self._cols for _ in range(self._rows)]
        new_terrain: List[List[Optional[str]]] = [
            [None] * self._cols for _ in range(self._rows)
        ]
        for row in range(self._rows):
            for col in range(self._cols):
                new_row, new_col = remap((row, col))
                new_grid[new_row][new_col] = self._board[row][col]
                new_terrain[new_row][new_col] = self._terrain[row][col]
        self._board = new_grid
        self._terrain = new_terrain
        self._arsenal_owners = {
            remap(pos): owner for pos, owner in self._arsenal_owners.items()
        }
        self._destroyed_arsenal_owners = {
            remap(pos): owner
            for pos, owner in self._destroyed_arsenal_owners.items()
        }
        self._pending_retreats = [remap(pos) for pos in self._pending_retreats]
        self._units_must_retreat = {remap(pos) for pos in self._units_must_retreat}
        self._moves_made = [
            (remap((fr, fc)) + remap((tr, tc)))
            for (fr, fc, tr, tc) in self._moves_made
        ]
        self._attack_target = remap(self._attack_target) if self._attack_target else None
        # Identity-keyed and per-turn bookkeeping cannot survive the remap
        self._moved_units = set()
        self._moved_unit_ids = set()
        self._retreated_unit_ids = set()
        self._move_stack = []
        self._move_seqs = []
        self._undo_redo_manager = UndoRedoManager(
            max_history=self._undo_redo_manager.max_history
        )
        self._last_retreat_captures = []
        self._network_dirty = True
        for cache in (
            self._active_north, self._active_south, self._relay_online_status,
            self._proximity_checked, self._adjacency_checked,
            self._network_coverage_north, self._network_coverage_south,
            self._ray_coverage_north, self._ray_coverage_south,
        ):
            cache.clear()
        self._check_victory()
        return self

    def mirror(self) -> 'Board':
        """Swap North and South in place: squares flip across the midline, owners swap."""
        from .pieces import Unit

        def swap_owner(owner: str) -> str:
            """Return the opposing player."""
            return (
                constants.PLAYER_SOUTH
                if owner == constants.PLAYER_NORTH
                else constants.PLAYER_NORTH
            )

        self.transform(square_mirror)
        for pos, owner in list(self._arsenal_owners.items()):
            self._arsenal_owners[pos] = swap_owner(owner)
        for pos, owner in list(self._destroyed_arsenal_owners.items()):
            self._destroyed_arsenal_owners[pos] = swap_owner(owner)
        for row in range(self._rows):
            for col in range(self._cols):
                unit = self._board[row][col]
                if unit is not None:
                    self._board[row][col] = Unit.from_symbol(unit.symbol().swapcase())
        self._turn = swap_owner(self._turn)
        self._check_victory()
        return self

    def __str__(self) -> str:
        """Render the position as 20 plain-text rows, one character per square.

        Units render as their FEN letters (lowercase is South); terrain as
        '^' mountain, '+' pass, '#' fortress; arsenals as 'A' (North) or
        'a' (South); empty squares as '.'.
        """
        terrain_marks = {
            constants.TERRAIN_MOUNTAIN: '^',
            constants.TERRAIN_MOUNTAIN_PASS: '+',
            constants.TERRAIN_FORTRESS: '#',
        }
        lines: List[str] = []
        for row in range(self._rows):
            cells: List[str] = []
            for col in range(self._cols):
                unit = self._board[row][col]
                if unit is not None:
                    cells.append(unit.symbol())
                elif self._terrain[row][col] is not None:
                    mark = self._terrain[row][col]
                    cells.append(terrain_marks.get(mark, '?') if mark else '?')
                elif (row, col) in self._arsenal_owners:
                    north_holds = self._arsenal_owners[(row, col)] == constants.PLAYER_NORTH
                    cells.append('A' if north_holds else 'a')
                else:
                    cells.append('.')
            lines.append(''.join(cells))
        return '\n'.join(lines)

    def __repr__(self) -> str:
        """Return a short state line for debugging."""
        return (
            f'Board(turn={self._turn!r}, phase={self._current_phase!r}, '
            f'turn_number={self._turn_number})'
        )

    # =====================================================================
    # 0.4.0 phase 3.3: the format methods
    # =====================================================================

    def fen(self) -> str:
        """Return the FEN string of the position and its turn state."""
        return board_to_fen(self)

    def set_fen(self, fen_string: str) -> None:
        """Replace the board's state with the position a FEN string describes.

        The rule options the board already carries stay — a FEN string cannot
        carry them. The move stack and the undo history reset: a FEN names a
        position, not a game.

        Args:
            fen_string: The FEN string (the 25-part form; the older shorter
                forms :func:`pykrieg.fen.fen_to_board` accepts are accepted
                here too)

        Raises:
            ValueError: If the string is not a FEN this board can take
        """
        parsed = self.from_fen(fen_string, ruleset=self._ruleset)
        self._adopt(parsed)

    @classmethod
    def from_fen(cls, fen_string: str, ruleset: Optional[RuleSet] = None) -> 'Board':
        """Build a board from a FEN string.

        Args:
            fen_string: The FEN string
            ruleset: The rule options to play under; None takes the defaults

        Returns:
            A new Board

        Raises:
            ValueError: If the string is not a FEN this board can take
        """
        return fen_to_board(fen_string, ruleset=ruleset)

    def kfen(self) -> str:
        """Return the KFEN document of the position and its history, as JSON text."""
        from .kfen import build_kfen_document, kfen_dumps
        return kfen_dumps(build_kfen_document(self))

    def set_kfen(self, kfen_text: str) -> None:
        """Replace the board's state with the game a KFEN document describes.

        The document carries the rule options, so they travel with it, and
        its history becomes the board's own — a KFEN names a game, not just
        a position.

        Args:
            kfen_text: The JSON text of a KFEN document

        Raises:
            ValueError: If the text is not a KFEN document this board can take
        """
        parsed = self.from_kfen(kfen_text)
        self._adopt(parsed)

    @classmethod
    def from_kfen(cls, kfen_text: str) -> 'Board':
        """Build a board from the JSON text of a KFEN document.

        Args:
            kfen_text: The JSON text of a KFEN document

        Returns:
            A new Board, with the document's rules and history

        Raises:
            ValueError: If the text is not a KFEN document this board can take
        """
        from .kfen import kfen_loads, reconstruct_board_from_history
        document = kfen_loads(kfen_text)
        return reconstruct_board_from_history(document)

    def _adopt(self, other: 'Board') -> None:
        """Take over another board's state wholesale; its objects are shareable."""
        self.__dict__.clear()
        self.__dict__.update(other.__dict__)

    # =====================================================================
    # Deprecated spellings — the 0.4.x deprecation wave; removal in 0.5.0.
    # Each warns and delegates to the private implementation beside it.
    # =====================================================================

    def get_unit(self, row: int, col: int) -> Optional[object]:
        """Deprecated spelling of unit_at(); warns and delegates."""
        warnings.warn('get_unit() is deprecated; use unit_at()', DeprecationWarning, stacklevel=2)
        return self._get_unit(row, col)

    def get_unit_type(self, row: int, col: int) -> Optional[str]:
        """Deprecated spelling of unit_at().unit_type; warns and delegates."""
        warnings.warn(
            'get_unit_type() is deprecated; use unit_at() and read unit_type',
            DeprecationWarning, stacklevel=2)
        return self._get_unit_type(row, col)

    def get_unit_owner(self, row: int, col: int) -> Optional[str]:
        """Deprecated spelling of unit_at().owner; warns and delegates."""
        warnings.warn(
            'get_unit_owner() is deprecated; use unit_at() and read owner',
            DeprecationWarning, stacklevel=2)
        return self._get_unit_owner(row, col)

    def get_all_units(self) -> Dict[Tuple[int, int], object]:
        """Deprecated spelling of unit_map(); warns and delegates."""
        warnings.warn(
            'get_all_units() is deprecated; use unit_map()', DeprecationWarning, stacklevel=2)
        return self._get_all_units()

    def get_units_by_type(self, unit_type: str) -> List[Tuple[int, int]]:
        """Deprecated spelling of unit_map(); warns and delegates."""
        warnings.warn(
            'get_units_by_type() is deprecated; use unit_map()', DeprecationWarning, stacklevel=2)
        return self._get_units_by_type(unit_type)

    def get_units_by_owner(self, owner: str) -> List[Tuple[int, int]]:
        """Deprecated spelling of unit_map(); warns and delegates."""
        warnings.warn(
            'get_units_by_owner() is deprecated; use unit_map()', DeprecationWarning, stacklevel=2)
        return self._get_units_by_owner(owner)

    def get_units_must_retreat(self) -> List[Tuple[int, int]]:
        """Deprecated spelling of pending_retreats; warns and delegates."""
        warnings.warn(
            'get_units_must_retreat() is deprecated; use pending_retreats',
            DeprecationWarning, stacklevel=2)
        return self._get_units_must_retreat()

    def has_pending_retreat(self, row: int, col: int) -> bool:
        """Deprecated spelling of pending_retreats; warns and delegates."""
        warnings.warn(
            'has_pending_retreat() is deprecated; use pending_retreats',
            DeprecationWarning, stacklevel=2)
        return self._has_pending_retreat(row, col)

    def is_unit_in_retreat(self, row: int, col: int) -> bool:
        """Deprecated spelling of pending_retreats; warns and delegates."""
        warnings.warn(
            'is_unit_in_retreat() is deprecated; use pending_retreats',
            DeprecationWarning, stacklevel=2)
        return self._is_unit_in_retreat(row, col)

    def get_moves_this_turn(self) -> int:
        """Deprecated spelling of moves_left; warns and delegates."""
        warnings.warn(
            'get_moves_this_turn() is deprecated; use 5 - moves_left',
            DeprecationWarning, stacklevel=2)
        return self._get_moves_this_turn()

    def get_attacks_this_turn(self) -> int:
        """Deprecated spelling of attacks_left; warns and delegates."""
        warnings.warn(
            'get_attacks_this_turn() is deprecated; use 1 - attacks_left',
            DeprecationWarning, stacklevel=2)
        return self._get_attacks_this_turn()

    def get_legal_moves(self, row: int, col: int) -> List[Tuple[int, int]]:
        """Deprecated spelling of legal_moves; warns and delegates."""
        warnings.warn(
            'get_legal_moves() is deprecated; use legal_moves', DeprecationWarning, stacklevel=2)
        return self._get_legal_moves(row, col)

    def get_attack_target(self) -> Optional[Tuple[int, int]]:
        """Deprecated spelling of move_stack; warns and delegates."""
        warnings.warn(
            'get_attack_target() is deprecated; use move_stack', DeprecationWarning, stacklevel=2)
        return self._get_attack_target()

    def can_move_more(self) -> bool:
        """Deprecated spelling of moves_left; warns and delegates."""
        warnings.warn(
            'can_move_more() is deprecated; use moves_left', DeprecationWarning, stacklevel=2)
        return self._can_move_more()

    def can_attack_more(self) -> bool:
        """Deprecated spelling of attacks_left; warns and delegates."""
        warnings.warn(
            'can_attack_more() is deprecated; use attacks_left', DeprecationWarning, stacklevel=2)
        return self._can_attack_more()

    def is_legal_move(self, from_row: int, from_col: int,
                      to_row: int, to_col: int) -> bool:
        """Deprecated spelling of is_legal(); warns and delegates."""
        warnings.warn(
            'is_legal_move() is deprecated; use is_legal(Move)', DeprecationWarning, stacklevel=2)
        return self._is_legal_move(from_row, from_col, to_row, to_col)

    def make_move(self, from_row: int, from_col: int,
                  to_row: int, to_col: int) -> object:
        """Deprecated spelling of push(); warns and delegates."""
        warnings.warn(
            'make_move() is deprecated; build a Move and push() it',
            DeprecationWarning, stacklevel=2)
        return self._make_move(from_row, from_col, to_row, to_col)

    def validate_move(self, from_row: int, from_col: int,
                      to_row: int, to_col: int) -> bool:
        """Deprecated spelling of move_rejection(); warns and delegates."""
        warnings.warn(
            'validate_move() is deprecated; use move_rejection()', DeprecationWarning, stacklevel=2)
        return self._validate_move(from_row, from_col, to_row, to_col)

    def validate_attack(self, target_row: int, target_col: int) -> bool:
        """Deprecated spelling of attack_rejection(); warns and delegates."""
        warnings.warn(
            'validate_attack() is deprecated; use attack_rejection()',
            DeprecationWarning, stacklevel=2)
        return self._validate_attack(target_row, target_col)

    def validate_pass(self) -> bool:
        """Deprecated spelling of pass_rejection(); warns and delegates."""
        warnings.warn(
            'validate_pass() is deprecated; use pass_rejection()', DeprecationWarning, stacklevel=2)
        return self._validate_pass()

    def validate_end_turn(self) -> bool:
        """Deprecated spelling of end_turn_rejection(); warns and delegates."""
        warnings.warn(
            'validate_end_turn() is deprecated; use end_turn_rejection()',
            DeprecationWarning, stacklevel=2)
        return self._validate_end_turn()

    @staticmethod
    def spreadsheet_to_tuple(coord: str) -> Tuple[int, int]:
        """Deprecated spelling of parse_square(); warns and delegates."""
        warnings.warn(
            'spreadsheet_to_tuple() is deprecated; use parse_square(),'
            ' square_row() and square_col()',
            DeprecationWarning, stacklevel=2)
        return Board._spreadsheet_to_tuple(coord)

    @staticmethod
    def tuple_to_spreadsheet(row: int, col: int) -> str:
        """Deprecated spelling of square_name(); warns and delegates."""
        warnings.warn(
            'tuple_to_spreadsheet() is deprecated; use square_name()',
            DeprecationWarning, stacklevel=2)
        return Board._tuple_to_spreadsheet(row, col)

    def make_turn_move(self, from_row: int, from_col: int,
                       to_row: int, to_col: int) -> Tuple[object, bool]:
        """Deprecated spelling of push(); warns and delegates."""
        warnings.warn(
            'make_turn_move() is deprecated; build a Move and push() it',
            DeprecationWarning, stacklevel=2)
        return self._make_turn_move(from_row, from_col, to_row, to_col)

    def make_turn_attack(self, target_row: int, target_col: int) -> Dict[str, object]:
        """Deprecated spelling of push(Move.attack()); warns and delegates."""
        warnings.warn(
            'make_turn_attack() is deprecated; build Move.attack() and push() it',
            DeprecationWarning, stacklevel=2)
        return self._make_turn_attack(target_row, target_col)
