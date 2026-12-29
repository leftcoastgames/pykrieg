"""The turn state an undo has to give back: the phase switch and the pass.
Neither changes a square, so for a long time neither was recorded.
An undo popped the action before it; the records and refusals are pinned here.
"""
import json

import pytest

from pykrieg.board import Board
from pykrieg.combat import calculate_attack_power
from pykrieg.constants import (
    PLAYER_NORTH,
    PLAYER_SOUTH,
    UNIT_CAVALRY,
    UNIT_INFANTRY,
)
from pykrieg.fen import board_to_fen, fen_to_board
from pykrieg.kfen import read_kfen, reconstruct_board_from_history, write_kfen
from pykrieg.ruleset import RuleSet
from pykrieg.undo_redo import (
    MoveAction,
    PassAction,
    PhaseChange,
    TurnBoundary,
    UndoRedoManager,
)
from pykrieg.validation import RejectionReason

from .support import ongoing_board

INF, CAV = UNIT_INFANTRY, UNIT_CAVALRY
REASON = RejectionReason
NORTH, SOUTH = PLAYER_NORTH, PLAYER_SOUTH


def state(board):
    """Units, player, phase and the counters of the turn, in a comparable form."""
    units = sorted(
        (row, col, board.get_unit_type(row, col), board.get_unit_owner(row, col),
         board.has_moved_this_turn(row, col), board.is_unit_retreated(row, col))
        for row in range(board.rows)
        for col in range(board.cols)
        if board.get_unit(row, col) is not None
    )
    return (
        units,
        board.turn,
        board.turn_number,
        board.current_phase,
        board.get_moves_this_turn(),
        board.get_attacks_this_turn(),
        board.get_attack_target(),
        sorted(board.get_units_must_retreat()),
        sorted(board.get_pending_retreats()),
        board.is_game_over(),
    )


def stack_types(board):
    """The actions on the undo stack, oldest first."""
    return [type(action).__name__ for action in board.undo_redo_manager.undo_stack]


def north_before_a_charge():
    """North's turn, a cavalry next to South's lone infantry.

    The charge (7) is one more than the infantry defends with (6): the
    infantry is dislodged and has to retreat when its turn comes.
    """
    board = ongoing_board()
    for row, col, kind, owner in (
        (7, 7, CAV, NORTH),
        (10, 10, INF, NORTH),
        (7, 6, INF, SOUTH),
    ):
        board.create_and_place_unit(row, col, kind, owner)
    return board


def north_after_a_pass():
    """North's turn, battle phase, one move made and the attack passed."""
    board = ongoing_board()
    board.create_and_place_unit(5, 5, INF, NORTH)
    board.make_turn_move(5, 5, 6, 5)
    board.switch_to_battle_phase()
    board.pass_attack()
    return board


def save(board, tmp_path, name="game.kfen"):
    """Writes a board's KFEN under a tmp_path name."""
    path = tmp_path / name
    write_kfen(board, str(path))
    return path


def load(path):
    """Rebuilds the board from a saved KFEN file."""
    return reconstruct_board_from_history(read_kfen(str(path)))


def rewrite(path, edit):
    """Change the JSON of a saved game with ``edit`` and return its path."""
    data = json.loads(path.read_text())
    edit(data)
    path.write_text(json.dumps(data))
    return path


def last_turn(document):
    """The last recorded turn of a KFEN document."""
    return document.turn_history[-1]


