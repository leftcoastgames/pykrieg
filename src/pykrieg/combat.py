"""Combat system for Pykrieg.

This module implements vector-based combat calculation for all unit types.
Combat is calculated by comparing power numbers along straight lines
(horizontal, vertical, diagonal).

Combat resolution:
- Attack ≤ Defense: FAIL (nothing happens)
- Attack = Defense + 1: RETREAT (defender must move next turn)
- Attack ≥ Defense + 2: CAPTURE (defender destroyed)

One resolver (``_resolve_powers``) decides which units contribute to an
attack. ``calculate_attack_power``, ``calculate_defense_power``,
``calculate_combat``, ``preview_combat`` and ``can_attack`` all read the same
breakdown, so the number the engine resolves is the number the player was
shown. The rules it enforces:

- Mountains completely obstruct fire, in attack and in defence alike.
- Only units in communication contribute; a unit that has retreated this
  turn adds no attack.
- A charge starts only from a cavalry unit in direct contact with the target
  and runs through up to four cavalry aligned without a break; each adds its
  attack factor plus three.
- Charging cavalry may not attack a unit in a mountain pass or a fortress, and
  a cavalry unit in a fortress attacks as infantry (factor 4) from there.
- A mountain pass adds 2 and a fortress 4 to the defence of infantry and
  artillery only; cavalry is unaffected. The bonus belongs to the unit under
  attack, never to a supporting unit.
- Enemy units obstruct fire; friendly units do not (the pykrieg reading,
  kept because the sources are silent).
"""

from enum import Enum
from typing import Dict, List, Optional, Tuple, TypedDict

from . import constants
from .board import Board


class CombatBreakdown(TypedDict):
    """Unit-by-unit result of resolving the fire on one target square.

    The ``*_units`` lists hold ``(row, col, unit, contribution)`` tuples for
    the units whose factors were counted and ``(row, col, unit, reason)``
    tuples for the units that were prevented from adding theirs.
    """

    attack_power: int
    defense_power: int
    attack_units: List[Tuple[int, int, object, int]]
    defense_units: List[Tuple[int, int, object, int]]
    charging_cavalry_count: int
    charging_cavalry_positions: List[Tuple[int, int]]
    blocked_attack_units: List[Tuple[int, int, object, str]]
    blocked_defense_units: List[Tuple[int, int, object, str]]
    target_terrain: Optional[str]
    terrain_bonus: int

#: Unit types that gain the defensive bonus of a mountain pass or a fortress.
FORTIFIED_UNIT_TYPES = (constants.UNIT_INFANTRY, constants.UNIT_CANNON,
                        constants.UNIT_SWIFT_CANNON)

#: Terrain types whose occupant cannot be charged.
CHARGE_EXCLUDED_TERRAIN = (constants.TERRAIN_MOUNTAIN_PASS, constants.TERRAIN_FORTRESS)

#: Attack factor added to every cavalry unit taking part in a charge.
CHARGE_BONUS = 3

#: Largest number of cavalry that can charge in one column.
MAX_CHARGE_SIZE = 4


def get_terrain_defense_bonus(terrain: Optional[str]) -> int:
    """Get defense bonus provided by terrain type.

    Args:
        terrain: Terrain type (None, 'MOUNTAIN', 'MOUNTAIN_PASS', 'FORTRESS')

    Returns:
        Defense bonus amount:
        - None: 0
        - MOUNTAIN: 0 (impassable, no combat there)
        - MOUNTAIN_PASS: +2 (passable with defensive bonus)
        - FORTRESS: +4 (passable with strong defensive bonus)

    Note:
        The bonus only applies to infantry and artillery; see
        :func:`get_unit_terrain_bonus`.
    """
    if terrain == constants.TERRAIN_MOUNTAIN_PASS:
        return 2
    elif terrain == constants.TERRAIN_FORTRESS:
        return 4
    return 0  # No terrain or MOUNTAIN (units can't be on mountains)


