# Pykrieg

A Pythonic wargame engine for Guy Debord's *Le Jeu de la Guerre* (A Game of War).

    pip install pykrieg

[![PyPI Version](https://img.shields.io/pypi/v/pykrieg?style=for-the-badge&logo=pypi&logoColor=white)](https://pypi.org/project/pykrieg/)
[![Documentation Status](https://readthedocs.org/projects/pykrieg/badge/?version=latest)](https://pykrieg.readthedocs.io/)
[![License](https://img.shields.io/badge/License-GPL%20v3-blue?style=for-the-badge)](LICENSE)

Status: Shipped

## CI/CD

    pip install -e ".[dev]" -e ./console ruff mypy
    make check

## Usage

Pykrieg is a python engine for playing Guy Debord's wargame, with pykrieg-console acting as a demo front end for the engine that runs in your terminal.

### Installation

The engine:

```bash
pip install pykrieg
pip install pykrieg-console # optional
```

### Console demo

Play using simple commands:
- `move 5,10 6,10` - Move a unit
- `attack 5,12` - Attack a target
- `pass` - Skip attack phase
- `end` - End turn
- `undo` - Take back the last action
- `help` - Show all commands

### Python API

```python
from pykrieg import create_default_game

game = create_default_game()

moves = list(game.legal_moves)    # every action the side to move may play now
game.push(moves[0])               # push plays it
print(game.peek() == moves[0])    # True
game.pop()                        # pop takes it back
```

The full tour lives in [docs/usage.md](docs/usage.md).

### Rule options

```python
from pykrieg import Board, RuleSet

board = Board(ruleset=RuleSet(adjacency_relay_propagation=True))
board.set_rule("fortress_cavalry_breaks_charge", False)
```

The options, their defaults and the rule each rests on are listed in
[docs/rules.md](docs/rules.md), Section 9.

## Credits

Third-party assets keep their own license (documented in LICENSE.ASSETS).

AI tooling: [GLM](https://z.ai) by z-ai: code and tooling assistance throughout.

Special thanks to Guy Debord: Le Jeu de la Guerre (1977).

## Licenses

All code is GPL-3.0-or-later.  All creative work made by LCG is CC-BY-SA-4.0.

