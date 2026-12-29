# The pykrieg API — a tour

This is a front-to-back tour of the engine, the way you would meet it
building a frontend. python-chess is the model: one obvious way to do each
thing, value types instead of tuples and dicts, and everything documented.
Every example here runs — the gate runs the docstrings, and this file is
the long form of the same story.

```python
>>> from pykrieg import create_default_game
>>> board = create_default_game()
>>> board.turn
'NORTH'
```

## The board

The game is played on Debord's 500-square board — 20 rows by 25 columns,
divided into North and South territories. Start from the classic position,
from an empty board, or from a classic board with terrain and no units:

```python
>>> from pykrieg import Board, create_classic_board, create_default_game
>>> game = create_default_game()
>>> empty = Board()
>>> terrain_only = create_classic_board()
```

The side to move, the phase and the turn number surface as properties —
the turn law of the game, first-class:

```python
>>> game.turn
'NORTH'
>>> game.phase
'M'
>>> game.turn_number
1
>>> game.moves_left
5
>>> game.attacks_left
1
```

A turn is a movement phase followed by a battle phase. Five units may move,
one attack may be declared. The player times the phase change and the turn
end; the engine refuses what the law refuses.

## Squares

A square is addressed by a `Square` index, a `(row, col)` tuple or a
spreadsheet name — column number, then row letter, the way the rulebook
prints the board. `11F` is column 11, row F, which is `(5, 10)`. Every
board API accepts any of the three forms (`IntoSquare`), the way
python-chess accepts `IntoSquareSet`:

```python
>>> from pykrieg import parse_square, square, square_name, square_distance
>>> square_name((5, 10))
'11F'
>>> parse_square('11F')
135
>>> square(5, 10)
135
>>> square_distance('1A', '3C')
2
```

`square_row` and `square_col` split a square back apart, `square_mirror`
swaps North and South across the midline, and `SQUARES` is every square in
row-major order.

## Units

Units are real objects — infantry, cavalry, cannon and relay, plus the
swift variants, one class each carrying attack, defence, movement and
range. Units are immutable, hashable and comparable:

```python
>>> from pykrieg import Infantry, Unit
>>> unit = Infantry('NORTH')
>>> unit.unit_type, unit.owner
('INFANTRY', 'NORTH')
>>> unit.symbol()
'I'
>>> Unit.from_symbol('i')
Infantry('SOUTH')
```

The FEN letters are the symbols: uppercase North, lowercase South — `I C K
R W X`, with `from_symbol` reading them back. Placement goes through the
board:

```python
>>> board = Board()
>>> board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')
Infantry('NORTH')
>>> board.unit_at('11F') is not None
True
```

## Legal moves

`board.legal_moves` yields every action the side to move may play now —
iterable, sized, membership-testable:

```python
>>> game = create_default_game()
>>> len(game.legal_moves) > 0
True
```

In the movement phase that is one `Move` per unit-and-destination the turn
law allows (five units may move, a unit that has moved does not move
again, a unit out of communication can do nothing, and while a dislodged
unit owes its retreat nothing else in its army acts), and then the turn's
two orders: the switch to the battle phase and the turn's end. In the
battle phase it is one attack `Move` per target the side may fire on, then
the pass and, once the attack has been made or declined, the turn's end.
The orders are listed last, so the first move listed is always a unit's
action, and only a finished game yields none: a side with nothing to fire
on still has its pass.

`board.pseudo_legal_moves` is the geometry without the turn law, and
`board.is_legal(move)` answers a single move while `board.rejection_for(move)`
explains the why — the typed rejection reasons from the conformance work
are the vocabulary:

```python
>>> from pykrieg import RejectionReason, describe_rejection
>>> describe_rejection(RejectionReason.MOVE_LIMIT_REACHED)
'five units have already moved this turn'
```

## Moves

A `Move` is immutable, hashable and totally ordered — a from-square and a
to-square in any accepted square form:

```python
>>> from pykrieg import Move
>>> move = Move('11F', '11G')
>>> move.notation()
'11F 11G'
>>> move.compact()
'11F11G'
>>> Move.parse_notation('11F 11G')
Move('11F' -> '11G')
```

A turn is more than its steps, so the three orders a turn is made of are
`Move`s of their own, naming no square: `Move.pass_attack()`,
`Move.to_battle_phase()` and `Move.end_turn()`. They read as words and
render as the protocol's tokens:

```python
>>> Move.to_battle_phase().notation()
'to battle phase'
>>> Move.end_turn().compact()
'endturn'
>>> Move.parse_notation('pass')
Move.pass_attack()
```

## Playing

`board.push(move)` plays any form: a step in the movement phase, an
attack in the battle phase, and the orders wherever the turn law allows
them, so a whole game runs through `push()` and `pop()` alone. A rejected
action raises `IllegalActionError` and consumes nothing. `board.pop()`
takes the last pushed move back, and only that far, however many orders
were pushed after it; `board.peek()` looks at it, and `board.move_stack`
remembers them:

```python
>>> game = create_default_game()
>>> move = next(iter(game.legal_moves))
>>> game.push(move)
Relay('NORTH')
>>> game.push(Move.to_battle_phase())
>>> game.phase
'B'
>>> game.peek() == Move.to_battle_phase()
True
>>> _ = game.pop()
>>> game.phase
'M'
>>> _ = game.pop()
>>> game.move_stack
[]
```

The orders have their direct spellings too, when a frontend times them
itself: `switch_to_battle_phase()`, `pass_attack()` and `end_turn()`, each
with a `*_rejection()` beside it that says why the turn law would refuse.

```python
>>> game.switch_to_battle_phase()    # movement is done
>>> game.pass_attack()               # the battle phase wants an attack or a pass
>>> game.end_turn()                  # done: the next turn begins
[]
```

