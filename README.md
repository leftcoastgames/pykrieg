# Pykrieg

A Pythonic wargame engine for Guy Debord's *Le Jeu de la Guerre* (A Game of War). Install: `pip install pykrieg`.

[![PyPI Version](https://img.shields.io/pypi/v/pykrieg?style=for-the-badge&logo=pypi&logoColor=white)](https://pypi.org/project/pykrieg/)
[![Documentation Status](https://readthedocs.org/projects/pykrieg/badge/?version=latest)](https://pykrieg.readthedocs.io/)
[![License](https://img.shields.io/badge/License-GPL%20v3-blue?style=for-the-badge)](LICENSE)

Status: shipped · PyPI 0.3.0, the Debord wargame engine

## CI/CD

<!-- Put the exact commands to CI/CD the repo here. -->

    python -m pytest tests/ -p no:cacheprovider
    ruff check .
    python -m mypy src/

## Usage

For the console interface with mouse support:

    pip install pykrieg[console]

Quick start: `python -m pykrieg.console`, then play using simple
commands: `move 5,10 6,10` (move a unit), `attack 5,12` (attack a
target), `pass` (skip the attack phase), `end` (end turn), `help` (all
commands).

Python API:

    from pykrieg import Board

    # Create a board
    board = Board()

    # Add units
    board.create_and_place_unit(5, 10, 'INFANTRY', 'NORTH')

    # Move a unit
    board.make_turn_move(5, 10, 6, 10)

    # Attack
    board.switch_to_battle_phase()
    result = board.make_turn_attack(1, 12)

    # End turn
    board.end_turn()

## Credits

Third-party assets keep their own license (documented in LICENSE.ASSETS).

AI tooling: [GLM](https://z.ai) by z-ai: code and tooling assistance throughout.

Special thanks to Guy Debord: Le Jeu de la Guerre (1977), the game pykrieg re-creates as a field of maneuver.

## Licenses

All code is GPL-3.0-or-later.  All creative work made by LCG is CC-BY-SA-4.0.
