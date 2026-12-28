"""The game record — a KFEN document read the way chess.pgn reads a game file.
Game wraps the document with headers, the mainline of moves and the board of the final position.
read_game and write_game carry records between boards and files; the document stays one call away.
"""

from typing import IO, TYPE_CHECKING, Any, Dict, Iterator, Optional, Union

from .kfen import (
    KFENDocument,
    KFENMetadata,
    build_kfen_document,
    kfen_dumps,
    kfen_loads,
    reconstruct_board_from_history,
)
from .moves import Move
from .squares import square

if TYPE_CHECKING:
    from .board import Board


class Game:
    """A game record over a KFEN document — the headers, the mainline and the final position.

    The mainline is the list of moves that were played, not a replay script:
    passes, phase changes and turn ends are the record's structure, not
    moves, and :meth:`board` gives the position they all led to.
    """

    def __init__(self, document: KFENDocument) -> None:
        """Wrap a KFEN document as a game record."""
        self._document = document

    @classmethod
    def from_board(cls, board: 'Board', metadata: Optional[KFENMetadata] = None) -> 'Game':
        """Record a live board — its position, its history and its rules — as a game.

        Args:
            board: The Board to record
            metadata: Optional metadata; its save date refreshes and its
                result follows the board's state

        Returns:
            A new Game
        """
        return cls(build_kfen_document(board, metadata))

    @property
    def document(self) -> KFENDocument:
        """Return the wrapped KFEN document."""
        return self._document

    @property
    def headers(self) -> Dict[str, Any]:
        """Return the record's metadata — names, dates, players, event and result."""
        metadata = self._document.metadata
        return {
            'game_name': metadata.game_name,
            'save_date': metadata.save_date,
            'created_date': metadata.created_date,
            'players': metadata.players,
            'event': metadata.event,
            'result': metadata.result,
        }

    def mainline(self) -> Iterator[Move]:
        """Iterate the moves that were played, oldest first.

        Movement-phase moves yield as from-to Moves; the attack of a turn
        yields as the attack form naming its target square.
        """
        for turn in self._document.turn_history:
            for move in turn.moves:
                yield Move(
                    square(move.from_pos['row'], move.from_pos['col']),
                    square(move.to_pos['row'], move.to_pos['col']),
                )
            if turn.attack is not None:
                target = turn.attack.target
                yield Move.attack(square(target['row'], target['col']))

    def board(self) -> 'Board':
        """Return the board of the game's final position, history and rules included."""
        return reconstruct_board_from_history(self._document)

    def result(self) -> str:
        """Return the recorded result — 'ONGOING', 'NORTH_WINS', 'SOUTH_WINS' or 'DRAW'."""
        return self._document.metadata.result

    def __repr__(self) -> str:
        """Return a short state line for debugging."""
        return (
            f'Game(turns={len(self._document.turn_history)}, '
            f'result={self._document.metadata.result!r})'
        )


def read_game(source: Union[str, IO[str]]) -> Game:
    """Read a game record from a path or an open file.

    Args:
        source: A path to a KFEN file, or an open text file holding one

    Returns:
        The Game the file records

    Raises:
        ValueError: If the content is not a KFEN document
    """
    if hasattr(source, 'read'):
        return Game(kfen_loads(source.read()))
    with open(source) as handle:
        return Game(kfen_loads(handle.read()))


def write_game(destination: Union[str, IO[str]], game: Game) -> None:
    """Write a game record to a path or an open file.

    Args:
        destination: A path for the KFEN file, or an open text file
        game: The Game to write
    """
    text = kfen_dumps(game.document)
    if hasattr(destination, 'write'):
        destination.write(text)
        return
    with open(destination, 'w') as handle:
        handle.write(text)
