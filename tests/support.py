"""Helpers shared by the test modules.
Carries the corner-piece boards and the small setups the batteries reuse.
One infantry per side, in corners no other test uses.
"""

from typing import Dict, Tuple

from pykrieg.board import Board
from pykrieg.constants import PLAYER_NORTH, PLAYER_SOUTH, UNIT_INFANTRY

# One infantry per side, in a corner no other test uses. With an arsenal the
# unit is also online once networks are enabled.
SPARING_PARTNERS: Dict[str, Tuple[int, int]] = {
    PLAYER_NORTH: (0, 24),
    PLAYER_SOUTH: (19, 24),
}


def ongoing_board(*, arsenals: bool = False) -> Board:
    """Return a fresh board on which neither player has lost.

    Victory is evaluated after every accepted action, and a player without
    units has been annihilated, so a one-sided board ends with its first move.
    Tests of turn and undo mechanics place the units they need themselves;
    this adds, out of the way, the one infantry per side that keeps the game
    open. With ``arsenals`` each unit also gets an arsenal next to it, which
    keeps both networks alive once networks are enabled.
    """
    board = Board()
    for owner, (row, col) in SPARING_PARTNERS.items():
        if arsenals:
            board.set_arsenal(row, col - 1, owner)
        board.create_and_place_unit(row, col, UNIT_INFANTRY, owner)
    return board
