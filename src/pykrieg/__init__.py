"""Pykrieg — the engine package for Guy Debord's Le Jeu de la Guerre.
Exposes the board, the rules, the save formats and the protocol; every public name is here.
Frontends import from this package; the console demo is the separate pykrieg-console distribution.
"""

__version__ = "0.4.0"
__author__ = "Corey Dunaway"
__license__ = "GPL-3.0"

from . import (
    board,
    combat,
    constants,
    fen,
    game,
    kfen,
    layout,
    movement,
    moves,
    ruleset,
    squares,
    types,
    validation,
    victory,
)
from .board import Board
from .combat import (
    CombatOutcome,
    calculate_attack_power,
    calculate_combat,
    calculate_defense_power,
    can_attack,
    execute_capture,
    get_directions,
    get_line_units,
    get_unit_terrain_bonus,
    is_adjacent,
    resolve_combat,
)
from .fen import Fen

# The game record API
from .game import Game, read_game, write_game
from .kfen import (
    convert_fen_to_kfen,
    export_kfen_to_fen,
    read_kfen,
    reconstruct_board_from_history,
    validate_history,
    write_kfen,
)
from .layout import (
    CLASSIC_ARSENALS,
    CLASSIC_FORTRESSES,
    CLASSIC_MOUNTAINS,
    CLASSIC_PASSES,
    CLASSIC_TERRAIN,
    DEFAULT_DEPLOYMENT,
    apply_classic_terrain,
    apply_default_deployment,
    classic_terrain_map,
    create_classic_board,
    create_default_game,
)
from .movement import (
    can_move,
    execute_move,
    generate_moves,
    get_movement_range,
    is_valid_move,
)
from .moves import Move
from .pieces import (
    Cannon,
    Cavalry,
    Infantry,
    Relay,
    SwiftCannon,
    SwiftRelay,
    Unit,
    create_piece,
)
from .ruleset import OPTIONS as RULE_OPTIONS
from .ruleset import RuleOption, RuleSet
from .squares import (
    SQUARES,
    IntoSquare,
    Square,
    coerce_square,
    parse_square,
    square,
    square_col,
    square_distance,
    square_mirror,
    square_name,
    square_row,
)
from .turn import (
    TurnState,
    TurnValidationError,
    can_end_turn,
    get_turn_state,
    get_turn_summary,
    turn_rejection,
    validate_turn_action,
)
from .validation import IllegalActionError, RejectionReason, Status, describe_rejection
from .victory import (
    GameState,
    Outcome,
    Termination,
    VictoryCondition,
    VictoryResult,
    check_network_collapse,
    check_total_annihilation,
    check_victory_conditions,
)

__all__ = [
    'board',
    'combat',
    'constants',
    'fen',
    'game',
    'kfen',
    'layout',
    'moves',
    'ruleset',
    'squares',
    'types',
    'movement',
    'turn',
    'validation',
    'victory',
    'Board',
    'Fen',
    'Game',
    'read_game',
    'write_game',
    'Move',
    'Square',
    'SQUARES',
    'IntoSquare',
    'square',
    'square_name',
    'parse_square',
    'square_row',
    'square_col',
    'square_distance',
    'square_mirror',
    'coerce_square',
    'Unit',
    'Infantry',
    'Cavalry',
    'Cannon',
    'Relay',
    'SwiftCannon',
    'SwiftRelay',
    'create_piece',
    'generate_moves',
    'is_valid_move',
    'execute_move',
    'get_movement_range',
    'can_move',
    'CombatOutcome',
    'calculate_attack_power',
    'calculate_defense_power',
    'calculate_combat',
    'resolve_combat',
    'execute_capture',
    'can_attack',
    'get_directions',
    'get_line_units',
    'is_adjacent',
    'get_unit_terrain_bonus',
    # Rule options
    'RuleSet',
    'RuleOption',
    'RULE_OPTIONS',
    # Typed rejections
    'RejectionReason',
    'IllegalActionError',
    'Status',
    'describe_rejection',
    'turn_rejection',
    # The classic board
    'CLASSIC_TERRAIN',
    'CLASSIC_ARSENALS',
    'CLASSIC_FORTRESSES',
    'CLASSIC_PASSES',
    'CLASSIC_MOUNTAINS',
    'DEFAULT_DEPLOYMENT',
    'classic_terrain_map',
    'apply_classic_terrain',
    'apply_default_deployment',
    'create_classic_board',
    'create_default_game',
    'TurnState',
    'TurnValidationError',
    'get_turn_state',
    'validate_turn_action',
    'can_end_turn',
    'get_turn_summary',
    'GameState',
    'VictoryCondition',
    'VictoryResult',
    'Termination',
    'Outcome',
    'check_total_annihilation',
    'check_network_collapse',
    'check_victory_conditions',
    # KFEN document functions
    'write_kfen',
    'read_kfen',
    'validate_history',
    'reconstruct_board_from_history',
    'convert_fen_to_kfen',
    'export_kfen_to_fen',
]
