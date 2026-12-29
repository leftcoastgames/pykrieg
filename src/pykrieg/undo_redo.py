"""The undo/redo manager — a snapshot after every accepted action, with named boundaries.
Restores positions, unit identity and the turn bookkeeping; KFEN keeps the stack across a save.
Board delegates undo(), redo() and the history queries here.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple, Union


@dataclass
class MoveAction:
    """Represents a move action for undo/redo."""
    from_pos: Tuple[int, int]
    to_pos: Tuple[int, int]
    unit_id: int
    unit_type: str
    owner: str
    was_retreat: bool
    destroyed_arsenal: Optional[Tuple[int, int, str]] = None  # Arsenal destroyed: (row, col, owner)
    action_type: str = 'move'

    def to_dict(self) -> Dict[str, Any]:
        """Convert MoveAction to dictionary for KFEN serialization.

        Returns:
            Dictionary representation of this action
        """
        result: Dict[str, Any] = {
            "from_pos": {"row": self.from_pos[0], "col": self.from_pos[1]},
            "to_pos": {"row": self.to_pos[0], "col": self.to_pos[1]},
            "unit_id": self.unit_id,
            "unit_type": self.unit_type,
            "owner": self.owner,
            "was_retreat": self.was_retreat,
            "action_type": self.action_type
        }
        if self.destroyed_arsenal:
            result["destroyed_arsenal"] = {
                "row": self.destroyed_arsenal[0],
                "col": self.destroyed_arsenal[1],
                "owner": self.destroyed_arsenal[2]
            }
        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'MoveAction':
        """Create MoveAction from dictionary (KFEN deserialization).

        Args:
            data: Dictionary representation of this action

        Returns:
            MoveAction object
        """
        destroyed_arsenal = None
        if "destroyed_arsenal" in data and data["destroyed_arsenal"]:
            destroyed_arsenal = (
                data["destroyed_arsenal"]["row"],
                data["destroyed_arsenal"]["col"],
                data["destroyed_arsenal"]["owner"]
            )

        return cls(
            from_pos=(data["from_pos"]["row"], data["from_pos"]["col"]),
            to_pos=(data["to_pos"]["row"], data["to_pos"]["col"]),
            unit_id=data["unit_id"],
            unit_type=data["unit_type"],
            owner=data["owner"],
            was_retreat=data["was_retreat"],
            destroyed_arsenal=destroyed_arsenal
        )


@dataclass
class AttackAction:
    """Represents an attack action for undo/redo."""
    target_pos: Tuple[int, int]
    outcome: str  # 'CAPTURE', 'RETREAT', 'FAIL'
    attacker: str
    captured_unit: Optional[Dict[str, Any]] = None  # {'unit_type': str, 'owner': str} if captured
    retreat_positions: List[Tuple[int, int]] = field(
        default_factory=list
    )  # Units marked for retreat
    action_type: str = 'attack'
    # The captured unit itself, so that an undo puts the same object back. The
    # board tells its units apart by object: whether a unit has moved or
    # retreated this turn is remembered for the object, and a new object on
    # its square would no longer be that unit. Kept in memory only.
    captured_unit_object: Optional[Any] = field(default=None, repr=False, compare=False)

    def to_dict(self) -> Dict[str, Any]:
        """Convert AttackAction to dictionary for KFEN serialization.

        Returns:
            Dictionary representation of this action
        """
        return {
            "target_pos": {"row": self.target_pos[0], "col": self.target_pos[1]},
            "outcome": self.outcome,
            "attacker": self.attacker,
            "captured_unit": self.captured_unit,
            "retreat_positions": [
                {"row": pos[0], "col": pos[1]} for pos in self.retreat_positions
            ],
            "action_type": self.action_type
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'AttackAction':
        """Create AttackAction from dictionary (KFEN deserialization).

        Args:
            data: Dictionary representation of this action

        Returns:
            AttackAction object
        """
        return cls(
            target_pos=(data["target_pos"]["row"], data["target_pos"]["col"]),
            outcome=data["outcome"],
            attacker=data["attacker"],
            captured_unit=data.get("captured_unit"),
            retreat_positions=[
                (pos["row"], pos["col"]) for pos in data.get("retreat_positions", [])
            ]
        )


@dataclass
class TurnBoundary:
    """Represents a turn boundary for undo/redo.

    Attributes:
        from_turn: (player, turn_number) before the turn ended
        to_turn: (player, turn_number) after the turn ended
        from_phase: Phase before the turn ended
        from_moves_made: Moves made before the turn ended
        from_attacks_this_turn: Attack count before the turn ended
        from_attack_target: Attack target before the turn ended
        from_units_must_retreat: Units that had to retreat before the turn ended
        from_pending_retreats: Pending retreats before the turn ended
        from_moved_unit_ids: Units that had moved before the turn ended (in memory only)
        from_retreated_unit_ids: Units that had retreated in that turn (in memory only)
        captured_units: Units destroyed at this boundary for want of a retreat
            square, each ``{'row', 'col', 'unit_type', 'owner', 'reason'}``
        captured_unit_objects: Those units themselves, in the same order, so
            that an undo puts the same objects back (see AttackAction).
            Kept in memory only.
    """
    from_turn: Tuple[str, int]  # (player, turn_number)
    to_turn: Tuple[str, int]  # (player, turn_number)
    from_phase: str
    from_moves_made: List[Tuple[int, int, int, int]]
    from_attacks_this_turn: int
    from_attack_target: Optional[Tuple[int, int]]
    from_units_must_retreat: Set[Tuple[int, int]]
    from_pending_retreats: List[Tuple[int, int]] = field(default_factory=list)
    from_moved_unit_ids: Set[int] = field(default_factory=set)
    from_retreated_unit_ids: Set[int] = field(default_factory=set)
    captured_units: List[Dict[str, Any]] = field(default_factory=list)
    action_type: str = 'turn_boundary'
    captured_unit_objects: List[Any] = field(
        default_factory=list, repr=False, compare=False
    )

    def to_dict(self) -> Dict[str, Any]:
        """Convert TurnBoundary to dictionary for KFEN serialization.

        Returns:
            Dictionary representation of this action
        """
        return {
            "from_turn": {"player": self.from_turn[0], "turn_number": self.from_turn[1]},
            "to_turn": {"player": self.to_turn[0], "turn_number": self.to_turn[1]},
            "from_phase": self.from_phase,
            "from_moves_made": self.from_moves_made,
            "from_attacks_this_turn": self.from_attacks_this_turn,
            "from_attack_target": (
                {"row": self.from_attack_target[0], "col": self.from_attack_target[1]}
                if self.from_attack_target else None
            ),
            "from_units_must_retreat": list(self.from_units_must_retreat),
            "from_pending_retreats": [
                {"row": pos[0], "col": pos[1]} for pos in self.from_pending_retreats
            ],
            "captured_units": [dict(captured) for captured in self.captured_units],
            "action_type": self.action_type
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'TurnBoundary':
        """Create TurnBoundary from dictionary (KFEN deserialization).

        Args:
            data: Dictionary representation of this action

        Returns:
            TurnBoundary object
        """
        attack_target = None
        if data.get("from_attack_target"):
            attack_target = (
                data["from_attack_target"]["row"],
                data["from_attack_target"]["col"]
            )

        pending_retreats: List[Tuple[int, int]] = []
        for pos in data.get("from_pending_retreats", []):
            if isinstance(pos, dict):
                pending_retreats.append((pos["row"], pos["col"]))
            else:
                pending_retreats.append((pos[0], pos[1]))

        return cls(
            from_turn=(data["from_turn"]["player"], data["from_turn"]["turn_number"]),
            to_turn=(data["to_turn"]["player"], data["to_turn"]["turn_number"]),
            from_phase=data["from_phase"],
            from_moves_made=data["from_moves_made"],
            from_attacks_this_turn=data["from_attacks_this_turn"],
            from_attack_target=attack_target,
            from_units_must_retreat={
                (pos["row"], pos["col"]) if isinstance(pos, dict) else (pos[0], pos[1])
                for pos in data.get("from_units_must_retreat", [])
            },
            from_pending_retreats=pending_retreats,
            captured_units=[dict(captured) for captured in data.get("captured_units", [])],
        )


@dataclass
class PhaseChange:
    """Represents a switch from the movement phase to the battle phase."""
    from_phase: str  # 'M'
    to_phase: str  # 'B'
    action_type: str = 'phase_change'

    def to_dict(self) -> Dict[str, Any]:
        """Convert PhaseChange to dictionary for KFEN serialization.

        Returns:
            Dictionary representation of this action
        """
        return {
            "from_phase": self.from_phase,
            "to_phase": self.to_phase,
            "action_type": self.action_type
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'PhaseChange':
        """Create PhaseChange from dictionary (KFEN deserialization).

        Args:
            data: Dictionary representation of this action

        Returns:
            PhaseChange object
        """
        return cls(
            from_phase=data["from_phase"],
            to_phase=data["to_phase"]
        )


@dataclass
class PassAction:
    """Represents a passed attack for undo/redo.

    A pass spends the attack of the turn just as a declared one does, so it is
    an action of its own and an undo has to give the attack back.
    """
    attacker: str  # 'NORTH' or 'SOUTH'
    action_type: str = 'pass'

    def to_dict(self) -> Dict[str, Any]:
        """Convert PassAction to dictionary for KFEN serialization.

        Returns:
            Dictionary representation of this action
        """
        return {
            "attacker": self.attacker,
            "action_type": self.action_type
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'PassAction':
        """Create PassAction from dictionary (KFEN deserialization).

        Args:
            data: Dictionary representation of this action

        Returns:
            PassAction object
        """
        return cls(attacker=data["attacker"])


# Type alias for all action types
Action = Union[MoveAction, AttackAction, TurnBoundary, PhaseChange, PassAction]


class UndoRedoManager:
    """Manages undo/redo functionality for game board.

    This class maintains action history, undo stack, and redo stack,
    and provides methods to record, undo, and redo actions.
    """

    def __init__(self, max_history: int = 0) -> None:
        """Initialize UndoRedoManager.

        Args:
            max_history: Maximum number of actions to keep in history, 0 (the
                default) for unlimited history. A cap also shortens the undo
                stack and the turn history a save writes: a long game loses its
                opening from the record, so keep it unlimited unless memory is
                the concern.
        """
        self.action_history: List[Action] = []
        self.undo_stack: List[Action] = []
        self.redo_stack: List[Action] = []
        # The sequence number of every action, beside its stack entry: a stamp
        # that survives undo, redo and trimming, so a push can name the exact
        # record it must later be unwound to.
        self._next_seq: int = 1
        self._undo_seqs: List[int] = []
        self._redo_seqs: List[int] = []
        self.max_history: int = max_history
        self._recording_during_undo_redo: bool = False

    def current_seq(self) -> int:
        """Return the sequence number of the action on top of the undo stack; 0 when empty."""
        return self._undo_seqs[-1] if self._undo_seqs else 0

    def record_action(self, action: Action) -> None:
        """Record an action for undo/redo.

        Args:
            action: The action to record
        """
        # Don't record actions during undo/redo operations
        if self._recording_during_undo_redo:
            return

        seq = self._next_seq
        self._next_seq += 1

        # Add to action history
        self.action_history.append(action)

        # Push to undo stack
        self.undo_stack.append(action)
        self._undo_seqs.append(seq)

        # Clear redo stack
        self.redo_stack.clear()
        self._redo_seqs.clear()

        # Trim history if needed
        if self.max_history > 0 and len(self.action_history) > self.max_history:
            self._drop_oldest()

    def _drop_oldest(self) -> None:
        """Drop the oldest history entry, and its undo record while it is still on the stack.

        The record is found by identity, never by value. An undone action stays in
        the history, so a search that pushes and pops one move many times fills the
        history with equal copies; matching by value would then evict the live
        record of the move just played instead of the expired one.
        """
        oldest_action = self.action_history.pop(0)
        for index, stacked in enumerate(self.undo_stack):
            if stacked is oldest_action:
                del self.undo_stack[index]
                del self._undo_seqs[index]
                return

    def undo(self, board: Any) -> Action:
        """Undo most recent action.

        Args:
            board: The Board object to apply undo to

        Returns:
            The action that was undone

        Raises:
            ValueError: If no actions to undo
        """
        if not self.can_undo():
            raise ValueError("No actions to undo")

        # Pop action from undo stack
        action = self.undo_stack.pop()
        seq = self._undo_seqs.pop()

        # Set flag to prevent clearing redo stack during undo
        self._recording_during_undo_redo = True

        try:
            # Execute reverse operation based on action type
            if action.action_type == 'move':
                self._undo_move(board, action)  # type: ignore[arg-type]
            elif action.action_type == 'attack':
                self._undo_attack(board, action)  # type: ignore[arg-type]
            elif action.action_type == 'turn_boundary':
                self._undo_turn_boundary(board, action)  # type: ignore[arg-type]
            elif action.action_type == 'phase_change':
                self._undo_phase_change(board, action)  # type: ignore[arg-type]
            elif action.action_type == 'pass':
                self._undo_pass(board, action)  # type: ignore[arg-type]

            # Mark network as dirty
            board._network_dirty = True

            # The game state follows from the position: undoing the action
            # that won the game reopens it
            board._check_victory()
        finally:
            self._recording_during_undo_redo = False

        # Push action to redo stack
        self.redo_stack.append(action)
        self._redo_seqs.append(seq)

        return action

    def redo(self, board: Any) -> Action:
        """Redo most recently undone action.

        Args:
            board: The Board object to apply redo to

        Returns:
            The action that was redone

        Raises:
            ValueError: If no actions to redo
        """
        if not self.can_redo():
            raise ValueError("No actions to redo")

        # Pop action from redo stack
        action = self.redo_stack.pop()
        seq = self._redo_seqs.pop()

        # Set flag to prevent clearing redo stack during redo
        self._recording_during_undo_redo = True

        try:
            # Re-execute action based on type
            if action.action_type == 'move':
                self._redo_move(board, action)  # type: ignore[arg-type]
            elif action.action_type == 'attack':
                self._redo_attack(board, action)  # type: ignore[arg-type]
            elif action.action_type == 'turn_boundary':
                self._redo_turn_boundary(board, action)  # type: ignore[arg-type]
            elif action.action_type == 'phase_change':
                self._redo_phase_change(board, action)  # type: ignore[arg-type]
            elif action.action_type == 'pass':
                self._redo_pass(board, action)  # type: ignore[arg-type]

            # Mark network as dirty
            board._network_dirty = True

            # The game state follows from the position
            board._check_victory()
        finally:
            self._recording_during_undo_redo = False

        # Push action back to undo stack
        self.undo_stack.append(action)
        self._undo_seqs.append(seq)

        return action

    def undo_multiple(self, board: Any, count: int) -> List[Action]:
        """Undo multiple actions.

        Args:
            board: The Board object to apply undo to
            count: Number of actions to undo

        Returns:
            List of actions that were undone

        Raises:
            ValueError: If count exceeds available actions
        """
        if count > len(self.undo_stack):
            raise ValueError(f"Cannot undo {count} actions, only {len(self.undo_stack)} available")

        undone_actions = []
        for _ in range(count):
            action = self.undo(board)
            undone_actions.append(action)

        return undone_actions

    def redo_multiple(self, board: Any, count: int) -> List[Action]:
        """Redo multiple actions.

        Args:
            board: The Board object to apply redo to
            count: Number of actions to redo

        Returns:
            List of actions that were redone

        Raises:
            ValueError: If count exceeds available actions
        """
        if count > len(self.redo_stack):
            raise ValueError(f"Cannot redo {count} actions, only {len(self.redo_stack)} available")

        redone_actions = []
        for _ in range(count):
            action = self.redo(board)
            redone_actions.append(action)

        return redone_actions

    def can_undo(self) -> bool:
        """Check if undo is available.

        Returns:
            True if undo is available, False otherwise
        """
        return len(self.undo_stack) > 0

    def can_redo(self) -> bool:
        """Check if redo is available.

        Returns:
            True if redo is available, False otherwise
        """
        return len(self.redo_stack) > 0

    def set_max_history(self, max_size: int) -> None:
        """Set maximum history size.

        Args:
            max_size: Maximum number of actions to keep. Set to 0 for unlimited.
        """
        self.max_history = max_size

        # Trim action_history if needed
        if self.max_history > 0 and len(self.action_history) > self.max_history:
            excess = len(self.action_history) - self.max_history
            for _ in range(excess):
                self._drop_oldest()

    def clear(self) -> None:
        """Clear all undo/redo history.

        This should be called on save/load operations.
        """
        self.action_history.clear()
        self.undo_stack.clear()
        self.redo_stack.clear()
        self._undo_seqs.clear()
        self._redo_seqs.clear()

    def restore(self, history: List[Action], undoable: List[Action]) -> None:
        """Adopt a history rebuilt from a file in place of the current one.

        Every action of ``history`` is stamped in order, as play would have stamped
        it. The actions named in ``undoable`` (by identity) take their place on the
        undo stack; the rest are history only. Nothing can be redone afterwards.

        Args:
            history: The complete action history, oldest first
            undoable: The actions that may still be undone, each one also in history
        """
        self.clear()
        wanted = {id(action) for action in undoable}
        seq = self._next_seq
        for action in history:
            self.action_history.append(action)
            if id(action) in wanted:
                self.undo_stack.append(action)
                self._undo_seqs.append(seq)
            seq += 1
        self._next_seq = seq

    def copy(self) -> 'UndoRedoManager':
        """Return an independent manager over the same records.

        The stacks are new lists and the counters travel; the records themselves
        are shared, which is sound because a recorded action is never changed
        afterwards — the undo paths copy a record's containers before the board
        takes them. A board's copy() clones its history through here.

        Returns:
            A manager with the same history, undo and redo stacks as this one
        """
        clone = UndoRedoManager(max_history=self.max_history)
        clone.action_history = list(self.action_history)
        clone.undo_stack = list(self.undo_stack)
        clone.redo_stack = list(self.redo_stack)
        clone._undo_seqs = list(self._undo_seqs)
        clone._redo_seqs = list(self._redo_seqs)
        clone._next_seq = self._next_seq
        clone._recording_during_undo_redo = self._recording_during_undo_redo
        return clone

    def get_history_size(self) -> int:
        """Get current history size.

        Returns:
            Number of actions in history
        """
        return len(self.action_history)

    # Private undo methods

    def _undo_move(self, board: Any, action: MoveAction) -> None:
        """Undo a move action.

        Args:
            board: The Board object
            action: The MoveAction to undo
        """
        from_pos = action.from_pos
        to_pos = action.to_pos

        # Get unit from destination
        unit = board._get_unit(to_pos[0], to_pos[1])
        if unit is None:
            raise ValueError(f"No unit at destination {to_pos} to undo move")

        # Move unit back to source
        board._board[from_pos[0]][from_pos[1]] = unit
        board._board[to_pos[0]][to_pos[1]] = None

        # Remove from board._moved_units
        if from_pos in board._moved_units:
            board._moved_units.remove(from_pos)

        # Remove from board._moved_unit_ids
        if action.unit_id in board._moved_unit_ids:
            board._moved_unit_ids.remove(action.unit_id)

        # Remove from board._moves_made
        move_tuple = (from_pos[0], from_pos[1], to_pos[0], to_pos[1])
        if move_tuple in board._moves_made:
            board._moves_made.remove(move_tuple)

        # If was retreat, add back to board._units_must_retreat; the unit has
        # then not retreated this turn. Its retreat is not pending again: the
        # turn had already begun, and a unit of the current player that has to
        # retreat is owed that retreat without being pending.
        if action.was_retreat:
            board._units_must_retreat.add(from_pos)
            board._retreated_unit_ids.discard(id(unit))

        # If arsenal was destroyed, recreate it. Taking an arsenal was the
        # attack of the turn, so that attack is available again.
        if action.destroyed_arsenal:
            row, col, owner = action.destroyed_arsenal
            board._restore_arsenal(row, col, owner)
            board._attacks_this_turn = max(0, board._attacks_this_turn - 1)

    def _undo_attack(self, board: Any, action: AttackAction) -> None:
        """Undo an attack action.

        Args:
            board: The Board object
            action: The AttackAction to undo
        """
        target_pos = action.target_pos

        # Handle based on outcome
        if action.outcome == 'CAPTURE':
            # Put the captured unit back on its square: the very object the
            # attack removed when the record holds it, otherwise a new unit of
            # the same kind (a record rebuilt from a file holds no object)
            if action.captured_unit_object is not None:
                board.place_unit(target_pos[0], target_pos[1], action.captured_unit_object)
            elif action.captured_unit:
                unit_type = action.captured_unit['unit_type']
                owner = action.captured_unit['owner']
                board.create_and_place_unit(target_pos[0], target_pos[1], unit_type, owner)

            # Remove from pending retreats if present
            if target_pos in board._pending_retreats:
                board._pending_retreats.remove(target_pos)

        elif action.outcome == 'RETREAT':
            # Remove from pending retreats
            if target_pos in board._pending_retreats:
                board._pending_retreats.remove(target_pos)

        # For both CAPTURE and RETREAT: remove retreat markers
        if action.outcome in ('CAPTURE', 'RETREAT'):
            # Remove all retreat positions marked by this attack
            for pos in action.retreat_positions:
                if pos in board._units_must_retreat:
                    board._units_must_retreat.remove(pos)

        # For all outcomes: decrement attack counter
        if board._attacks_this_turn > 0:
            board._attacks_this_turn -= 1

        # Clear attack target
        if board._attack_target == target_pos:
            board._attack_target = None

    def _undo_phase_change(self, board: Any, action: PhaseChange) -> None:
        """Undo a switch to the battle phase.

        The phase is all that a switch changes, so it is set back directly.

        Args:
            board: The Board object
            action: The PhaseChange to undo
        """
        board._current_phase = action.from_phase

    def _undo_pass(self, board: Any, action: PassAction) -> None:
        """Undo a passed attack: the attack of the turn is available again.

        Args:
            board: The Board object
            action: The PassAction to undo
        """
        if board._attacks_this_turn > 0:
            board._attacks_this_turn -= 1

    def _undo_turn_boundary(self, board: Any, action: TurnBoundary) -> None:
        """Undo a turn boundary action.

        Args:
            board: The Board object
            action: The TurnBoundary to undo
        """
        # Restore turn number and player
        board._turn_number = action.from_turn[1]
        board._turn = action.from_turn[0]

        # Restore phase
        board._current_phase = action.from_phase

        # Restore moved_units and moved_unit_ids
        board._moved_units.clear()
        board._moved_unit_ids.clear()
        for move in action.from_moves_made:
            from_pos = (move[0], move[1])
            board._moved_units.add(from_pos)
        board._moved_unit_ids.update(action.from_moved_unit_ids)

        # Restore moves_made
        board._moves_made = action.from_moves_made.copy()

        # Restore attacks_this_turn
        board._attacks_this_turn = action.from_attacks_this_turn

        # Restore attack_target
        board._attack_target = action.from_attack_target

        # Restore units_must_retreat and the pending retreats that were
        # resolved when the new player's turn began
        board._units_must_retreat = action.from_units_must_retreat.copy()
        board._pending_retreats = list(action.from_pending_retreats)
        board._retreated_unit_ids = set(action.from_retreated_unit_ids)

        # Put back the units destroyed for want of a retreat square: the same
        # objects the turn change removed when the record holds them
        for index, captured in enumerate(action.captured_units):
            row, col = captured['row'], captured['col']
            if board._get_unit(row, col) is not None:
                continue
            kept = (
                action.captured_unit_objects[index]
                if index < len(action.captured_unit_objects) else None
            )
            if kept is not None:
                board.place_unit(row, col, kept)
            else:
                board.create_and_place_unit(
                    row, col, captured['unit_type'], captured['owner']
                )

    # Private redo methods

    def _redo_move(self, board: Any, action: MoveAction) -> None:
        """Redo a move action.

        Args:
            board: The Board object
            action: The MoveAction to redo
        """
        from_pos = action.from_pos
        to_pos = action.to_pos

        # Call make_turn_move to re-execute the move
        # This will handle all of tracking and state updates
        board._make_turn_move(from_pos[0], from_pos[1], to_pos[0], to_pos[1])

    def _redo_attack(self, board: Any, action: AttackAction) -> None:
        """Redo an attack action.

        Args:
            board: The Board object
            action: The AttackAction to redo
        """
        target_pos = action.target_pos

        # Call make_turn_attack to re-execute the attack
        # This will handle all of tracking and state updates
        board._make_turn_attack(target_pos[0], target_pos[1])

    def _redo_phase_change(self, board: Any, action: PhaseChange) -> None:
        """Redo a switch to the battle phase.

        Args:
            board: The Board object
            action: The PhaseChange to redo
        """
        board._current_phase = action.to_phase

    def _redo_pass(self, board: Any, action: PassAction) -> None:
        """Redo a passed attack: the attack of the turn is spent again.

        Args:
            board: The Board object
            action: The PassAction to redo
        """
        board._attacks_this_turn += 1
        board._attack_target = None  # Pass = no target

    def _redo_turn_boundary(self, board: Any, action: TurnBoundary) -> None:
        """Redo a turn boundary action.

        The turn change is replayed through the board itself, so that the new
        player's retreats are resolved again exactly as they were. The caller
        suppresses recording, so no second boundary action is stored.

        A boundary rebuilt from a file (see
        :func:`pykrieg.kfen.reconstruct_board_from_history`) did not come from
        this board's ``end_turn()``, so replaying it would not land on the
        recorded turn; in that case the recorded turn is restored directly.

        Args:
            board: The Board object
            action: The TurnBoundary to redo
        """
        from . import constants

        try:
            board.end_turn()
        except ValueError:
            # The record cannot be replayed: restore the recorded state.
            self._restore_recorded_turn(board, action, constants)
        else:
            if (board._turn, board._turn_number) != tuple(action.to_turn):
                self._restore_recorded_turn(board, action, constants)

    @staticmethod
    def _restore_recorded_turn(board: Any, action: TurnBoundary,
                               constants: Any) -> None:
        """Put the board into the turn a boundary record says followed it."""
        board._turn_number = action.to_turn[1]
        board._turn = action.to_turn[0]
        board._current_phase = constants.PHASE_MOVEMENT

        # Clear per-turn state
        board._moved_units.clear()
        board._moved_unit_ids.clear()
        board._moves_made.clear()
        board._attacks_this_turn = 0
        board._attack_target = None
        board._retreated_unit_ids.clear()
