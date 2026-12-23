"""The Move value type — one board action, a from-square and a to-square.
Immutable, hashable and totally ordered; notation() renders '11F 11G', the protocol's '11F11G'.
Board.push() consumes moves; parsers build them with Move.parse_notation().
"""

from dataclasses import dataclass

from .squares import Square, coerce_square, parse_square, square_name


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
        """Coerce both squares and refuse the null move."""
        object.__setattr__(self, "from_square", coerce_square(self.from_square))
        object.__setattr__(self, "to_square", coerce_square(self.to_square))
        if self.from_square == self.to_square:
            raise ValueError("A move cannot begin and end on the same square")

    def notation(self) -> str:
        """Render the move as 'from to' spreadsheet names, the API notation.

        >>> Move((5, 10), (6, 10)).notation()
        '11F 11G'
        """
        return f"{square_name(self.from_square)} {square_name(self.to_square)}"

    @classmethod
    def parse_notation(cls, text: str) -> "Move":
        """Parse '11F 11G' (or the protocol's compact '11F11G') into a Move.

        >>> Move.parse_notation('11F 11G').to_square
        160
        """
        compact = text.strip()
        if len(compact) >= 3 and " " not in compact:
            half = len(compact) // 2
            first, second = compact[:half], compact[half:]
        else:
            parts = compact.split()
            if len(parts) != 2:
                raise ValueError(f"Invalid move notation: {text!r}")
            first, second = parts
        return cls(parse_square(first), parse_square(second))

    def __repr__(self) -> str:
        """Return an eval-shape repr naming both squares."""
        return f"Move('{square_name(self.from_square)}' -> '{square_name(self.to_square)}')"
