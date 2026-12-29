# Pykrieg

A Pythonic wargame engine for Guy Debord's *Le Jeu de la Guerre* (A Game of War).

    pip install pykrieg

[![PyPI Version](https://img.shields.io/pypi/v/pykrieg?style=for-the-badge&logo=pypi&logoColor=white)](https://pypi.org/project/pykrieg/)
[![Documentation Status](https://readthedocs.org/projects/pykrieg/badge/?version=latest)](https://pykrieg.readthedocs.io/)
[![License](https://img.shields.io/badge/License-GPL%20v3-blue?style=for-the-badge)](LICENSE)

Status: shipped · v0.3.0 on PyPI; 0.4.0 in development — the console demo split landed, the engine API overhaul underway.

## CI/CD

<!-- Put the exact commands to CI/CD the repo here. -->

    python -m pytest tests/ -p no:cacheprovider
    ruff check .
    python -m mypy src/

## About

Pykrieg is a Python library that implements the complex rules of Guy Debord's strategic tabletop game, providing a clean, extensible API for developers to build custom interfaces, AI opponents, and analysis tools. The project is inspired by the successful **python-chess** library and follows similar design principles.

## Installation

The engine is a pure library — the role [python-chess](https://python-chess.readthedocs.io/) plays for chess. Frontends import it; it carries no user interface of its own.

```bash
pip install pykrieg
```

The terminal demo is a separate distribution, a frontend like any other:

```bash
pip install pykrieg-console
```

## Features

- **Complete Game Engine**: Full implementation of Debord's strategic game rules, pinned by a conformance suite
- **Rule Options**: Every point the rules leave open, or that can be read two ways, is a named option with a default
- **Undo and Redo**: Moves, attacks, passes, phase switches and turn ends can be taken back and replayed
- **Format Support**: KFEN format for saving and sharing games with their whole history, plain FEN for a position
- **Console Demo**: A separate distribution (`pykrieg-console`) with interactive terminal play, mouse support and undo/redo
- **Protocol Support**: UCI-like protocol for engine-frontend communication (v0.3.0)

## Quick Start

### Console Demo (Casual Players)

Install the demo — it depends on the engine — and launch it:

```bash
pip install pykrieg-console
python -m pykrieg_console
```

On Windows, mouse support rides `windows-curses`, which the console
distribution declares for itself — nothing extra to install.

From a source checkout, `bash console/play.sh` installs both distributions and launches the demo.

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

From a source checkout, with both distributions installed:

```bash
pip install -e ".[dev]" -e ./console ruff mypy

# The gate, one verb: engine tests with doctests, the console suite, ruff,
# mypy, the wheel audit (no console in the engine, no engine in the console),
# the project map and the self-play smoke
make check

# Random self-play under every rule option, with an undo/redo and a save/load check on every turn
python scripts/random_selfplay.py

# The docstring conventions and the generated project map, for both packages
python scripts/projectmap.py --check
```

## Credits

Pykrieg is built by Corey Dunaway (corey@dunaway.io) — an engine for
Guy Debord's *Le Jeu de la Guerre*. The fleet conventions live in the
[standards repo](https://github.com/leftcoastgames/standards).

Third-party assets keep their own license (documented in LICENSE.ASSETS).

AI tooling: [GLM](https://z.ai) by z-ai: code and tooling assistance throughout.

Special thanks to Guy Debord: Le Jeu de la Guerre (1977), the game pykrieg re-creates as a field of maneuver.

## Licenses

All code is GPL-3.0-or-later.  All creative work made by LCG is CC-BY-SA-4.0.
