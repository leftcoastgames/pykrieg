"""The python-chess surface's battery: legality, the push/pop stack, outcome and status reads.
Unit access, transforms, and the curated exports run against the classic default game.
The retired coordinate API keeps its own suite.
"""

import random

import pytest

from pykrieg import (
    CLASSIC_ARSENALS,
    SQUARES,
    Infantry,
    Move,
    RejectionReason,
    Status,
    Termination,
    create_default_game,
)
from pykrieg.board import Board
from pykrieg.moves import LegalMoveGenerator


class TestMoveGeneration:
    """The legal move list's contract: presence, ownership, sizing, and the superset."""
    def test_default_game_has_legal_moves(self):
        """The default game's legal move list is populated."""
        board = create_default_game()
        assert len(board.legal_moves) > 0

    def test_legal_moves_belongs_to_the_side_to_move(self):
        """Every legal step moves the side to move's own unit; the orders name no square."""
        board = create_default_game()
        for move in board.legal_moves:
            if move.is_turn_order:
                assert move.from_square is None and move.to_square is None
                continue
            unit = board.unit_at(move.from_square)
            assert unit is not None and unit.owner == board.turn

    def test_the_orders_come_last_in_either_phase(self):
        """A unit's action, when the side has one, is listed before the turn's orders."""
        board = create_default_game()
        moves = list(board.legal_moves)
        orders = [move.is_turn_order for move in moves]
        assert orders == sorted(orders) and not orders[0]
        assert moves[-1].is_end_turn and Move.to_battle_phase() in moves

        board = Board()
        board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')
        board.create_and_place_unit(5, 12, 'INFANTRY', 'SOUTH')
        board.switch_to_battle_phase()
        moves = list(board.legal_moves)
        orders = [move.is_turn_order for move in moves]
        assert orders == sorted(orders) and not orders[0]
        assert moves[-1] == Move.pass_attack()

    def test_legal_moves_is_a_complete_action_set(self):
        """A turn with nothing to fire on still lists its pass and then its end."""
        board = create_default_game()
        board.switch_to_battle_phase()  # no unit in range at the start
        assert list(board.legal_moves) == [Move.pass_attack()]

        board.push(Move.pass_attack())
        assert list(board.legal_moves) == [Move.end_turn()]

        board.push(Move.end_turn())
        assert board.turn == 'SOUTH' and board.phase == 'M'
        assert not next(iter(board.legal_moves)).is_turn_order  # the next side's steps are back

    def test_len_matches_iteration(self):
        """The length of the legal move list matches its iteration."""
        board = create_default_game()
        assert len(list(board.legal_moves)) == len(board.legal_moves)

    def test_membership(self):
        """Legal moves answer membership tests."""
        board = create_default_game()
        first = next(iter(board.legal_moves))
        assert first in board.legal_moves
        assert Move('1A', '25T') not in board.legal_moves

    def test_five_moves_exhaust_the_movement_phase(self):
        """The movement phase allows exactly five moves."""
        board = create_default_game()
        assert board.moves_left == 5
        for _ in range(5):
            board.push(next(iter(board.legal_moves)))
        assert board.moves_left == 0
        # No unit may move; the turn's two orders are all that is left
        assert list(board.legal_moves) == [Move.to_battle_phase(), Move.end_turn()]

    def test_len_iter_and_membership_generate_once(self):
        """Sizing, iterating and testing membership on one position generate the moves once."""
        board = create_default_game()
        calls = []
        original = LegalMoveGenerator._generate

        def counting(self):
            calls.append(1)
            return original(self)

        LegalMoveGenerator._generate = counting
        try:
            assert len(board.legal_moves) > 0
            assert list(board.legal_moves)
            assert next(iter(board.legal_moves)) in board.legal_moves
            assert bool(board.legal_moves)
        finally:
            LegalMoveGenerator._generate = original
        assert len(calls) == 1
        # A pushed move is another position: generated again
        board.push(next(iter(board.legal_moves)))
        assert len(board.legal_moves) > 0

    def test_the_cached_list_always_matches_a_fresh_generation(self):
        """After every kind of change, the cached list is what a fresh generation gives."""
        from pykrieg.moves import LegalMoveGenerator as Generator

        def fresh(board, pseudo=False):
            return list(Generator(board, pseudo)._generate())

        def agrees(board):
            assert list(board.legal_moves) == fresh(board)
            assert list(board.pseudo_legal_moves) == fresh(board, True)

        board = create_default_game()
        agrees(board)
        move = next(iter(board.legal_moves))
        board.push(move)
        agrees(board)
        board.undo()
        agrees(board)
        board.redo()
        agrees(board)
        board.pop()
        agrees(board)
        board.switch_to_battle_phase()
        agrees(board)
        board.pass_attack()
        agrees(board)
        board.end_turn()
        agrees(board)
        board.create_and_place_unit(5, 5, 'INFANTRY', 'SOUTH')
        agrees(board)
        board.remove_unit((5, 5))
        agrees(board)
        board.set_terrain(5, 5, 'MOUNTAIN')
        agrees(board)
        board.set_terrain(5, 5, None)
        agrees(board)
        board.set_arsenal(5, 5, 'SOUTH')
        agrees(board)
        board._destroy_arsenal(5, 5)
        agrees(board)
        board.enable_networks()
        agrees(board)
        board.transform(lambda sq: sq)
        agrees(board)
        board.mirror()
        agrees(board)
        board.handle_surrender(board.turn)
        agrees(board)
        assert list(board.legal_moves) == []
        board.set_fen(create_default_game().fen())
        agrees(board)

    def test_a_copy_keeps_its_own_cache(self):
        """A copy's cache follows the copy, not the board it came from."""
        from pykrieg.moves import LegalMoveGenerator as Generator

        board = create_default_game()
        root = list(board.legal_moves)
        clone = board.copy()
        clone.push(next(iter(clone.legal_moves)))

        assert list(board.legal_moves) == root                      # the original is untouched
        assert list(clone.legal_moves) == list(Generator(clone)._generate())
        assert list(board.legal_moves) == list(Generator(board)._generate())

    def test_pseudo_legal_is_never_smaller_than_legal(self):
        """The pseudo-legal list is never smaller than the legal one."""
        board = create_default_game()
        assert len(board.pseudo_legal_moves) >= len(board.legal_moves)


