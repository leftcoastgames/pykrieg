"""Tests for the clean break — the names the 0.4.0 API retired stay retired.
The deprecated shims, the dict-shaped pieces and the Fen static class are pinned here.
The curated surface is pinned too. The phase 3.5 acceptance reads these.
"""

import pykrieg
from pykrieg import Board
from pykrieg.fen import board_to_fen, fen_to_board

EXPECTED_ALL = [
    # The packages
    'board', 'combat', 'constants', 'fen', 'game', 'kfen', 'layout',
    'movement', 'moves', 'ruleset', 'squares', 'types', 'turn',
    'validation', 'victory', 'zobrist',
    # The board and its vocabulary
    'Board', 'Move', 'MoveKind', 'LegalMoveGenerator', 'Square', 'SQUARES', 'IntoSquare',
    'square', 'square_name', 'parse_square', 'square_row', 'square_col',
    'square_distance', 'square_mirror', 'coerce_square',
    # Units
    'Unit', 'Infantry', 'Cavalry', 'Cannon', 'Relay', 'SwiftCannon',
    'SwiftRelay', 'create_piece',
    # Rules and the classic board
    'RuleSet', 'create_classic_board', 'create_default_game',
    'CLASSIC_TERRAIN', 'CLASSIC_ARSENALS', 'CLASSIC_FORTRESSES',
    'CLASSIC_PASSES', 'CLASSIC_MOUNTAINS', 'DEFAULT_DEPLOYMENT',
    'classic_terrain_map',
    # The turn law and its refusals
    'RejectionReason', 'IllegalActionError', 'Status', 'describe_rejection',
    # The game's end
    'Outcome', 'Termination',
    # The position's identity
    'zobrist_hash',
    # The game record
    'Game', 'read_game', 'write_game',
]

RETIRED_NAMES = (
    'Fen', 'get_piece', 'set_piece', 'KFENDocument', 'KFENMetadata',
    'GameState', 'VictoryCondition', 'VictoryResult', 'TurnState',
    'generate_moves', 'resolve_combat', 'CombatOutcome', 'RULE_OPTIONS',
)


class TestRemovedShims:
    """The retired shims stay gone from the Board."""
    def test_get_piece_and_set_piece_are_gone(self):
        """get_piece and set_piece are no longer Board attributes."""
        assert not hasattr(Board, 'get_piece')
        assert not hasattr(Board, 'set_piece')

    def test_the_retired_names_are_not_exported(self):
        """The retired names never appear in pykrieg.__all__."""
        for name in RETIRED_NAMES:
            assert name not in pykrieg.__all__

    def test_the_package_version_matches_the_manifest(self):
        """pykrieg.__version__ agrees with the installed distribution."""
        import importlib.metadata

        assert pykrieg.__version__ == importlib.metadata.version("pykrieg")

    def test_the_removed_names_are_absent_from_the_namespace(self):
        """Fen, the KFEN dataclasses and RULE_OPTIONS left the namespace outright."""
        # Fen, the KFEN dataclasses and RULE_OPTIONS left the namespace
        # outright; GameState & co. stay importable, only out of __all__.
        for name in ('Fen', 'KFENDocument', 'KFENMetadata', 'RULE_OPTIONS'):
            assert not hasattr(pykrieg, name)


class TestDictPiecesGone:
    """The dict-shaped piece API is gone from the types module."""
    def test_the_piece_typed_dict_is_gone(self):
        """The Piece TypedDict no longer exists in pykrieg.types."""
        import pykrieg.types

        assert not hasattr(pykrieg.types, 'Piece')


class TestFenClassGone:
    """The Fen static class is gone from the fen module."""
    def test_the_fen_class_is_gone(self):
        """pykrieg.fen no longer carries a Fen class."""
        import pykrieg.fen

        assert not hasattr(pykrieg.fen, 'Fen')
        assert 'Fen' not in pykrieg.__all__

    def test_the_module_functions_remain(self):
        """The module-level board_to_fen function remains available."""
        board = Board()
        text = board_to_fen(board)
        assert fen_to_board(text).unit_map() == board.unit_map()


class TestCuratedSurface:
    """The curated surface: the vocabulary is pinned and every exported name exists."""
    def test_the_vocabulary_is_pinned(self):
        """__all__ is exactly the expected vocabulary."""
        assert sorted(pykrieg.__all__) == sorted(EXPECTED_ALL)

    def test_every_exported_name_exists(self):
        """Every name in __all__ resolves to a real attribute."""
        for name in pykrieg.__all__:
            assert getattr(pykrieg, name) is not None
