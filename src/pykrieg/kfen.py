"""The KFEN reader and writer — JSON game records with board, history, options and metadata.
Files without a rules block load at the defaults; the history rebuilds a playable board.
Console save/load and the self-play round-trip check both run through it.
"""

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple

if TYPE_CHECKING:
    from .board import Board
    from .ruleset import RuleSet

# =====================================================================
# KFEN Data Structures
# =====================================================================

def _default_timestamp() -> str:
    """Generate default timestamp for KFEN metadata."""
    return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')


@dataclass
class KFENMetadata:
    """Metadata for a KFEN game record."""
    game_name: Optional[str] = None
    save_date: str = field(default_factory=_default_timestamp)
    created_date: str = field(default_factory=_default_timestamp)
    players: Optional[Dict[str, str]] = None
    event: Optional[str] = None
    result: str = "ONGOING"  # ONGOING, NORTH_WINS, SOUTH_WINS, DRAW


@dataclass
class KFENBoardInfo:
    """Board information for KFEN."""
    rows: int = 20
    cols: int = 25
    fen: str = ""  # FEN string representation


@dataclass
class KFENGameState:
    """Current game state for KFEN."""
    turn_number: int = 1
    current_player: str = "NORTH"
    current_phase: str = "M"  # M for Movement, B for Battle
    pending_retreats: List[Dict[str, int]] = field(default_factory=list)
    # Format: [{"row": 1, "col": 5}, {"row": 2, "col": 10}, ...]
    # Dislodged units that stay where they are for the rest of the turn: they
    # had no square to retreat to and the rule option that destroys an
    # offline unit was switched off. They add no attack power this turn.
    # Written only when there is one, so that other files are unchanged.
    dislodged_units: List[Dict[str, int]] = field(default_factory=list)


@dataclass
class KFENMove:
    """Represents a single move in KFEN."""
    from_pos: Dict[str, int]  # {"row": int, "col": int}
    to_pos: Dict[str, int]  # {"row": int, "col": int}
    unit_type: str
    unit_id: int
    was_retreat: bool
    destroyed_arsenal: Optional[Dict[str, Any]] = None  # {"row": int, "col": int, "owner": str}


@dataclass
class KFENPhaseChange:
    """Represents a phase change in KFEN."""
    from_phase: str
    to_phase: str
    moves_made: int


@dataclass
class KFENAttack:
    """Represents an attack in KFEN."""
    target: Dict[str, int]  # {"row": int, "col": int}
    outcome: str  # CAPTURE, RETREAT, FAIL
    captured_unit: Optional[Dict[str, str]] = None  # {"unit_type": str, "owner": str}
    retreat_positions: List[Dict[str, int]] = field(default_factory=list)


@dataclass
class KFENTurnEnd:
    """Represents end of turn information in KFEN."""
    captured_units: List[Dict[str, Any]] = field(default_factory=list)
    # Each captured unit: {"row", "col", "unit": {"unit_type", "owner"}, "reason"}


@dataclass
class KFENTurn:
    """Represents a complete turn in KFEN.

    Attributes:
        phase_change: The switch to the battle phase, when the file records
            one. A turn that holds an attack or a passed attack stands in the
            battle phase whether or not the switch is recorded.
        attack_passed: True when the attack of the turn was passed. A passed
            attack spends the attack like a declared one. The key is absent in
            files written before 0.4.0.
    """
    turn_number: int
    player: str  # NORTH or SOUTH
    phase: str  # M or B
    moves: List[KFENMove] = field(default_factory=list)
    phase_change: Optional[KFENPhaseChange] = None
    attack: Optional[KFENAttack] = None
    attack_passed: bool = False
    end_turn: Optional[KFENTurnEnd] = None


@dataclass
class KFENUndoRedo:
    """Undo/redo state for KFEN."""
    max_history: int = 0
    current_index: int = 0


@dataclass
class KFENDocument:
    """Complete KFEN document.

    Attributes:
        rules: The rule options the game is played under, as a
            ``{option name: bool}`` dictionary (see
            :class:`pykrieg.ruleset.RuleSet`). Absent in files written before
            0.4.0, which are then read with every option at its default.
    """
    kfen_version: str = "1.0"
    metadata: KFENMetadata = field(default_factory=KFENMetadata)
    board_info: KFENBoardInfo = field(default_factory=KFENBoardInfo)
    game_state: KFENGameState = field(default_factory=KFENGameState)
    turn_history: List[KFENTurn] = field(default_factory=list)
    undo_redo: KFENUndoRedo = field(default_factory=KFENUndoRedo)
    rules: Dict[str, bool] = field(default_factory=dict)


# =====================================================================
# KFEN Serialization (Writer)
# =====================================================================