def get_unit_terrain_bonus(unit_type: Optional[str], terrain: Optional[str]) -> int:
    """Get the terrain bonus that applies to a given unit type on a terrain.

    Infantry and artillery (foot and mounted) defend at +2 on a mountain pass
    and +4 in a fortress. Cavalry is unaffected, and a communications unit
    gains nothing.

    Args:
        unit_type: Unit type string, or None for an empty square
        terrain: Terrain type (None, 'MOUNTAIN', 'MOUNTAIN_PASS', 'FORTRESS')

    Returns:
        Defense bonus amount
    """
    if unit_type is not None and unit_type not in FORTIFIED_UNIT_TYPES:
        return 0
    return get_terrain_defense_bonus(terrain)


class CombatOutcome(Enum):
    """Result of a combat calculation."""
    FAIL = "FAIL"
    RETREAT = "RETREAT"
    CAPTURE = "CAPTURE"


def get_directions() -> List[Tuple[int, int]]:
    """Get all 8 cardinal and diagonal directions.

    Returns:
        List of (row_offset, col_offset) tuples for each direction:
        - (-1, 0): Up
        - (1, 0): Down
        - (0, -1): Left
        - (0, 1): Right
        - (-1, -1): Up-Left
        - (-1, 1): Up-Right
        - (1, -1): Down-Left
        - (1, 1): Down-Right
    """
    return [
        (-1, 0),  # Up
        (1, 0),  # Down
        (0, -1),  # Left
        (0, 1),  # Right
        (-1, -1),  # Up-Left
        (-1, 1),  # Up-Right
        (1, -1),  # Down-Left
        (1, 1),  # Down-Right
    ]


def get_line_units(board: Board, target_row: int, target_col: int,
                   direction: Tuple[int, int], owner: str) -> List[Tuple[int, int, object]]:
    """Get all units of a given owner in a specific direction from target.

    This function enumerates all squares in a straight line from the target
    in specified direction, collecting all units owned by the specified player.
    It does not apply line-of-sight rules; it is a plain enumeration used for
    reporting. Contributions are decided by :func:`preview_combat`.

    Args:
        board: The game board
        target_row: Target row (0-19)
        target_col: Target column (0-24)
        direction: (row_offset, col_offset) tuple
        owner: 'NORTH' or 'SOUTH' - units to collect

    Returns:
        List of (row, col, unit) tuples for matching units in the line
    """
    row_offset, col_offset = direction
    units = []

    # Start from target square and move in direction
    current_row = target_row + row_offset
    current_col = target_col + col_offset

    while board.is_valid_square(current_row, current_col):
        unit = board.get_unit(current_row, current_col)
        if unit is not None:
            if getattr(unit, 'owner', None) == owner:
                units.append((current_row, current_col, unit))

        # Move to next square in line
        current_row += row_offset
        current_col += col_offset

    return units


def _unit_type(unit: object) -> str:
    """Return the unit type string of a unit object."""
    return str(getattr(unit, 'unit_type', ''))


def _is_relay(unit: object) -> bool:
    """Check whether a unit is a communications unit."""
    return _unit_type(unit) in (constants.UNIT_RELAY, constants.UNIT_SWIFT_RELAY)


def _in_communication(board: Board, row: int, col: int, unit: object) -> bool:
    """Check whether a unit is in communication (online in its owner's network).

    When networks have never been enabled every unit counts as in
    communication. Communications units are always considered in touch for
    movement; they have no attack and never support, so their own status does
    not matter here.
    """
    if _is_relay(unit) or not board._network_calculated:
        return True
    return board._is_unit_active(row, col, str(getattr(unit, 'owner', '')))


def _may_attack(board: Board, row: int, col: int, unit: object) -> Tuple[bool, str]:
    """Check the unit-level conditions for adding attack power.

    Returns:
        (allowed, reason): ``allowed`` is False when the unit is out of
        communication or has retreated this turn; ``reason`` explains why.
    """
    if not _in_communication(board, row, col, unit):
        return False, "Out of communication"
    if board.is_unit_retreated(row, col):
        return False, "Retreated this turn"
    return True, ""


