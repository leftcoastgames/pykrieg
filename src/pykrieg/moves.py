"""The Move value type — one action on a turn, from a unit's step to the turn's own end.
Immutable, hashable and totally ordered; notation() renders for players, compact() for the wire.
Board.push() consumes every form; parsers build them with Move.parse_notation().
"""

import functools
from dataclasses import dataclass
from typing import TYPE_CHECKING, Dict, Iterator, List, Literal, Optional, Tuple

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

MoveKind = Literal['move', 'attack', 'pass', 'end_turn', 'phase']
"""Which action a Move is: a unit's step, an attack on a square, or one of the turn's orders."""

SQUARE_KINDS: Tuple[MoveKind, ...] = ('move', 'attack')
"""The forms that name squares; the others name none."""

_KIND_RANK: Dict[str, int] = {'move': 0, 'attack': 1, 'pass': 2, 'end_turn': 3, 'phase': 4}
_NOTATION: Dict[MoveKind, str] = {
    'pass': 'pass', 'end_turn': 'end turn', 'phase': 'to battle phase',
}
_COMPACT: Dict[MoveKind, str] = {'pass': 'pass', 'end_turn': 'endturn', 'phase': 'phase'}
_REPR_FACTORY: Dict[MoveKind, str] = {
    'pass': 'pass_attack', 'end_turn': 'end_turn', 'phase': 'to_battle_phase',
}


@dataclass(frozen=True)
@functools.total_ordering
class Move:
    """One action on a turn: a unit's step, an attack on a square, or one of the turn's orders.

    A step names a from-square and a to-square, each in any accepted square form.
    An attack names one square, its target, twice. A pass, a turn end and the
    switch to the battle phase name no square at all: they are the orders a turn
    is made of beside its moves, and the rules refuse or allow them like moves.

    >>> move = Move('11F', '11G')
    >>> move.notation()
    '11F 11G'
    >>> Move.pass_attack().is_pass
    True
    """

    from_square: Optional[Square]
    to_square: Optional[Square]
    kind: MoveKind = 'move'

    def __post_init__(self) -> None:
        """Coerce the squares of a square form, and refuse a malformed Move."""
        if self.kind not in _KIND_RANK:
            raise ValueError(f"Invalid move kind: {self.kind!r}")
        if self.kind not in SQUARE_KINDS:
            if self.from_square is not None or self.to_square is not None:
                raise ValueError(f"A {self.kind} names no square")
            return
        from_value, to_value = self.from_square, self.to_square
        if from_value is None or to_value is None:
            raise ValueError(f"A {self.kind} names two squares")
        from_square = coerce_square(from_value)
        to_square = coerce_square(to_value)
        object.__setattr__(self, "from_square", from_square)
        object.__setattr__(self, "to_square", to_square)
        if self.kind == 'attack':
            if from_square != to_square:
                raise ValueError("The attack form names one square, its target")
        elif from_square == to_square:
            # From and to naming the same square is the attack form
            object.__setattr__(self, "kind", 'attack')

    # ---------------------------------------------------------------------
    # The constructors

    @classmethod
    def attack(cls, target: IntoSquare) -> "Move":
        """Build the attack form — a move that names one square as its target.

        The rules fire every unit able to reach the target; the attack names
        the square, not the firer.

        >>> Move.attack('11G').is_attack
        True
        """
        target_square = coerce_square(target)
        return cls(target_square, target_square, 'attack')

    @classmethod
    def pass_attack(cls) -> "Move":
        """Build the pass — the battle phase's attack, declined.

        Legal in the battle phase, once, while no unit of the side owes a retreat.

        >>> Move.pass_attack().compact()
        'pass'
        """
        return cls(None, None, 'pass')

    @classmethod
    def end_turn(cls) -> "Move":
        """Build the turn's end — the order that hands the turn to the other side.

        Legal in the movement phase at any time, and in the battle phase once
        the attack has been made or passed.

        >>> Move.end_turn().notation()
        'end turn'
        """
        return cls(None, None, 'end_turn')

    @classmethod
    def to_battle_phase(cls) -> "Move":
        """Build the switch to the battle phase — the movement phase, declared done.

        Legal in the movement phase while no unit of the side owes a retreat.

        >>> Move.to_battle_phase().is_phase_change
        True
        """
        return cls(None, None, 'phase')

    # ---------------------------------------------------------------------
    # The form

    def _squares(self) -> Tuple[Square, Square]:
        """Return the from and to squares of a square form; an order names none and never asks."""
        if self.from_square is None or self.to_square is None:
            raise ValueError(f"{self!r} names no square")
        return self.from_square, self.to_square

    @property
    def is_attack(self) -> bool:
        """True when this is the attack form — a single square named as the target."""
        return self.kind == 'attack'

    @property
    def is_pass(self) -> bool:
        """True when this is the pass of the battle phase."""
        return self.kind == 'pass'

    @property
    def is_end_turn(self) -> bool:
        """True when this is the turn's end."""
        return self.kind == 'end_turn'

    @property
    def is_phase_change(self) -> bool:
        """True when this is the switch to the battle phase."""
        return self.kind == 'phase'

    @property
    def is_turn_order(self) -> bool:
        """True when this is one of the three orders — a pass, a turn end, a phase switch."""
        return self.kind not in SQUARE_KINDS

    @property
    def target_square(self) -> Optional[Square]:
        """Return the square an attack names; None for every other form."""
        return self.to_square if self.is_attack else None

    # ---------------------------------------------------------------------
    # Rendering and parsing

    def notation(self) -> str:
        """Render the move for a player; the turn's orders read as words.

        >>> Move((5, 10), (6, 10)).notation()
        '11F 11G'
        >>> Move.attack('11G').notation()
        '11G'
        >>> Move.to_battle_phase().notation()
        'to battle phase'
        """
        if self.is_turn_order:
            return _NOTATION[self.kind]
        from_square, to_square = self._squares()
        if self.is_attack:
            return square_name(to_square)
        return f"{square_name(from_square)} {square_name(to_square)}"

    def compact(self) -> str:
        """Render the move in the protocol's compact form — one token, no spaces.

        A step is its two squares; an attack repeats its target square; the
        turn's orders are their words. Every form round-trips through
        :meth:`parse_notation`.

        >>> Move((5, 10), (6, 10)).compact()
        '11F11G'
        >>> Move.attack('11G').compact()
        '11G11G'
        >>> Move.end_turn().compact()
        'endturn'
        """
        if self.is_turn_order:
            return _COMPACT[self.kind]
        from_square, to_square = self._squares()
        if self.is_attack:
            name = square_name(to_square)
            return f'{name}{name}'
        return f'{square_name(from_square)}{square_name(to_square)}'

    @classmethod
    def parse_notation(cls, text: str) -> "Move":
        """Parse any rendered form: '11F 11G', '11F11G', a lone square, or an order's word.

        >>> Move.parse_notation('11F 11G').to_square
        160
        >>> Move.parse_notation('11G').is_attack
        True
        >>> Move.parse_notation('endturn').is_end_turn
        True
        """
        compact = text.strip()
        if not compact:
            raise ValueError(f"Invalid move notation: {text!r}")
        lowered = compact.lower()
        for kind, word in _COMPACT.items():
            if lowered == word or lowered == _NOTATION[kind]:
                return cls(None, None, kind)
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
        """Return an eval-shape repr, naming both squares or the order."""
        if self.is_turn_order:
            return f"Move.{_REPR_FACTORY[self.kind]}()"
        from_square, to_square = self._squares()
        return f"Move('{square_name(from_square)}' -> '{square_name(to_square)}')"

    # ---------------------------------------------------------------------
    # Order

    def _order_key(self) -> Tuple[int, int, int, int]:
        """Steps first by their squares, then attacks by theirs, then the orders by kind."""
        group = 2 if self.is_turn_order else (0 if self.kind == 'move' else 1)
        return (group, self.from_square or 0, self.to_square or 0, _KIND_RANK[self.kind])

    def __lt__(self, other: object) -> bool:
        """Order moves by form, then by their squares: steps, attacks, and the orders last."""
        if not isinstance(other, Move):
            return NotImplemented
        return self._order_key() < other._order_key()


