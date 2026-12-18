# Pykrieg

[![PyPI Version](https://img.shields.io/pypi/v/pykrieg?style=for-the-badge&logo=pypi&logoColor=white)](https://pypi.org/project/pykrieg/)
[![Documentation](https://img.shields.io/badge/docs-RTD-blue?style=for-the-badge&logo=readthedocs&logoColor=white)](https://pykrieg.readthedocs.io/)
[![License](https://img.shields.io/badge/License-GPL%20v3-blue?style=for-the-badge)](LICENSE)

A Pythonic wargame engine for Guy Debord's *Le Jeu de la Guerre* (A Game of War).

## About

Pykrieg is a Python library that implements the complex rules of Guy Debord's strategic tabletop game, providing a clean, extensible API for developers to build custom interfaces, AI opponents, and analysis tools. The project is inspired by the successful **python-chess** library and follows similar design principles.

## Installation

```bash
pip install pykrieg
```

For console interface with mouse support:

```bash
pip install pykrieg[console]
```

## Features

- **Complete Game Engine**: Full implementation of Debord's strategic game rules, pinned by a conformance suite
- **Rule Options**: Every point the rules leave open, or that can be read two ways, is a named option with a default
- **Undo and Redo**: Moves, attacks, passes, phase switches and turn ends can be taken back and replayed
- **Format Support**: KFEN format for saving and sharing games with their whole history, plain FEN for a position
- **Console Interface**: Interactive terminal-based gameplay
- **Protocol Support**: UCI-like protocol for engine-frontend communication (v0.3.0)

## Quick Start

### Console Interface (Casual Players)

Launch the interactive console game:

```bash
python -m pykrieg.console
```

Play using simple commands:
- `move 5,10 6,10` - Move a unit
- `attack 5,12` - Attack a target
- `pass` - Skip attack phase
- `end` - End turn
- `undo` - Take back the last action
- `help` - Show all commands

### Python API (Developers)

```python
from pykrieg import Board

# Create a board: rows 0-9 belong to North, rows 10-19 to South
board = Board()

# Add units
board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')
board.create_and_place_unit(8, 10, 'INFANTRY', 'NORTH')
board.create_and_place_unit(10, 10, 'INFANTRY', 'SOUTH')

# Move a unit: up to five moves per turn
board.make_turn_move(5, 10, 6, 10)

# Attack: the infantry two squares from the target adds its 4 attack
# against the defender's 6. An attack needs more than the defence.
board.switch_to_battle_phase()
result = board.make_turn_attack(10, 10)
print(result['attack_power'], result['defense_power'], result['outcome'].value)  # 4 6 FAIL

# End turn: South to move
board.end_turn()
print(board.turn)  # SOUTH
```

The full API is described in [docs/usage.md](docs/usage.md), the rules as the engine plays them in [docs/rules.md](docs/rules.md).

## Rule Options

Debord's rules leave a few points open, and pykrieg had read a few others its own way. Each one is a named option with a default, so a game states exactly which reading it is played under, and a saved game keeps the options:

```python
from pykrieg import Board, RuleSet

board = Board(ruleset=RuleSet(adjacency_relay_propagation=True))
board.set_rule("fortress_cavalry_breaks_charge", False)
```

The options, their defaults and the rule each rests on are listed in [docs/rules.md](docs/rules.md), Section 9.

## Testing

From a source checkout:

```bash
pip install -e .[dev] ruff mypy

# Unit tests, the rule conformance suite and the docstring examples
python -m pytest tests/ --doctest-modules src/pykrieg

# Random self-play under every rule option, with an undo/redo and a save/load check on every turn
python scripts/random_selfplay.py

# The docstring conventions and the generated project map
python scripts/projectmap.py --check

ruff check .
python -m mypy src/
```

## Donations

If you like the project and want to support future development, consider donating!

[![Donate with PayPal](https://img.shields.io/badge/PayPal-Donate-00457C?style=for-the-badge&logo=paypal&logoColor=white)](https://www.paypal.com/donate/?hosted_button_id=V444RPNWZTNXQ)

## Credits

Pykrieg is built by Corey Dunaway (corey@dunaway.io) — an engine for
Guy Debord's *Le Jeu de la Guerre*. The fleet conventions live in the
[standards repo](https://github.com/leftcoastgames/standards).

## License

This project is licensed under the GNU General Public License v3.0 - see [LICENSE](LICENSE) for details.

The GPL v3 license ensures that:
- The software remains free for all users
- Commercial use is permitted, including selling the software or offering it as a service
- Derivative works must be shared under the same license (copyleft)
- Users have the freedom to study, modify, and distribute the software