def _may_support(board: Board, row: int, col: int, unit: object) -> Tuple[bool, str]:
    """Check the unit-level conditions for adding defensive support."""
    if not _in_communication(board, row, col, unit):
        return False, "Out of communication"
    return True, ""


def _resolve_powers(board: Board, target_row: int, target_col: int,
                    attacker: str, defender: str) -> CombatBreakdown:
    """Resolve every unit that contributes fire on the target square.

    This is the single resolver behind every combat figure the engine reports.
    For each of the eight straight lines through the target it walks
    outwards, stopping at a mountain and at the first unit of the opposing
    side, and decides unit by unit whether it fires.

    Args:
        board: The game board
        target_row: Target row (0-19)
        target_col: Target column (0-24)
        attacker: 'NORTH' or 'SOUTH' - player making the attack
        defender: 'NORTH' or 'SOUTH' - player being attacked

    Returns:
        Dictionary with the breakdown (see :func:`preview_combat` for the keys).
    """
    board._ensure_network_calculated()

    target_unit = board.get_unit(target_row, target_col)
    target_terrain = board.get_terrain(target_row, target_col)
    charge_allowed = target_terrain not in CHARGE_EXCLUDED_TERRAIN
    breaks_at_fortress = board.ruleset.fortress_cavalry_breaks_charge

    attack_units: List[Tuple[int, int, object, int]] = []
    defense_units: List[Tuple[int, int, object, int]] = []
    blocked_attack_units: List[Tuple[int, int, object, str]] = []
    blocked_defense_units: List[Tuple[int, int, object, str]] = []
    charging_cavalry_positions: List[Tuple[int, int]] = []

    # The unit under attack defends with its own factor (0 when out of
    # communication); a friendly unit in communication still supports it.
    terrain_bonus = 0
    if target_unit is not None and getattr(target_unit, 'owner', None) == defender:
        allowed, reason = _may_support(board, target_row, target_col, target_unit)
        if allowed:
            defense_units.append((target_row, target_col, target_unit,
                                  int(getattr(target_unit, 'defense', 0))))
        else:
            defense_units.append((target_row, target_col, target_unit, 0))
            blocked_defense_units.append((target_row, target_col, target_unit, reason))
        terrain_bonus = get_unit_terrain_bonus(_unit_type(target_unit), target_terrain)
    else:
        # Nobody occupies the square: the terrain alone is what stands there.
        terrain_bonus = get_terrain_defense_bonus(target_terrain)

    for row_offset, col_offset in get_directions():
        _resolve_attack_line(
            board, target_row, target_col, row_offset, col_offset, attacker,
            charge_allowed, breaks_at_fortress,
            attack_units, blocked_attack_units, charging_cavalry_positions,
        )
        _resolve_defense_line(
            board, target_row, target_col, row_offset, col_offset, defender,
            defense_units, blocked_defense_units,
        )

    attack_power = sum(item[3] for item in attack_units)
    defense_power = terrain_bonus + sum(item[3] for item in defense_units)

    return {
        'attack_power': attack_power,
        'defense_power': defense_power,
        'attack_units': attack_units,
        'defense_units': defense_units,
        'charging_cavalry_count': len(charging_cavalry_positions),
        'charging_cavalry_positions': charging_cavalry_positions,
        'blocked_attack_units': blocked_attack_units,
        'blocked_defense_units': blocked_defense_units,
        'target_terrain': target_terrain,
        'terrain_bonus': terrain_bonus,
    }


def _can_charge(board: Board, row: int, col: int, unit: object) -> bool:
    """Check whether a cavalry unit is able to charge from its square.

    A cavalry unit charges only when it is in communication, has not retreated
    this turn and is not standing in a fortress.
    """
    if board.get_terrain(row, col) == constants.TERRAIN_FORTRESS:
        return False
    allowed, _reason = _may_attack(board, row, col, unit)
    return allowed


