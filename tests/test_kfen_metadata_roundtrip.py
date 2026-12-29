"""test_kfen_metadata_roundtrip.py - the stored record survives saves and loads.

Pins the 0.4.1 fix: set_kfen_metadata feeds Board.kfen(), created_date is
born at the first save and travels with the board, loads restore the
identity fields, and transform keeps them.
"""
import json

from pykrieg import Board
from pykrieg.kfen import KFENMetadata, build_kfen_document, read_kfen, write_kfen


def test_kfen_carries_stored_metadata():
    board = Board()
    board.set_kfen_metadata({"game_name": "Final", "event": "X"})
    metadata = json.loads(board.kfen())["metadata"]
    assert metadata["game_name"] == "Final"
    assert metadata["event"] == "X"


def test_created_date_stable_across_saves():
    board = Board()
    first = json.loads(board.kfen())["metadata"]["created_date"]
    second = json.loads(board.kfen())["metadata"]["created_date"]
    assert first == second


def test_explicit_metadata_wins():
    board = Board()
    board.set_kfen_metadata({"game_name": "Stored"})
    document = build_kfen_document(board, KFENMetadata(game_name="Explicit"))
    assert document.metadata.game_name == "Explicit"


def test_write_then_read_keeps_created_date(tmp_path):
    board = Board()
    path = tmp_path / "game.kfen"
    write_kfen(board, str(path))
    first = read_kfen(str(path)).metadata.created_date
    write_kfen(board, str(path))
    assert read_kfen(str(path)).metadata.created_date == first


def test_round_trip_restores_identity_fields():
    board = Board()
    board.set_kfen_metadata({"game_name": "Final", "event": "X"})
    loaded = Board.from_kfen(board.kfen())
    stored = loaded.get_kfen_metadata()
    assert stored["game_name"] == "Final"
    assert stored["event"] == "X"
    assert stored["created_date"] == json.loads(board.kfen())["metadata"]["created_date"]


def test_mirror_keeps_identity():
    board = Board()
    board.set_kfen_metadata({"game_name": "Final"})
    mirrored = board.mirror()
    assert mirrored.get_kfen_metadata()["game_name"] == "Final"