def build_kfen_document(board: 'Board', metadata: Optional[KFENMetadata] = None) -> KFENDocument:
    """Build the KFEN document for a board's position and history.

    Args:
        board: The Board object to serialize
        metadata: Optional metadata for the game record; its save date
            refreshes and its result follows the board's state. Without
            it, the board's stored record is used - the created date is
            born at the board's first save and stays with it

    Returns:
        KFENDocument object
    """
    from . import fen

    # Use provided metadata, or the record the board carries, or a fresh one
    if metadata is None:
        stored = dict(board.get_kfen_metadata() or {})
        game_name = stored.get('game_name')
        created = stored.get('created_date')
        players = stored.get('players')
        event = stored.get('event')
        metadata = KFENMetadata(
            game_name=game_name if isinstance(game_name, str) else None,
            created_date=created if isinstance(created, str) else _default_timestamp(),
            players=players if isinstance(players, dict) else None,
            event=event if isinstance(event, str) else None,
        )
    # The save date always describes this save
    metadata.save_date = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    # A game's created date is born at its first save and then travels with
    # the board, so the next save keeps it
    stored = board.get_kfen_metadata() or {}
    if not stored.get('created_date'):
        stored['created_date'] = metadata.created_date
        board.set_kfen_metadata(stored)

    # Set result from board state
    if board.is_game_over():
        metadata.result = board._game_state
    else:
        metadata.result = "ONGOING"

    # Extract board info (without redundant turn state - that's in game_state)
    # FEN is written as a single line (JSON doesn't allow raw newlines in strings)
    fen_string = fen.board_to_fen(board, include_turn_state=False)

    board_info = KFENBoardInfo(
        rows=board.rows,
        cols=board.cols,
        fen=fen_string
    )

    # Extract game state. The retreats in the file are every retreat still
    # owed: a unit of the side to move that has to retreat first is in it too.
    pending_retreats_list = []
    for row, col in board._get_retreats_owed():
        pending_retreats_list.append({"row": row, "col": col})

    game_state = KFENGameState(
        turn_number=board.turn_number,
        current_player=board.turn,
        current_phase=board.phase,
        pending_retreats=pending_retreats_list,
        # A unit dislodged that stays in place made no move the file could
        # tell it by, so it is named here
        dislodged_units=[
            {"row": row, "col": col} for row, col in board._get_dislodged_units()
        ],
    )

    # Extract turn history from undo/redo manager
    turn_history = _extract_turn_history(board)

    # Extract undo/redo state
    undo_redo_info = KFENUndoRedo(
        max_history=board._undo_redo_manager.max_history,
        current_index=len(board._undo_redo_manager.undo_stack)
    )

    # Create document
    return KFENDocument(
        kfen_version="1.0",
        metadata=metadata,
        board_info=board_info,
        game_state=game_state,
        turn_history=turn_history,
        undo_redo=undo_redo_info,
        rules=board.ruleset.to_dict()
    )


def write_kfen(board: 'Board', filename: str, metadata: Optional[KFENMetadata] = None) -> None:
    """Write board state and turn history to KFEN file.

    Args:
        board: The Board object to serialize
        filename: Path to output KFEN file
        metadata: Optional metadata for the game record

    Example:
        >>> import os, tempfile
        >>> from pykrieg import Board
        >>> board = Board()
        >>> metadata = KFENMetadata(game_name="Tournament Final")
        >>> folder = tempfile.mkdtemp()
        >>> write_kfen(board, os.path.join(folder, "game_123.kfen"), metadata)
        >>> os.path.exists(os.path.join(folder, "game_123.kfen"))
        True
    """
    document = build_kfen_document(board, metadata)
    with open(filename, 'w') as f:
        f.write(kfen_dumps(document))