def _resolve_attack_line(board: Board, target_row: int, target_col: int,
                         row_offset: int, col_offset: int, attacker: str,
                         charge_allowed: bool, breaks_at_fortress: bool,
                         attack_units: List[Tuple[int, int, object, int]],
                         blocked_attack_units: List[Tuple[int, int, object, str]],
                         charging: List[Tuple[int, int]]) -> None:
    """Walk one line from the target outwards and collect the units attacking."""
    row, col = target_row + row_offset, target_col + col_offset
    distance = 1
    column_open = False  # a charge column is running; the next square may join
    column_size = 0

    while board.is_valid_square(row, col):
        if board.get_terrain(row, col) == constants.TERRAIN_MOUNTAIN:
            break  # Mountains completely obstruct fire
        unit = board.get_unit(row, col)

        if unit is None:
            column_open = False  # A gap breaks "aligned without a break"
            row += row_offset
            col += col_offset
            distance += 1
            continue

        if getattr(unit, 'owner', None) != attacker:
            break  # An enemy unit obstructs the fire of everything behind it

        is_cavalry = _unit_type(unit) == constants.UNIT_CAVALRY
        in_fortress = board.get_terrain(row, col) == constants.TERRAIN_FORTRESS

        if column_open and is_cavalry and in_fortress and not breaks_at_fortress:
            # Reading "does not take part in a charge": the alignment is not
            # broken, the column goes on, and this cavalry fires at 4.
            _add_normal_attacker(board, row, col, unit, target_row, target_col,
                                 distance, attack_units, blocked_attack_units)
        elif (column_open and is_cavalry and column_size < MAX_CHARGE_SIZE
              and _can_charge(board, row, col, unit)):
            _add_charging(board, row, col, unit, attack_units, charging)
            column_size += 1
        else:
            column_open = False
            leads_charge = (
                is_cavalry and distance == 1 and charge_allowed
                and _can_charge(board, row, col, unit)
            )
            if leads_charge:
                _add_charging(board, row, col, unit, attack_units, charging)
                column_open = True
                column_size = 1
            else:
                _add_normal_attacker(board, row, col, unit, target_row, target_col,
                                     distance, attack_units, blocked_attack_units)

        row += row_offset
        col += col_offset
        distance += 1


def _add_charging(board: Board, row: int, col: int, unit: object,
                  attack_units: List[Tuple[int, int, object, int]],
                  charging: List[Tuple[int, int]]) -> None:
    """Record a cavalry unit as charging: attack factor plus the charge bonus."""
    contribution = int(getattr(unit, 'attack', 0)) + CHARGE_BONUS
    attack_units.append((row, col, unit, contribution))
    charging.append((row, col))


def _add_normal_attacker(board: Board, row: int, col: int, unit: object,
                         target_row: int, target_col: int, distance: int,
                         attack_units: List[Tuple[int, int, object, int]],
                         blocked_attack_units: List[Tuple[int, int, object, str]]) -> None:
    """Record a unit firing normally, or why it cannot."""
    allowed, reason = _may_attack(board, row, col, unit)
    if not allowed:
        blocked_attack_units.append((row, col, unit, reason))
        return
    unit_range = getattr(unit, 'range', None)
    if unit_range is None or distance > int(unit_range):
        blocked_attack_units.append((row, col, unit, "Out of range"))
        return
    if is_path_blocked_by_enemy(board, row, col, target_row, target_col,
                                str(getattr(unit, 'owner', ''))):
        blocked_attack_units.append((row, col, unit, "Path blocked"))
        return
    attack_units.append((row, col, unit, int(getattr(unit, 'attack', 0))))