class LegalMoveGenerator:
    """The actions the side to move may play — iterable, sized and membership-testable.

    :attr:`pykrieg.board.Board.legal_moves` builds the turn-law-filtered form;
    :attr:`pykrieg.board.Board.pseudo_legal_moves` the geometry-only form. The
    turn's orders — the pass, the turn end, the switch to the battle phase —
    come after the moves, so the first move listed is always a unit's action.
    The board keeps each list under the position's key, so ``len()``, the
    iteration and a membership test on one position generate the moves once.
    """

    def __init__(self, board: 'Board', pseudo: bool = False) -> None:
        """Hold the board; the moves generate lazily on first use."""
        self._board = board
        self._pseudo = pseudo

    def _generate(self) -> List[Move]:
        """Compute every action the board's phase and this generator's mode allow."""
        board = self._board
        pseudo = self._pseudo
        moves: List[Move] = []
        if board.is_game_over():
            return moves
        if board.current_phase == constants.PHASE_MOVEMENT:
            for from_row, from_col in board.get_units_by_owner(board.turn):
                for to_row, to_col in board.get_legal_moves(from_row, from_col):
                    rejected = board.move_rejection(from_row, from_col, to_row, to_col)
                    if pseudo or rejected is None:
                        moves.append(Move(square(from_row, from_col), square(to_row, to_col)))
            # The movement phase may be declared done at any time
            if pseudo or board.phase_switch_rejection() is None:
                moves.append(Move.to_battle_phase())
        else:
            enemy = (
                constants.PLAYER_SOUTH
                if board.turn == constants.PLAYER_NORTH
                else constants.PLAYER_NORTH
            )
            for row, col in board.get_units_by_owner(enemy):
                if pseudo or board.attack_rejection(row, col) is None:
                    moves.append(Move.attack(square(row, col)))
            # The battle phase's attack may be declined
            if pseudo or board.pass_rejection() is None:
                moves.append(Move.pass_attack())
        if pseudo or board.end_turn_rejection() is None:
            moves.append(Move.end_turn())
        return moves

    def _moves(self) -> List[Move]:
        """The moves, asked of the board, which keeps them under the position's key."""
        return self._board._cached_moves(self._pseudo)

    def __iter__(self) -> Iterator[Move]:
        """Iterate the moves."""
        return iter(self._moves())

    def __len__(self) -> int:
        """Return how many moves are available."""
        return len(self._moves())

    def __contains__(self, move: object) -> bool:
        """Return whether move is among the available moves."""
        return move in self._moves()

    def __bool__(self) -> bool:
        """Return whether any move is available.

        Only a finished game has none: a side that can neither move nor fire
        may still pass, and end its turn.
        """
        return bool(self._moves())

    def __repr__(self) -> str:
        """Return the available count for a quick look."""
        return f'<LegalMoveGenerator ({len(self._moves())} moves)>'