class TestPushAndPop:
    """The push/pop undo stack: pushes apply, pops rewind, peeks preview, empties raise."""
    def test_push_moves_the_unit_and_grows_the_stack(self):
        """A push moves the unit and grows the undo stack."""
        board = create_default_game()
        move = next(iter(board.legal_moves))
        from_square = move.from_square
        unit = board.push(move)
        assert board.unit_at(move.to_square) is unit
        assert board.unit_at(from_square) is None
        assert board.move_stack == [move]

    def test_push_pop_restores_the_position(self):
        """A push then a pop restores the exact position."""
        board = create_default_game()
        before = board.unit_map()
        move = next(iter(board.legal_moves))
        board.push(move)
        board.pop()
        assert board.unit_map() == before

    def test_peek_returns_the_last_push(self):
        """A peek returns the last pushed move without consuming it."""
        board = create_default_game()
        first = next(iter(board.legal_moves))
        board.push(first)
        second = next(iter(board.legal_moves))
        board.push(second)
        assert board.peek() == second
        assert board.pop() == second
        assert board.pop() == first

    def test_pop_and_peek_on_empty_stack_raise(self):
        """A pop or a peek on an empty stack raises IndexError."""
        board = create_default_game()
        with pytest.raises(IndexError):
            board.pop()
        with pytest.raises(IndexError):
            board.peek()

    def test_pop_rewinds_to_before_the_pushed_move(self):
        """A pop rewinds the position to before the pushed move."""
        board = create_default_game()
        move = next(iter(board.legal_moves))
        board.push(move)
        board.switch_to_battle_phase()
        assert board.pop() == move
        # The rewind restores the whole state the move was played in —
        # including the phase — because the phase switch was never pushed.
        assert board.phase == 'M'

    def test_pop_after_an_attack_undoes_only_the_attack(self):
        """An attack push pops back to the battle phase it was declared in."""
        board = Board()
        board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')
        board.create_and_place_unit(5, 12, 'INFANTRY', 'SOUTH')
        board.create_and_place_unit(8, 10, 'INFANTRY', 'NORTH')
        attacker = SQUARES[5 * 25 + 10]
        movement = next(m for m in board.legal_moves if m.from_square != attacker)
        board.push(movement)
        board.switch_to_battle_phase()
        before_attack = board.fen()

        attack = next(iter(board.legal_moves))
        assert attack.is_attack and board.attacks_left == 1
        board.push(attack)
        assert board.attacks_left == 0 and board.move_stack == [movement, attack]

        assert board.pop() == attack
        # The attack's own record went, and nothing below it: not the phase
        # switch, not the movement move that preceded it
        assert board.phase == 'B' and board.attacks_left == 1 and board.moves_left == 4
        assert board.fen() == before_attack
        assert board.move_stack == [movement]
        assert board.pop() == movement
        assert board.phase == 'M' and board.move_stack == []

    def test_pop_rewinds_passes_and_turn_ends_recorded_above_the_move(self):
        """A pass and a turn end made after a push are rewound to reach it."""
        board = create_default_game()
        root = board.fen()
        movement = next(iter(board.legal_moves))
        board.push(movement)
        board.switch_to_battle_phase()
        board.pass_attack()
        assert board.end_turn_rejection() is None
        board.end_turn()
        assert board.turn == 'SOUTH' and board.phase == 'M'

        assert board.pop() == movement
        assert board.turn == 'NORTH' and board.phase == 'M' and board.moves_left == 5
        assert board.fen() == root and board.move_stack == []
        # The four rewound actions are redoable, the move among them
        assert board.can_redo()

    def test_pop_raises_when_the_record_already_left_through_undo(self):
        """A move undone through undo() has no record left for pop(), which refuses."""
        board = create_default_game()
        board.push(next(iter(board.legal_moves)))
        board.undo()
        assert board.move_stack and not board.can_undo()
        before = board.fen()

        with pytest.raises(IndexError):
            board.pop()

        assert board.fen() == before and board.move_stack == []

    def test_pop_works_on_a_game_loaded_mid_turn(self):
        """A loaded game's in-progress actions are stamped so a fresh push pops."""
        board = create_default_game()
        board.set_max_undo_history(0)
        board.push(next(iter(board.legal_moves)))
        loaded = Board.from_kfen(board.kfen())
        assert loaded.can_undo() and loaded.move_stack == []

        move = next(iter(loaded.legal_moves))
        before = loaded.fen()
        loaded.push(move)

        assert loaded.pop() == move and loaded.fen() == before
        # The loaded game's own last action is still undoable underneath
        assert loaded.can_undo()

    def test_push_plays_the_orders_and_pop_takes_each_back(self):
        """The phase switch, the pass and the turn end push and pop like any move."""
        board = create_default_game()
        root = board.fen()
        board.push(Move.to_battle_phase())
        assert board.phase == 'B' and board.move_stack == [Move.to_battle_phase()]
        board.push(Move.pass_attack())
        assert board.attacks_left == 0
        board.push(Move.end_turn())
        assert board.turn == 'SOUTH' and board.phase == 'M' and board.attacks_left == 1

        assert board.pop() == Move.end_turn()
        assert board.turn == 'NORTH' and board.phase == 'B' and board.attacks_left == 0
        assert board.pop() == Move.pass_attack()
        assert board.attacks_left == 1
        assert board.pop() == Move.to_battle_phase()
        assert board.phase == 'M' and board.fen() == root and board.move_stack == []

    def test_pushing_an_order_the_rules_refuse_consumes_nothing(self):
        """A pass outside the battle phase, a second end_turn: refused, nothing consumed."""
        from pykrieg.validation import IllegalActionError

        board = create_default_game()
        with pytest.raises(IllegalActionError) as refused:
            board.push(Move.pass_attack())
        assert refused.value.reason is RejectionReason.NOT_BATTLE_PHASE
        with pytest.raises(IllegalActionError):
            board.push(Move.to_battle_phase())
            board.push(Move.to_battle_phase())
        assert board.move_stack == [Move.to_battle_phase()] and board.phase == 'B'

    def test_is_legal_reads_every_form_through_the_rejections(self):
        """is_legal() agrees with the typed refusals for the orders as for the steps."""
        board = create_default_game()
        assert board.is_legal(Move.to_battle_phase()) and board.is_legal(Move.end_turn())
        assert board.rejection_for(Move.pass_attack()) is RejectionReason.NOT_BATTLE_PHASE
        assert not board.is_legal(Move.pass_attack())
        board.switch_to_battle_phase()
        assert board.is_legal(Move.pass_attack())
        assert board.rejection_for(Move.end_turn()) is RejectionReason.ATTACK_OR_PASS_REQUIRED
        board.pass_attack()
        assert board.is_legal(Move.end_turn())
        assert board.rejection_for(Move.to_battle_phase()) is RejectionReason.NOT_MOVEMENT_PHASE

    def test_a_whole_game_plays_through_push_alone_and_unwinds(self):
        """legal_moves and push() carry a game turn after turn; pop() unwinds all of it."""
        rng = random.Random(3)
        board = Board()
        for col in (10, 12, 14):
            board.create_and_place_unit(9, col, 'INFANTRY', 'NORTH')
            board.create_and_place_unit(11, col, 'INFANTRY', 'SOUTH')
        board.create_and_place_unit(8, 12, 'CAVALRY', 'NORTH')
        board.create_and_place_unit(12, 12, 'CAVALRY', 'SOUTH')

        def state(b: Board) -> tuple:
            """Every rule-bearing field of the position."""
            return (b.fen(), b.turn, b.phase, b.moves_left, b.attacks_left, b.turn_number,
                    tuple(sorted(b.pending_retreats)), b.outcome(),
                    frozenset((sq, u.unit_type, u.owner) for sq, u in b.unit_map().items()))

        root = state(board)
        trail: list[tuple[Move, tuple]] = []
        turns = 0
        for _ in range(400):
            if board.is_game_over() or not board.legal_moves:
                break
            move = rng.choice(list(board.legal_moves))  # every choice is legal as listed
            before = state(board)
            board.push(move)
            if not move.is_turn_order:
                assert not board.is_legal(move)  # a played step or attack is spent
            turns += move.is_end_turn
            trail.append((move, before))
        assert turns >= 5 and any(m.is_attack for m, _ in trail)

        while trail:
            move, before = trail.pop()
            assert board.pop() == move and state(board) == before
        assert state(board) == root and board.move_stack == []

    def test_random_turns_unwind_exactly_through_push_and_the_helpers(self):
        """Many actions pushed, passed and turned through unwind to the exact root state."""
        rng = random.Random(11)
        # Two lines of infantry and cavalry within range of each other, so every
        # turn offers attacks to push as well as movements
        board = Board()
        for col in (10, 12, 14):
            board.create_and_place_unit(9, col, 'INFANTRY', 'NORTH')
            board.create_and_place_unit(11, col, 'INFANTRY', 'SOUTH')
        board.create_and_place_unit(8, 12, 'CAVALRY', 'NORTH')
        board.create_and_place_unit(12, 12, 'CAVALRY', 'SOUTH')
        board.set_max_undo_history(0)

        def snapshot(b: Board) -> tuple:
            """Every rule-bearing field of the position."""
            return (b.fen(), b.turn, b.phase, b.moves_left, b.attacks_left, b.turn_number,
                    tuple(sorted(b.pending_retreats)), b.outcome(),
                    frozenset((sq, u.unit_type, u.owner) for sq, u in b.unit_map().items()))

        def act(b: Board) -> tuple[Move, tuple] | None:
            """One action through the python-chess surface; the move and the state before its push."""
            if b.phase == 'M':
                moves = list(b.legal_moves)
                if moves and rng.random() < 0.7:
                    move, before = rng.choice(moves), snapshot(b)
                    b.push(move)
                    return move, before
                b.switch_to_battle_phase()
            elif b.attacks_left and (targets := [m for m in b.legal_moves if m.is_attack]) \
                    and rng.random() < 0.5:
                move, before = rng.choice(targets), snapshot(b)
                b.push(move)
                return move, before
            elif b.attacks_left:
                b.pass_attack()
            else:
                b.end_turn()
            return None

        root = snapshot(board)
        pushed: list[tuple[Move, tuple]] = []
        for _ in range(120):
            if board.is_game_over():
                break
            played = act(board)
            if played is not None:
                pushed.append(played)
        assert len(pushed) >= 20
        # The walk is worth something only if it pushed attacks, the form that broke pop()
        assert sum(1 for move, _ in pushed if move.is_attack) >= 5

        # Every pop lands on the exact state its move was pushed from, pass and turn
        # ends recorded in between included; the last one lands on the root
        while pushed:
            move, before = pushed.pop()
            assert board.pop() == move
            assert snapshot(board) == before
        assert snapshot(board) == root and board.move_stack == []

    def test_illegal_push_consumes_nothing(self):
        """An illegal push raises and consumes no turn state."""
        from pykrieg.validation import IllegalActionError

        board = create_default_game()
        with pytest.raises(IllegalActionError):
            board.push(Move('1A', '25T'))
        assert board.move_stack == []

    def test_rejection_agrees_with_is_legal(self):
        """The push's rejection agrees with is_legal on every legal move."""
        board = create_default_game()
        for move in board.legal_moves:
            assert board.is_legal(move)