def _resolve_defense_line(board: Board, target_row: int, target_col: int,
                          row_offset: int, col_offset: int, defender: str,
                          defense_units: List[Tuple[int, int, object, int]],
                          blocked_defense_units: List[Tuple[int, int, object, str]]) -> None:
    """Walk one line from the target outwards and collect the units supporting."""
    row, col = target_row + row_offset, target_col + col_offset
    distance = 1

    while board.is_valid_square(row, col):
        if board.get_terrain(row, col) == constants.TERRAIN_MOUNTAIN:
            break  # Mountains completely obstruct fire
        unit = board.get_unit(row, col)

        if unit is None:
            row += row_offset
            col += col_offset
            distance += 1
            continue

        if getattr(unit, 'owner', None) != defender:
            break  # An enemy unit obstructs the fire of everything behind it

        allowed, reason = _may_support(board, row, col, unit)
        unit_range = getattr(unit, 'range', None)
        if not allowed:
            blocked_defense_units.append((row, col, unit, reason))
        elif unit_range is None or distance > int(unit_range):
            blocked_defense_units.append((row, col, unit, "Out of range"))
        elif is_path_blocked_by_enemy(board, row, col, target_row, target_col, defender):
            blocked_defense_units.append((row, col, unit, "Path blocked"))
        else:
            defense_units.append((row, col, unit, int(getattr(unit, 'defense', 0))))

        row += row_offset
        col += col_offset
        distance += 1


def calculate_attack_power(board: Board, target_row: int, target_col: int,
                           attacker: str) -> int:
    """Calculate total attack power against a target square.

    Attack power is the sum of the attack factors of the attacker's units that
    are on one of the eight straight lines through the target, within range and
    able to fire, plus the charge bonus of a charging cavalry column.

    Rules applied (see :func:`preview_combat` for the unit-by-unit breakdown):
    - Mountains completely obstruct fire
    - A unit out of communication, or one that retreated this turn, adds nothing
    - Enemy units obstruct fire; friendly units do not
    - A charge starts from a cavalry unit adjacent to the target, cannot be
      aimed at a unit in a mountain pass or a fortress, and runs through up to
      four cavalry aligned without a break, each at attack factor + 3
    - A cavalry unit in a fortress attacks as infantry (factor 4)

    Args:
        board: The game board
        target_row: Target row (0-19)
        target_col: Target column (0-24)
        attacker: 'NORTH' or 'SOUTH' - player making the attack

    Returns:
        Total attack power (integer)
    """
    defender = (constants.PLAYER_SOUTH if attacker == constants.PLAYER_NORTH
                else constants.PLAYER_NORTH)
    breakdown = _resolve_powers(board, target_row, target_col, attacker, defender)
    return breakdown['attack_power']


def calculate_defense_power(board: Board, target_row: int, target_col: int,
                            defender: str) -> int:
    """Calculate total defense power for a target square.

    Defense power is the sum of the defense factors of the defender's units
    able to fire on the target (the unit on the target square included), plus
    the terrain bonus of the target square.

    Rules applied (see :func:`preview_combat` for the unit-by-unit breakdown):
    - Mountains completely obstruct fire
    - The unit under attack defends with 0 when it is out of communication,
      but friendly units in communication still support it
    - Supporting units must be within their range; enemy units obstruct their
      fire, friendly units do not
    - A mountain pass adds 2 and a fortress 4, to infantry and artillery only;
      the bonus belongs to the unit under attack, never to a supporting unit

    Args:
        board: The game board
        target_row: Target row (0-19)
        target_col: Target column (0-24)
        defender: 'NORTH' or 'SOUTH' - player being attacked

    Returns:
        Total defense power (integer)
    """
    attacker = (constants.PLAYER_SOUTH if defender == constants.PLAYER_NORTH
                else constants.PLAYER_NORTH)
    breakdown = _resolve_powers(board, target_row, target_col, attacker, defender)
    return breakdown['defense_power']


def get_distance(row1: int, col1: int, row2: int, col2: int) -> int:
    """Calculate Chebyshev distance between two squares.

    Chebyshev distance is the maximum of the absolute differences
    of row and column coordinates. This is appropriate for
    8-directional movement (including diagonals).

    Args:
        row1: First square row
        col1: First square column
        row2: Second square row
        col2: Second square column

    Returns:
        Distance in squares
    """
    return max(abs(row1 - row2), abs(col1 - col2))