class TestPhaseSwitchUndo:
    """The phase switch is an undoable action: recorded, undone, redone, cleared."""
    def test_switch_is_recorded(self):
        """Switching to battle records the phase change."""
        board = ongoing_board()
        board.switch_to_battle_phase()
        assert stack_types(board) == ["PhaseChange"]
        action = board.undo_redo_manager.undo_stack[0]
        assert (action.from_phase, action.to_phase) == ("M", "B")

    def test_undo_returns_to_the_movement_phase(self):
        """Undoing the switch returns to the movement phase."""
        board = ongoing_board()
        board.create_and_place_unit(5, 5, INF, NORTH)
        before = state(board)
        board.make_turn_move(5, 5, 6, 5)

        board.switch_to_battle_phase()
        assert board.current_phase == "B"
        board.undo()

        # The move still stands; only the switch is taken back
        assert board.current_phase == "M"
        assert board.get_moves_this_turn() == 1
        assert board.get_unit(6, 5) is not None
        assert board.move_rejection(6, 5, 7, 5) is REASON.UNIT_ALREADY_MOVED

        # The next undo is the move
        board.undo()
        assert state(board) == before
        assert stack_types(board) == []

    def test_redo_switches_again(self):
        """Redoing the switch re-enters the battle phase."""
        board = ongoing_board()
        board.switch_to_battle_phase()
        board.undo()
        board.redo()
        assert board.current_phase == "B"
        assert stack_types(board) == ["PhaseChange"]

    def test_a_new_action_clears_the_redo_of_a_switch(self):
        """A new action after undoing clears the switch's redo."""
        board = ongoing_board()
        board.create_and_place_unit(5, 5, INF, NORTH)
        board.switch_to_battle_phase()
        board.undo()
        board.make_turn_move(5, 5, 6, 5)
        assert board.can_redo() is False
        assert stack_types(board) == ["MoveAction"]


class TestPassUndo:
    """The pass is an undoable action: recorded, undone, redone, traversed."""
    def test_pass_is_recorded(self):
        """Passing the attack records the pass."""
        board = ongoing_board()
        board.switch_to_battle_phase()
        board.pass_attack()
        assert stack_types(board) == ["PhaseChange", "PassAction"]
        assert board.undo_redo_manager.undo_stack[1].attacker == NORTH

    def test_undo_gives_the_attack_back(self):
        """Undoing the pass gives the attack back."""
        board = north_after_a_pass()
        assert board.end_turn_rejection() is None
        board.undo()

        # Battle phase, the attack not spent: it has to be declared or passed
        assert board.current_phase == "B"
        assert board.get_attacks_this_turn() == 0
        assert board.pass_rejection() is None
        assert board.end_turn_rejection() is REASON.ATTACK_OR_PASS_REQUIRED

    def test_redo_passes_again(self):
        """Redoing passes again."""
        board = north_after_a_pass()
        board.undo()
        board.redo()
        assert board.get_attacks_this_turn() == 1
        assert board.get_attack_target() is None
        assert board.pass_rejection() is REASON.ATTACK_ALREADY_MADE
        assert board.end_turn_rejection() is None

    def test_undo_across_the_end_of_a_passed_turn(self):
        """Undo crosses the end of a passed turn coherently."""
        board = north_after_a_pass()
        passed = state(board)
        board.end_turn()
        assert board.turn == SOUTH

        board.undo()
        # South's turn did not begin: North sits where the pass left it
        assert state(board) == passed
        assert stack_types(board) == ["MoveAction", "PhaseChange", "PassAction"]


class TestWholeTurnsReplay:
    """Whole turns replay step by step under undo and redo."""
    def test_two_turns_undo_and_redo_step_by_step(self):
        """Two turns undo and redo action by action to identical states."""
        board = north_before_a_charge()
        steps = [
            lambda: board.make_turn_move(10, 10, 11, 10),
            board.switch_to_battle_phase,
            lambda: board.make_turn_attack(7, 6),
            board.end_turn,
            # South's dislodged infantry retreats first, then passes
            lambda: board.make_turn_move(7, 6, 6, 5),
            board.switch_to_battle_phase,
            board.pass_attack,
            board.end_turn,
        ]

        states = [state(board)]
        results = []
        for step in steps:
            results.append(step())
            states.append(state(board))

        # What was played, for the reader of a failure further down
        assert results[2]["outcome"].value == "RETREAT"
        assert board.get_unit_owner(6, 5) == SOUTH
        assert board.turn_number == 3
        assert stack_types(board) == [
            "MoveAction", "PhaseChange", "AttackAction", "TurnBoundary",
            "MoveAction", "PhaseChange", "PassAction", "TurnBoundary",
        ]

        for expected in reversed(states[:-1]):
            board.undo()
            assert state(board) == expected
        assert board.can_undo() is False

        for expected in states[1:]:
            board.redo()
            assert state(board) == expected
        assert board.can_redo() is False

    def test_undo_count_counts_the_switch_and_the_pass(self):
        """The undo count includes the switch and the pass records."""
        board = north_after_a_pass()
        # One undo takes the pass, a second the switch, a third the move
        board.undo(3)
        assert board.get_moves_this_turn() == 0
        assert board.get_unit(5, 5) is not None
        board.redo(3)
        assert board.get_attacks_this_turn() == 1


