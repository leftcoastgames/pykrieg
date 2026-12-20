# Pykrieg Usage Guide

Advanced usage and API documentation for developers.

## Table of Contents

- [Board API](#board-api)
- [Unit Creation and Placement](#unit-creation-and-placement)
- [Movement](#movement)
- [Combat](#combat)
- [Turn Management](#turn-management)
- [Undo and Redo](#undo-and-redo)
- [Rule Options](#rule-options)
- [FEN Format](#fen-format)
- [Lines of Communications (LOC) Network](#lines-of-communications-loc-network)
- [Console Interface](#console-interface)

---

## Board API

### Creating a Board

```python
from pykrieg import Board

# Create an empty board
board = Board()

# Query board state
print(board.count_units())  # Total units on board
print(board.turn)  # Current player ('NORTH' or 'SOUTH')
print(board.turn_number)  # Current turn number (starts at 1)
print(board.current_phase)  # 'M' (movement) or 'B' (battle)
```

### Querying Units

```python
from pykrieg import Board

board = Board()

# Count all units
print(board.count_units())

# Count specific unit type
print(board.count_units(unit_type='INFANTRY'))
print(board.count_units(owner='NORTH'))
print(board.count_units(unit_type='CAVALRY', owner='SOUTH'))

# Get unit at position
unit = board.get_unit(5, 10)
if unit:
    print(unit.unit_type)
    print(unit.owner)

# Get all units by owner
north_units = board.get_units_by_owner('NORTH')
print(north_units)  # List of (row, col) tuples
```

### Coordinate System

Pykrieg uses a 0-indexed (row, col) coordinate system:

```python
from pykrieg import Board

# Convert to/from spreadsheet notation: column number first, then row letter
print(Board.tuple_to_spreadsheet(0, 0))  # '1A': the top-left square
print(Board.tuple_to_spreadsheet(5, 10))  # '11F': column 11, row F
print(Board.spreadsheet_to_tuple('1A'))  # (0, 0)
print(Board.spreadsheet_to_tuple('11F'))  # (5, 10)

# Territory ownership
print(board.get_territory(0, 0))  # 'NORTH' (north side)
print(board.get_territory(19, 24))  # 'SOUTH' (south side)
```

---

## Unit Creation and Placement

### Creating Units

```python
from pykrieg import Infantry, Cavalry, Cannon, Relay, SwiftCannon, SwiftRelay

# Create units directly
infantry = Infantry('NORTH')
cavalry = Cavalry('SOUTH')
cannon = Cannon('NORTH')
relay = Relay('NORTH')
swift_cannon = SwiftCannon('NORTH')
swift_relay = SwiftRelay('SOUTH')
```

**Note**: Arsenals are terrain structures, not units. Use `board.set_arsenal()` to place an arsenal.

### Placing Units

```python
from pykrieg import Board

board = Board()

# Using factory function (recommended)
board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')
board.create_and_place_unit(5, 11, 'CAVALRY', 'SOUTH')

# Creating and placing separately
from pykrieg import Infantry, Cannon
infantry = Infantry('NORTH')
cannon = Cannon('NORTH')

board.place_unit(10, 10, infantry)
board.place_unit(12, 12, cannon)

# Note: You can only place units in your territory
# Attempting to place in enemy territory will fail
```

### Unit Properties

```python
from pykrieg import Board, get_movement_range, can_move

unit = board.get_unit(5, 10)

# Movement properties
print(get_movement_range(unit))  # 0, 1, or 2
print(can_move(unit))  # True or False

# Unit type and owner
print(unit.unit_type)  # Unit type string
print(unit.owner)  # 'NORTH' or 'SOUTH'
```

---

## Movement

### Getting Legal Moves

```python
from pykrieg import Board, generate_moves

board = Board()
board.create_and_place_unit(5, 10, 'CAVALRY', 'NORTH')

# Get legal moves for a unit
moves = generate_moves(board, 5, 10)
print(f"Available moves: {moves}")  # List of (row, col) tuples

# Using Board method
moves = board.get_legal_moves(5, 10)  # Same result
```

### Validating Moves

```python
from pykrieg import Board, is_valid_move, describe_rejection

board = Board()
board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')

# Ask why a move would be refused: None when it can be made now
reason = board.move_rejection(5, 10, 6, 10)
if reason is None:
    print("Move is legal!")
else:
    print(f"Move refused: {describe_rejection(reason)}")

# The same check as a yes or no (turn rules included)
print(board.validate_move(5, 10, 6, 10))  # True

# The pseudo-legal check of the movement module: position, range and path only
print(is_valid_move(board, 5, 10, 6, 10, 'NORTH'))  # True
print(board.is_legal_move(5, 10, 6, 10))  # The same, as a Board method
```

### Executing Moves

```python
from pykrieg import Board, execute_move

board = Board()
board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')

# Move as the turn's move: counted as one of the five, and refused
# when a rule of the turn forbids it
unit, arsenal_destroyed = board.make_turn_move(5, 10, 6, 10)
print(f"Moved {unit.unit_type} to (6, 10)")

# The low-level move, without the rules of the turn (pseudo-legal only)
board = Board()
board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')
unit = board.make_move(5, 10, 6, 10)
print(f"Moved {unit.unit_type} to (6, 10)")

# The same move as a module function
board = Board()
board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')
unit = execute_move(board, 5, 10, 6, 10)
```

---

## Combat

### Calculating Combat

```python
from pykrieg import Board, calculate_combat, CombatOutcome

board = Board()
board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')
board.create_and_place_unit(5, 12, 'CAVALRY', 'SOUTH')

# Calculate combat for a target square
result = calculate_combat(board, 5, 12, attacker='NORTH', defender='SOUTH')
print(f"Attack Power: {result['attack_power']}")
print(f"Defense Power: {result['defense_power']}")
print(f"Outcome: {result['outcome'].value}")  # FAIL, RETREAT or CAPTURE

# Using Board method
result = board.calculate_combat(5, 12, 'NORTH', 'SOUTH')
```

### Capturing Units

```python
from pykrieg import Board, calculate_combat, execute_capture, CombatOutcome

board = Board()
board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')
board.create_and_place_unit(5, 12, 'CAVALRY', 'SOUTH')

# Calculate combat
result = calculate_combat(board, 5, 12, attacker='NORTH', defender='SOUTH')

# Capture if attack was successful
if result['outcome'] == CombatOutcome.CAPTURE:
    captured_unit = execute_capture(board, 5, 12)
    print(f"Captured {captured_unit.unit_type}!")

# Using Board method
captured = board.execute_capture(5, 12)
```

---

## Turn Management

Pykrieg enforces turn rules to ensure fair play, following the game's structure of movement phase (up to 5 units) and battle phase (1 attack or pass).

### Movement Phase

During the movement phase, you can move up to 5 units:

```python
from pykrieg import Board

board = Board()

# Place units (a side with no units left has lost, so South keeps one on the board)
board.create_and_place_unit(5, 10, "INFANTRY", "NORTH")
board.create_and_place_unit(5, 11, "CAVALRY", "NORTH")
board.create_and_place_unit(5, 12, "CANNON", "NORTH")
board.create_and_place_unit(15, 10, "INFANTRY", "SOUTH")

# Make moves (enforces 5-unit limit)
board.make_turn_move(5, 10, 6, 10)
board.make_turn_move(5, 11, 6, 11)
board.make_turn_move(5, 12, 6, 12)

# Check move status
print(f"Moves made: {board.get_moves_this_turn()}")  # 3
print(f"Moves remaining: {5 - board.get_moves_this_turn()}")  # 2
print(f"Can move more: {board.can_move_more()}")  # True

# Check whether a unit has already moved: ask the move itself, it answers for the
# unit now on the square
print(board.move_rejection(6, 10, 7, 10))  # RejectionReason.UNIT_ALREADY_MOVED

# has_moved_this_turn asks about the square a move started from
print(f"Did a unit leave (5, 10)? {board.has_moved_this_turn(5, 10)}")  # True
```

### Battle Phase

After movement, switch to the battle phase to attack or pass:

```python
from pykrieg import Board

board = Board()
board.create_and_place_unit(5, 10, "INFANTRY", "NORTH")
board.create_and_place_unit(5, 12, "INFANTRY", "SOUTH")

# Switch to battle phase
board.switch_to_battle_phase()
print(f"Current phase: {board.current_phase}")  # 'B'

# Attack the enemy unit, two squares away on the same row
result = board.make_turn_attack(5, 12)
print(f"Attack power: {result['attack_power']}")    # 4
print(f"Defense power: {result['defense_power']}")  # 6
print(f"Attack result: {result['outcome'].value}")  # FAIL: attack 4 does not get past defence 6
print(f"Attacks made: {board.get_attacks_this_turn()}")  # 1
print(f"Can attack more: {board.can_attack_more()}")  # False, one attack per turn

# Or pass (skip the attack): board.pass_attack()
```

### Turn Sequence

Complete a full turn by moving, attacking, and ending:

```python
from pykrieg import Board, get_turn_summary

board = Board()

# Setup: NORTH's turn
board.create_and_place_unit(5, 10, "INFANTRY", "NORTH")
board.create_and_place_unit(5, 11, "CAVALRY", "NORTH")
board.create_and_place_unit(5, 12, "CANNON", "SOUTH")

# Movement Phase
board.make_turn_move(5, 10, 6, 10)
board.make_turn_move(5, 11, 6, 11)

# Switch to battle
board.switch_to_battle_phase()

# Attack
result = board.make_turn_attack(5, 12)
print(f"Outcome: {result['outcome'].value}")

# End turn (switches to SOUTH, resets phase, resolves retreats)
board.end_turn()

# Check new turn state
print(f"Turn {board.turn_number}, {board.turn}'s turn")
print(f"Phase: {board.current_phase}")  # 'M' (movement)
```

### Turn Summary

Get a detailed summary of the current turn:

```python
from pykrieg import Board, get_turn_summary

board = Board()
board.create_and_place_unit(5, 10, "INFANTRY", "NORTH")
board.make_turn_move(5, 10, 6, 10)

summary = get_turn_summary(board)
print(f"Turn: {summary['turn_number']}")          # 1
print(f"Player: {summary['current_player']}")     # NORTH
print(f"Phase: {summary['current_phase']}")       # M
print(f"Moves: {summary['moves_made']}/{summary['moves_made'] + summary['moves_remaining']}")  # 1/5
print(f"Attacks: {summary['attacks_made']}/{summary['attacks_made'] + summary['attacks_remaining']}")  # 0/1
print(f"Retreats waiting for their turn: {summary['pending_retreats']}")  # 0
```

### Retreat Management

When an attack wins by exactly one point, the result is RETREAT and the defending unit is dislodged: it has to leave its square as the first move of its side's next turn. Until it has, its side can do nothing else, and once it has moved it adds no attack power for the rest of that turn.

```python
from pykrieg import Board

board = Board()
board.create_and_place_unit(5, 10, "INFANTRY", "NORTH")
board.create_and_place_unit(15, 10, "INFANTRY", "SOUTH")   # dislodged by North's attack
board.create_and_place_unit(18, 20, "INFANTRY", "SOUTH")

# North's attack won by one point
board.add_pending_retreat(15, 10)

# End NORTH's turn: South's turn begins and the dislodged unit has to move first
board.end_turn()

print(board.get_pending_retreats())     # []: it is no longer waiting for its turn
print(board.get_units_must_retreat())   # [(15, 10)]: it must move before anything else
print(board.get_retreats_owed())        # [(15, 10)]: every retreat still owed, what a save file keeps

# Another unit may not move yet, and the turn may not be ended
print(board.move_rejection(18, 20, 18, 19))  # RejectionReason.ANOTHER_UNIT_MUST_RETREAT
print(board.validate_end_turn())             # False

# The retreat is the unit's move of the turn, one of the five
unit, _ = board.make_turn_move(15, 10, 15, 9)
print(board.get_units_must_retreat())   # []
print(board.get_units_retreated_this_turn())  # [(15, 9)]

# The retreated unit is in communication again, and has spent its move
print(board.is_unit_online(15, 9, 'SOUTH'))     # True
print(board.move_rejection(15, 9, 15, 8))       # RejectionReason.UNIT_ALREADY_MOVED
```

The attack power of a dislodged unit is zero from the moment it is dislodged until its side's turn ends:

```python
from pykrieg import Board, calculate_attack_power

board = Board()
board.create_and_place_unit(15, 10, "INFANTRY", "SOUTH")
board.create_and_place_unit(5, 10, "INFANTRY", "NORTH")
board.add_pending_retreat(15, 10)
board.end_turn()

# Before the retreat: the dislodged unit adds no attack power on its old square either
print(calculate_attack_power(board, 15, 10, 'SOUTH'))  # 0

board.make_turn_move(15, 10, 15, 9)
print(board.is_unit_retreated(15, 9))                  # True
print(calculate_attack_power(board, 15, 9, 'SOUTH'))   # 0 for the rest of this turn
```

### Turn State with FEN

Turn state is preserved in FEN format:

```python
from pykrieg import Board, Fen

board = Board()
board.create_and_place_unit(5, 10, "INFANTRY", "NORTH")
board.make_turn_move(5, 10, 6, 10)

# Export board with turn state
fen = Fen.board_to_fen(board)
print(fen)  # Includes turn_number, phase, and retreats

# Import and restore turn state
board2 = Fen.fen_to_board(fen)
print(f"Restored turn: {board2.turn_number}")
print(f"Restored phase: {board2.current_phase}")
print(f"Restored player: {board2.turn}")
```

The FEN format records the turn number, the phase, the side to move, the moves made this turn, the attack made or passed, and every retreat still owed. It cannot record that a unit retreated earlier in the current turn and therefore adds no attack power; for such a position `Fen.board_to_fen` raises `ValueError` and asks for a KFEN file, which keeps the whole move history (see [FEN Format](#fen-format)).

### Turn Validation

The board validates all turn actions, and each check has a form that returns the reason for a refusal:

```python
from pykrieg import Board, can_end_turn

board = Board()
board.create_and_place_unit(5, 10, "INFANTRY", "NORTH")
board.create_and_place_unit(5, 12, "INFANTRY", "SOUTH")

# Validate a move before making it
if board.validate_move(5, 10, 6, 10):
    board.make_turn_move(5, 10, 6, 10)

# Validate an attack before making it
board.switch_to_battle_phase()
if board.validate_attack(5, 12):
    result = board.make_turn_attack(5, 12)

# Check if the turn can be ended
if can_end_turn(board):
    board.end_turn()
```

`make_turn_move`, `make_turn_attack`, `pass_attack` and `end_turn` run the same checks themselves and raise `IllegalActionError` with the reason when they refuse, so validating first is a convenience and not a requirement. The reasons are values of `RejectionReason`, and `describe_rejection(reason)` turns one into a sentence.

---

## Undo and Redo

Every action that changes the game is recorded: a move, an attack, a pass, a phase switch and the end of a turn. `undo` takes actions back, one at a time or several at once, `redo` replays them, and a new action made after an undo drops everything that was undone.

```python
from pykrieg import Board

board = Board()
board.create_and_place_unit(5, 10, "INFANTRY", "NORTH")
board.create_and_place_unit(15, 10, "INFANTRY", "SOUTH")
unit = board.get_unit(5, 10)

board.make_turn_move(5, 10, 6, 10)
board.switch_to_battle_phase()
board.pass_attack()
board.end_turn()

print(board.turn)                         # SOUTH
board.undo()                              # the end of turn
print(board.turn, board.current_phase)    # NORTH B: the turn is back, in its battle phase
board.undo(2)                             # the pass and the phase switch
print(board.current_phase)                # M
print(board.get_moves_this_turn())        # 1
board.undo()                              # the move
print(board.get_unit(5, 10) is unit)      # True: the same piece is back on its square
board.redo(4)                             # everything again
print(board.turn, board.current_phase)    # SOUTH M
print(board.can_undo(), board.can_redo()) # True False
```

An undone action brings back what it changed. A captured unit returns to its square as the same object, and so does a unit destroyed because it had no square to retreat to. A unit that had already moved this turn, or had already made its retreat this turn, is marked as having done so again, so it cannot move a second time and still adds no attack power. An arsenal destroyed by a move is rebuilt.

---

## Rule Options

A few points of the rules are open to interpretation, or were read one way by pykrieg and another way by the rulebook. Each is a named option with a default. A board plays under the options it was created with, a saved game keeps them, and `tests/test_conformance.py` pins the effect of every one. [rules.md](rules.md), Section 9, lists them with the rule each rests on.

```python
from pykrieg import Board, RuleSet, RULE_OPTIONS

for option in RULE_OPTIONS:
    print(option.name, option.default)

# A board created without options plays under the defaults
board = Board()
print(board.ruleset.adjacency_relay_propagation)   # False
print(board.ruleset.adjacency_through_relays)      # True
print(board.ruleset.to_dict())                     # every option, by name

# Play under another reading
board = Board(ruleset=RuleSet(adjacency_relay_propagation=True))
print(board.ruleset.get("adjacency_relay_propagation"))  # True

# Or change one option of a board in play
board.set_rule("fortress_cavalry_breaks_charge", False)
print(board.ruleset.fortress_cavalry_breaks_charge)      # False
```

---

## FEN Format

Pykrieg uses KFEN (Krieg FEN) format for saving and loading game states.

### Exporting to FEN

```python
from pykrieg import Board, Fen

board = Board()

# Setup board
board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')
board.create_and_place_unit(5, 11, 'CAVALRY', 'NORTH')
board.create_and_place_unit(5, 12, 'CANNON', 'SOUTH')

# Make some moves
board.make_turn_move(5, 10, 6, 10)

# Export to FEN string
fen = Fen.board_to_fen(board)
print(fen)
```

### Importing from FEN

```python
from pykrieg import Fen

# Load from FEN string
board = Fen.fen_to_board(fen)

# Or write one to a file and read it back
with open('save_game.fen', 'w') as f:
    f.write(fen)
with open('save_game.fen', 'r') as f:
    board = Fen.fen_to_board(f.read())
```

### Saving a Game with its History (KFEN)

A KFEN file is JSON. It holds the position, the turn state, the rule options the game is played under, and the list of every move, attack, pass and phase switch made so far. A board is restored by replaying that history, so the undo stack is rebuilt and you can still take back a move made before the save. Use it for anything the plain FEN format cannot carry: a mid-game position of a real game, a unit that retreated this turn, the rule options.

```python
from pykrieg import Board, write_kfen, read_kfen, reconstruct_board_from_history

board = Board()
board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')
board.create_and_place_unit(15, 10, 'INFANTRY', 'SOUTH')
board.make_turn_move(5, 10, 6, 10)

write_kfen(board, 'my_game.kfen')     # the game and its history
document = read_kfen('my_game.kfen')  # the same file, as a document to inspect
loaded = reconstruct_board_from_history(document)

print(loaded.turn, loaded.current_phase)     # NORTH M
loaded.undo()                                # the move was recorded, so it can be taken back
print(loaded.get_unit(5, 10) is not None)    # True
```

### FEN Format Specification

See [KFEN-SPECIFICATION.md](KFEN-SPECIFICATION.md) for complete format details.

---

## Lines of Communication (LOC) Network

The Lines of Communication system (v0.3.0) implements network connectivity rules where units must be connected to Arsenals through lines of sight to function properly.

### Network States

The network system has two states:

1. **Disabled (Default)**: All units are considered "online" and can move, attack, and defend normally. This is the pre-0.3.0 behavior and provides backward compatibility.

2. **Enabled**: Units must be within network coverage to function. Arsenals emit signals along 8 directional rays; Relays and Swift Relays can extend these signals. Units not connected have zero attack/defense/range (except Relays which can still move and defend).

### Enabling Networks

Network rules are **not enabled by default**. To activate them, explicitly call `enable_networks()` after setting up your board:

```python
from pykrieg import Board

board = Board()

# Setup board with arsenals and units
board.set_arsenal(5, 10, 'NORTH')
board.create_and_place_unit(5, 12, 'RELAY', 'NORTH')
board.create_and_place_unit(5, 14, 'INFANTRY', 'NORTH')

# ENABLE network rules for both players
board.enable_networks()

# Now network rules apply:
# - Check if a unit is online
if board.is_unit_online(5, 14, 'NORTH'):
    print("Infantry is online and can act")
else:
    print("Infantry is offline (zero attack/defense/range)")

# - Get all online units
online_units = board.get_online_units('NORTH')
print(f"Online units: {len(online_units)}")

# - Get all offline units
offline_units = board.get_offline_units('NORTH')
print(f"Offline units: {len(offline_units)}")
```

### Network Coverage Calculation

The network system propagates the signal in three steps, and a fourth that is a rule option (off by default):

**Step 1**: Arsenals activate all units along 8 directional rays (horizontal, vertical, diagonal).

**Step 2**: Relays and Swift Relays propagate the signal. If a Relay or Swift Relay is activated, it also activates units along its own 8 rays. This process repeats until no new Relays are activated.

**Step 3**: A unit next to a unit that is in communication is in communication too, and so on until no unit is added. Communications units pass the signal on only while the rule option `adjacency_through_relays` is on (the default).

**Step 4 (rule option `adjacency_relay_propagation`, off)**: A relay that was activated by Step 3 alone, because it stands next to a unit in communication but not on any line, spreads lines of its own. With the option off such a relay is online itself and brings nothing online.

Lines are stopped by mountains and by enemy units. See [rules.md](rules.md), Sections 3 and 9, for the rule options.

Example:
```python
from pykrieg import Board

board = Board()

# Arsenal at (5, 0) - emits signal in all directions
board.set_arsenal(5, 0, 'NORTH')

# Relay at (5, 5) - receives signal from Arsenal
board.create_and_place_unit(5, 5, 'RELAY', 'NORTH')

# Infantry at (5, 10) - receives signal from Relay
board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')

# Second Relay at (5, 8) - receives signal from first Relay
board.create_and_place_unit(5, 8, 'RELAY', 'NORTH')

# Enable networks
board.enable_networks()

# Check connectivity
print(board.is_unit_online(5, 0, 'NORTH'))  # True (Arsenal)
print(board.is_unit_online(5, 5, 'NORTH'))  # True (connected to Arsenal)
print(board.is_unit_online(5, 8, 'NORTH'))  # True (connected to Relay at 5,5)
print(board.is_unit_online(5, 10, 'NORTH'))  # True (connected to Relay at 5,8)
```

### Effective Stats

When networks are enabled, units have "effective" stats that depend on their online status:

- **Attack/Defense/Range**: Zero for offline units (except Relays which always have defense)
- **Movement**: Zero for offline units (except Relays and Swift Relays which can move even when offline)

```python
from pykrieg import Board

board = Board()

# Enable networks (no arsenals = all units offline)
board.enable_networks()
board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')

unit = board.get_unit(5, 10)

# Effective stats (offline = zero)
print(unit.get_effective_attack(board))    # 0 (no network connection)
print(unit.get_effective_defense(board))   # 0 (no network connection)
print(unit.get_effective_movement(board))  # 0 (no network connection)

# Relays can still move and defend when offline
board.create_and_place_unit(5, 11, 'RELAY', 'NORTH')
relay = board.get_unit(5, 11)
print(relay.get_effective_defense(board))   # 1 (Relays always have defense)
print(relay.get_effective_movement(board))  # 1 (Relays can move offline)
```

### Backward Compatibility

If you don't call `enable_networks()`, the system uses the optimistic default (all units online):

```python
from pykrieg import Board

board = Board()

# No enable_networks() call = networks disabled
board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')

# All units considered online
print(board.is_unit_online(5, 10, 'NORTH'))  # True

# All units have full stats
unit = board.get_unit(5, 10)
print(unit.get_effective_attack(board))    # 4 (full attack)
print(unit.get_effective_defense(board))   # 6 (full defense)
print(unit.get_effective_movement(board))  # 1 (full movement)
```

### Loading Games with Networks

A FEN string keeps the position, the arsenals and the turn, not the network switch: a board loaded from one has the networks disabled until you enable them again.

```python
from pykrieg import Board, Fen

board = Board()
board.set_arsenal(5, 10, 'NORTH')
board.create_and_place_unit(5, 14, 'INFANTRY', 'NORTH')
fen = Fen.board_to_fen(board)

# Load from FEN string
board = Fen.fen_to_board(fen)

# Re-enable networks if game uses them
board.enable_networks()

print(board.is_unit_online(5, 14, 'NORTH'))  # True
```

### Network Queries

```python
from pykrieg import Board

board = Board()
board.set_arsenal(5, 10, 'NORTH')
board.create_and_place_unit(5, 12, 'RELAY', 'NORTH')      # on a line from the arsenal
board.create_and_place_unit(5, 14, 'INFANTRY', 'NORTH')   # on a line from the relay
board.create_and_place_unit(8, 24, 'INFANTRY', 'NORTH')   # off every line, next to no unit
board.enable_networks()

row, col = 5, 14

# Check if a unit is covered by the network
if board.is_unit_online(row, col, 'NORTH'):
    print(f"Unit at ({row}, {col}) is online")

# Check if a relay is online (can propagate)
if board.is_relay_online(5, 12):
    print("Relay at (5, 12) is online and active")

# Get all online units for a player
online_units = board.get_online_units('NORTH')
print(f"North has {len(online_units)} online units")      # 3

# Get all offline units for a player
offline_units = board.get_offline_units('NORTH')
print(f"North has {len(offline_units)} offline units")    # 1

# Get active relays (can propagate signal)
active_relays = board.get_network_active_relays('NORTH')
print(f"North has {len(active_relays)} active relays")    # 1
```

---

## Console Interface

The terminal demo is its own distribution, `pykrieg-console`, a frontend like any other: `pip install pykrieg` installs the engine alone, and the demo depends on it.

### Launching the Console

```bash
# Install the demo (the engine comes with it as a dependency)
pip install pykrieg-console

# Auto-detect terminal capabilities
python -m pykrieg_console

# Force curses mode (Unicode + colors)
python -m pykrieg_console --mode=curses

# Force compatibility mode (ASCII only)
python -m pykrieg_console --mode=compat

# Write a debug log under the system cache directory (nothing is written otherwise)
python -m pykrieg_console --debug

# Show help
python -m pykrieg_console --help
```

The demo opens on the default position, which it builds from the engine's `pykrieg.layout` tables (`create_default_game()`), with lines of communication on. From a source checkout, `bash console/play.sh` installs both distributions and launches the demo.

### Console Commands

| Command | Aliases | Description |
|---------|----------|-------------|
| `move 5,10 6,10` | `m 5,10 6,10` | Move a unit from position A to B |
| `attack 5,12` | `a 5,12` | Attack a target position |
| `pass` | `p` | Skip attack phase |
| `end` | `e` | End turn |
| `phase battle` | `ph b` | Switch to battle phase |
| `phase movement` | `ph m` | Switch to movement phase |
| `save [file.kfen]` | `s [file.kfen]` | Save game as KFEN with its history (default: `pykrieg_save.kfen`); a name ending in `.fen` saves the position only |
| `load [file.kfen]` | `l [file.kfen]` | Load game from a KFEN or FEN file |
| `help` | `h`, `?` | Show available commands |
| `mode curses/compat` | - | Switch display mode |
| `undo [count]` | `u [count]` | Undo last action(s) |
| `redo [count]` | `r [count]` | Redo last undone action(s) |
| `set_undo_limit <n>` | - | Set max undo history (0 = unlimited) |
| `quit` | `q` | Exit to game |

### Undo/Redo System

The console interface includes a full undo/redo system that allows you to:

- **Undo mistakes during gameplay**: moves, attacks, passes, phase switches and the end of a turn are all recorded
- **Redo actions if you change your mind**
- **Set a maximum history limit**
- **Undo/redo across turn boundaries**

#### Usage Examples

```bash
# Undo last action
undo

# Undo last 5 actions
undo 5

# Redo last undone action
redo

# Redo last 3 actions
redo 3

# Set maximum history to 50 actions
set_undo_limit 50

# Set unlimited history
set_undo_limit 0
```

#### Important Notes

- **History Kept in KFEN**: A game saved with `save` is a KFEN file that holds the whole history. After `load` you can still undo moves made before the save. A file saved with a name ending in `.fen` holds the position only: loading it starts with nothing to undo.
- **Network Recalculation**: After undo/redo operations, the network system automatically recalculates coverage for both players.
- **Turn Boundaries**: You can undo past turn boundaries to return to a previous turn, including restoring all turn state (phase, moves made, attacks made, etc.). A unit captured or destroyed comes back as the same piece, and keeps its "moved this turn" or "retreated this turn" mark.
- **Redo Stack Cleared**: Making any new action after undoing clears the redo stack.
- **Refusals tell you the reason and the way out**: `move` while a dislodged unit still has to retreat answers with the rule and the hint `move the dislodged unit first`; `attack` in the movement phase answers `use 'phase battle' to switch`.

### Console Features

- **Automatic Terminal Detection**: Auto-detects Unicode and color support
- **Two Display Modes**:
  - Curses mode: Unicode symbols with ANSI colors (modern terminals)
  - Compatibility mode: ASCII characters (older terminals)
- **Mouse Support**: Click-to-coordinate entry (requires `prompt_toolkit`)
- **Command Buffering**: Queue multiple commands before execution
- **Copy/Paste Support**: Multi-line and semicolon-separated commands

### Console API

The demo's own package is `pykrieg_console`; the examples below assume `pip install pykrieg-console`.

#### BoardDisplay

```python
from pykrieg_console import BoardDisplay, DisplayMode
from pykrieg import Board

board = Board()
board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')

# Compatibility mode renders the board to an ASCII string
display = BoardDisplay(DisplayMode.COMPATIBILITY)
output = display.render(board)
print(output)

# Curses mode draws into a terminal window instead, and render returns None
display = BoardDisplay(DisplayMode.CURSES)
print(display.render(board))  # None
```

#### CommandBuffer

```python
from pykrieg_console import CommandBuffer

buffer = CommandBuffer()

# Add commands
buffer.add_command("move 5,10 6,10")
buffer.add_command("end")

# Get queued commands
commands = buffer.get_commands()  # Returns newline-separated string

# Remove last command
buffer.remove_last()

# Clear buffer
buffer.clear()
```

#### CommandParser

```python
from pykrieg_console import parse_command, validate_command

# Parse command string
command = parse_command("move 5,10 6,10")

# Validate command
from pykrieg import Board
board = Board()
is_valid, error = validate_command(board, command)
```

**Note**: `get_help_text()` is available for programmatic access but is an internal function:
```python
from pykrieg_console.parser import get_help_text
help_text = get_help_text()
```

---

## Additional Resources

- **[Read the Docs](https://pykrieg.readthedocs.io/)** - Comprehensive API reference
- **[KFEN Specification](KFEN-SPECIFICATION.md)** - Game format specification
- **[Contributing Guidelines](CONTRIBUTING.md)** - How to contribute to the project
