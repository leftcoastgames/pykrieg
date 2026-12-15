"""The classic board of Le Jeu de la Guerre.

Debord's two territories "are asymmetrically disposed, but each contains the
following: two arsenal squares, three fort squares, one mountain-pass square,
and nine mountain squares" (Nicholson-Smith translation, section 1). The
tables below are that layout, square by square, as the FreeBoardGames
implementation and Wikipedia both give it; the engine takes it as its only
canonical terrain. Coordinates are 0-indexed ``(row, col)`` with ``(0, 0)``
at the top-left corner, the convention the whole package uses.

Deployment is free: "each side or army ('North' and 'South') may deploy its
units as it sees fit within its own territory, one unit per square", in
ignorance of the adversary's arrangements. The deployment shipped here is
therefore only a default, the one the FreeBoardGames implementation opens
with: seventeen units a side, every one of them on its own side of the
boundary at row 10.
"""

from typing import Dict, Optional, Tuple

from . import constants
from .board import Board
from .ruleset import RuleSet

# Arsenals, by owner.
CLASSIC_ARSENALS: Dict[str, Tuple[Tuple[int, int], ...]] = {
    constants.PLAYER_NORTH: ((1, 14), (3, 7)),
    constants.PLAYER_SOUTH: ((19, 2), (19, 22)),
}

# Fortresses, both territories together.
CLASSIC_FORTRESSES: Tuple[Tuple[int, int], ...] = (
    (1, 7), (7, 20), (8, 12),          # North
    (11, 14), (12, 2), (14, 22),       # South
)

# Mountain passes.
CLASSIC_PASSES: Tuple[Tuple[int, int], ...] = ((5, 9), (14, 15))

# Mountains.
CLASSIC_MOUNTAINS: Tuple[Tuple[int, int], ...] = (
    (2, 9), (2, 10), (2, 11), (2, 12),  # North
    (3, 9), (4, 9), (6, 9), (7, 9), (8, 9),
    (13, 10), (13, 11), (13, 12), (13, 13), (13, 14), (13, 15),  # South
    (15, 15), (16, 15), (17, 15),
)

# Every non-empty square of the classic board as (row, col, terrain), in
# reading order. Arsenals carry their owner in :data:`CLASSIC_ARSENALS`.
CLASSIC_TERRAIN: Tuple[Tuple[int, int, str], ...] = tuple(
    sorted(
        [(row, col, constants.TERRAIN_MOUNTAIN) for row, col in CLASSIC_MOUNTAINS]
        + [(row, col, constants.TERRAIN_MOUNTAIN_PASS) for row, col in CLASSIC_PASSES]
        + [(row, col, constants.TERRAIN_FORTRESS) for row, col in CLASSIC_FORTRESSES]
        + [
            (row, col, constants.TERRAIN_ARSENAL)
            for squares in CLASSIC_ARSENALS.values()
            for row, col in squares
        ]
    )
)

# The default deployment: (unit type, square). Squares use the spreadsheet
# notation of the rest of the package, column number then row letter, so
# "3D" is column 3, row D = (3, 2).
DEFAULT_DEPLOYMENT: Dict[str, Tuple[Tuple[str, str], ...]] = {
    constants.PLAYER_NORTH: (
        (constants.UNIT_RELAY, '3D'),
        (constants.UNIT_SWIFT_RELAY, '5F'),
        (constants.UNIT_INFANTRY, '10F'),
        (constants.UNIT_CAVALRY, '3G'),
        (constants.UNIT_CAVALRY, '4G'),
        (constants.UNIT_INFANTRY, '6G'),
        (constants.UNIT_INFANTRY, '7G'),
        (constants.UNIT_CANNON, '8G'),
        (constants.UNIT_INFANTRY, '9G'),
        (constants.UNIT_CAVALRY, '3H'),
        (constants.UNIT_CAVALRY, '4H'),
        (constants.UNIT_INFANTRY, '5H'),
        (constants.UNIT_SWIFT_CANNON, '6H'),
        (constants.UNIT_INFANTRY, '7H'),
        (constants.UNIT_INFANTRY, '8H'),
        (constants.UNIT_INFANTRY, '9H'),
        (constants.UNIT_INFANTRY, '6I'),
    ),
    constants.PLAYER_SOUTH: (
        (constants.UNIT_INFANTRY, '15K'),
        (constants.UNIT_INFANTRY, '16K'),
        (constants.UNIT_INFANTRY, '17K'),
        (constants.UNIT_CANNON, '18K'),
        (constants.UNIT_CAVALRY, '19K'),
        (constants.UNIT_INFANTRY, '15L'),
        (constants.UNIT_INFANTRY, '16L'),
        (constants.UNIT_INFANTRY, '17L'),
        (constants.UNIT_CAVALRY, '18L'),
        (constants.UNIT_CAVALRY, '19L'),
        (constants.UNIT_INFANTRY, '15M'),
        (constants.UNIT_INFANTRY, '16M'),
        (constants.UNIT_INFANTRY, '17M'),
        (constants.UNIT_CAVALRY, '18M'),
        (constants.UNIT_SWIFT_RELAY, '17N'),
        (constants.UNIT_SWIFT_CANNON, '16O'),
        (constants.UNIT_RELAY, '23O'),
    ),
}