class TestActionRecords:
    """The action records: dict roundtrips, value comparison, undo placement."""
    @pytest.mark.parametrize("action", [PhaseChange("M", "B"), PassAction("SOUTH")])
    def test_to_dict_and_back(self, action):
        """A record's dict roundtrips to an equal record."""
        rebuilt = type(action).from_dict(action.to_dict())
        assert rebuilt == action
        assert rebuilt.action_type == action.action_type

    def test_records_compare_by_value(self):
        """Records compare by value, not identity."""
        assert PhaseChange("M", "B") == PhaseChange("M", "B")
        assert PassAction(NORTH) != PassAction(SOUTH)

    def test_records_sit_among_the_other_actions(self):
        """The records sit in the UndoRedoManager beside the moves."""
        manager = UndoRedoManager()
        for action in (
            MoveAction((0, 0), (1, 1), 1, "INFANTRY", NORTH, False),
            PhaseChange("M", "B"),
            PassAction(NORTH),
            TurnBoundary((NORTH, 1), (SOUTH, 2), "B", [], 1, None, set()),
        ):
            manager.record_action(action)
        assert [type(action).__name__ for action in manager.undo_stack] == [
            "MoveAction", "PhaseChange", "PassAction", "TurnBoundary",
        ]


def set_game_phase_to_movement(data):
    """Rewrites a saved game back into the movement phase."""
    data["game_state"]["current_phase"] = "M"


def add_a_pass_to_the_last_turn(data):
    """Adds an attack-passed flag to the saved last turn."""
    data["turn_history"][-1]["attack_passed"] = True


def write_the_pass_as_a_word(data):
    """Writes the attack-passed flag as a word instead of a boolean."""
    data["turn_history"][-1]["attack_passed"] = "yes"


def switch_back_in_the_last_turn(data):
    """Rewrites the saved switch back into the movement phase."""
    data["turn_history"][-1]["phase_change"]["to"] = "M"


def drop_the_recorded_switch(data):
    """Removes the phase-change record from the saved turn."""
    data["turn_history"][-1].pop("phase_change")