## Attacks

Debord's combat names a target, not a firer: every unit able to reach the
target adds its strength to the volley. An attack is therefore the attack
form of `Move` — one square, named twice:

```python
>>> board = Board()
>>> board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')
Infantry('NORTH')
>>> board.create_and_place_unit(5, 12, 'INFANTRY', 'SOUTH')
Infantry('SOUTH')
>>> board.switch_to_battle_phase()
>>> attack = next(iter(board.legal_moves))
>>> attack.is_attack
True
>>> result = board.push(attack)
```

Winning by one dislodges the defender, who must retreat before anything
else in its army acts; winning by two or more destroys it. The battle
phase allows one attack, or a pass.

## The game's end

Both enemy arsenals taken, an army with no unit in communication, or an
annihilated army ends the game. `board.outcome()` returns `None` while it
lasts and an `Outcome` after — the termination and the winner, with the
traditional score string:

```python
>>> board = create_default_game()
>>> board.outcome() is None
True
>>> board.result()
'*'
```

`board.status()` reports position problems as `Status` flags instead of
raising — a unit on a mountain, an arsenal without an owner, a retreat
owed with no unit to make it.

## The lines of communication

Relays carry communication from the arsenals along rays; a unit offline
can neither move nor fight. The board recalculates the network lazily and
answers the counts:

```python
>>> board = create_classic_board()
>>> board.enable_networks()
>>> board.terrain_at('10F')
'MOUNTAIN_PASS'
```

The rule options the sources leave open — five readings, each with a
default — live in `pykrieg.RuleSet` and travel inside KFEN saves:

```python
>>> from pykrieg import RuleSet
>>> rules = RuleSet(adjacency_relay_propagation=True)
>>> board = Board(ruleset=rules)
```

## FEN and KFEN

The board reads and writes both formats itself. FEN is the single-line
serialization of a position and its turn state; KFEN is the JSON document
of a whole game — position, history, rules, undo state and metadata:

```python
>>> board = create_default_game()
>>> fen = board.fen()
>>> same_position = Board.from_fen(fen)
>>> kfen = board.kfen()
>>> same_game = Board.from_kfen(kfen)
```

`set_fen` and `set_kfen` replace a board's state in place. FEN keeps the
rule options the board already carries — the string cannot carry them;
KFEN brings its own. Plain FEN refuses what it cannot express: a unit that
retreated this turn, for instance, is a KFEN-only save.

## The game record

`pykrieg.game` reads and writes game records over the KFEN document,
chess.pgn style:

```python
>>> from pykrieg import Game
>>> record = Game.from_board(create_default_game())
>>> record.headers['result']
'ONGOING'
>>> record.board().turn
'NORTH'
```

`read_game(path_or_file)` and `write_game(path_or_file, record)` carry
records between files and streams. The mainline is the list of moves that
were played — passes, phase changes and turn ends are the record's
structure, not moves.

## The protocol

Engines and frontends speak a UCI-like protocol over lines of text,
defined one-to-one in docs/protocol-specification.md. The commands and
replies are typed objects — fourteen frozen command dataclasses that
render the wire exactly, and twelve replies that do the same:

```python
>>> from pykrieg.protocol import ProtocolParser, Uci
>>> parser = ProtocolParser()
>>> command = parser.parse('uci')
>>> command == Uci()
True
>>> command.render()
'uci'
```

An engine is a `pykrieg.protocol.UCIEngine` subclass: it declares its
name and author, answers `go(params)` with the chosen `Move`, and
`handle(command)` turns a parsed command into the replies the wire
carries. The board-less base answers the five pykrieg queries — `status`,
`network`, `victory`, `phase`, `retreats` — from the subclass.

## Undo and redo

Everything pushed is undoable, across moves, phase changes and turn
boundaries; redo brings it back:

```python
>>> game = create_default_game()
>>> move = next(iter(game.legal_moves))
>>> game.push(move)
Relay('NORTH')
>>> game.undo()
>>> game.redo()
```

## A position's identity

`zobrist_hash(board)` is a 64-bit key over every field the rules read:
units, terrain, arsenals standing and destroyed, retreats owed, the side to
move, the phase, what the turn has spent, whether the lines of communication
are in force, the rule options. It reads nothing else, so two boards
holding the same position hash the same however they came by it. The table is
fixed, so a key outlives the process that drew it; an engine keys a
transposition table with it. A `Board` is mutable and keeps its identity
hash, as python-chess's does.

```python
>>> from pykrieg import zobrist_hash
>>> game = create_default_game()
>>> root = zobrist_hash(game)
>>> move = next(iter(game.legal_moves))
>>> _ = game.push(move)
>>> zobrist_hash(game) != root
True
>>> _ = game.pop()
>>> zobrist_hash(game) == root
True
```

`board.is_repetition(count)` walks the undo history and says whether the
position has come back `count` times, the present one included. The game has
no repetition rule; this is the engine's predicate, for a search that wants
to see a shuffle:

```python
>>> game.is_repetition(2)
False
```

## Rule options

The five readings the sources leave open, each with a default, each
carried inside KFEN saves and exercisable under both readings by the
conformance suite: `adjacency_relay_propagation`,
`adjacency_through_relays`, `fortress_cavalry_breaks_charge`,
`relay_may_enter_enemy_arsenal`, `dislodged_offline_unit_destroyed`.

```python
>>> from pykrieg import RuleSet
>>> rules = RuleSet()
>>> options = sorted(rules.to_dict())
>>> len(options)
5
>>> 'adjacency_relay_propagation' in options
True
```

The terminal demo ships separately as `pykrieg-console` — a frontend like
any other, and the proof the engine contract holds. `pip install
pykrieg-console` gives you `python -m pykrieg_console`.