def is_adjacent(row1: int, col1: int, row2: int, col2: int) -> bool:
    """Check if two squares are adjacent (Chebyshev distance = 1).

    Adjacent means sharing a side or corner (8-directional adjacency).

    Args:
        row1: First square row
        col1: First square column
        row2: Second square row
        col2: Second square column

    Returns:
        True if adjacent, False otherwise
    """
    distance = get_distance(row1, col1, row2, col2)
    return distance == 1


def is_unit_in_range(board: Board, unit_row: int, unit_col: int,
                     target_row: int, target_col: int) -> bool:
    """Check if a unit is within range of a target square.

    Args:
        board: The game board
        unit_row: Unit row (0-19)
        unit_col: Unit column (0-24)
        target_row: Target row (0-19)
        target_col: Target column (0-24)

    Returns:
        True if unit is within range, False otherwise
    """
    unit = board.get_unit(unit_row, unit_col)
    if unit is None:
        return False

    # Get unit range
    unit_range: Optional[int] = None
    if hasattr(unit, 'get_effective_range'):
        unit_range = unit.get_effective_range(board)
    else:
        unit_range = getattr(unit, 'range', None)

    # Structures with range=None cannot participate in attacks
    if unit_range is None:
        return False

    # Check if within range (including 0 range units)
    distance = get_distance(unit_row, unit_col, target_row, target_col)
    return distance <= unit_range


def is_path_blocked_by_enemy(board: Board, unit_row: int, unit_col: int,
                             target_row: int, target_col: int, owner: str) -> bool:
    """Check if the path from unit to target is blocked by an enemy unit.

    This checks all squares along the direct line between unit and target
    (excluding the start and end squares) for enemy units.

    Args:
        board: The game board
        unit_row: Unit row (0-19)
        unit_col: Unit column (0-24)
        target_row: Target row (0-19)
        target_col: Target column (0-24)
        owner: 'NORTH' or 'SOUTH' - owner of the unit checking path

    Returns:
        True if path is blocked by an enemy unit, False otherwise
    """
    # Calculate direction from unit to target
    row_diff = target_row - unit_row
    col_diff = target_col - unit_col

    # If same position, not blocked
    if row_diff == 0 and col_diff == 0:
        return False

    # Normalize direction to -1, 0, or 1
    if row_diff != 0:
        row_step = 1 if row_diff > 0 else -1
    else:
        row_step = 0

    if col_diff != 0:
        col_step = 1 if col_diff > 0 else -1
    else:
        col_step = 0

    # Walk from unit towards target, stopping before reaching target
    current_row = unit_row + row_step
    current_col = unit_col + col_step

    while (current_row != target_row or current_col != target_col):
        if not board.is_valid_square(current_row, current_col):
            # Should not happen if units are on valid squares
            break

        unit_in_path = board.get_unit(current_row, current_col)
        if unit_in_path is not None:
            unit_owner = getattr(unit_in_path, 'owner', None)
            # Check if this is an enemy unit
            if unit_owner is not None and unit_owner != owner:
                return True  # Path blocked by enemy

        current_row += row_step
        current_col += col_step

    return False  # Path clear