class TestSavedTurnState:
    """The saved turn state: writes, refusals, and reloads hold exactly."""
    def test_switch_and_pass_are_written(self, tmp_path):
        """The saved turn records both the switch and the pass."""
        path = save(north_after_a_pass(), tmp_path)
        turn = last_turn(read_kfen(str(path)))

        change = turn.phase_change
        assert change is not None
        assert (change.from_phase, change.to_phase, change.moves_made) == ("M", "B", 1)
        assert turn.attack_passed is True
        assert turn.attack is None
        assert '"attack_passed": true' in path.read_text()

    def test_turn_without_a_pass_writes_no_key(self, tmp_path):
        """A turn without a pass writes no attack-passed key."""
        board = ongoing_board()
        board.create_and_place_unit(5, 5, INF, NORTH)
        board.make_turn_move(5, 5, 6, 5)
        board.end_turn()
        assert "attack_passed" not in save(board, tmp_path).read_text()

    def test_loaded_turn_undoes_to_the_movement_phase(self, tmp_path):
        """A loaded passed turn still undoes to the movement phase."""
        board = load(save(north_after_a_pass(), tmp_path))

        assert board.current_phase == "B"
        assert board.get_attacks_this_turn() == 1
        assert board.end_turn_rejection() is None
        assert stack_types(board) == ["MoveAction", "PhaseChange", "PassAction"]

        board.undo()
        assert board.current_phase == "B"
        assert board.get_attacks_this_turn() == 0
        board.undo()
        assert board.current_phase == "M"
        assert board.get_moves_this_turn() == 1
        board.undo()
        assert board.get_moves_this_turn() == 0
        assert board.get_unit(5, 5) is not None
        assert board.can_undo() is False

        board.redo(3)
        assert board.current_phase == "B"
        assert board.get_attacks_this_turn() == 1

    def test_switch_without_attack_or_pass_is_saved(self, tmp_path):
        """A lone switch saves without an attack or a pass."""
        board = ongoing_board()
        board.switch_to_battle_phase()
        board = load(save(board, tmp_path))

        assert board.current_phase == "B"
        assert board.get_attacks_this_turn() == 0
        assert stack_types(board) == ["PhaseChange"]
        board.undo()
        assert board.current_phase == "M"

    def test_attack_is_saved_with_its_switch(self, tmp_path):
        """The attack saves together with its switch."""
        board = north_before_a_charge()
        board.switch_to_battle_phase()
        board.make_turn_attack(7, 6)
        board = load(save(board, tmp_path))

        assert stack_types(board) == ["PhaseChange", "AttackAction"]
        board.undo()
        assert board.get_attacks_this_turn() == 0
        assert board.get_pending_retreats() == []
        board.undo()
        assert board.current_phase == "M"

    def test_saved_again_after_loading(self, tmp_path):
        """A loaded turn saves again identically."""
        board = load(save(north_after_a_pass(), tmp_path))
        turn = last_turn(read_kfen(str(save(board, tmp_path, "again.kfen"))))

        assert turn.phase_change is not None
        assert turn.attack_passed is True
        assert len(turn.moves) == 1

    def test_file_from_before_the_switch_was_recorded(self, tmp_path):
        """Older files hold the attack but not the switch before it."""
        board = north_before_a_charge()
        board.switch_to_battle_phase()
        board.make_turn_attack(7, 6)
        path = rewrite(save(board, tmp_path), drop_the_recorded_switch)
        board = load(path)

        # The attack can only have been made in the battle phase
        assert board.current_phase == "B"
        assert stack_types(board) == ["PhaseChange", "AttackAction"]
        board.undo()
        board.undo()
        assert board.current_phase == "M"

    def test_passed_turn_saved_in_the_movement_phase_is_refused(self, tmp_path):
        """A passed turn saved in the movement phase is refused."""
        path = rewrite(save(north_after_a_pass(), tmp_path), set_game_phase_to_movement)
        with pytest.raises(ValueError, match="battle phase"):
            load(path)

    def test_attack_and_pass_together_are_refused(self, tmp_path):
        """An attack and a pass together are refused."""
        board = north_before_a_charge()
        board.switch_to_battle_phase()
        board.make_turn_attack(7, 6)
        path = rewrite(save(board, tmp_path), add_a_pass_to_the_last_turn)
        with pytest.raises(ValueError, match="an attack and a passed attack"):
            load(path)

    def test_pass_that_is_not_true_or_false_is_refused(self, tmp_path):
        """A pass flag that is not true or false is refused."""
        path = rewrite(save(north_after_a_pass(), tmp_path), write_the_pass_as_a_word)
        with pytest.raises(ValueError, match="attack_passed"):
            read_kfen(str(path))

    def test_other_phase_changes_are_refused(self, tmp_path):
        """Phase changes other than movement-to-battle are refused."""
        path = rewrite(save(north_after_a_pass(), tmp_path), switch_back_in_the_last_turn)
        with pytest.raises(ValueError, match="unsupported phase change"):
            load(path)


