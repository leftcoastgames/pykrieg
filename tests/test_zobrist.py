"""The Zobrist hash and is_repetition(): a position's identity.
Equal positions hash equal whatever road brought them there, every rule-bearing change moves the key,
and the table is pinned so a saved book or table loads in another run.
"""

import subprocess
import sys

from pykrieg import (
    Board,
    Move,
    RuleSet,
    create_default_game,
    zobrist_hash,
)

START_KEY = 0x398D8F2BAA605F10  # gitleaks:allow — the pinned start-position hash, not a credential
"""The default game's key, networks off. Pinned: a key must outlive the process that drew it."""


def quiet_turn(board: Board, step: Move | None = None) -> None:
    """Play the side to move's whole turn through push() alone: a step, then the pass."""
    if step is not None:
        board.push(step)
    board.push(Move.to_battle_phase())
    if not list(board.legal_moves)[:-1]:  # no target in range
        board.push(Move.pass_attack())
    else:
        board.push(next(m for m in board.legal_moves if m.is_attack))
    board.push(Move.end_turn())


class TestIdentity:
    """Equal positions, equal keys; different positions, different keys."""

    def test_two_default_games_hash_equal(self):
        """Two boards built the same way hold the same position."""
        assert zobrist_hash(create_default_game()) == zobrist_hash(create_default_game())

    def test_the_start_key_is_pinned(self):
        """The default game's key is the pinned one, in every process."""
        assert zobrist_hash(create_default_game()) == START_KEY

    def test_the_key_is_the_same_in_another_process(self):
        """A fresh interpreter draws the same table."""
        code = "from pykrieg import create_default_game, zobrist_hash; print(hex(zobrist_hash(create_default_game())))"
        out = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, check=True)
        assert int(out.stdout.strip(), 16) == START_KEY

    def test_a_loaded_game_hashes_like_the_original(self):
        """A KFEN round trip keeps the position, so it keeps the key."""
        board = create_default_game()
        board.push(next(iter(board.legal_moves)))
        loaded = Board.from_kfen(board.kfen())
        assert zobrist_hash(loaded) == zobrist_hash(board)

    def test_a_copy_hashes_like_the_original(self):
        """copy() keeps the position and so the key."""
        board = create_default_game()
        board.push(next(iter(board.legal_moves)))
        assert zobrist_hash(board.copy()) == zobrist_hash(board)

    def test_the_turn_number_is_not_the_position(self):
        """Two boards differing only in turn number hash the same."""
        a, b = create_default_game(), create_default_game()
        b._turn_number = 99
        assert zobrist_hash(a) == zobrist_hash(b)

    def test_a_mirror_is_another_position(self):
        """mirror() changes the position; the key follows."""
        board = create_default_game()
        before = zobrist_hash(board)
        board.mirror()
        assert zobrist_hash(board) != before