def _extract_turn_history(board: 'Board') -> List[KFENTurn]:
    """Extract turn history from board's undo/redo manager.

    Only the actions still in force are written. An action that was undone and
    replaced stays in the manager's complete log, but it was not played, and a
    file that recorded it would not match the saved position.

    Args:
        board: The Board object

    Returns:
        List of KFENTurn objects representing complete turn history
    """
    from .undo_redo import AttackAction, MoveAction, PassAction, PhaseChange, TurnBoundary

    manager = board._undo_redo_manager
    in_force = {id(action) for action in manager.undo_stack}
    history = [action for action in manager.action_history if id(action) in in_force]
    turns: List[KFENTurn] = []
    current_turn: Optional[KFENTurn] = None
    turn_number = 1
    player = "NORTH"
    phase = "M"

    # The log keeps a limited number of actions, so it may no longer reach
    # back to a turn boundary. The oldest actions then belong to the turn that
    # the first boundary in the log ended.
    head = next(
        (action.from_turn for action in history if isinstance(action, TurnBoundary)),
        ("NORTH", 1),
    )

    for action in history:
        if isinstance(action, TurnBoundary):
            # This marks the end of a turn
            if current_turn is not None:
                # Add turn boundary info
                current_turn.end_turn = KFENTurnEnd(
                    captured_units=[
                        {
                            "row": unit["row"],
                            "col": unit["col"],
                            "unit": {
                                "unit_type": unit.get("unit_type"),
                                "owner": unit.get("owner"),
                            },
                            "reason": unit.get("reason", ""),
                        }
                        for unit in action.captured_units
                    ]
                )
                turns.append(current_turn)

            # Start new turn
            turn_number = action.to_turn[1]
            player = action.to_turn[0]
            phase = "M"  # Always start with movement phase
            current_turn = KFENTurn(
                turn_number=turn_number,
                player=player,
                phase=phase
            )

        elif isinstance(action, MoveAction):
            if current_turn is None:
                # Create initial turn if we haven't seen a TurnBoundary yet
                current_turn = KFENTurn(
                    turn_number=head[1],
                    player=head[0],
                    phase="M"
                )

            move = KFENMove(
                from_pos={"row": action.from_pos[0], "col": action.from_pos[1]},
                to_pos={"row": action.to_pos[0], "col": action.to_pos[1]},
                unit_type=action.unit_type,
                unit_id=action.unit_id,
                was_retreat=action.was_retreat,
                destroyed_arsenal=(
                    {"row": action.destroyed_arsenal[0],
                     "col": action.destroyed_arsenal[1],
                     "owner": action.destroyed_arsenal[2]}
                    if action.destroyed_arsenal else None
                )
            )
            current_turn.moves.append(move)

        elif isinstance(action, AttackAction):
            if current_turn is None:
                # Create initial turn if we haven't seen a TurnBoundary yet
                current_turn = KFENTurn(
                    turn_number=head[1],
                    player=head[0],
                    phase="M"
                )

            retreat_pos = [{"row": pos[0], "col": pos[1]} for pos in action.retreat_positions]
            attack = KFENAttack(
                target={"row": action.target_pos[0], "col": action.target_pos[1]},
                outcome=action.outcome,
                captured_unit=action.captured_unit,
                retreat_positions=retreat_pos
            )
            current_turn.attack = attack

        elif isinstance(action, PhaseChange):
            if current_turn is None:
                # Create initial turn if we haven't seen a TurnBoundary yet
                current_turn = KFENTurn(
                    turn_number=head[1],
                    player=head[0],
                    phase="M"
                )

            current_turn.phase_change = KFENPhaseChange(
                from_phase=action.from_phase,
                to_phase=action.to_phase,
                moves_made=len(current_turn.moves)
            )

        elif isinstance(action, PassAction):
            if current_turn is None:
                # Create initial turn if we haven't seen a TurnBoundary yet
                current_turn = KFENTurn(
                    turn_number=head[1],
                    player=head[0],
                    phase="M"
                )

            current_turn.attack_passed = True

    # Add the last turn if it doesn't end with a TurnBoundary
    if current_turn is not None and (not turns or turns[-1] != current_turn):
        turns.append(current_turn)

    return turns


def _document_to_dict(document: KFENDocument) -> Dict[str, Any]:
    """Convert KFENDocument to dictionary for JSON serialization.

    Args:
        document: KFENDocument to convert

    Returns:
        Dictionary representation
    """
    result: Dict[str, Any] = {
        "kfen_version": document.kfen_version,
        "metadata": {
            "game_name": document.metadata.game_name,
            "save_date": document.metadata.save_date,
            "created_date": document.metadata.created_date,
            "players": document.metadata.players,
            "event": document.metadata.event,
            "result": document.metadata.result
        },
        "board_info": {
            "rows": document.board_info.rows,
            "cols": document.board_info.cols,
            "fen": document.board_info.fen
        },
        "game_state": {
            "turn_number": document.game_state.turn_number,
            "current_player": document.game_state.current_player,
            "current_phase": document.game_state.current_phase,
            "pending_retreats": document.game_state.pending_retreats
        },
        "turn_history": [],
        "undo_redo": {
            "max_history": document.undo_redo.max_history,
            "current_index": document.undo_redo.current_index
        },
        "rules": dict(document.rules)
    }
    if document.game_state.dislodged_units:
        result["game_state"]["dislodged_units"] = document.game_state.dislodged_units

    # Convert turn history
    for turn in document.turn_history:
        turn_dict: Dict[str, Any] = {
            "turn_number": turn.turn_number,
            "player": turn.player,
            "phase": turn.phase,
            "moves": [],
            "phase_change": None,
            "attack": None,
            "end_turn": None
        }

        # Convert moves
        for move in turn.moves:
            move_dict = {
                "from": move.from_pos,
                "to": move.to_pos,
                "unit_type": move.unit_type,
                "unit_id": move.unit_id,
                "was_retreat": move.was_retreat,
                "destroyed_arsenal": move.destroyed_arsenal
            }
            turn_dict["moves"].append(move_dict)

        # Convert phase change
        if turn.phase_change:
            turn_dict["phase_change"] = {
                "from": turn.phase_change.from_phase,
                "to": turn.phase_change.to_phase,
                "moves_made": turn.phase_change.moves_made
            }

        # Convert attack
        if turn.attack:
            turn_dict["attack"] = {
                "target": turn.attack.target,
                "outcome": turn.attack.outcome,
                "captured_unit": turn.attack.captured_unit,
                "retreat_positions": turn.attack.retreat_positions
            }

        # A passed attack is written only when there was one, so that every
        # other file reads exactly as before
        if turn.attack_passed:
            turn_dict["attack_passed"] = True

        # Convert end turn
        if turn.end_turn:
            turn_dict["end_turn"] = {
                "captured_units": turn.end_turn.captured_units
            }

        result["turn_history"].append(turn_dict)

    return result


