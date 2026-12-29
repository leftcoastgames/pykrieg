"""Tests for the format methods — the FEN and KFEN roundtrips on the Board.
FEN carries a position and keeps the table's rule options; KFEN carries a whole game with its rules.
The phase-3.3 acceptance reads these.
"""

import pytest

from pykrieg import RuleSet, create_default_game
from pykrieg.board import Board
from pykrieg.kfen import build_kfen_document, kfen_dumps, kfen_loads


class TestFenMethods:
    """The FEN surface: roundtrips preserve the position and snapshots restore."""
    def test_fen_roundtrip_preserves_the_position(self):
        """A FEN roundtrip preserves the position."""
        board = create_default_game()
        board.push(next(iter(board.legal_moves)))
        text = board.fen()
        loaded = Board.from_fen(text)
        assert loaded.unit_map() == board.unit_map()
        assert loaded.turn == board.turn
        assert loaded.phase == board.phase
        assert loaded.turn_number == board.turn_number

    def test_set_fen_restores_a_snapshot(self):
        """Setting a FEN restores the exact snapshot."""
        board = create_default_game()
        snapshot = board.fen()
        board.push(next(iter(board.legal_moves)))
        assert board.moves_left == 4
        board.set_fen(snapshot)
        assert board.moves_left == 5
        assert board.move_stack == []

    def test_set_fen_keeps_the_table_rules(self):
        """Setting a FEN keeps the table's rule options."""
        board = create_default_game()
        board.set_rule('adjacency_relay_propagation', True)
        snapshot = board.fen()
        board.set_fen(snapshot)
        assert board.ruleset.to_dict()['adjacency_relay_propagation'] is True

    def test_from_fen_takes_a_ruleset(self):
        """from_fen accepts an explicit ruleset."""
        board = create_default_game()
        ruleset = RuleSet(adjacency_relay_propagation=True)
        loaded = Board.from_fen(board.fen(), ruleset=ruleset)
        assert loaded.ruleset.to_dict()['adjacency_relay_propagation'] is True


class TestKfenMethods:
    """The KFEN surface: roundtrips preserve the game and the rules ride along."""
    def test_kfen_roundtrip_preserves_the_game(self):
        """A KFEN roundtrip preserves the whole game."""
        board = create_default_game()
        board.push(next(iter(board.legal_moves)))
        board.switch_to_battle_phase()
        text = board.kfen()
        loaded = Board.from_kfen(text)
        assert loaded.unit_map() == board.unit_map()
        assert loaded.turn == board.turn
        assert loaded.phase == board.phase
        assert loaded.turn_number == board.turn_number

    def test_kfen_carries_the_rules(self):
        """KFEN carries the table's rule options."""
        board = create_default_game()
        board.set_rule('adjacency_relay_propagation', True)
        loaded = Board.from_kfen(board.kfen())
        assert loaded.ruleset.to_dict()['adjacency_relay_propagation'] is True

    def test_set_kfen_adopts_in_place(self):
        """Setting a KFEN adopts the game in place."""
        board = create_default_game()
        text = board.kfen()
        board.push(next(iter(board.legal_moves)))
        board.set_kfen(text)
        assert len(board.move_stack) == 0
        assert board.moves_left == 5

    def test_from_kfen_refuses_garbage(self):
        """from_kfen refuses garbage with a ValueError."""
        with pytest.raises(ValueError):
            Board.from_kfen('{}')

    def test_dumps_loads_roundtrip(self):
        """The dumps/loads pair roundtrips the document."""
        board = create_default_game()
        document = build_kfen_document(board)
        again = kfen_loads(kfen_dumps(document))
        assert again.kfen_version == document.kfen_version
        assert again.rules == document.rules
        assert again.metadata.result == document.metadata.result
        assert len(again.turn_history) == len(document.turn_history)

    def test_write_and_read_kfen_still_agree_with_the_string_forms(self):
        """The file forms agree with the string forms."""
        import json
        import os
        import tempfile

        from pykrieg import write_kfen

        board = create_default_game()
        folder = tempfile.mkdtemp()
        path = os.path.join(folder, 'game.kfen')
        write_kfen(board, path)
        with open(path) as handle:
            file_text = handle.read()
        string_text = board.kfen()
        # The two forms differ only in the save timestamp the write refreshes
        file_json = json.loads(file_text)
        string_json = json.loads(string_text)
        # Both documents timestamp themselves at build time; mask the pair
        for key in ('save_date', 'created_date'):
            file_json['metadata'][key] = string_json['metadata'][key]
        assert file_json == string_json
        loaded = Board.from_kfen(file_text)
        assert loaded.unit_map() == board.unit_map()
