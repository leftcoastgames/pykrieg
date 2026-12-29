API Reference
=============

Generated from the curated :data:`pykrieg.__all__` by ``scripts/gen_api_docs.py`` —
do not edit by hand; run the script instead.

pykrieg
=======

The packages

.. module:: pykrieg.board

.. module:: pykrieg.combat

.. module:: pykrieg.constants

.. module:: pykrieg.fen

.. module:: pykrieg.game

.. module:: pykrieg.kfen

.. module:: pykrieg.layout

.. module:: pykrieg.movement

.. module:: pykrieg.moves

.. module:: pykrieg.ruleset

.. module:: pykrieg.squares

.. module:: pykrieg.types

.. module:: pykrieg.turn

.. module:: pykrieg.validation

.. module:: pykrieg.victory

.. module:: pykrieg.zobrist

pykrieg.squares
===============

Squares — the canonical board addresses

.. data:: pykrieg.Square

.. data:: pykrieg.SQUARES

.. data:: pykrieg.IntoSquare

.. autofunction:: pykrieg.square

.. autofunction:: pykrieg.square_name

.. autofunction:: pykrieg.parse_square

.. autofunction:: pykrieg.square_row

.. autofunction:: pykrieg.square_col

.. autofunction:: pykrieg.square_distance

.. autofunction:: pykrieg.square_mirror

.. autofunction:: pykrieg.coerce_square

pykrieg.pieces
==============

Units

.. autoclass:: pykrieg.Unit

.. autoclass:: pykrieg.Infantry

.. autoclass:: pykrieg.Cavalry

.. autoclass:: pykrieg.Cannon

.. autoclass:: pykrieg.Relay

.. autoclass:: pykrieg.SwiftCannon

.. autoclass:: pykrieg.SwiftRelay

.. autofunction:: pykrieg.create_piece

pykrieg.board
=============

The board

.. autoclass:: pykrieg.Board

pykrieg.moves
=============

Moves and legal-move generation

.. autoclass:: pykrieg.Move

.. data:: pykrieg.MoveKind

.. autoclass:: pykrieg.LegalMoveGenerator

pykrieg.ruleset
===============

Rule options

.. autoclass:: pykrieg.RuleSet

pykrieg.layout
==============

The classic board

.. autofunction:: pykrieg.create_classic_board

.. autofunction:: pykrieg.create_default_game

.. data:: pykrieg.CLASSIC_TERRAIN

.. data:: pykrieg.CLASSIC_ARSENALS

.. data:: pykrieg.CLASSIC_FORTRESSES

.. data:: pykrieg.CLASSIC_PASSES

.. data:: pykrieg.CLASSIC_MOUNTAINS

.. data:: pykrieg.DEFAULT_DEPLOYMENT

.. autofunction:: pykrieg.classic_terrain_map

pykrieg.validation
==================

The turn law and its refusals

.. autoclass:: pykrieg.RejectionReason

.. autoclass:: pykrieg.IllegalActionError

.. autoclass:: pykrieg.Status

.. autofunction:: pykrieg.describe_rejection

pykrieg.victory
===============

The game's end

.. autoclass:: pykrieg.Outcome

.. autoclass:: pykrieg.Termination

pykrieg.zobrist
===============

The position hash

.. autofunction:: pykrieg.zobrist_hash

pykrieg.game
============

The game record

.. autoclass:: pykrieg.Game

.. autofunction:: pykrieg.read_game

.. autofunction:: pykrieg.write_game