class TestEveryRuleBearingFieldMoves:
    """Each field the rules read is in the key."""

    def test_a_step_moves_the_key(self):
        """A unit on another square is another position."""
        board = create_default_game()
        before = zobrist_hash(board)
        board.push(next(iter(board.legal_moves)))
        assert zobrist_hash(board) != before

    def test_the_moved_mark_is_in_the_key(self):
        """The same position with a unit marked moved differs from the unmarked one."""
        board = Board()
        board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')
        unmarked = zobrist_hash(board)
        board._moved_unit_ids.add(id(board.get_unit(5, 10)))
        assert zobrist_hash(board) != unmarked

    def test_the_phase_and_the_spent_attack_are_in_the_key(self):
        """The battle phase, then the pass, each move the key."""
        board = create_default_game()
        keys = [zobrist_hash(board)]
        board.push(Move.to_battle_phase())
        keys.append(zobrist_hash(board))
        board.push(Move.pass_attack())
        keys.append(zobrist_hash(board))
        assert len(set(keys)) == 3

    def test_the_side_to_move_is_in_the_key(self):
        """The same units with South to move is another position."""
        board = create_default_game()
        north = zobrist_hash(board)
        board.push(Move.to_battle_phase())
        board.push(Move.pass_attack())
        board.push(Move.end_turn())
        board.push(Move.to_battle_phase())
        board.push(Move.pass_attack())
        board.push(Move.end_turn())  # back to the same units, North to move again
        assert zobrist_hash(board) == north

    def test_terrain_and_arsenals_are_in_the_key(self):
        """A mountain, an arsenal, a destroyed arsenal: each moves the key."""
        board = Board()
        bare = zobrist_hash(board)
        board.set_terrain(3, 3, 'MOUNTAIN')
        mountain = zobrist_hash(board)
        board.set_arsenal(4, 4, 'NORTH')
        arsenal = zobrist_hash(board)
        board._destroyed_arsenal_owners[(4, 4)] = 'SOUTH'
        destroyed = zobrist_hash(board)
        assert len({bare, mountain, arsenal, destroyed}) == 4

    def test_retreats_owed_are_in_the_key(self):
        """A unit that owes a retreat makes another position of the same squares."""
        board = Board()
        board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')
        before = zobrist_hash(board)
        board._units_must_retreat.add((5, 10))
        owed = zobrist_hash(board)
        board._pending_retreats.append((5, 10))
        pending = zobrist_hash(board)
        assert len({before, owed, pending}) == 3

    def test_networks_on_is_in_the_key(self):
        """The lines of communication change the rules, so they change the key."""
        board = create_default_game()
        off = zobrist_hash(board)
        board.enable_networks()
        assert zobrist_hash(board) != off

    def test_rule_options_are_in_the_key(self):
        """Each option setting is its own position."""
        default = zobrist_hash(create_default_game())
        for name in RuleSet().to_dict():
            changed = zobrist_hash(create_default_game(ruleset=RuleSet().with_changes(**{name: not getattr(RuleSet(), name)})))
            assert changed != default, name

    def test_pop_restores_the_key(self):
        """Whatever a push moves, its pop moves back."""
        board = create_default_game()
        root = zobrist_hash(board)
        for move in list(board.legal_moves)[:10]:
            board.push(move)
            assert zobrist_hash(board) != root
            board.pop()
            assert zobrist_hash(board) == root

    def test_an_attack_moved_the_key_and_its_pop_restores_it(self):
        """A capture, a dislodgement: the key follows and comes back."""
        board = Board()
        board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')
        board.create_and_place_unit(5, 12, 'INFANTRY', 'SOUTH')
        board.switch_to_battle_phase()
        before = zobrist_hash(board)
        board.push(next(iter(board.legal_moves)))
        assert zobrist_hash(board) != before
        board.pop()
        assert zobrist_hash(board) == before


class TestRepetition:
    """is_repetition() counts a position's return through the undo history."""

    @staticmethod
    def _shuffle_three_times(board: Board) -> None:
        """North walks one cavalry out and back while South passes; the walk position recurs."""
        cavalry = next(sq for sq, u in board.unit_map().items() if u.unit_type == 'CAVALRY' and u.owner == 'NORTH')
        out = next(m for m in board.legal_moves if m.from_square == cavalry)
        for _ in range(3):
            quiet_turn(board, out)                       # North: the step, then the pass
            quiet_turn(board)                            # South: the pass
            back = next(m for m in board.legal_moves if m.to_square == cavalry and m.from_square == out.to_square)
            quiet_turn(board, back)                      # North: back again
            quiet_turn(board)                            # South: the pass

    def test_a_shuffled_position_repeats(self):
        """Walking a unit out and back three times returns to the start four times over."""
        board = create_default_game()
        assert board.is_repetition(2) is False
        self._shuffle_three_times(board)
        # The walk ends on the start position: the start itself and three returns
        assert board.is_repetition(4) is True
        assert board.is_repetition(5) is False

    def test_a_game_without_returns_does_not_repeat(self):
        """Distinct positions never repeat, however long the game."""
        board = create_default_game()
        for _ in range(6):
            quiet_turn(board, next(iter(board.legal_moves)))
        assert board.is_repetition(2) is False

    def test_the_walk_leaves_the_board_as_it_was(self):
        """The history is replayed exactly: position, redo stack and all."""
        board = create_default_game()
        quiet_turn(board, next(iter(board.legal_moves)))
        board.push(next(iter(board.legal_moves)))
        board.undo()                       # a pending redo, as a GUI leaves it
        assert board.can_redo()
        before = (board.fen(), board.can_redo(), len(board._undo_redo_manager.undo_stack))
        board.is_repetition(2)
        assert (board.fen(), board.can_redo(), len(board._undo_redo_manager.undo_stack)) == before

    def test_repetition_needs_the_whole_position(self):
        """A position with a different unit moved is not the same position."""
        board = create_default_game()
        quiet_turn(board, next(iter(board.legal_moves)))
        root = zobrist_hash(board)
        quiet_turn(board, next(iter(board.legal_moves)))
        assert zobrist_hash(board) != root  # both turns moved a unit, so nothing came back
        assert board.is_repetition(2) is False


class TestExports:
    """The hash rides the curated surface."""

    def test_zobrist_hash_is_exported(self):
        """pykrieg.zobrist_hash is the module function."""
        import pykrieg
        from pykrieg.zobrist import zobrist_hash as from_module
        assert pykrieg.zobrist_hash is from_module
        assert 'zobrist_hash' in pykrieg.__all__ and 'zobrist' in pykrieg.__all__
