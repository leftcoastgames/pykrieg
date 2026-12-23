# dev_log.md — pykrieg

Append-only. Dated entries: what changed and why — evidence, not law.

## 2026-12-23 — phase 3.1: the value types land (3-value-types)

- `pykrieg.squares` is new: `Square` (the canonical square index,
  row-major over the 500-square board) with `square_name`, `parse_square`,
  `square_row`/`square_col`, Chebyshev `square_distance`, `square_mirror`
  and `SQUARES`; `IntoSquare` names what board APIs accept — a Square, a
  (row, col) tuple or a spreadsheet name — and `coerce_square` is the one
  coercion path.
- `pykrieg.moves` is new: `Move`, a frozen, hashable, totally ordered
  dataclass of from-square and to-square that accepts any IntoSquare form
  and refuses the null move. `notation()` renders '11F 11G' where the
  protocol writes '11F11G'; `parse_notation` reads both.
- Units gain `symbol()`/`from_symbol()` — the FEN letters, case carrying
  the owner — and become truly immutable: `__slots__`, every assignment
  raises. The repr turns eval-shape (`Infantry('NORTH')`, was
  `INFANTRY(NORTH)`); the doctests that printed the old shape (movement
  ×5, board ×1) updated with it, as did `test_stats_immutability`, which
  had asserted the instance-shadowing behavior the immutability law retires.
- Exports: `Square`, `SQUARES`, `IntoSquare`, `square`, `square_name`,
  `parse_square`, `square_row`, `square_col`, `square_distance`,
  `square_mirror`, `coerce_square`, `Move` join the curated `__all__`;
  the map lists 33 modules. Engine line coverage holds at 91%.

## 2026-12-20 — phase 2: the console demo leaves the engine

- `src/pykrieg/console/**` is now `console/src/pykrieg_console/**`, its own
  distribution `pykrieg-console` (depends on `pykrieg>=0.4.0,<0.5`;
  `windows-curses` only on win32; runs as `python -m pykrieg_console` or the
  `pykrieg-console` script). The engine wheel carries no console:
  `scripts/check_packaging.py` builds both wheels and audits their file
  lists inside the gate.
- The console tests moved with it into `console/tests/` and import
  `pykrieg_console`; the suite runs inside its package (`cd console &&
  python -m pytest`) as part of `make check`. 245 tests, 6 of them new.
- The opening position is regenerated from `pykrieg.layout.create_default_game()`
  at startup and the shipped `default_starting_position.kfen` is removed. The
  file had drifted from the tables once already (three terrain squares); a
  comparison showed the two described the same position. `test_fixed_board`
  now round-trips the default game through KFEN instead of reading a file.
- The debug log is opt-in (`--debug`) and goes to the system cache directory
  (`pykrieg_console/debug_log.py`): XDG cache on Linux, `~/Library/Caches`
  on macOS, `%LOCALAPPDATA%` on Windows. The demo no longer writes
  `pykrieg_debug.log` into its install tree — the reason a 630 KB log ended
  up tracked in git.
- `play.sh` → `console/play.sh`: installs both distributions from the
  checkout on first run; `--rich` now passes `--mode=curses` (it passed
  `--mode=rich`, which the game ignored); `--debug` added.
- `scripts/projectmap.py` scans both packages (`--root` takes several roots);
  the map lists 31 modules. Engine line coverage after the split: 91%.
- `ci.yml`: the check job installs both distributions; a new demo job
  installs the console as a wheel, runs both entry points and its suite.
- Engine `pyproject.toml`: the `[console]` extra and the `pykrieg.console`
  package data are gone; `build` joins the dev extra; ruff treats both
  packages as first-party; mypy runs over `console/src/` too.
- Docs: README, docs/usage.md, docs/instructions.md, CONTRIBUTING.md and the
  ROADMAP (phase 2 done, with how it landed). Left for the owner: the
  `pykrieg-console` PyPI project and trusted publisher do not exist yet, so
  `release.yml` still publishes the engine only.

## 2026-12-15 — the standards adoption

- Adopted the LCG standards: `AGENTS.md`/`.clinerules` symlinks, the
  `docs/` memory set (projectMap → generated `PROJECT_MAP.md`), CI
  consolidation (`test`+`gates`+`publish`+`testpypi`+`release` → one
  `ci.yml` gate + one `release.yml`), and the identity sweep
  (`Corey Dunaway <corey@dunaway.io>`, `leftcoastgames` URLs).
- Supersession: the old `test.yml`'s `continue-on-error` lint/mypy steps
  are gone — the gate is hard, per the universal law.