class TestHistoryInForce:
    """The history stays in force: replaced moves were never played."""
    def test_replaced_move_is_not_written(self, tmp_path):
        """A move that was undone for another one was not played."""
        board = ongoing_board()
        board.create_and_place_unit(5, 5, INF, NORTH)
        board.create_and_place_unit(5, 10, INF, NORTH)
        board.make_turn_move(5, 5, 6, 5)
        board.undo()
        board.make_turn_move(5, 10, 6, 10)

        path = save(board, tmp_path)
        moves = last_turn(read_kfen(str(path))).moves
        assert [(move.from_pos["row"], move.from_pos["col"]) for move in moves] == [(5, 10)]
        # A file with both moves would not match the board it was saved from
        board = load(path)
        assert board.get_unit(6, 5) is None
        assert board.get_unit(6, 10) is not None

    def test_redone_action_is_written_once(self, tmp_path):
        """A redone action is written into the save exactly once."""
        board = ongoing_board()
        board.create_and_place_unit(5, 5, INF, NORTH)
        board.make_turn_move(5, 5, 6, 5)
        board.undo()
        board.redo()

        moves = last_turn(read_kfen(str(save(board, tmp_path)))).moves
        assert len(moves) == 1

    def test_replaced_switch_is_not_written(self, tmp_path):
        """Two switches look alike: the one still in force is the one written."""
        board = ongoing_board()
        board.create_and_place_unit(5, 5, INF, NORTH)
        board.switch_to_battle_phase()
        board.undo()
        board.make_turn_move(5, 5, 6, 5)
        board.switch_to_battle_phase()

        path = save(board, tmp_path)
        turn = last_turn(read_kfen(str(path)))
        assert turn.phase_change is not None
        assert stack_types(load(path)) == ["MoveAction", "PhaseChange"]

    def test_trimmed_history_names_the_turns_right(self, tmp_path):
        """A log too long to reach back to turn 1 still names its first turns."""
        board = ongoing_board()
        for start, owner in ((5, NORTH), (15, SOUTH)):
            for offset in range(3):
                board.create_and_place_unit(start, 5 + offset, INF, owner)

        # Four actions per turn: a move, the switch, a pass, the end of turn
        def play_turn(row, col):
            """Plays one turn's move and switches to battle."""
            board.make_turn_move(row, col, row + (1 if row == 5 else -1), col)
            board.switch_to_battle_phase()
            board.pass_attack()
            board.end_turn()

        board.set_max_undo_history(6)
        play_turn(5, 5)  # North, turn 1
        play_turn(15, 5)  # South, turn 2
        board.make_turn_move(5, 7, 6, 7)  # North, turn 3
        board.switch_to_battle_phase()

        # Ten actions were recorded; the log keeps the last six, which begin
        # with South's move of turn 2
        assert board.undo_redo_manager.get_history_size() == 6
        path = save(board, tmp_path)
        turns = read_kfen(str(path)).turn_history
        assert [(turn.turn_number, turn.player) for turn in turns] == [
            (2, SOUTH), (3, NORTH),
        ]
        assert len(turns[0].moves) == 1
        assert turns[0].attack_passed is True
        assert turns[0].phase_change is not None
        assert turns[1].attack_passed is False
        assert turns[1].phase_change is not None

        loaded = load(path)
        assert (loaded.turn_number, loaded.current_phase) == (3, "B")
        assert stack_types(loaded) == ["MoveAction", "PhaseChange"]


def south_owes_a_retreat():
    """South's turn has begun: its dislodged infantry has to retreat first."""
    board = north_before_a_charge()
    board.switch_to_battle_phase()
    board.make_turn_attack(7, 6)
    board.end_turn()
    return board


def refuses_everything_but_the_retreat(board):
    """The side to move owes a retreat: check it on a loaded board."""
    assert board.turn == SOUTH
    assert board.get_units_must_retreat() == [(7, 6)]
    assert board.move_rejection(19, 24, 18, 24) is REASON.ANOTHER_UNIT_MUST_RETREAT
    assert board.end_turn_rejection() is REASON.UNIT_MUST_RETREAT
    with pytest.raises(ValueError, match="must retreat"):
        board.switch_to_battle_phase()
    assert board.move_rejection(7, 6, 6, 5) is None
    board.make_turn_move(7, 6, 6, 5)
    assert board.get_retreats_owed() == []
    assert board.get_units_must_retreat() == []


