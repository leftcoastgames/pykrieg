"""Pykrieg — the engine package for Guy Debord's Le Jeu de la Guerre.
Exposes the board, the rules, the save formats and the protocol; every public name is here.
Frontends import from this package; the console demo is the separate pykrieg-console distribution.
"""

__version__ = "0.4.0"
__author__ = "Corey Dunaway"
__license__ = "GPL-3.0"

from . import board as board
from . import combat as combat
from . import constants as constants
from . import fen as fen
from . import game as game
from . import kfen as kfen
from . import layout as layout
from . import movement as movement
from . import moves as moves
from . import ruleset as ruleset
from . import squares as squares
from . import turn as turn
from . import types as types
from . import validation as validation
from . import victory as victory
from . import zobrist as zobrist
from .board import Board
from .combat import CombatOutcome as CombatOutcome
from .combat import calculate_attack_power as calculate_attack_power
from .combat import calculate_combat as calculate_combat
from .combat import calculate_defense_power as calculate_defense_power
from .combat import can_attack as can_attack
from .combat import execute_capture as execute_capture
from .combat import get_directions as get_directions
from .combat import get_line_units as get_line_units
from .combat import get_unit_terrain_bonus as get_unit_terrain_bonus
from .combat import is_adjacent as is_adjacent
from .combat import resolve_combat as resolve_combat

# The game record API
from .game import Game, read_game, write_game
from .kfen import convert_fen_to_kfen as convert_fen_to_kfen
from .kfen import export_kfen_to_fen as export_kfen_to_fen
from .kfen import read_kfen as read_kfen
from .kfen import reconstruct_board_from_history as reconstruct_board_from_history
from .kfen import validate_history as validate_history
from .kfen import write_kfen as write_kfen
from .layout import (
    CLASSIC_ARSENALS,
    CLASSIC_FORTRESSES,
    CLASSIC_MOUNTAINS,
    CLASSIC_PASSES,
    CLASSIC_TERRAIN,
    DEFAULT_DEPLOYMENT,
    classic_terrain_map,
    create_classic_board,
    create_default_game,
)
from .layout import apply_classic_terrain as apply_classic_terrain
from .layout import apply_default_deployment as apply_default_deployment
from .movement import can_move as can_move
from .movement import execute_move as execute_move
from .movement import generate_moves as generate_moves
from .movement import get_movement_range as get_movement_range
from .movement import is_valid_move as is_valid_move
from .moves import LegalMoveGenerator, Move
from .moves import MoveKind as MoveKind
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
from .ruleset import RuleOption as RuleOption
from .ruleset import RuleSet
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
from .turn import TurnState as TurnState
from .turn import TurnValidationError as TurnValidationError
from .turn import can_end_turn as can_end_turn
from .turn import get_turn_state as get_turn_state
from .turn import get_turn_summary as get_turn_summary
from .turn import turn_rejection as turn_rejection
from .turn import validate_turn_action as validate_turn_action
from .validation import IllegalActionError, RejectionReason, Status, describe_rejection
from .victory import GameState as GameState
from .victory import (
    Outcome,
    Termination,
)
from .victory import VictoryCondition as VictoryCondition
from .victory import VictoryResult as VictoryResult
from .victory import check_network_collapse as check_network_collapse
from .victory import check_total_annihilation as check_total_annihilation
from .victory import check_victory_conditions as check_victory_conditions
from .zobrist import zobrist_hash as zobrist_hash

__all__ = [
    # The packages
    'board',
    'combat',
    'constants',
    'fen',
    'game',
    'kfen',
    'layout',
    'movement',
    'moves',
    'ruleset',
    'squares',
    'types',
    'turn',
    'validation',
    'victory',
    'zobrist',
    # The board and its vocabulary
    'Board',
    'Move',
    'MoveKind',
    'LegalMoveGenerator',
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
    # Units
    'Unit',
    'Infantry',
    'Cavalry',
    'Cannon',
    'Relay',
    'SwiftCannon',
    'SwiftRelay',
    'create_piece',
    # Rules and the classic board
    'RuleSet',
    'create_classic_board',
    'create_default_game',
    'CLASSIC_TERRAIN',
    'CLASSIC_ARSENALS',
    'CLASSIC_FORTRESSES',
    'CLASSIC_PASSES',
    'CLASSIC_MOUNTAINS',
    'DEFAULT_DEPLOYMENT',
    'classic_terrain_map',
    # The turn law and its refusals
    'RejectionReason',
    'IllegalActionError',
    'Status',
    'describe_rejection',
    # The game's end
    'Outcome',
    'Termination',
    # The position's identity
    'zobrist_hash',
    # The game record
    'Game',
    'read_game',
    'write_game',
]