# =====================================================================
# KFEN Deserialization (Reader)
# =====================================================================

def read_kfen(filename: str) -> KFENDocument:
    """Read KFEN file and return KFENDocument.

    Args:
        filename: Path to KFEN file

    Returns:
        KFENDocument object

    Raises:
        ValueError: If file format is invalid
        IOError: If file cannot be read
    """
    with open(filename) as f:
        json_data = json.load(f)

    return _dict_to_document(json_data)


def kfen_dumps(document: KFENDocument) -> str:
    """Serialize a KFEN document to its JSON text.

    Args:
        document: The KFENDocument to serialize

    Returns:
        The JSON text of the document
    """
    return json.dumps(_document_to_dict(document), indent=2)


def kfen_loads(text: str) -> KFENDocument:
    """Parse the JSON text of a KFEN document.

    Args:
        text: The JSON text of a KFEN document

    Returns:
        KFENDocument object

    Raises:
        ValueError: If the text is not a valid KFEN document
    """
    return _dict_to_document(json.loads(text))


def _dict_to_document(data: Dict[str, Any]) -> KFENDocument:
    """Convert dictionary to KFENDocument.

    Args:
        data: Dictionary representation of KFEN

    Returns:
        KFENDocument object

    Raises:
        ValueError: If data structure is invalid
    """
    # Validate required fields
    if "kfen_version" not in data:
        raise ValueError("Missing required field: kfen_version")

    # Parse metadata
    metadata_dict = data.get("metadata", {})
    metadata = KFENMetadata(
        game_name=metadata_dict.get("game_name"),
        save_date=metadata_dict.get("save_date", ""),
        created_date=metadata_dict.get("created_date", ""),
        players=metadata_dict.get("players"),
        event=metadata_dict.get("event"),
        result=metadata_dict.get("result", "ONGOING")
    )

    # Parse board info
    board_info_dict = data.get("board_info", {})
    board_info = KFENBoardInfo(
        rows=board_info_dict.get("rows", 20),
        cols=board_info_dict.get("cols", 25),
        fen=board_info_dict.get("fen", "")
    )

    # Parse game state
    game_state_dict = data.get("game_state", {})
    dislodged = game_state_dict.get("dislodged_units", [])
    if not isinstance(dislodged, list) or not all(
        isinstance(pos, dict)
        and isinstance(pos.get("row"), int)
        and isinstance(pos.get("col"), int)
        for pos in dislodged
    ):
        raise ValueError(
            "Invalid game state: 'dislodged_units' must be a list of "
            f"{{'row', 'col'}} objects, got {dislodged!r}"
        )
    game_state = KFENGameState(
        turn_number=game_state_dict.get("turn_number", 1),
        current_player=game_state_dict.get("current_player", "NORTH"),
        current_phase=game_state_dict.get("current_phase", "M"),
        pending_retreats=game_state_dict.get("pending_retreats", []),
        dislodged_units=dislodged,
    )

    # Parse turn history
    turn_history_list = data.get("turn_history", [])
    turn_history = []
    for turn_dict in turn_history_list:
        turn = KFENTurn(
            turn_number=turn_dict.get("turn_number", 1),
            player=turn_dict.get("player", "NORTH"),
            phase=turn_dict.get("phase", "M")
        )

        # Parse moves
        moves_list = turn_dict.get("moves", [])
        for move_dict in moves_list:
            move = KFENMove(
                from_pos=move_dict.get("from", {}),
                to_pos=move_dict.get("to", {}),
                unit_type=move_dict.get("unit_type", ""),
                unit_id=move_dict.get("unit_id", 0),
                was_retreat=move_dict.get("was_retreat", False),
                destroyed_arsenal=move_dict.get("destroyed_arsenal")
            )
            turn.moves.append(move)

        # Parse phase change
        phase_change_dict = turn_dict.get("phase_change")
        if phase_change_dict:
            turn.phase_change = KFENPhaseChange(
                from_phase=phase_change_dict.get("from", "M"),
                to_phase=phase_change_dict.get("to", "B"),
                moves_made=phase_change_dict.get("moves_made", 0)
            )

        # Parse attack
        attack_dict = turn_dict.get("attack")
        if attack_dict:
            turn.attack = KFENAttack(
                target=attack_dict.get("target", {}),
                outcome=attack_dict.get("outcome", ""),
                captured_unit=attack_dict.get("captured_unit"),
                retreat_positions=attack_dict.get("retreat_positions", [])
            )

        # A passed attack is absent in files written before 0.4.0
        attack_passed = turn_dict.get("attack_passed", False)
        if not isinstance(attack_passed, bool):
            raise ValueError(
                f"Invalid turn history: 'attack_passed' must be true or false, "
                f"got {attack_passed!r}"
            )
        turn.attack_passed = attack_passed

        # Parse end turn
        end_turn_dict = turn_dict.get("end_turn")
        if end_turn_dict:
            turn.end_turn = KFENTurnEnd(
                captured_units=end_turn_dict.get("captured_units", [])
            )

        turn_history.append(turn)

    # Parse undo/redo
    undo_redo_dict = data.get("undo_redo", {})
    undo_redo = KFENUndoRedo(
        max_history=undo_redo_dict.get("max_history", 0),
        current_index=undo_redo_dict.get("current_index", 0)
    )

    # Parse rule options: unknown names and non-boolean values are refused
    rules_dict = data.get("rules", {})
    if not isinstance(rules_dict, dict):
        raise ValueError("Invalid rules: expected an object of rule options")
    from .ruleset import RuleSet
    rules = RuleSet.from_dict(rules_dict).to_dict()

    return KFENDocument(
        kfen_version=data["kfen_version"],
        metadata=metadata,
        board_info=board_info,
        game_state=game_state,
        turn_history=turn_history,
        undo_redo=undo_redo,
        rules=rules
    )