def get_eligible_line_units(board: Board, target_row: int, target_col: int,
                            direction: Tuple[int, int], owner: str,
                            is_attack: bool = False,
                            charging_cavalry_exempt: bool = False) -> List[Tuple[int, int, object]]:
    """Get eligible units of a given owner in a specific direction from target.

    This function filters units based on range and path blocking rules. It is
    kept for callers that need a per-line list; the figures the engine acts on
    come from :func:`preview_combat`, which also applies line of sight.

    Args:
        board: The game board
        target_row: Target row (0-19)
        target_col: Target column (0-24)
        direction: (row_offset, col_offset) tuple
        owner: 'NORTH' or 'SOUTH' - units to collect
        is_attack: True if checking attacking units, False for defending units
        charging_cavalry_exempt: If True, cavalry adjacent to the target are listed
            without the range and blocking checks

    Returns:
        List of (row, col, unit) tuples for eligible units in the line
    """
    # Get all units in the line
    all_units = get_line_units(board, target_row, target_col, direction, owner)

    eligible_units = []

    for row, col, unit in all_units:
        unit_type = getattr(unit, 'unit_type', None)

        # Check if this is a cavalry in charge stack (exempt from checks)
        is_charging_cavalry = False
        if charging_cavalry_exempt and unit_type == 'CAVALRY':
            # Check if adjacent to target (starts charge)
            if is_adjacent(row, col, target_row, target_col):
                is_charging_cavalry = True

        # For attacking cavalry in charge stack, exempt from range and blocking checks
        if is_attack and is_charging_cavalry:
            eligible_units.append((row, col, unit))
            continue

        # Check range
        if not is_unit_in_range(board, row, col, target_row, target_col):
            # Out of range, skip
            continue

        # Check path blocking
        if is_path_blocked_by_enemy(board, row, col, target_row, target_col, owner):
            # Path blocked by enemy, skip
            continue

        # Unit is eligible
        eligible_units.append((row, col, unit))

    return eligible_units


def resolve_combat(attack_power: int, defense_power: int) -> CombatOutcome:
    """Resolve combat based on attack vs defense power.

    Combat outcomes:
    - Attack ≤ Defense: FAIL (nothing happens)
    - Attack = Defense + 1: RETREAT (defender must move next turn)
    - Attack ≥ Defense + 2: CAPTURE (defender destroyed)

    Args:
        attack_power: Total attack power
        defense_power: Total defense power

    Returns:
        CombatOutcome enum (FAIL, RETREAT, or CAPTURE)
    """
    if attack_power <= defense_power:
        return CombatOutcome.FAIL
    elif attack_power == defense_power + 1:
        return CombatOutcome.RETREAT
    else:  # attack_power >= defense_power + 2
        return CombatOutcome.CAPTURE


def calculate_combat(board: Board, target_row: int, target_col: int,
                     attacker: str, defender: str) -> Dict[str, object]:
    """Calculate complete combat scenario.

    This function performs full combat calculation:
    1. Calculate attack power
    2. Calculate defense power
    3. Resolve combat outcome

    Args:
        board: The game board
        target_row: Target row (0-19)
        target_col: Target column (0-24)
        attacker: 'NORTH' or 'SOUTH' - player making the attack
        defender: 'NORTH' or 'SOUTH' - player being attacked

    Returns:
        Dictionary with combat results:
        {
            'attack_power': int,
            'defense_power': int,
            'outcome': CombatOutcome,
            'attack_units': List[Tuple[int, int, object]],  # every unit in line
            'defense_units': List[Tuple[int, int, object]],  # every unit in line
            'contributing_attack_units': List[Tuple[int, int, object, int]],
            'contributing_defense_units': List[Tuple[int, int, object, int]],
        }

    Note:
        'attack_units' and 'defense_units' enumerate every unit standing on
        the lines through the target, whether or not it can fire; the
        'contributing_' lists hold the units whose factors were counted, with
        the amount each added.
    """
    breakdown = _resolve_powers(board, target_row, target_col, attacker, defender)

    attack_power = breakdown['attack_power']
    defense_power = breakdown['defense_power']

    # Resolve combat
    outcome = resolve_combat(attack_power, defense_power)

    # Collect unit information for debugging/analysis
    attack_units = []
    defense_units = []

    for direction in get_directions():
        attack_units.extend(get_line_units(board, target_row, target_col, direction, attacker))
        defense_units.extend(get_line_units(board, target_row, target_col, direction, defender))

    result: Dict[str, object] = dict(breakdown)
    result.update({
        'outcome': outcome,
        'attack_units': attack_units,
        'defense_units': defense_units,
        'contributing_attack_units': breakdown['attack_units'],
        'contributing_defense_units': breakdown['defense_units'],
    })
    return result


