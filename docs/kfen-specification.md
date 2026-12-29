# Save formats: FEN and KFEN

This document describes the two save formats pykrieg 0.4.0 reads and writes. It
is derived from the code, `src/pykrieg/fen.py` and `src/pykrieg/kfen.py`. Every
example string below was written by the engine and read back before it was
written down.

| Format | What it keeps | Use it for |
| --- | --- | --- |
| FEN string (version 0.2.1) | position, side to move, phase, the moves or the attack of the turn, turn number, retreats still owed | a short note of a position, exchange with other programs |
| KFEN document (`kfen_version` 1.0, JSON) | everything above, plus the history of the turns, the rule options, the undo state and metadata | saving a game so that it can be loaded and undone |

## 1 Coordinates

The engine addresses a square by `(row, col)`, both 0-based: rows 0 to 19 from
top to bottom, columns 0 to 24 from left to right. The KFEN document uses these
numbers.

The action fields of the FEN string name a square by its **column number
followed by the row letter**, the way the rulebook's board is printed: `1A` is
the top-left square, `11F` is column 11 and row F, which is `(5, 10)` for the
engine. The letter comes second. The console accepts both forms (`11F` or
`5,10`) and reads a pair of numbers as `row, col`.

```python
>>> from pykrieg import Board
>>> Board.spreadsheet_to_tuple("11F")
(5, 10)
>>> Board.tuple_to_spreadsheet(5, 10)
'11F'
```

## 2 FEN string (version 0.2.1)

### 2.1 Structure

```
<board data>/<turn>/<phase>/<actions>/<turn_number>/<retreats>
```

The string has 25 parts. Two older forms are still read: one with 23 parts
(board data, turn, phase, actions) loads with turn number 1 and no retreats
owed, and one with the board data alone (20 parts) loads as North's turn 1 in
the movement phase.

| Part | Values | Meaning |
| --- | --- | --- |
| board data | 20 rows separated by `/`, 25 squares each | the position, row 0 first |
| turn | `N` or `S` | the side to move |
| phase | `M` or `B` | the phase of the turn |
| actions | `[]`, a list of moves, `pass`, or one target square | what the side to move has done this turn; see below |
| turn_number | an integer, 1 or more | the number of the turn |
| retreats | `[row,col,row,col,...]` | every retreat the side to move still owes, before any other move |

The actions part takes three forms:

- `[]`: nothing has been done in the movement phase, or the phase was reached
  with no move.
- A list of moves in the movement phase, each written as a pair of squares:
  `[(11F,11G)]` for the move from `(5, 10)` to `(6, 10)`.
- In the battle phase, either the target of the attack (`13F` for an attack on
  the square `(5, 12)`) or `pass` when the attack was passed.

### 2.2 Squares

A row lists its 25 squares from left to right. A square is one of:

| Token | Square |
| --- | --- |
| `_` | empty |
| `I C K R W X` | infantry, cavalry, cannon, relay, swift cannon, swift relay of North |
| `i c k r w x` | the same units of South |
| `m`, `p`, `f` | mountain, mountain pass, fortress |
| `A`, `a` | the arsenal of North, of South |
| `(I)` | a unit on a mountain pass (here North's infantry) |
| `[i]` | a unit in a fortress (here South's infantry) |
| `A{C}` | a unit on an arsenal (here North's cavalry on North's arsenal) |

A unit letter is always uppercase for North and lowercase for South, also
inside the brackets. The example row below holds, from left to right: North's
infantry on a pass, South's infantry in a fortress, a fortress, a pass, a
mountain, North's arsenal, North's cavalry on South's arsenal, then five further
unit types of North. The next row holds North's infantry and four unit types of
South.

```
row 0: (I)[i]fpmAa{C}CKRWX_____________
row 1: _______Ikrwx_____________
```

### 2.3 Examples

Each tail below is the part of the string after the board data, written by
`board.fen()` (the writer is `pykrieg.fen.board_to_fen`) and read back with
`Board.from_fen(string)` (the reader is `pykrieg.fen.fen_to_board`).

| Position | Tail |
| --- | --- |
| Empty board, nothing played | `N/M/[]/1/[]` |
| North moved its infantry from `(5, 10)` to `(6, 10)` | `N/M/[(11F,11G)]/1/[]` |
| Battle phase reached, nothing declared (written as a pass) | `N/B/pass/1/[]` |
| Attack passed | `N/B/pass/1/[]` |
| Attack made on `(5, 12)` | `N/B/13F/1/[]` |
| South to move and its infantry on `(15, 10)` owes a retreat | `S/M/[]/2/[15,10]` |

The empty board in the 23-part form ends in `N/M/[]`; the board alone (20
parts) loads as North's turn 1 in the movement phase.

### 2.4 Limitations of the string

- A battle phase reached with nothing declared and a passed attack are written
  alike, as `pass`. The string has no field that tells them apart; the KFEN
  document has (`attack_passed`).
- The writer refuses a position in which a unit retreated this turn and raises
  `ValueError`, because the string cannot record it. Save such a game as KFEN.

## 3 KFEN document (version 1.0)

### 3.1 Top-level keys

```python
>>> from pykrieg import Board
>>> from pykrieg.kfen import write_kfen, read_kfen, reconstruct_board_from_history
>>> import os, tempfile
>>> board = Board()
>>> folder = tempfile.mkdtemp()
>>> write_kfen(board, os.path.join(folder, "my_game.kfen"))   # position, history and rules
>>> document = read_kfen(os.path.join(folder, "my_game.kfen"))
>>> loaded = reconstruct_board_from_history(document)
>>> loaded.fen().rsplit("/", 5)[-5:]     # turn state of the loaded board
['N', 'M', '[]', '1', '[]']
```

| Key | Content |
| --- | --- |
| `kfen_version` | `"1.0"` |
| `metadata` | `game_name`, `save_date`, `created_date`, `players`, `event`, `result` |
| `board_info` | `rows`, `cols`, and `fen`: the board data of the FEN string, without its turn state |
| `game_state` | `turn_number`, `current_player` (`NORTH` or `SOUTH`), `current_phase` (`M` or `B`), `pending_retreats`, and `dislodged_units` when there are any |
| `turn_history` | one object per turn, oldest first |
| `undo_redo` | `max_history` and `current_index`, the state of the undo stack. `max_history` is the cap the writing board kept on its history, `0` for none; a document carries the cap it was written under, and a board loading it takes that cap up again. The library default is `0`: a capped history shortens the turn history a save writes, and a long game would lose its opening from the record |
| `rules` | the rule options by name, each `true` or `false` (not written before 0.4.0) |

`pending_retreats` lists every retreat the side to move still owes, as
`{"row": 15, "col": 10}`. `dislodged_units` lists the units that were dislodged
but not destroyed: they stay on their square and add no attack power until the
turn of their side ends. The key is written only when the list is not empty.

### 3.2 A turn of the history

| Key | Content |
| --- | --- |
| `turn_number`, `player`, `phase` | the number of the turn and the side that moved; the engine writes `M` in `phase` for every turn, the switch to the battle phase is recorded in `phase_change` |
| `moves` | one object per move: `from` and `to` as `{"row", "col"}`, `unit_type`, `unit_id`, `was_retreat`, and `destroyed_arsenal` (`{"row", "col", "owner"}` when the move took an arsenal, else `null`) |
| `phase_change` | `{"from": "M", "to": "B", "moves_made": n}` when the turn reached the battle phase, else `null` |
| `attack` | `null`, or `target` (`{"row", "col"}`), `outcome` (`FAIL`, `RETREAT` or `CAPTURE`), `captured_unit` (`{"unit_type", "owner"}` or `null`) and `retreat_positions` |
| `attack_passed` | `true`; written only when the attack was passed |
| `end_turn` | the units captured at the end of the turn, when the turn was ended |

A move with `was_retreat: true` is the retreat a dislodged unit had to make
before anything else; it restores the mark that the unit adds no attack power.
The move that takes the enemy arsenal is the attack of its turn.

### 3.3 What is checked when the file is read

`validate_history` refuses a document whose history:

- has a `kfen_version` other than `"1.0"`;
- has more than five moves in one turn;
- has both an attack and a passed attack in one turn;
- records a phase change that does not go from `M` to `B`;
- lets the same side move on consecutive turn numbers;
- ends with a turn number greater than `game_state.turn_number`.

A file that names `dislodged_units` is refused when the rule option
`dislodged_offline_unit_destroyed` is on, because such units cannot exist under
that option.

### 3.4 Abridged example

The game below was played with the engine and saved. The board rows are given
in full. The listing leaves out the fourth turn (a move of South's cavalry and
a passed attack) and the fields every entry repeats or leaves empty: `unit_id`,
`was_retreat` and `end_turn`.

```json
{
  "kfen_version": "1.0",
  "metadata": {
    "game_name": "Example",
    "save_date": "2026-12-11T19:24:42.668577Z",
    "created_date": "2026-12-11T19:24:42.668572Z",
    "players": {"NORTH": "A", "SOUTH": "B"},
    "event": "Worked example",
    "result": "NORTH_WINS"
  },
  "board_info": {
    "rows": 20,
    "cols": 25,
    "fen": "_________________________/_________________________/_________________________/_________________________/_________________________/_________________________/____________i____________/___________c_____________/____C____________________/_____c___________________/_________________________/_________________________/____________________I____/_________________________/_________________________/_________________________/_________________________/_________________________/_________________________/_________________________"
  },
  "game_state": {
    "turn_number": 5,
    "current_player": "NORTH",
    "current_phase": "M",
    "pending_retreats": []
  },
  "turn_history": [
    {
      "turn_number": 1,
      "player": "NORTH",
      "phase": "M",
      "moves": [
        {"from": {"row": 5, "col": 10}, "to": {"row": 6, "col": 10},
         "unit_type": "INFANTRY", "destroyed_arsenal": null}
      ],
      "phase_change": {"from": "M", "to": "B", "moves_made": 1},
      "attack": {"target": {"row": 6, "col": 12}, "outcome": "FAIL",
                 "captured_unit": null, "retreat_positions": []}
    },
    {
      "turn_number": 2,
      "player": "SOUTH",
      "phase": "M",
      "moves": [
        {"from": {"row": 8, "col": 12}, "to": {"row": 7, "col": 11},
         "unit_type": "CAVALRY", "destroyed_arsenal": null}
      ],
      "phase_change": {"from": "M", "to": "B", "moves_made": 1},
      "attack": {"target": {"row": 6, "col": 10}, "outcome": "CAPTURE",
                 "captured_unit": {"unit_type": "INFANTRY", "owner": "NORTH"},
                 "retreat_positions": []}
    },
    {
      "turn_number": 3,
      "player": "NORTH",
      "phase": "M",
      "moves": [],
      "phase_change": {"from": "M", "to": "B", "moves_made": 0},
      "attack": null,
      "attack_passed": true
    },
    {
      "turn_number": 5,
      "player": "NORTH",
      "phase": "M",
      "moves": [
        {"from": {"row": 12, "col": 19}, "to": {"row": 12, "col": 20},
         "unit_type": "INFANTRY",
         "destroyed_arsenal": {"row": 12, "col": 20, "owner": "SOUTH"}}
      ],
      "attack": null
    }
  ],
  "undo_redo": {"max_history": 0, "current_index": 16},
  "rules": {
    "adjacency_relay_propagation": false,
    "adjacency_through_relays": true,
    "fortress_cavalry_breaks_charge": true,
    "relay_may_enter_enemy_arsenal": true,
    "dislodged_offline_unit_destroyed": true
  }
}
```

Turn 1: North moves its infantry and attacks South's infantry on `13G`
(`(6, 12)`); the attack fails. Turn 2: South's cavalry charges North's infantry
on `11G` (`(6, 10)`) and captures it. Turn 3: North reaches the battle phase
without a move and passes. Turn 5: North's infantry enters South's arsenal on
`21M` (`(12, 20)`), which wins the game; the game is over, so the turn has no
phase change. After loading, the board is in the same state as before saving
(side to move, turn number, phase and attacks made), and `undo()` works.

### 3.5 Functions and console commands

| Call | Effect |
| --- | --- |
| `write_kfen(board, filename, metadata=None)` | write the document; `metadata` is a `KFENMetadata` |
| `read_kfen(filename)` | read the document and validate its history |
| `reconstruct_board_from_history(document)` | the board, with the position, the turn state and the history on the undo stack |
| `convert_fen_to_kfen(fen_file, kfen_file, metadata=None)` | a FEN file becomes a KFEN file without history |
| `export_kfen_to_fen(kfen_file, fen_file)` | the position of a KFEN file as a FEN string with its turn state |

In the console, `save` writes `pykrieg_save.kfen` (the KFEN document) and
`save <name>.fen` writes the FEN string. `load` reads either; the console turns
the networks on when it loads a file. A game loaded from a `.fen` file has no
history to undo.

## 4 Known limitations

- A battle phase reached with nothing declared is written as `pass` in a FEN
  string (section 2.4).
- A FEN string cannot hold a unit that retreated this turn; the writer refuses
  it.
- A game loaded from KFEN and saved again has the same position and the same
  game state, but the turn history it writes is not identical to the one it
  read.
