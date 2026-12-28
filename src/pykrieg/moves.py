"""The Move value type — one board action, a from-square and a to-square.
Immutable, hashable and totally ordered; notation() renders '11F 11G', the protocol's '11F11G'.
Board.push() consumes moves; parsers build them with Move.parse_notation().
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Iterator, List

from . import constants
from .squares import (
    IntoSquare,
    Square,
    coerce_square,
    parse_square,
    square,
    square_name,
)

if TYPE_CHECKING:
    from .board import Board


@dataclass(frozen=True, order=True)
class Move:
    """One action on the board: a from-square and a to-square, each in any accepted square form.

    >>> move = Move('11F', '11G')
    >>> move.notation()
    '11F 11G'
    """

    from_square: Square
    to_square: Square

    def __post_init__(self) -> None:
        """Coerce both squares into Square form."""
        object.__setattr__(self, "from_square", coerce_square(self.from_square))
        object.__setattr__(self, "to_square", coerce_square(self.to_square))

    @classmethod
    def attack(cls, target: IntoSquare) -> "Move":
        """Build the attack form — a move that names one square as its target.

        The rules fire every unit able to reach the target; the attack names
        the square, not the firer.

        >>> Move.attack('11G').is_attack
        True
        """
        target_square = coerce_square(target)
        return cls(target_square, target_square)

    @property
    def is_attack(self) -> bool:
        """True when this is the attack form — from and to name the same square."""
        return self.from_square == self.to_square

    @property
    def target_square(self) -> Square:
        """Return the square an attack names; meaningful only in the attack form."""
        return self.to_square

    def notation(self) -> str:
        """Render the move; the attack form names its single square, a move renders 'from to'.

        >>> Move((5, 10), (6, 10)).notation()
        '11F 11G'
        >>> Move.attack('11G').notation()
        '11G'
        """
        if self.is_attack:
            return square_name(self.to_square)
        return f"{square_name(self.from_square)} {square_name(self.to_square)}"

    def compact(self) -> str:
        """Render the move in the protocol's compact square form — no spaces.

        The attack form repeats its target square, so it round-trips through
        :meth:`parse_notation`.

        >>> Move((5, 10), (6, 10)).compact()
        '11F11G'
        >>> Move.attack('11G').compact()
        '11G11G'
        """
        if self.is_attack:
            name = square_name(self.to_square)
            return f'{name}{name}'
        return f'{square_name(self.from_square)}{square_name(self.to_square)}'

    @classmethod
    def parse_notation(cls, text: str) -> "Move":
        """Parse '11F 11G', the protocol's compact '11F11G', or a lone square (the attack form).

        >>> Move.parse_notation('11F 11G').to_square
        160
        >>> Move.parse_notation('11G').is_attack
        True
        """
        compact = text.strip()
        if not compact:
            raise ValueError(f"Invalid move notation: {text!r}")
        if " " in compact:
            parts = compact.split()
            if len(parts) != 2:
                raise ValueError(f"Invalid move notation: {text!r}")
            return cls(parse_square(parts[0]), parse_square(parts[1]))
        if len(compact) in (2, 3):
            return cls.attack(compact)
        if len(compact) in (4, 5, 6):
            half = len(compact) // 2
            return cls(parse_square(compact[:half]), parse_square(compact[half:]))
        raise ValueError(f"Invalid move notation: {text!r}")

    def __repr__(self) -> str:
        """Return an eval-shape repr naming both squares."""
        return f"Move('{square_name(self.from_square)}' -> '{square_name(self.to_square)}')"


class LegalMoveGenerator:
    """The actions the side to move may play — iterable, sized and membership-testable.

    :attr:`pykrieg.board.Board.legal_moves` builds the turn-law-filtered form;
    :attr:`pykrieg.board.Board.pseudo_legal_moves` the geometry-only form.
    """

    def __init__(self, board: 'Board', pseudo: bool = False) -> None:
        """Hold the board; the moves generate lazily on first use."""
        self._board = board
        self._pseudo = pseudo

    def _generate(self) -> List[Move]:
        """Compute every action the board's phase and this generator's mode allow."""
        board = self._board
        moves: List[Move] = []
        if board.current_phase == constants.PHASE_MOVEMENT:
            for from_row, from_col in board.get_units_by_owner(board.turn):
                for to_row, to_col in board.get_legal_moves(from_row, from_col):
                    rejected = board.move_rejection(from_row, from_col, to_row, to_col)
                    if self._pseudo or rejected is None:
                        moves.append(Move(square(from_row, from_col), square(to_row, to_col)))
        else:
            enemy = (
                constants.PLAYER_SOUTH
                if board.turn == constants.PLAYER_NORTH
                else constants.PLAYER_NORTH
            )
            for row, col in board.get_units_by_owner(enemy):
                if self._pseudo or board.attack_rejection(row, col) is None:
                    moves.append(Move.attack(square(row, col)))
        return moves

    def __iter__(self) -> Iterator[Move]:
        """Iterate the moves."""
        return iter(self._generate())

    def __len__(self) -> int:
        """Return how many moves are available."""
        return len(self._generate())

    def __contains__(self, move: object) -> bool:
        """Return whether move is among the available moves."""
        return move in self._generate()

    def __bool__(self) -> bool:
        """Return whether any move is available."""
        return len(self._generate()) > 0

    def __repr__(self) -> str:
        """Return the available count for a quick look."""
        return f'<LegalMoveGenerator ({len(self._generate())} moves)>'