def preview_combat(board: Board, target_row: int, target_col: int,
                   attacker: str, defender: str) -> Dict[str, object]:
    """Preview a combat scenario with detailed unit information.

    This function calculates battle details without executing the attack,
    providing information for confirmation dialogs and battle planning. It
    uses the same resolver as the executed attack, so the headline numbers
    equal the sum of the listed contributions.

    Returns detailed information including:
    - Attack and defense power
    - Combat outcome
    - List of participating units with their contributions
    - Count and positions of charging cavalry
    - List of blocked units with reasons
    - Terrain of the target square and the bonus it gives

    Args:
        board: The game board
        target_row: Target row (0-19)
        target_col: Target column (0-24)
        attacker: 'NORTH' or 'SOUTH' - player making the attack
        defender: 'NORTH' or 'SOUTH' - player being attacked

    Returns:
        Dictionary with detailed combat results:
        {
            'attack_power': int,
            'defense_power': int,
            'outcome': CombatOutcome,
            'attack_units': List[Tuple[int, int, object, int]],  # (row, col, unit, contribution)
            'defense_units': List[Tuple[int, int, object, int]],  # (row, col, unit, contribution)
            'charging_cavalry_count': int,
            'charging_cavalry_positions': List[Tuple[int, int]],
            'defending_cavalry_positions': List[Tuple[int, int]],
            'blocked_attack_units': List[Tuple[int, int, object, str]],  # (row, col, unit, reason)
            'blocked_defense_units': List[Tuple[int, int, object, str]],
            'target_terrain': Optional[str],
            'terrain_bonus': int,
        }
    """
    breakdown = _resolve_powers(board, target_row, target_col, attacker, defender)

    attack_power = breakdown['attack_power']
    defense_power = breakdown['defense_power']
    outcome = resolve_combat(attack_power, defense_power)

    # Collect defending cavalry positions for display highlighting
    defending_cavalry_positions = []
    for row, col, unit, _contribution in breakdown['defense_units']:
        if _unit_type(unit) == constants.UNIT_CAVALRY:
            defending_cavalry_positions.append((row, col))

    result: Dict[str, object] = dict(breakdown)
    result['outcome'] = outcome
    result['defending_cavalry_positions'] = defending_cavalry_positions
    return result


def execute_capture(board: Board, target_row: int, target_col: int) -> object:
    """Execute a capture (remove target unit from board).

    This function removes the unit at target square.
    After capture, networks are recalculated for both players (0.2.0).

    Args:
        board: The game board
        target_row: Target row (0-19)
        target_col: Target column (0-24)

    Returns:
        The captured Unit object

    Raises:
        ValueError: If no unit at target position

    Note:
        Retreat execution is handled in turn management (0.1.4).
    """
    unit = board.get_unit(target_row, target_col)
    if unit is None:
        raise ValueError(f"No unit to capture at ({target_row}, {target_col})")

    board.clear_square(target_row, target_col)

    # Network recalculation is now lazy - marked dirty by clear_square()
    # Will be recalculated automatically when needed via _ensure_network_calculated()
    # This ensures backward compatibility for scenarios that don't use network system

    return unit


def can_attack(board: Board, target_row: int, target_col: int,
               attacker: str) -> bool:
    """Check whether an attack by ``attacker`` on the target square would count.

    True when an enemy unit stands on the target square and at least one unit
    of the attacker is in communication, within range and able to fire on it.
    Turn state (phase, attacks already declared) is not considered here; use
    :meth:`~pykrieg.board.Board.validate_attack` for that.

    Args:
        board: The game board
        target_row: Target row (0-19)
        target_col: Target column (0-24)
        attacker: 'NORTH' or 'SOUTH' - player making the attack

    Returns:
        True if the attack has an enemy target and positive attack power
    """
    return board.attack_unit_rejection(target_row, target_col, attacker) is None