# =====================================================================
# KFEN Validation
# =====================================================================

def _validate_game_state(document: KFENDocument) -> Tuple[bool, Optional[str]]:
    """Validate game state fields in KFEN document.

    Args:
        document: KFENDocument to validate

    Returns:
        Tuple of (is_valid, error_message)
    """
    # Validate game state consistency
    if document.game_state.turn_number < 1:
        msg = "Invalid game state: turn_number must be >= 1"
        msg += f", got {document.game_state.turn_number}"
        return False, msg

    if document.game_state.current_player not in ["NORTH", "SOUTH"]:
        msg = "Invalid game state: current_player must be NORTH or SOUTH"
        msg += f", got {document.game_state.current_player}"
        return False, msg

    if document.game_state.current_phase not in ["M", "B"]:
        msg = "Invalid game state: current_phase must be M or B"
        msg += f", got {document.game_state.current_phase}"
        return False, msg

    # Validate metadata result
    valid_results = ["ONGOING", "NORTH_WINS", "SOUTH_WINS", "DRAW"]
    if document.metadata.result not in valid_results:
        return False, f"Invalid metadata result: {document.metadata.result}"

    return True, None


def validate_history(document: KFENDocument) -> Tuple[bool, Optional[str]]:
    """Validate turn history in KFEN document.

    Allows incomplete/partial histories (e.g., turns 8-11 when on turn 11).
    Validates internal consistency rather than requiring sequential from turn 1.

    Args:
        document: KFENDocument to validate

    Returns:
        Tuple of (is_valid, error_message)
        - is_valid: True if history is valid, False otherwise
        - error_message: Error description if invalid, None if valid
    """
    # Check version compatibility
    if document.kfen_version not in ["1.0"]:
        return False, f"Unsupported KFEN version: {document.kfen_version}"

    # Validate board dimensions
    if document.board_info.rows <= 0 or document.board_info.cols <= 0:
        return False, "Invalid board dimensions"

    # If no history, only validate game state
    if not document.turn_history:
        return _validate_game_state(document)

    # Validate turn sequence (allow gaps, require internal consistency)
    for i, turn in enumerate(document.turn_history):
        # Check turn number is positive
        if turn.turn_number < 1:
            return False, f"Turn {i}: turn_number must be >= 1, got {turn.turn_number}"

        # Validate player string
        if turn.player not in ["NORTH", "SOUTH"]:
            return False, f"Turn {i}: invalid player '{turn.player}'"

        # Validate phase
        if turn.phase not in ["M", "B"]:
            return False, f"Turn {i}: invalid phase '{turn.phase}'"

        # Check move count (max 5)
        if len(turn.moves) > 5:
            return False, f"Turn {i}: too many moves ({len(turn.moves)}, max 5)"

        # A turn holds one attack or one passed attack, never both
        if turn.attack is not None and turn.attack_passed:
            return False, f"Turn {i}: records an attack and a passed attack"

        # This engine only switches from the movement phase to the battle phase
        change = turn.phase_change
        if change is not None and (change.from_phase, change.to_phase) != ("M", "B"):
            return False, (
                f"Turn {i}: unsupported phase change "
                f"'{change.from_phase}' to '{change.to_phase}'"
            )

        # Verify players alternate between consecutive turns
        if i > 0:
            prev_turn = document.turn_history[i - 1]
            # If these are consecutive turn numbers, players must alternate
            if prev_turn.turn_number + 1 == turn.turn_number:
                expected_player = "SOUTH" if prev_turn.player == "NORTH" else "NORTH"
                if turn.player != expected_player:
                    return False, f"Turn {i}: expected player {expected_player}, got {turn.player}"

    # Validate game state consistency
    is_valid, error = _validate_game_state(document)
    if not is_valid:
        return False, error

    # If history exists, verify game_state is consistent with last turn
    if document.turn_history:
        last_turn = document.turn_history[-1]

        # Check if turn_number is not less than last turn
        if document.game_state.turn_number < last_turn.turn_number:
            msg = (f"game_state.turn_number ({document.game_state.turn_number}) "
                    f"is less than last turn ({last_turn.turn_number})")
            return False, msg

        # Note: We allow game_state.turn_number > last_turn.turn_number
        # This happens when we're in the middle of a turn (no TurnBoundary yet)

        # Check if current_player is consistent
        # For now, be lenient - partial histories may have inconsistencies here

    return True, None