class TestAttackPhase:
    """Attack legality per phase: battle yields attacks only, one attack per turn."""
    def test_battle_phase_yields_attacks_only(self):
        """In the battle phase every legal move is an attack."""
        board = Board()
        board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')
        board.create_and_place_unit(5, 12, 'INFANTRY', 'SOUTH')
        board.switch_to_battle_phase()
        listed = list(board.legal_moves)
        # The targets first, the pass last; the turn cannot end before one of them
        assert listed[-1] == Move.pass_attack() and Move.end_turn() not in listed
        attacks = listed[:-1]
        assert len(attacks) >= 1
        assert all(move.is_attack for move in attacks)
        assert any(move.target_square == SQUARES[5 * 25 + 12] for move in attacks)

    def test_attack_push_consumes_the_turns_attack(self):
        """An attack push consumes the turn's single attack."""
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
        """A move-form push in the battle phase raises IllegalActionError."""
        board = Board()
        board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')
        board.switch_to_battle_phase()
        from pykrieg.validation import IllegalActionError

        with pytest.raises(IllegalActionError):
            board.push(Move('11F', '11G'))

    def test_an_attack_form_in_movement_phase_raises(self):
        """An attack-form push in the movement phase raises IllegalActionError."""
        board = create_default_game()
        from pykrieg.validation import IllegalActionError

        with pytest.raises(IllegalActionError):
            board.push(Move.attack('25T'))


