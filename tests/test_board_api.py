"""Tests for the python-chess surface — legality, push/pop, outcome, status and transforms.
Every path runs against the classic default game; the old coordinate API keeps its own suite.
The phase-3.2 acceptance reads these.
"""

import pytest

from pykrieg import (
    CLASSIC_ARSENALS,
    SQUARES,
    Infantry,
    Move,
    Status,
    Termination,
    create_default_game,
)
from pykrieg.board import Board


class TestMoveGeneration:
    def test_default_game_has_legal_moves(self):
        board = create_default_game()
        assert len(board.legal_moves) > 0

    def test_legal_moves_belongs_to_the_side_to_move(self):
        board = create_default_game()
        for move in board.legal_moves:
            unit = board.unit_at(move.from_square)
            assert unit is not None and unit.owner == board.turn

    def test_len_matches_iteration(self):
        board = create_default_game()
        assert len(list(board.legal_moves)) == len(board.legal_moves)

    def test_membership(self):
        board = create_default_game()
        first = next(iter(board.legal_moves))
        assert first in board.legal_moves
        assert Move('1A', '25T') not in board.legal_moves

    def test_five_moves_exhaust_the_movement_phase(self):
        board = create_default_game()
        assert board.moves_left == 5
        for _ in range(5):
            board.push(next(iter(board.legal_moves)))
        assert board.moves_left == 0
        assert len(board.legal_moves) == 0

    def test_pseudo_legal_is_never_smaller_than_legal(self):
        board = create_default_game()
        assert len(board.pseudo_legal_moves) >= len(board.legal_moves)


class TestPushAndPop:
    def test_push_moves_the_unit_and_grows_the_stack(self):
        board = create_default_game()
        move = next(iter(board.legal_moves))
        from_square = move.from_square
        unit = board.push(move)
        assert board.unit_at(move.to_square) is unit
        assert board.unit_at(from_square) is None
        assert board.move_stack == [move]

    def test_push_pop_restores_the_position(self):
        board = create_default_game()
        before = board.unit_map()
        move = next(iter(board.legal_moves))
        board.push(move)
        board.pop()
        assert board.unit_map() == before

    def test_peek_returns_the_last_push(self):
        board = create_default_game()
        first = next(iter(board.legal_moves))
        board.push(first)
        second = next(iter(board.legal_moves))
        board.push(second)
        assert board.peek() == second
        assert board.pop() == second
        assert board.pop() == first

    def test_pop_and_peek_on_empty_stack_raise(self):
        board = create_default_game()
        with pytest.raises(IndexError):
            board.pop()
        with pytest.raises(IndexError):
            board.peek()

    def test_pop_rewinds_to_before_the_pushed_move(self):
        board = create_default_game()
        move = next(iter(board.legal_moves))
        board.push(move)
        board.switch_to_battle_phase()
        assert board.pop() == move
        # The rewind restores the whole state the move was played in —
        # including the phase — because the phase switch was never pushed.
        assert board.phase == 'M'

    def test_illegal_push_consumes_nothing(self):
        from pykrieg.validation import IllegalActionError

        board = create_default_game()
        with pytest.raises(IllegalActionError):
            board.push(Move('1A', '25T'))
        assert board.move_stack == []

    def test_rejection_agrees_with_is_legal(self):
        board = create_default_game()
        for move in board.legal_moves:
            assert board.is_legal(move)


class TestAttackPhase:
    def test_battle_phase_yields_attacks_only(self):
        board = Board()
        board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')
        board.create_and_place_unit(5, 12, 'INFANTRY', 'SOUTH')
        board.switch_to_battle_phase()
        attacks = list(board.legal_moves)
        assert len(attacks) >= 1
        assert all(move.is_attack for move in attacks)
        assert any(move.target_square == SQUARES[5 * 25 + 12] for move in attacks)

    def test_attack_push_consumes_the_turns_attack(self):
        board = Board()
        board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')
        board.create_and_place_unit(5, 12, 'INFANTRY', 'SOUTH')
        board.switch_to_battle_phase()
        attack = next(iter(board.legal_moves))
        result = board.push(attack)
        assert isinstance(result, dict)
        assert board.attacks_left == 0
        assert board.move_stack == [attack]

    def test_a_move_form_in_battle_phase_raises(self):
        board = Board()
        board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')
        board.switch_to_battle_phase()
        from pykrieg.validation import IllegalActionError

        with pytest.raises(IllegalActionError):
            board.push(Move('11F', '11G'))

    def test_an_attack_form_in_movement_phase_raises(self):
        board = create_default_game()
        from pykrieg.validation import IllegalActionError

        with pytest.raises(IllegalActionError):
            board.push(Move.attack('25T'))


