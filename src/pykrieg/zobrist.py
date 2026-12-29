"""The Zobrist hash — a position's identity, for transposition tables and repetition.
zobrist_hash() folds every rule-bearing field of a board into a 64-bit key from a fixed table.
Engines key their tables with it; Board.is_repetition() counts a position's return with it.
"""

import random
from typing import TYPE_CHECKING, Dict, Tuple, cast

from . import constants
from .pieces import Unit

if TYPE_CHECKING:
    from .board import Board

_BITS = 64
_SEED = 0x4B52_4945_47_5A4F  # "KRIEG" and "ZO": any fixed seed, never changed

_rng = random.Random(_SEED)
_SQUARES = range(constants.BOARD_SIZE)
_PLAYERS = (constants.PLAYER_NORTH, constants.PLAYER_SOUTH)


def _key() -> int:
    """Draw one key from the seeded generator; the sequence is the table."""
    return _rng.getrandbits(_BITS)


_UNIT: Dict[Tuple[int, str, str], int] = {
    (sq, unit_type, owner): _key()
    for sq in _SQUARES for unit_type in constants.ALL_UNIT_TYPES for owner in _PLAYERS
}
_TERRAIN: Dict[Tuple[int, str], int] = {
    (sq, terrain): _key() for sq in _SQUARES for terrain in constants.ALL_TERRAIN_TYPES
}
_ARSENAL: Dict[Tuple[int, str], int] = {
    (sq, owner): _key() for sq in _SQUARES for owner in _PLAYERS
}
_DESTROYED_ARSENAL: Dict[Tuple[int, str], int] = {
    (sq, owner): _key() for sq in _SQUARES for owner in _PLAYERS
}
_MOVED: Tuple[int, ...] = tuple(_key() for _ in _SQUARES)
_RETREATED: Tuple[int, ...] = tuple(_key() for _ in _SQUARES)
_MUST_RETREAT: Tuple[int, ...] = tuple(_key() for _ in _SQUARES)
_PENDING_RETREAT: Tuple[int, ...] = tuple(_key() for _ in _SQUARES)
_TURN_SOUTH = _key()
_PHASE_BATTLE = _key()
_ATTACK_MADE = _key()
_NETWORKS_ON = _key()
_GAME_OVER = _key()
_RULES: Dict[str, int] = {}


def _rule_keys(board: 'Board') -> Dict[str, int]:
    """The rule option keys, drawn once on the first board that asks."""
    if not _RULES:
        for name in board.ruleset.to_dict():
            _RULES[name] = _key()
    return _RULES


def zobrist_hash(board: 'Board') -> int:
    """Return the 64-bit Zobrist key of the position the board holds.

    Every field the rules read goes into the key: the units and their squares,
    the terrain and the arsenals standing and destroyed, the retreats owed, the
    side to move, the phase, the units that have moved or retreated this turn,
    the attack spent, whether the lines of communication are in force, the
    rule options, and whether the game is over. Nothing else does — the turn
    number and the metadata are not the position — so two boards holding the
    same position hash the same, however they came by it.

    The table is fixed: a key is the same in every process and every release,
    so an opening book or a saved table loads against it.

    Args:
        board: The board to hash

    Returns:
        The position's key
    """
    key = 0
    moved = board._moved_unit_ids
    retreated = board._retreated_unit_ids
    for sq, piece in board.unit_map().items():
        unit = cast(Unit, piece)
        key ^= _UNIT[(sq, unit.unit_type, unit.owner)]
        if id(unit) in moved:
            key ^= _MOVED[sq]
        if id(unit) in retreated:
            key ^= _RETREATED[sq]
    for index in _SQUARES:
        terrain = board._terrain[index // constants.BOARD_COLS][index % constants.BOARD_COLS]
        if terrain is not None:
            key ^= _TERRAIN[(index, terrain)]
    for (row, col), owner in board._arsenal_owners.items():
        key ^= _ARSENAL[(row * constants.BOARD_COLS + col, owner)]
    for (row, col), owner in board._destroyed_arsenal_owners.items():
        key ^= _DESTROYED_ARSENAL[(row * constants.BOARD_COLS + col, owner)]
    for row, col in board._units_must_retreat:
        key ^= _MUST_RETREAT[row * constants.BOARD_COLS + col]
    for row, col in board._pending_retreats:
        key ^= _PENDING_RETREAT[row * constants.BOARD_COLS + col]
    if board._turn == constants.PLAYER_SOUTH:
        key ^= _TURN_SOUTH
    if board._current_phase == constants.PHASE_BATTLE:
        key ^= _PHASE_BATTLE
    if board._attacks_this_turn:
        key ^= _ATTACK_MADE
    if board._network_calculated:
        key ^= _NETWORKS_ON
    if board._game_state != 'ONGOING':
        key ^= _GAME_OVER
    rules = _rule_keys(board)
    for name, value in board.ruleset.to_dict().items():
        if value:
            key ^= rules[name]
    return key