class TestOwedRetreats:
    """A retreat the side to move still owes is part of the saved game.

    A dislodged unit is pending until its side's turn begins, and is then a
    unit that must retreat first. The two save formats stored the pending ones
    only, so a game saved at that point loaded with no retreat to make.
    """

    def test_the_two_lists_are_told_apart(self):
        """The pending list stays empty while the owed obligation stands."""
        board = south_owes_a_retreat()
        assert board.get_pending_retreats() == []
        assert board.get_units_must_retreat() == [(7, 6)]
        assert board.get_retreats_owed() == [(7, 6)]

    def test_pending_and_owed_are_both_listed(self):
        """The pending list and the owed obligation can both be listed."""
        board = south_owes_a_retreat()
        # North's infantry at (10, 10) dislodged, waiting for North's turn
        board.add_pending_retreat(10, 10)
        assert board.get_pending_retreats() == [(10, 10)]
        # The pending ones come first, then those owed this turn
        assert board.get_retreats_owed() == [(10, 10), (7, 6)]

    def test_undone_retreat_move_gives_the_obligation_back(self):
        """Undoing the retreat move restores the obligation."""
        board = south_owes_a_retreat()
        board.make_turn_move(7, 6, 6, 5)
        board.undo()
        assert board.get_units_must_retreat() == [(7, 6)]
        # It is owed now, not pending: nothing waits for a later turn
        assert board.get_pending_retreats() == []
        assert board.get_retreats_owed() == [(7, 6)]

    def test_kfen_keeps_the_obligation(self, tmp_path):
        """KFEN keeps the owed obligation across a save."""
        path = save(south_owes_a_retreat(), tmp_path)
        assert read_kfen(str(path)).game_state.pending_retreats == [
            {"row": 7, "col": 6},
        ]
        refuses_everything_but_the_retreat(load(path))

    def test_fen_keeps_the_obligation(self):
        """FEN keeps the owed obligation in its tail."""
        text = board_to_fen(south_owes_a_retreat())
        assert text.endswith("/S/M/[]/2/[7,6]")
        refuses_everything_but_the_retreat(fen_to_board(text))

    def test_both_lists_survive_a_kfen_round_trip(self, tmp_path):
        """Both lists survive a KFEN round trip."""
        board = south_owes_a_retreat()
        board.add_pending_retreat(10, 10)
        loaded = load(save(board, tmp_path))
        assert loaded.get_units_must_retreat() == [(7, 6)]
        assert loaded.get_pending_retreats() == [(10, 10)]
        assert loaded.get_retreats_owed() == [(10, 10), (7, 6)]


def south_has_a_dislodged_unit():
    """South's turn; its infantry at (1, 2) was dislodged and stays in place.

    The infantry is on no ray of South's arsenal at (0, 0) and touches no
    unit in communication, so it cannot move and has no square to retreat to.
    The rule option that destroys such a unit is switched off: the infantry
    stays, and adds no attack power this turn. South's cavalry at (0, 5) can
    close the gap to it.
    """
    board = Board(ruleset=RuleSet(dislodged_offline_unit_destroyed=False))
    board.set_arsenal(0, 0, SOUTH)
    board.set_arsenal(19, 24, NORTH)
    for row, col, kind, owner in (
        (1, 2, INF, SOUTH),
        (0, 5, CAV, SOUTH),
        (3, 2, INF, NORTH),
    ):
        board.create_and_place_unit(row, col, kind, owner)
    board.enable_networks()
    board.add_pending_retreat(1, 2)
    board.end_turn()
    return board


def close_the_gap(board):
    """Bring South's dislodged infantry back into communication."""
    board.enable_networks()
    board.make_turn_move(0, 5, 0, 3)


def attack_on_north_infantry(board):
    """What South's units add to an attack on the infantry at (3, 2)."""
    return calculate_attack_power(board, 3, 2, SOUTH)


def name_an_empty_square(data):
    """Marks a dislodged unit on an empty square."""
    data["game_state"]["dislodged_units"] = [{"row": 5, "col": 5}]


def name_an_enemy_unit(data):
    """Marks a dislodged unit on an enemy-occupied square."""
    data["game_state"]["dislodged_units"] = [{"row": 3, "col": 2}]


def switch_the_destroying_rule_back_on(data):
    """Turns the dislodged-unit destruction rule on."""
    data["rules"]["dislodged_offline_unit_destroyed"] = True


def write_the_key_as_a_word(data):
    """Writes the dislodged-units key as a word instead of a list."""
    data["game_state"]["dislodged_units"] = "none"


def drop_dislodged_units(data):
    """Deletes the dislodged-units key from the save."""
    del data["game_state"]["dislodged_units"]