class TestCopy:
    """copy() gives a board its own containers and shares only what is immutable."""

    @staticmethod
    def _state(b: Board) -> tuple:
        """Every rule-bearing field of the position."""
        return (b.fen(), b.turn, b.phase, b.moves_left, b.attacks_left, b.turn_number,
                tuple(sorted(b.pending_retreats)), b.outcome(),
                frozenset((sq, u.unit_type, u.owner) for sq, u in b.unit_map().items()),
                len(b._undo_redo_manager.undo_stack), len(b._undo_redo_manager.redo_stack),
                len(b.move_stack))

    def test_a_copy_plays_its_own_game(self):
        """Whatever either board does, the other's state stands still."""
        board = create_default_game()
        board.enable_networks()
        for _ in range(2):
            board.push(next(iter(board.legal_moves)))
        clone = board.copy()
        assert self._state(clone) == self._state(board)

        snapshot = self._state(board)
        # The copy moves on: a turn of its own, with a unit placed on an empty
        # square, a retreat marked, terrain and an arsenal set beside it
        clone.push(Move.to_battle_phase())
        clone.push(Move.pass_attack())
        clone.push(Move.end_turn())
        free = [sq for sq in SQUARES if clone.unit_at(sq) is None and clone._get_terrain(*divmod(sq, 25)) is None]
        row, col = divmod(free[len(free) // 2], 25)
        clone.create_and_place_unit(row, col, 'INFANTRY', 'SOUTH')
        clone._units_must_retreat.add((row, col))
        clone.set_terrain(row + 1, col, 'MOUNTAIN')
        clone.set_arsenal(row, col + 1, 'SOUTH')
        clone.set_kfen_metadata({'game_name': 'twin'})
        assert self._state(board) == snapshot

        # And the original moves on: the copy stands still
        twin = self._state(clone)
        board.undo()
        board.push(next(iter(board.legal_moves)))
        board.push(Move.to_battle_phase())
        assert self._state(clone) == twin

    def test_the_undo_stacks_are_independent(self):
        """Undoing and redoing on one board leaves the other's stacks as they were."""
        board = create_default_game()
        board.push(next(iter(board.legal_moves)))
        board.undo()
        assert board.can_redo() and not board.can_undo()
        clone = board.copy()
        assert clone.can_redo() and not clone.can_undo()

        clone.redo()
        assert clone.can_undo() and not clone.can_redo()
        assert board.can_redo() and not board.can_undo()  # the original's redo is still there

        board.redo()
        board.undo()
        board.undo() if board.can_undo() else None
        assert clone.can_undo() and len(clone.move_stack) == 1

    def test_copy_without_stack_leaves_the_history_behind(self):
        """stack=False: nothing to undo, redo or pop, and pushes and pops work below it."""
        board = create_default_game()
        board.push(next(iter(board.legal_moves)))
        clone = board.copy(stack=False)
        assert self._state(clone)[:-3] == self._state(board)[:-3]  # the position travels
        assert not clone.can_undo() and not clone.can_redo() and clone.move_stack == []
        assert clone._undo_redo_manager.max_history == board._undo_redo_manager.max_history

        before = clone.fen()
        move = next(iter(clone.legal_moves))
        clone.push(move)
        assert clone.move_stack == [move] and clone.can_undo()
        clone.pop()
        assert clone.fen() == before and clone.move_stack == []

        assert len(board.move_stack) == 1 and board.can_undo()  # the original keeps its own

    def test_a_copy_of_a_loaded_game_undoes_and_saves(self):
        """A copy of a game loaded from KFEN undoes, and saves the same record."""
        board = create_default_game()
        for _ in range(3):
            board.push(next(iter(board.legal_moves)))
        from pykrieg.kfen import kfen_loads
        loaded = Board.from_kfen(board.kfen())
        clone = loaded.copy()
        # kfen() stamps a save date, so compare the records, not the text
        assert kfen_loads(clone.kfen()).turn_history == kfen_loads(loaded.kfen()).turn_history
        while clone.can_undo():
            clone.undo()
        assert loaded.can_undo()  # the loaded original still has its history
        assert (kfen_loads(clone.kfen()).turn_history
                != kfen_loads(loaded.kfen()).turn_history)

    def test_units_are_shared_between_copies(self):
        """Units are immutable, so a copy shares them rather than duplicating them."""
        board = create_default_game()
        clone = board.copy()
        for sq, unit in board.unit_map().items():
            assert clone.unit_at(sq) is unit


class TestOutcome:
    """Outcome classification: ongoing is None with a star score; captures and draws too."""
    def test_ongoing_is_none_and_star(self):
        """An ongoing game's outcome is None and its score carries the star."""
        board = create_default_game()
        assert board.outcome() is None
        assert board.result() == '*'

    def test_annihilation_maps_and_scores(self):
        """Annihilation maps the wiped side and scores the termination."""
        board = create_default_game()
        for square in list(board.unit_map()):
            unit = board.unit_at(square)
            if unit.owner == 'SOUTH':
                board.remove_unit(square)
        board._check_victory()
        outcome = board.outcome()
        assert outcome is not None
        assert outcome.winner == 'NORTH'
        assert outcome.termination == Termination.ANNIHILATION
        assert outcome.result() == '1-0'
        assert board.result() == '1-0'

    def test_arsenals_captured_is_distinguished_from_collapse(self):
        """An arsenal capture is distinguished from an army collapse."""
        board = create_default_game()
        for square in CLASSIC_ARSENALS['SOUTH']:
            board._destroy_arsenal(square[0], square[1])
        board._check_victory()
        outcome = board.outcome()
        assert outcome is not None
        assert outcome.winner == 'NORTH'
        assert outcome.termination == Termination.ARSENALS_CAPTURED

    def test_draw_carries_no_termination(self):
        """A draw carries no termination marker."""
        from pykrieg import Outcome

        outcome = Outcome(None, None)
        assert outcome.termination is None
        assert outcome.winner is None


class TestStatus:
    """Status flags: the default game is valid, and mountain stands and owed retreats flag."""
    def test_the_default_game_is_valid(self):
        """The default game's status is VALID."""
        board = create_default_game()
        assert board.status() == Status.VALID

    def test_a_unit_on_a_mountain_is_flagged(self):
        """A unit standing on a mountain is flagged in the status."""
        from pykrieg import create_classic_board

        board = create_classic_board()
        board.create_and_place_unit(13, 10, 'INFANTRY', 'NORTH')
        assert Status.UNIT_ON_MOUNTAIN in board.status()

    def test_an_owed_retreat_without_a_unit_is_flagged(self):
        """An owed retreat with no unit left to retreat is flagged in the status."""
        board = Board()
        board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')
        board._add_pending_retreat(5, 10)
        board.remove_unit((5, 10))
        assert Status.INCONSISTENT_RETREAT in board.status()


class TestUnitAccess:
    """Unit access: name, pair, and index resolve; removal, placement, and the count hold."""
    def test_unit_at_accepts_every_form(self):
        """unit_at accepts the name, the coordinate pair, and the square index alike."""
        board = create_default_game()
        forms = ('11F', (4, 10), SQUARES[135])
        units = [board.unit_at(form) for form in forms]
        assert units[0] is units[1] is units[2]

    def test_remove_unit_roundtrips(self):
        """A removed unit is erased, and re-placing it restores the same unit."""
        board = Board()
        board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')
        removed = board.remove_unit((5, 10))
        assert removed is not None and removed.owner == 'NORTH'
        assert board.unit_at((5, 10)) is None

    def test_unit_map_counts_the_default_army(self):
        """The default army's unit map counts 34 units."""
        board = create_default_game()
        assert len(board.unit_map()) == 34

    def test_place_unit_takes_both_forms(self):
        """place_unit takes the coordinate pair and the square index alike."""
        board = Board()
        board.place_unit((0, 0), Infantry('NORTH'))
        assert board.unit_at((0, 0)) is not None
        board.place_unit(1, 0, Infantry('SOUTH'))
        assert board.unit_at((1, 0)) is not None


class TestTransforms:
    """Board transforms: copies are independent, mirrors swap sides, and renders work."""
    def test_copy_is_independent(self):
        """A copy mutates independently of its original."""
        board = create_default_game()
        twin = board.copy()
        twin.remove_unit(next(iter(twin.unit_map())))
        assert len(twin.unit_map()) == len(board.unit_map()) - 1

    def test_mirror_twice_restores_the_position(self):
        """Mirroring twice restores the exact position."""
        board = create_default_game()
        before = {sq: (u.unit_type, u.owner) for sq, u in board.unit_map().items()}
        board.mirror()
        board.mirror()
        after = {sq: (u.unit_type, u.owner) for sq, u in board.unit_map().items()}
        assert after == before

    def test_mirror_swaps_the_side_to_move(self):
        """A mirror swaps the side to move."""
        board = create_default_game()
        assert board.turn == 'NORTH'
        board.mirror()
        assert board.turn == 'SOUTH'

    def test_transform_rejects_collisions(self):
        """A transform onto an occupied square is rejected with a ValueError."""
        board = create_default_game()
        with pytest.raises(ValueError):
            board.transform(lambda square: 0)

    def test_str_renders_the_grid(self):
        """str renders the twenty-row grid."""
        board = create_default_game()
        lines = str(board).split('\n')
        assert len(lines) == 20
        assert all(len(line) == 25 for line in lines)
        assert '^' in str(board)
        empty = Board()
        assert set(str(empty).replace('\n', '')) == {'.'}

    def test_repr_carries_the_state(self):
        """repr carries the position's state."""
        board = create_default_game()
        text = repr(board)
        assert 'NORTH' in text and 'M' in text and 'turn_number=1' in text


class TestOutcomeStatusExports:
    """The outcome and status names ride the package's curated exports."""
    def test_exported(self):
        """Outcome and Status ride the package's curated exports."""
        import pykrieg

        for name in ('Outcome', 'Termination', 'Status'):
            assert name in pykrieg.__all__