# =====================================================================
# Board Reconstruction
# =====================================================================

def reconstruct_board_from_history(document: KFENDocument,
                                   ruleset: Optional['RuleSet'] = None) -> 'Board':
    """Reconstruct board from KFEN document with full history.

    The position is taken from the FEN; the history is not replayed. What the
    file does restore beyond the squares is everything the rules need in order
    to keep refusing the same moves after loading: the moves already made in
    the current turn, whether its attack has been spent (including on the
    taking of an arsenal), the units that retreated this turn, and the retreats
    still owed by the side to move.

    The history goes into the manager's ``action_history`` whole, so that the
    game can be saved again without losing it. Only the actions of the
    current, un-ended turn are put on the undo stack: they are the only ones
    the file allows to be undone exactly. Undoing further would need the
    positions the earlier turns were played from, which a partial history
    does not carry.

    Args:
        document: KFENDocument to reconstruct from
        ruleset: The rule options to play the position under. None takes them
            from the document (``document.rules``), or the defaults for a file
            written before 0.4.0.

    Returns:
        Board object with complete state and history

    Raises:
        ValueError: If history is invalid, the rules are unknown, the history
            does not match the position, or reconstruction fails
    """
    from .ruleset import RuleSet

    # Validate history first
    is_valid, error = validate_history(document)
    if not is_valid:
        raise ValueError(f"Invalid KFEN history: {error}")

    if ruleset is None:
        ruleset = RuleSet.from_dict(document.rules or None)

    # Load board from FEN
    from . import fen
    board = fen.fen_to_board(document.board_info.fen, ruleset=ruleset)

    # Set game state
    board._turn = document.game_state.current_player
    board._turn_number = document.game_state.turn_number
    board._current_phase = document.game_state.current_phase

    # Restore pending retreats
    for retreat_pos in document.game_state.pending_retreats:
        board._add_pending_retreat(retreat_pos["row"], retreat_pos["col"])

    # Reconstruct undo/redo history
    board._undo_redo_manager.clear()
    _reconstruct_undo_redo_history(board, document.turn_history)

    # Put the current turn back together: moves made, attack spent, retreats
    # made earlier in the turn
    _restore_current_turn(board, document)

    # A dislodged unit of the side to move retreats before anything else. One
    # with nowhere to go would have been destroyed when its turn began, so a
    # file that still shows it does not describe a position play can reach.
    destroyed = board._resolve_retreats()
    if destroyed:
        row, col = destroyed[0][0], destroyed[0][1]
        raise ValueError(
            f"Invalid pending retreat: the unit at ({row}, {col}) has no square "
            f"to retreat to"
        )

    # Units dislodged that stay where they are add no attack power this turn.
    # Only a game whose rules spare an offline unit can have one.
    if document.game_state.dislodged_units:
        if ruleset.dislodged_offline_unit_destroyed:
            raise ValueError(
                "KFEN game_state records dislodged units that stay, which the "
                "rule option 'dislodged_offline_unit_destroyed' of the saved "
                "game does not allow"
            )
        for pos in document.game_state.dislodged_units:
            board._mark_dislodged(pos["row"], pos["col"])

    # The game state follows from the position
    board._check_victory()

    # Set undo/redo state
    board._undo_redo_manager.max_history = document.undo_redo.max_history

    # The record's identity fields travel with the document: a loaded game
    # saves again under its own name and creation date (the save date
    # describes saves, not the game, so it is not restored)
    metadata = document.metadata
    board._kfen_metadata = {
        'game_name': metadata.game_name,
        'created_date': metadata.created_date,
        'players': metadata.players,
        'event': metadata.event,
        'result': metadata.result,
    }

    return board