def classic_terrain_map() -> Dict[Tuple[int, int], str]:
    """Return the classic terrain as a ``(row, col) -> terrain`` dictionary.

    Arsenals appear as ``'ARSENAL'``; their owners are in
    :data:`CLASSIC_ARSENALS`.

    >>> terrain = classic_terrain_map()
    >>> len(terrain)
    30
    >>> terrain[(1, 7)], terrain[(5, 9)], terrain[(2, 9)], terrain[(3, 7)]
    ('FORTRESS', 'MOUNTAIN_PASS', 'MOUNTAIN', 'ARSENAL')
    """
    return {(row, col): terrain for row, col, terrain in CLASSIC_TERRAIN}


def apply_classic_terrain(board: Board) -> None:
    """Put the classic mountains, passes, fortresses and arsenals on a board.

    Only the thirty squares of :data:`CLASSIC_TERRAIN` are touched; anything
    else already on the board is left alone.

    Args:
        board: The board to dress

    Raises:
        ValueError: If a unit stands on a square that becomes a mountain.
    """
    for row, col, terrain in CLASSIC_TERRAIN:
        if terrain == constants.TERRAIN_MOUNTAIN and board.get_unit(row, col) is not None:
            raise ValueError(
                f"cannot place a mountain under the unit at ({row}, {col})"
            )
        if terrain == constants.TERRAIN_ARSENAL:
            owner = constants.PLAYER_NORTH if row < board.territory_boundary \
                else constants.PLAYER_SOUTH
            board.set_arsenal(row, col, owner)
        else:
            board.set_terrain(row, col, terrain)


def apply_default_deployment(board: Board) -> None:
    """Place the seventeen default units of each side on their own territory.

    Args:
        board: A board that already carries the classic terrain

    Raises:
        ValueError: If a destination square already holds a unit.
    """
    for owner, units in DEFAULT_DEPLOYMENT.items():
        for unit_type, square in units:
            row, col = Board.spreadsheet_to_tuple(square)
            if board.get_unit(row, col) is not None:
                raise ValueError(f"square {square} is already occupied")
            board.create_and_place_unit(row, col, unit_type, owner)


def create_classic_board(
    enable_adjacency_relay_propagation: Optional[bool] = None,
    ruleset: Optional[RuleSet] = None,
) -> Board:
    """Create an empty board that carries the classic terrain.

    Args:
        enable_adjacency_relay_propagation: Overrides the
            ``adjacency_relay_propagation`` rule option (see
            :class:`~pykrieg.board.Board`).
        ruleset: The rule options; None means the defaults.

    Returns:
        A board with thirty terrain squares and no units.
    """
    board = Board(
        enable_adjacency_relay_propagation=enable_adjacency_relay_propagation,
        ruleset=ruleset,
    )
    apply_classic_terrain(board)
    return board


def create_default_game(
    enable_adjacency_relay_propagation: Optional[bool] = None,
    ruleset: Optional[RuleSet] = None,
) -> Board:
    """Create the default game: classic terrain and the default deployment.

    This is the position the console interface opens with.

    Args:
        enable_adjacency_relay_propagation: Overrides the
            ``adjacency_relay_propagation`` rule option (see
            :class:`~pykrieg.board.Board`).
        ruleset: The rule options; None means the defaults.

    Returns:
        A board ready to play, North to move in the movement phase.
    """
    board = create_classic_board(
        enable_adjacency_relay_propagation=enable_adjacency_relay_propagation,
        ruleset=ruleset,
    )
    apply_default_deployment(board)
    return board