class TestOutcome:
    def test_ongoing_is_none_and_star(self):
        board = create_default_game()
        assert board.outcome() is None
        assert board.result() == '*'

    def test_annihilation_maps_and_scores(self):
        board = create_default_game()
        for square in list(board.unit_map()):
            unit = board.unit_at(square)
            if unit.owner == 'SOUTH':
                board.remove_unit(square)
        board.check_victory()
        outcome = board.outcome()
        assert outcome is not None
        assert outcome.winner == 'NORTH'
        assert outcome.termination == Termination.ANNIHILATION
        assert outcome.result() == '1-0'
        assert board.result() == '1-0'

    def test_arsenals_captured_is_distinguished_from_collapse(self):
        board = create_default_game()
        for square in CLASSIC_ARSENALS['SOUTH']:
            board.destroy_arsenal(square[0], square[1])
        board.check_victory()
        outcome = board.outcome()
        assert outcome is not None
        assert outcome.winner == 'NORTH'
        assert outcome.termination == Termination.ARSENALS_CAPTURED

    def test_draw_carries_no_termination(self):
        from pykrieg import Outcome

        outcome = Outcome(None, None)
        assert outcome.termination is None
        assert outcome.winner is None


class TestStatus:
    def test_the_default_game_is_valid(self):
        board = create_default_game()
        assert board.status() == Status.VALID

    def test_a_unit_on_a_mountain_is_flagged(self):
        from pykrieg import create_classic_board

        board = create_classic_board()
        board.create_and_place_unit(13, 10, 'INFANTRY', 'NORTH')
        assert Status.UNIT_ON_MOUNTAIN in board.status()

    def test_an_owed_retreat_without_a_unit_is_flagged(self):
        board = Board()
        board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')
        board.add_pending_retreat(5, 10)
        board.remove_unit((5, 10))
        assert Status.INCONSISTENT_RETREAT in board.status()


class TestUnitAccess:
    def test_unit_at_accepts_every_form(self):
        board = create_default_game()
        forms = ('11F', (4, 10), SQUARES[135])
        units = [board.unit_at(form) for form in forms]
        assert units[0] is units[1] is units[2]

    def test_remove_unit_roundtrips(self):
        board = Board()
        board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')
        removed = board.remove_unit((5, 10))
        assert removed is not None and removed.owner == 'NORTH'
        assert board.unit_at((5, 10)) is None

    def test_unit_map_counts_the_default_army(self):
        board = create_default_game()
        assert len(board.unit_map()) == 34

    def test_place_unit_takes_both_forms(self):
        board = Board()
        board.place_unit((0, 0), Infantry('NORTH'))
        assert board.unit_at((0, 0)) is not None
        board.place_unit(1, 0, Infantry('SOUTH'))
        assert board.unit_at((1, 0)) is not None


class TestTransforms:
    def test_copy_is_independent(self):
        board = create_default_game()
        twin = board.copy()
        twin.remove_unit(next(iter(twin.unit_map())))
        assert len(twin.unit_map()) == len(board.unit_map()) - 1

    def test_mirror_twice_restores_the_position(self):
        board = create_default_game()
        before = {sq: (u.unit_type, u.owner) for sq, u in board.unit_map().items()}
        board.mirror()
        board.mirror()
        after = {sq: (u.unit_type, u.owner) for sq, u in board.unit_map().items()}
        assert after == before

    def test_mirror_swaps_the_side_to_move(self):
        board = create_default_game()
        assert board.turn == 'NORTH'
        board.mirror()
        assert board.turn == 'SOUTH'

    def test_transform_rejects_collisions(self):
        board = create_default_game()
        with pytest.raises(ValueError):
            board.transform(lambda square: 0)

    def test_str_renders_the_grid(self):
        board = create_default_game()
        lines = str(board).split('\n')
        assert len(lines) == 20
        assert all(len(line) == 25 for line in lines)
        assert '^' in str(board)
        empty = Board()
        assert set(str(empty).replace('\n', '')) == {'.'}

    def test_repr_carries_the_state(self):
        board = create_default_game()
        text = repr(board)
        assert 'NORTH' in text and 'M' in text and 'turn_number=1' in text


class TestOutcomeStatusExports:
    def test_exported(self):
        import pykrieg

        for name in ('Outcome', 'Termination', 'Status'):
            assert name in pykrieg.__all__