def _restore_current_turn(board: 'Board', document: KFENDocument) -> None:
    """Restore the in-progress turn of a KFEN document onto the board.

    The last turn of the history is the one in progress when it has no
    ``end_turn``. Its moves and its attack must agree with the position: each
    move ends on a unit of the side to move, and a move that took an arsenal
    has spent the attack of the turn.

    Raises:
        ValueError: If the history does not match the position.
    """
    if not document.turn_history:
        return
    turn = document.turn_history[-1]
    if turn.end_turn is not None:
        return

    state = document.game_state
    if (turn.turn_number, turn.player) != (state.turn_number, state.current_player):
        raise ValueError(
            "KFEN history does not match game_state: the last turn is "
            f"{turn.player}'s turn {turn.turn_number}, game_state says "
            f"{state.current_player}'s turn {state.turn_number}"
        )

    # A switch to the battle phase is never taken back within a turn, so a
    # turn that records one was saved in the battle phase
    switched = (
        turn.phase_change is not None or turn.attack is not None or turn.attack_passed
    )
    if switched and state.current_phase != "B":
        raise ValueError(
            "KFEN history does not match game_state: the last turn records a "
            f"switch to the battle phase, game_state says phase '{state.current_phase}'"
        )

    # The history of the turn in progress is authoritative: the FEN actions
    # field cannot tell "the attack has been passed" from "not yet declared".
    board._attacks_this_turn = 0
    board._attack_target = None

    for move in turn.moves:
        to = (move.to_pos["row"], move.to_pos["col"])
        unit = board._get_unit(*to)
        if getattr(unit, 'owner', None) != board.turn:
            raise ValueError(
                f"KFEN history does not match the board: the move to {to} "
                f"does not end on a unit of {board.turn}"
            )
        board._moved_units.add((move.from_pos["row"], move.from_pos["col"]))
        board._moved_unit_ids.add(id(unit))
        board._moves_made.append((move.from_pos["row"], move.from_pos["col"], to[0], to[1]))
        # A unit that retreated this turn adds no attack
        if move.was_retreat:
            board._retreated_unit_ids.add(id(unit))
        # Taking an arsenal is the attack of the turn
        if move.destroyed_arsenal:
            board._attacks_this_turn = 1

    if turn.attack is not None:
        board._attacks_this_turn = 1
        board._attack_target = (turn.attack.target["row"], turn.attack.target["col"])
    elif turn.attack_passed:
        # A passed attack has spent the attack of the turn all the same
        board._attacks_this_turn = 1


