"""The square — the canonical addressing of the board's 500 squares.
Module functions convert between square indexes, (row, col) tuples and spreadsheet names ('11F').
Board APIs accept all three forms (IntoSquare) and coerce at the boundary.
"""

from typing import NewType, Tuple, Union

from . import constants

Square = NewType("Square", int)
"""One square of the board, indexed row-major: square 0 is '1A', square 499 is '25T'."""

IntoSquare = Union[Square, Tuple[int, int], str]
"""Anything a board API accepts as a square: a Square, a (row, col) tuple, or a spreadsheet name."""

SQUARES = tuple(Square(i) for i in range(constants.BOARD_SIZE))
"""Every square, in row-major order."""

_ROWS = "ABCDEFGHIJKLMNOPQRST"


def square(row: int, col: int) -> Square:
    """Build the Square at a (row, col) coordinate.

    >>> square(5, 10)
    135
    """
    if not (0 <= row < constants.BOARD_ROWS and 0 <= col < constants.BOARD_COLS):
        raise ValueError(f"Square out of bounds: row={row}, col={col}")
    return Square(row * constants.BOARD_COLS + col)


def square_row(square: IntoSquare) -> int:
    """Return the row of a square given in any accepted form.

    >>> square_row('11F')
    5
    """
    return coerce_square(square) // constants.BOARD_COLS


def square_col(square: IntoSquare) -> int:
    """Return the column of a square given in any accepted form.

    >>> square_col('11F')
    10
    """
    return coerce_square(square) % constants.BOARD_COLS


def square_name(square: IntoSquare) -> str:
    """Render a square as its spreadsheet name: column number, then row letter.

    >>> square_name((5, 10))
    '11F'
    """
    s = coerce_square(square)
    return f"{s % constants.BOARD_COLS + 1}{_ROWS[s // constants.BOARD_COLS]}"


def parse_square(name: str) -> Square:
    """Parse a spreadsheet name ('11F') into a Square; the row letter ignores case.

    >>> parse_square('11F')
    135
    """
    if not isinstance(name, str) or len(name) < 2:
        raise ValueError(f"Invalid square name: {name!r}")
    col_part, row_part = name[:-1], name[-1]
    if not col_part.isdigit() or not row_part.isalpha():
        raise ValueError(f"Invalid square name: {name!r}")
    col = int(col_part) - 1
    row = _ROWS.index(row_part.upper())
    return square(row, col)


def square_distance(a: IntoSquare, b: IntoSquare) -> int:
    """Return the Chebyshev distance between two squares — the range fire and movement measure.

    >>> square_distance('1A', '3C')
    2
    """
    sa, sb = coerce_square(a), coerce_square(b)
    return max(abs(square_row(sa) - square_row(sb)), abs(square_col(sa) - square_col(sb)))


def square_mirror(square: IntoSquare) -> Square:
    """Mirror a square across the midline, swapping North and South territory.

    >>> square_name(square_mirror('1A'))
    '1T'
    """
    s = coerce_square(square)
    return Square((constants.BOARD_ROWS - 1 - square_row(s)) * constants.BOARD_COLS + square_col(s))


def coerce_square(value: IntoSquare) -> Square:
    """Coerce any accepted square form — Square, (row, col) tuple or spreadsheet name — to a Square.

    >>> coerce_square('11F') == coerce_square((5, 10))
    True
    """
    if isinstance(value, str):
        return parse_square(value)
    if isinstance(value, tuple):
        row, col = value
        return square(row, col)
    if isinstance(value, int):
        if not 0 <= value < constants.BOARD_SIZE:
            raise ValueError(f"Square out of bounds: {value}")
        return Square(value)
    raise ValueError(f"Invalid square: {value!r}")
