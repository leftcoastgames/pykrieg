Pykrieg Documentation
=====================

Welcome to Pykrieg's documentation!

Pykrieg is a Pythonic wargame engine for Guy Debord's *Le Jeu de la Guerre*
(A Game of War) — the role `python-chess <https://python-chess.readthedocs.io/>`_
plays for chess: a pure engine with zero dependencies, complete mypy typings
and a curated public surface that other frontends build on.

.. toctree::
   :maxdepth: 2
   :caption: Contents:

   usage
   api
   rules
   kfen-specification
   protocol-specification

What 0.4.0 is
-------------

- Complete rules implementation, pinned by a conformance suite: one test
  per row of a 39-row rules matrix, with every rule the sources leave open
  as a named option (``pykrieg.RuleSet``)
- Lines of communication: the network system decides which units may move
  and fight
- Real value types: ``Square`` names, ``Move`` objects (immutable,
  hashable, comparable), units with ``symbol()``/``from_symbol()``
- A python-chess-style board surface: ``legal_moves``, ``push``/``pop``,
  ``outcome()``, ``status()``, ``turn``/``phase``/``moves_left``
- FEN and KFEN through the board itself — ``board.fen()``,
  ``board.kfen()``, ``Board.from_fen()``, ``Board.from_kfen()``
- A game record over KFEN, ``pykrieg.game``, chess.pgn style
- A typed engine protocol: fourteen commands and twelve replies as frozen
  dataclasses that render the wire exactly
- The terminal demo ships separately, as the ``pykrieg-console`` distribution
- Undo/redo, KFEN game records with history, victory detection
- Zero runtime dependencies; Python 3.11–3.15

Quick start
-----------

.. code-block:: python

   from pykrieg import create_default_game

   board = create_default_game()   # Debord's classic position

   # The side to move plays from legal_moves, the way python-chess does
   for move in board.legal_moves:
       print(move.notation())      # '11F 11G'
       break

   board.push(move)                # plays it; board.pop() takes it back

   # The turn law surfaces as properties
   print(board.turn, board.phase, board.moves_left, board.attacks_left)

   # Save and load the whole game
   text = board.kfen()
   again = Board.from_kfen(text)

More reading:

- GitHub repository: https://github.com/leftcoastgames/pykrieg
- Protocol specification: docs/protocol-specification.md
- KFEN specification: docs/kfen-specification.md
- Usage tour: docs/usage.md

The full API reference: https://pykrieg.readthedocs.io/en/latest/
