"""Tests for the game record — read_game/write_game, headers, mainline and the final board.
Games round-trip through files and strings; the mainline lists the moves a KFEN turn records.
The phase-3.3 game-record acceptance reads these.
"""

import io

from pykrieg import Move, create_default_game, read_game, write_game
from pykrieg.board import Board
from pykrieg.game import Game
from pykrieg.kfen import KFENMetadata

DATA_NAMES = (
    'KFENDocument', 'KFENMetadata', 'KFENBoardInfo', 'KFENGameState', 'KFENMove',
    'KFENPhaseChange', 'KFENAttack', 'KFENTurn', 'KFENTurnEnd', 'KFENUndoRedo',
)


def _battle_scarred_board() -> Board:
    """Build a board that has moved, switched phases and fired its attack."""
    board = Board()
    board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')
    board.create_and_place_unit(5, 12, 'INFANTRY', 'SOUTH')
    board.switch_to_battle_phase()
    board.push(Move.attack((5, 12)))
    return board


class TestGameRecord:
    """The game record: from_board records the final position and the headers."""
    def test_from_board_records_the_final_position(self):
        """from_board records the position after the played moves as the final board."""
        board = create_default_game()
        board.push(next(iter(board.legal_moves)))
        game = Game.from_board(board)
        assert game.board().unit_map() == board.unit_map()
        assert game.result() == 'ONGOING'

    def test_headers_carry_the_metadata(self):
        """The record's headers carry the given metadata."""
        board = create_default_game()
        game = Game.from_board(board, KFENMetadata(game_name='Test', event='Suite'))
        headers = game.headers
        assert headers['game_name'] == 'Test'
        assert headers['event'] == 'Suite'
        assert headers['result'] == 'ONGOING'

    def test_mainline_lists_moves_and_attacks(self):
        """The mainline lists the moves and the attacks a battle-scarred board played."""
        board = _battle_scarred_board()
        game = Game.from_board(board)
        moves = list(game.mainline())
        assert len(moves) == 1
        assert moves[0].is_attack
        assert moves[0].target_square == 5 * 25 + 12

    def test_mainline_covers_movement_moves(self):
        """The mainline covers plain movement moves too."""
        board = create_default_game()
        played = []
        for _ in range(3):
            move = next(iter(board.legal_moves))
            played.append(move)
            board.push(move)
        game = Game.from_board(board)
        assert list(game.mainline()) == played


class TestReadWrite:
    """Reading and writing: records roundtrip through paths and streams."""
    def test_roundtrip_through_a_path(self):
        """A record roundtrips through a file path."""
        import os
        import tempfile

        board = _battle_scarred_board()
        game = Game.from_board(board)
        folder = tempfile.mkdtemp()
        path = os.path.join(folder, 'record.kfen')
        write_game(path, game)
        loaded = read_game(path)
        assert loaded.headers['result'] == game.headers['result']
        assert list(loaded.mainline()) == list(game.mainline())
        assert loaded.board().unit_map() == game.board().unit_map()

    def test_roundtrip_through_a_stream(self):
        """A record roundtrips through a stream."""
        board = create_default_game()
        game = Game.from_board(board)
        stream = io.StringIO()
        write_game(stream, game)
        loaded = read_game(io.StringIO(stream.getvalue()))
        assert loaded.board().unit_map() == board.unit_map()

    def test_the_record_loads_as_a_kfen_document_too(self):
        """The record loads as a KFEN document through kfen_loads."""
        from pykrieg.kfen import kfen_loads

        board = create_default_game()
        game = Game.from_board(board)
        document = kfen_loads(_as_text(game))
        assert document.kfen_version == '1.0'


class TestExtraction:
    """Extraction: the dataclasses left the namespace; the names ride the exports."""
    def test_the_dataclasses_left_the_top_level_namespace(self):
        """The game dataclasses no longer sit in pykrieg's top-level namespace."""
        import pykrieg

        for name in DATA_NAMES:
            assert name not in pykrieg.__all__
        for name in DATA_NAMES:
            import pykrieg.kfen
            assert getattr(pykrieg.kfen, name) is not None

    def test_game_names_are_exported(self):
        """The game-record names ride the package exports."""
        import pykrieg

        for name in ('game', 'Game', 'read_game', 'write_game'):
            assert name in pykrieg.__all__


def _as_text(game: Game) -> str:
    """Render a game's document as its JSON text."""
    from pykrieg.kfen import kfen_dumps
    return kfen_dumps(game.document)
