"""The Move value type — one board action, a from-square and a to-square.
Immutable, hashable and totally ordered; notation() renders '11F 11G', the protocol's '11F11G'.
Board.push() consumes moves; parsers build them with Move.parse_notation().
"""

from dataclasses import dataclass

from .squares import IntoSquare, Square, coerce_square, parse_square, square_name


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