def _reconstruct_undo_redo_history(board: 'Board', turn_history: List[KFENTurn]) -> None:
    """Rebuild the undo/redo history from the turn history of a file.

    The complete history goes into ``action_history``, with a turn boundary
    after each recorded turn, so that a later save writes the same turns back.
    Only the actions of the current, un-ended turn also go on the undo stack;
    their unit ids are replaced by the ids of the units now on the board. The
    manager stamps the rebuilt history, so pop() can name its records.

    Args:
        board: Board object to populate history for
        turn_history: List of KFENTurn objects
    """
    from .undo_redo import AttackAction, MoveAction, PassAction, PhaseChange, TurnBoundary

    current_turn_player = "NORTH"
    current_turn_number = 1
    last_index = len(turn_history) - 1
    history: List[Any] = []
    undoable: List[Any] = []

    for index, turn in enumerate(turn_history):
        # The last turn is still in progress when it was never ended
        in_progress = index == last_index and turn.end_turn is None
        undoable = []

        # Add moves
        for move in turn.moves:
            unit = board._get_unit(move.to_pos["row"], move.to_pos["col"])
            move_action = MoveAction(
                from_pos=(move.from_pos["row"], move.from_pos["col"]),
                to_pos=(move.to_pos["row"], move.to_pos["col"]),
                # A stored id is only meaningful to the process that wrote it
                unit_id=id(unit) if (in_progress and unit is not None) else move.unit_id,
                unit_type=move.unit_type,
                owner=turn.player,  # Player who made the move
                was_retreat=move.was_retreat,
                destroyed_arsenal=(
                    (move.destroyed_arsenal["row"],
                     move.destroyed_arsenal["col"],
                     move.destroyed_arsenal["owner"])
                    if move.destroyed_arsenal else None
                )
            )
            history.append(move_action)
            if in_progress:
                undoable.append(move_action)

        # The switch to the battle phase: recorded in the file, or implied by
        # an attack or a pass, which are only made in the battle phase
        if turn.phase_change is not None or turn.attack is not None or turn.attack_passed:
            phase_action = PhaseChange(from_phase="M", to_phase="B")
            history.append(phase_action)
            if in_progress:
                undoable.append(phase_action)

        # A passed attack spends the attack of the turn
        if turn.attack_passed:
            pass_action = PassAction(attacker=turn.player)
            history.append(pass_action)
            if in_progress:
                undoable.append(pass_action)

        # Add attack if present
        if turn.attack:
            retreat_pos_list = [(pos["row"], pos["col"]) for pos in turn.attack.retreat_positions]
            attack_action = AttackAction(
                target_pos=(turn.attack.target["row"], turn.attack.target["col"]),
                outcome=turn.attack.outcome,
                attacker=turn.player,
                captured_unit=turn.attack.captured_unit,
                retreat_positions=retreat_pos_list
            )
            history.append(attack_action)
            if in_progress:
                undoable.append(attack_action)

        # Add turn boundary
        turn_boundary_action = TurnBoundary(
            from_turn=(current_turn_player, current_turn_number),
            to_turn=(turn.player, turn.turn_number),
            from_phase="M",
            from_moves_made=[],
            from_attacks_this_turn=1 if turn.attack else 0,
            from_attack_target=None,
            from_units_must_retreat=set()
        )
        history.append(turn_boundary_action)

        # Update turn tracking
        current_turn_number = turn.turn_number
        current_turn_player = turn.player

    # The stamps follow the recorded order, so pop() can name the records of a
    # loaded game exactly as it names those of a game played in this process
    board._undo_redo_manager.restore(history, undoable)


# =====================================================================
# FEN Conversion
# =====================================================================

def convert_fen_to_kfen(fen_file: str, kfen_file: str,
                        metadata: Optional[KFENMetadata] = None) -> None:
    """Convert FEN file to KFEN format.

    Args:
        fen_file: Path to input FEN file
        kfen_file: Path to output KFEN file
        metadata: Optional metadata for the game record

    Example:
        >>> import os, tempfile
        >>> from pykrieg import Board
        >>> from pykrieg.fen import board_to_fen
        >>> folder = tempfile.mkdtemp()
        >>> fen_file = os.path.join(folder, "old_save.fen")
        >>> written = open(fen_file, "w").write(board_to_fen(Board()))
        >>> convert_fen_to_kfen(fen_file, os.path.join(folder, "new_save.kfen"))
        >>> os.path.exists(os.path.join(folder, "new_save.kfen"))
        True
    """
    from . import fen

    # Read FEN file
    with open(fen_file) as f:
        fen_string = f.read().strip()

    # Load board from FEN
    board = fen.fen_to_board(fen_string)

    # Set created_date from file modification time if not provided
    if metadata is None:
        import os
        metadata = KFENMetadata(
            created_date=datetime.fromtimestamp(os.path.getmtime(fen_file)).isoformat() + 'Z'
        )

    # Write KFEN
    write_kfen(board, kfen_file, metadata)


def export_kfen_to_fen(kfen_file: str, fen_file: str) -> None:
    """Export board state from KFEN to FEN format.

    Args:
        kfen_file: Path to input KFEN file
        fen_file: Path to output FEN file

    Example:
        >>> import os, tempfile
        >>> from pykrieg import Board
        >>> folder = tempfile.mkdtemp()
        >>> kfen_file = os.path.join(folder, "game.kfen")
        >>> fen_file = os.path.join(folder, "game.fen")
        >>> write_kfen(Board(), kfen_file)
        >>> export_kfen_to_fen(kfen_file, fen_file)
        >>> os.path.exists(fen_file)
        True
    """
    from . import fen

    # Read KFEN file
    document = read_kfen(kfen_file)

    # Reconstruct board from KFEN (this adds turn state)
    board = reconstruct_board_from_history(document)

    # Generate complete FEN with turn state
    fen_string = fen.board_to_fen(board, include_turn_state=True)

    # Write FEN file
    with open(fen_file, 'w') as f:
        f.write(fen_string)