class TestDislodgedUnits:
    """A dislodged unit that stays in place keeps adding no attack power.

    It made no retreat move, so nothing in a file told it by. Saved and loaded,
    it added attack power again for the rest of the turn.
    """

    def test_it_stays_and_adds_nothing(self):
        """A dislodged unit stays listed and adds nothing new."""
        board = south_has_a_dislodged_unit()
        assert board.get_units_must_retreat() == []
        assert board.get_dislodged_units() == [(1, 2)]
        assert board.is_unit_online(1, 2, SOUTH) is False
        close_the_gap(board)
        assert board.is_unit_online(1, 2, SOUTH) is True
        assert attack_on_north_infantry(board) == 0

    def test_cleared_with_the_turn(self):
        """The dislodged marking clears with the turn."""
        board = south_has_a_dislodged_unit()
        board.end_turn()
        assert board.get_dislodged_units() == []
        assert board.is_unit_retreated(1, 2) is False

    def test_a_retreat_by_move_is_not_one(self):
        """A retreat made by move stops being a pending retreat."""
        board = south_owes_a_retreat()
        board.make_turn_move(7, 6, 6, 5)
        assert board.is_unit_retreated(6, 5) is True
        assert board.get_dislodged_units() == []

    def test_kfen_round_trip(self, tmp_path):
        """The dislodged marking survives a KFEN round trip."""
        board = south_has_a_dislodged_unit()
        path = save(board, tmp_path)
        assert read_kfen(str(path)).game_state.dislodged_units == [
            {"row": 1, "col": 2},
        ]
        loaded = load(path)
        assert state(loaded) == state(board)
        close_the_gap(loaded)
        assert attack_on_north_infantry(loaded) == 0

    def test_file_without_the_key_lets_it_attack_again(self, tmp_path):
        """A file written before the key existed cannot say; nothing is marked."""
        path = rewrite(save(south_has_a_dislodged_unit(), tmp_path), drop_dislodged_units)
        loaded = load(path)
        assert loaded.is_unit_retreated(1, 2) is False
        close_the_gap(loaded)
        assert attack_on_north_infantry(loaded) == 4

    def test_key_is_written_only_when_there_is_one(self, tmp_path):
        """The dislodged-units key writes only when a unit is marked."""
        path = save(north_after_a_pass(), tmp_path)
        assert "dislodged_units" not in json.loads(path.read_text())["game_state"]

    @pytest.mark.parametrize(
        "edit, message",
        [
            (name_an_empty_square, "No unit of the side to move at \\(5, 5\\)"),
            (name_an_enemy_unit, "No unit of the side to move at \\(3, 2\\)"),
            (switch_the_destroying_rule_back_on, "does not allow"),
            (write_the_key_as_a_word, "must be a list"),
        ],
    )
    def test_files_that_cannot_be_played_are_refused(self, tmp_path, edit, message):
        """Saves edited into impossible shapes are refused with the reason."""
        path = rewrite(save(south_has_a_dislodged_unit(), tmp_path), edit)
        with pytest.raises(ValueError, match=message):
            load(path)

    def test_only_a_unit_that_still_stood_there_can_be_marked(self):
        """Only a unit still standing on its square can be marked dislodged."""
        board = north_after_a_pass()
        with pytest.raises(ValueError, match="has moved this turn"):
            board.mark_dislodged(6, 5)
        board = south_owes_a_retreat()
        with pytest.raises(ValueError, match="has to retreat first"):
            board.mark_dislodged(7, 6)
        with pytest.raises(ValueError, match="Invalid coordinates"):
            board.mark_dislodged(20, 0)

    def test_fen_refuses_rather_than_lose_it(self):
        """The plain FEN has no field for it, so it does not write the game."""
        with pytest.raises(ValueError, match="cannot record; save the game as KFEN"):
            board_to_fen(south_has_a_dislodged_unit())
        # The board alone, as KFEN embeds it, has nothing to lose
        assert "I" in board_to_fen(south_has_a_dislodged_unit(), include_turn_state=False)


