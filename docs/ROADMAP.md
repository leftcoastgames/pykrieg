# Pykrieg Roadmap

`main` is the trunk (AGENTS.md §9). 0.4.0 shipped (the three phases below,
the `v0.4.0` release under #5); 0.4.1 and 0.4.2 followed as patches. 0.4.2
(the search primitives, the console on the intended surface, the internals
private) is in flight on the `0.4.2` branch under #38, gate green, PR held.
The ladder to 0.5.0 is sequenced at the bottom of this file and filed as
epics #52, #54, #53 and #55.

## Now

- [x] close the 0.4.0 series — phase 2 (the console demo split) + phase 3 (the engine API) (#2)
- [x] ship 0.4.0: the tag, the GitHub Release, `pykrieg` and `pykrieg-console` on PyPI (#5)
- [x] ship 0.4.1: the KFEN round trip (#30)
- [x] land 0.4.2: the search primitives, the console migration, the
  privatization wave (#38, PR #56, rebase-merged at `4ee9f49`)
- [x] cut `v0.4.2`: the tag, the GitHub Release with all four artifacts,
  both PyPI publishes (release run 52642970132); the install smoke ran
  from PyPI and the shipped wheel answers the pinned start key

## Next

- 0.4.3 — the review backlog (#52): the LOC extraction (#34), the shim
  migration (#41), the typed accessors (#33), the protocol coverage (#35)
- 0.4.4 — the hot path (#54): the benchmark harness (#40), the incremental
  position key (#42), move generation to target (#44) — an order of
  magnitude, measured

## Later

- 0.4.5 — UCI parity and the engine SDK (#53): async go (#46), the engine
  client (#43), the first opponents (#45), the SPRT harness (#49), the
  perft oracle (#39)
- 0.5.0 — the engine and the ML experiment platform (#55): the encoding
  design (#47), self-play data at scale (#48), the search engine (#50),
  the robustness bar (#51), the clean break (#32)



| Phase | Scope | Status |
| --- | --- | --- |
| 1 — Rules overhaul | The engine agrees with Debord's rules; five named rule options; a 39-row rules matrix, one test per row; undo/redo and KFEN made whole | **done** |
| — Comment conventions (sub-phase) | One house docstring style for `src/`, enforced by a linter that generates the tracked project map | **done** |
| 2 — Separate the console demo | `pykrieg` becomes a pure engine package; the console demo moves to its own distribution | **done** |
| 3 — Engine API to python-chess level | The API surface, documentation and packaging of an engine other frontends build on | **done** |

## The goal of 0.4.0

`pykrieg` is an engine that other frontends build on — the role
[python-chess](https://python-chess.readthedocs.io/) plays for chess. 0.3.0
could play the game, but its API still carries the shape of the console it
grew out of: dict-shaped pieces, four-integer moves, a `Fen` class of static
methods, ten `KFEN*` dataclasses in the top-level namespace, and the console
demo living inside the package. 0.4.0 is a clean break with that shape.

The bar is python-chess itself: Python 3.11+, GPL-3, zero dependencies,
complete mypy typings, and a curated public surface in which every name is
documented and every docstring example runs. Phase 3 translates that bar into
a module-by-module specification for Debord's game.

Non-goals for 0.4.0: AI strength (that is 0.5), bitboard-level performance,
and graphical frontends.

## Phase 1 — Rules overhaul (done)

The engine now agrees with the rules. Every rule the matrix marks as deviating
is corrected, every rule the sources read two ways became a named option with
a default, and one test per row pins the whole matrix:

- The five options live in `pykrieg.RuleSet` — `adjacency_relay_propagation`,
  `adjacency_through_relays`, `fortress_cavalry_breaks_charge`,
  `relay_may_enter_enemy_arsenal`, `dislodged_offline_unit_destroyed` — are
  carried inside KFEN saves, and each cites its printed sources in
  `pykrieg.ruleset` and in `docs/rules.md`, section 9.
- `tests/test_conformance.py` holds one named test per row of the matrix
  below; `RULES_MATRIX_ROWS` and its meta-test keep the matrix and the tests
  in sync.
- `scripts/random_selfplay.py` plays seeded games under every combination of
  options, checking the engine's invariants, an undo/redo round-trip after
  every action and a KFEN round-trip after every turn.
- Undo covers phase switches, passes and whole turns and restores positions
  and unit identity; KFEN carries the history, the rule options, dislodged
  marks and a retreat still owed; plain FEN refuses a position it cannot
  express.

### The rules matrix

Thirty-nine rows. Rows marked ◇ are the ambiguous ones, exercised under both
readings of their option; every other row is pinned against the rule text.
Which rows the engine previously got wrong is recorded in the dev_log's
0.4.0 entries.

Terrain — `TestTerrain`

| Row | The rule | Test |
| --- | --- | --- |
| mountain_blocks_fire | Mountains block fire: nothing fires into or out of a mountain, for attack and defence alike | `test_mountain_blocks_fire` |
| mountain_blocks_loc | Mountains stop lines of communication | `test_mountain_blocks_loc` |
| pass_bonus | A unit defending on a mountain pass gets the pass bonus; cavalry does not | `test_pass_bonus` |
| fort_bonus | A unit defending in a fortress gets the fortress bonus; cavalry does not | `test_fort_bonus` |
| target_only_bonus | Only the target square's terrain counts; supporting units' squares give nothing | `test_target_only_bonus` |
| fixed_board | The classic board: mountain 11N, passes 10F and 16O, fortresses 15L and 23O, four arsenals, seventeen units a side; the shipped save loads | `test_fixed_board` |

Lines of communication — `TestNetwork`

| Row | The rule | Test |
| --- | --- | --- |
| offline_cannot_move | A unit out of communication cannot move | `test_offline_cannot_move` |
| offline_cannot_attack | A unit out of communication cannot attack | `test_offline_cannot_attack` |
| offline_zero_defence | An offline unit has no defence of its own | `test_offline_zero_defence` |
| offline_gets_support | An offline unit still gets defensive support from friendly units in communication | `test_offline_gets_support` |
| adjacency_transitive | Communication runs along adjacency, from unit to unit, through the whole army | `test_adjacency_transitive` |
| enemy_cuts_line | Enemy units cut a line of communication | `test_enemy_cuts_line` |
| relay_on_line | A relay on a line of communication extends it | `test_relay_on_line` |
| relay_moves_offline | A relay may still move while offline | `test_relay_moves_offline` |
| relay_no_redirect_offline | An offline relay passes communication on to nothing | `test_relay_no_redirect_offline` |
| adjacency_relay_rule ◇ | Whether a relay woken by adjacency spreads lines of communication of its own (`adjacency_relay_propagation`, off) | `test_adjacency_relay_rule` |

Combat — `TestCombat`

| Row | The rule | Test |
| --- | --- | --- |
| attack_le_fail | An attack needs more strength than the defence; equal or less fails | `test_attack_le_fail` |
| attack_plus_one_retreat | Winning by one dislodges: the defender must retreat | `test_attack_plus_one_retreat` |
| attack_plus_two_capture | Winning by two or more destroys the defender | `test_attack_plus_two_capture` |
| attack_sum | Every unit firing on the line adds its strength to the attack | `test_attack_sum` |
| defence_sum | Every friendly unit on the line adds its strength to the defence | `test_defence_sum` |
| ranges | Each unit type keeps its fire range; nothing outside it can be hit | `test_ranges` |
| charge_stack | Up to four cavalry in line charge together and add their charge bonus | `test_charge_stack` |
| charge_not_pass_or_fort_target | A charge does not strike a target on a pass or in a fortress | `test_charge_not_pass_or_fort_target` |
| cavalry_in_fort_no_charge | Cavalry in a fortress does not join the charge | `test_cavalry_in_fort_no_charge` |
| charge_broken_by_fort ◇ | Whether cavalry in a fortress breaks the charge of the column behind it (`fortress_cavalry_breaks_charge`, on) | `test_charge_broken_by_fort` |
| cavalry_in_pass_charges | Cavalry on a mountain pass may charge | `test_cavalry_in_pass_charges` |
| one_attack | The battle phase allows one attack | `test_one_attack` |
| target_must_be_enemy_in_range | Only an enemy unit within range may be named as the target | `test_target_must_be_enemy_in_range` |
| arsenal_is_attack | Entering an enemy arsenal is the turn's attack | `test_arsenal_is_attack` |
| only_fighters_take_arsenal ◇ | A relay may enter an enemy arsenal without taking it; a fighting unit takes it (`relay_may_enter_enemy_arsenal`, on) | `test_only_fighters_take_arsenal` |
| retreat_first_move | A dislodged unit retreats before anything else; the retreat is its move | `test_retreat_first_move` |
| retreat_no_attack | A unit that retreated this turn cannot attack in the same turn | `test_retreat_no_attack` |
| no_retreat_square | A dislodged unit with nowhere to retreat is destroyed | `test_no_retreat_square` |

Victory — `TestVictory`

| Row | The rule | Test |
| --- | --- | --- |
| win_two_arsenals | Taking both enemy arsenals wins, judged after every action | `test_win_two_arsenals` |

Turns — `TestTurn`

| Row | The rule | Test |
| --- | --- | --- |
| movement_rates | Each unit type keeps its movement allowance | `test_movement_rates` |
| five_units | Up to five units may move in the movement phase | `test_five_units` |
| no_double_move | The same unit does not move twice in one turn | `test_no_double_move` |
| two_phases | A turn is a movement phase then a battle phase; out-of-order actions raise `IllegalActionError` | `test_two_phases` |

The two options without a row of their own — `adjacency_through_relays` and
`dislodged_offline_unit_destroyed` — are exercised under both readings in
`TestRuleOptions`.

Acceptance: the full suite, the doctests and the self-play gate pass on
Python 3.11–3.15 (`.github/workflows/gates.yml`).

## Comment conventions and the project map (sub-phase)

Docstrings follow one house convention, ported from the style the newer repos
use and enforced by `scripts/projectmap.py` — an ast-based linter that also
generates `memory-bank/projectMap.md`, the module map agents and reviewers
read first. The map is tracked in git, and the gate fails when it is stale.

- Module docstrings are exactly three lines: what the module is, what it does,
  who uses it and what it deliberately does not do.
- Every function, method and class (dunders excepted) carries a one-line
  summary on the opening quotes of its docstring; details may follow.

Status: **done** — the linter runs in the gate (`gates.yml`), all of
`src/pykrieg` is compliant, and the map is tracked.

## Phase 2 — Separate the console demo from the engine

The engine distribution must not carry a terminal UI. `pip install pykrieg`
installs an engine; the demo is a frontend like any other, with its own
package and release cadence — the arrangement python-chess keeps (library
only; terminal UIs are separate projects).

Target layout, chosen over an `examples/` folder or a `[console]` extra so
the demo can move at its own pace:

    pykrieg/                     repository
    ├── src/pykrieg/             the engine — a pure library, no UI
    ├── console/
    │   ├── pyproject.toml       distribution "pykrieg-console", depends on pykrieg
    │   ├── src/pykrieg_console/ run with `python -m pykrieg_console`
    │   └── tests/
    ├── tests/                   engine tests
    ├── scripts/                 engine tooling (conformance, self-play)
    └── docs/

Moves to the console package: `src/pykrieg/console/**` (game, display,
curses_input, terminal, mouse_handler, parser, input_buffer, `__main__`), the
shipped `default_starting_position.kfen` (or regenerated from
`pykrieg.layout.create_default_game()` at startup), the `windows-curses`
dependency, `play.sh`, and the console test modules (`test_console*.py`,
`test_display.py`, `test_input_buffer.py`, `test_mouse_handler.py`,
`test_network/test_console_relay_chaining.py`).

Stays in the engine: `pykrieg.layout` (the classic terrain and default
deployment are engine data), `pykrieg.protocol`, and — added in phase 3 — a
plain-text `Board.__str__`, so any frontend can render a position without
the demo.

Fixed while moving: the console must not write its debug log into the
installed package directory (the reason a 630 KB `src/pykrieg_debug.log`
ended up tracked in git); logs go to the system cache directory and only
when asked for.

Acceptance:

- `pip install pykrieg` contains no `pykrieg.console`; CI checks the wheel's
  file list.
- `pip install pykrieg-console` gives a working `python -m pykrieg_console`;
  the console test suite runs inside its own package.
- `ci.yml` gains a demo job: install both packages, run the console tests.
- README, docs/usage.md and `play.sh` describe the new install.

Status: **done** (2026-12-20, on the `0.4.0` branch; dev_log entry of the same
date). How it landed, where the text above left a choice or fell short:

- The opening position is **regenerated** from
  `pykrieg.layout.create_default_game()` at startup — the shipped
  `default_starting_position.kfen` is gone. It had drifted from the tables
  once already (three terrain squares), and a byte-comparison showed the two
  described the same position; one source of truth wins. The `fixed_board`
  row of the conformance suite now proves the default game round-trips
  through KFEN instead of reading a file.
- `tests/test_terrain_display.py` moved with the demo too (it imports the
  renderer); the list above had missed it.
- `play.sh` moved to `console/play.sh` and installs both distributions from
  the checkout on first run; its `--rich` flag used to pass `--mode=rich`,
  which the game ignored.
- The gate grew with the split: `make check` runs the console suite,
  `scripts/check_packaging.py` (builds both wheels and audits their file
  lists — the engine wheel's absence of `pykrieg.console` is now a check, not
  a hope) and the map audit over both packages. `ci.yml` gained the demo job.
- Not done here, for the owner: the console distribution has no PyPI project
  or trusted publisher yet, so `release.yml` still publishes the engine
  only. Publishing `pykrieg-console` is a release-time decision.

## Phase 3 — Engine API to python-chess level

The API becomes the thing a frontend author meets first: value types instead
of tuples and dicts, one obvious way to do each thing, everything documented,
nothing deprecated left behind. Where python-chess has an idiom, pykrieg
adopts it; where Debord's game has no chess analogue — the two phases of a
turn, the movement limits, the retreats — the phase 1 model is promoted to
first-class API.

### 3.1 Value types

- `Square`: one canonical square type, with `square_name()`, `parse_square()`
  and distance helpers. Every API accepts a `Square`, a `(row, col)` tuple or
  a spreadsheet string (`IntoSquare`), the way python-chess accepts
  `IntoSquareSet`.
- `Move(from, to)`: immutable, hashable, comparable; `move.notation()` and
  `Move.parse_notation("11F 11G")`, mirroring `Move.uci()` /
  `Move.from_uci()`.
- Units: the `Unit` classes keep their names; add `Unit.symbol()` and
  `Unit.from_symbol()` matching the FEN letters; `unit_type` and `owner`
  everywhere, no dict-shaped pieces.
- Every value type is immutable, hashable, comparable, with a useful `repr`.

### 3.2 Board

- `board.legal_moves` / `board.pseudo_legal_moves`: iterable, `len()`, `in` —
  legality includes the turn's limits, the phase and the lines of
  communication.
- `board.is_legal(move)`, `board.is_pseudo_legal(move)`; the `*_rejection()`
  API from phase 1 stays, for the "why not".
- `board.push(move)` / `board.pop()` / `board.peek()` / `board.move_stack`:
  push plays the move in the movement phase or the attack in the battle
  phase, whichever the board expects.
- `board.outcome()` → `Outcome(termination, winner)` with a `Termination`
  enum (arsenals captured, network collapse, annihilation);
  `board.is_game_over()`, `board.result()`, and the predicates beside it.
- `board.status()` → `Status` flags for position validity (a unit on a
  mountain, an arsenal without owner, an inconsistent retreat) instead of
  raising; exceptions remain for illegal actions.
- `board.copy()`, `board.mirror()` (swap North and South),
  `board.transform()`.
- Unit access: `board.unit_at(square)`, `board.place_unit()`,
  `board.remove_unit()`, `board.unit_map()`.
- The turn model first-class: `board.turn`, `board.phase`,
  `board.moves_left`, `board.attacks_left`, `board.pending_retreats`,
  `board.turn_number`.
- `print(board)` renders plain text from the core; rich terminal rendering
  belongs to frontends.

### 3.3 Formats

- `board.fen()` / `board.set_fen()` / `Board.from_fen()`;
  `board.kfen()` / `board.set_kfen()` / `Board.from_kfen()`, beside the
  module functions.
- `pykrieg.game`: a game-record API (`Game`, `read_game`, `write_game`,
  headers, mainline) over the KFEN document, python-chess `chess.pgn` style.
- The ten `KFEN*` dataclasses leave the top-level namespace; plain FEN keeps
  refusing what it cannot express.

### 3.4 Protocol

- `pykrieg.protocol` stays in the core — it is engine surface — with typed
  command and response objects instead of string plumbing, matching
  `docs/protocol-specification.md` one to one.
- Stretch: a client helper, python-chess `chess.engine` style, so a frontend
  can drive a pykrieg engine subprocess.

### 3.5 Clean break

- Removed: `get_piece()`/`set_piece()`, dict-shaped pieces, the `Fen` static
  class (module functions and board methods remain), and anything else
  marked deprecated.
- `__all__` curated to the engine vocabulary; internals and the KFEN
  dataclasses go.

### 3.6 Documentation

- Read the Docs builds install the package; `docs/api.rst` is generated from
  the curated `__all__`, module by module.
- Every public name documented; every docstring example is a doctest, and
  they all run in CI (already enforced).
- docs/usage.md rewritten as the python-chess-style tour of the API; README links
  it; `docs/index.rst` regenerated (it still advertises 0.3.0).

### 3.7 Packaging and quality

- Zero runtime dependencies, `py.typed`, mypy strict, ruff clean,
  Python 3.11–3.15.
- Engine test coverage at 90% lines or better (measured after phase 2 splits
  the console out).
- The dev_log records every removal under 0.4.0.

Acceptance for phase 3: a frontend author can build a working client against
the documented API and protocol alone; `help(pykrieg)` reads like
python-chess; no deprecated name remains; every gate is green.

## After 0.4.0 (scheduled: the ladder)

The unscheduled list grew into the ladder to 0.5.0, sequenced and filed:

- Engines: random, then heuristic, then search — #45 and #50, decided by
  the SPRT harness (#49), exposed through the protocol so every frontend
  gets an opponent for free (#43).
- Performance: the hot path, benchmarked the python-chess way (#40) —
  0.4.4's order of magnitude (#42, #44).
- Ecosystem: a second frontend built against the documented API remains
  the standing proof the engine contract holds; unscheduled still.

## The ladder to 0.5.0

Sequenced patches, each an epic with sub-issues. The bar for 0.5.0: a
usable engine to play against, robust enough to power a research-grade ML
experiment deriving the best engine we can — fast and bulletproof.

| Patch | Epic | Scope | The exit |
| --- | --- | --- | --- |
| 0.4.3 | #52 | the review backlog: the LOC extraction (#34), the shim migration (#41), the typed accessors (#33), the protocol coverage (#35) | board.py materially smaller; the suite warning-free; the hot path a one-module job |
| 0.4.4 | #54 | the benchmark harness (#40), the incremental position key (#42), movegen and LOC to target (#44) | an order of magnitude: movegen <= 2 ms developed, cached ops <= 50 us, self-play >= 400 actions/s |
| 0.4.5 | #53 | UCI parity (#46), the engine client (#43), the first opponents (#45), the SPRT harness (#49), the perft oracle (#39) | a frontend drives a pykrieg engine from Python alone; changes decided by SPRT; movegen pinned by oracle counts |
| 0.5.0 | #55 | the encoding design (#47), self-play data at scale (#48), the search engine (#50), the robustness bar (#51), the clean break (#32) | the SPRT-decided engine; reproducible training runs; the suite shim-free |

The measured baseline (0.4.2, one machine, indicative — the benchmark
harness (#40) is what makes these claims checkable):

| Operation | Measured |
| --- | --- |
| zobrist_hash (full fold) | 376 us |
| cached legal-move len/iterate/in | 425-540 us |
| push + pop | 576 us |
| copy / copy(stack=False) | 72 / 101 us |
| fen | 1.58 ms |
| fresh movegen | 5 ms start, 38.6 ms developed |
| depth-2 search loop | ~3,990 leaves/s |
| random self-play | ~39 actions/s |
| is_game_over / outcome | 0.7 / 5.9 us |

The research the ladder stands on (2026-12-29): python-chess's scope is
the API bar (core, pgn, the chess.engine client, polyglot books, the
tablebase probes; a fuzz directory and perft-pinned counts are the testing
bar — plain unittest, the discipline not the framework). Stockfish-class
engines need what the protocol lacks (async go, time controls, ponder,
rich info) plus fast make/unmake, an incremental key and repetition
detection from the library — 0.4.2 delivered the ground for the latter
three. fishtest decides patches by SPRT with paired games and recorded
bounds (0/5, alpha = beta = 0.05).

## How we work

- Feature branches land on `main` through PRs (AGENTS.md §9); release tags
  are cut on `main` by `standards/tools/release.sh`.
- `.github/workflows/ci.yml` is the definition of done: `make check` (the
  suite with doctests, ruff, mypy, the packaging/map/api-docs audits, the
  markdown a11y rules and a self-play smoke) on Python 3.11–3.15, plus the
  demo job that installs both distributions the way a user does.
- Python versions: exactly those still receiving security fixes — the policy
  and the update checklist live in CONTRIBUTING.md.
- The dev_log is updated with every change (the changelog retired 2026-12-18;
  its text lives in docs/archive/changelog.md).
- A phase is done when its acceptance criteria hold and its section here says
  so, with the commit that closed it.