class TestUnitsPutBack:
    """An undo puts back the very unit object it removed.

    Whether a unit has moved or retreated this turn is remembered for the
    object. A new object on its square was no longer that unit: rewound into
    the turn, the unit could move a second time, and added attack power again.
    """

    def test_undone_capture_puts_the_same_unit_back(self):
        """An undone capture puts the same unit back on the board."""
        board = ongoing_board()
        for row, col, owner in ((7, 5, NORTH), (6, 6, NORTH), (7, 6, SOUTH)):
            board.create_and_place_unit(row, col, INF, owner)
        unit = board.get_unit(7, 6)
        board.switch_to_battle_phase()
        # Two infantry (4 each) against one (6): captured
        assert board.make_turn_attack(7, 6)["outcome"].value == "CAPTURE"
        board.undo()
        assert board.get_unit(7, 6) is unit
        board.redo()
        assert board.get_unit(7, 6) is None
        board.undo()
        assert board.get_unit(7, 6) is unit

    def test_unit_lost_for_want_of_a_square_comes_back_the_same(self):
        """A unit lost for want of a retreat square comes back identical on undo."""
        board = Board()
        for row, col, owner in ((0, 0, SOUTH), (0, 1, NORTH), (1, 0, NORTH), (1, 1, NORTH)):
            board.create_and_place_unit(row, col, INF, owner)
        board.enable_networks()
        unit = board.get_unit(0, 0)
        board.add_pending_retreat(0, 0)
        board.end_turn()
        assert board.get_unit(0, 0) is None
        board.undo()
        assert board.get_unit(0, 0) is unit

    def test_rewound_into_its_turn_the_unit_still_counts_as_moved(self):
        """A unit rewound into its own turn still counts as moved."""
        board = south_owes_a_retreat()
        board.make_turn_move(7, 6, 6, 5)
        unit = board.get_unit(6, 5)
        board.switch_to_battle_phase()
        board.pass_attack()
        board.end_turn()
        # North's turn: the infantry that retreated is captured
        for row, col in ((6, 6), (6, 7)):
            board.create_and_place_unit(row, col, INF, NORTH)
        board.switch_to_battle_phase()
        assert board.make_turn_attack(6, 5)["outcome"].value == "CAPTURE"

        # Back over the capture, North's switch, the end of the turn, the pass
        # and the switch
        board.undo(5)
        assert (board.turn, board.current_phase) == (SOUTH, "M")
        assert board.get_unit(6, 5) is unit
        assert board.is_unit_retreated(6, 5) is True
        assert board.move_rejection(6, 5, 5, 5) is REASON.UNIT_ALREADY_MOVED
        # Before the retreat was made, the same move was legal
        board.undo()
        assert board.move_rejection(7, 6, 6, 5) is None


class TestRetreatMoveMark:
    """The retreat move marks its unit: it adds no attack power this turn.

    Rule 3: the dislodged unit "may not contribute as part of that next turn
    in any attack". The mark has to survive an undo and redo of the move, and
    a save and load of the game.
    """

    def test_undo_and_redo_of_the_retreat_move(self):
        """The retreat move undoes and redoes coherently."""
        board = south_owes_a_retreat()
        board.make_turn_move(7, 6, 6, 5)
        assert board.get_units_retreated_this_turn() == [(6, 5)]
        board.undo()
        assert board.get_units_retreated_this_turn() == []
        board.redo()
        assert board.get_units_retreated_this_turn() == [(6, 5)]

    def test_kfen_keeps_the_mark_and_fen_refuses(self, tmp_path):
        """KFEN keeps the moved dislodged mark while FEN refuses it."""
        board = south_owes_a_retreat()
        board.make_turn_move(7, 6, 6, 5)
        # An enemy two squares from the retreated unit: in range, were it allowed
        board.create_and_place_unit(6, 7, INF, NORTH)
        assert calculate_attack_power(board, 6, 7, SOUTH) == 0

        loaded = load(save(board, tmp_path))
        assert loaded.is_unit_retreated(6, 5) is True
        assert calculate_attack_power(loaded, 6, 7, SOUTH) == 0

        # The plain format has no mark for it and says so; the board alone,
        # as KFEN embeds it, is unaffected
        with pytest.raises(ValueError, match="retreated this turn.*save the game as KFEN"):
            board_to_fen(board)
        assert "I" in board_to_fen(board, include_turn_state=False)
