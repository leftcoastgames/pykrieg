# dev_log.md — pykrieg

Append-only. Dated entries: what changed and why — evidence, not law.

## 2026-12-29 — the ship: v0.4.2 on PyPI, both distributions (#38)

- PR #56 (the search primitives, the console on the intended surface, the
  privatization wave) landed on `main` by rebase at `4ee9f49`; CI green on
  all nine checks (the 3.11-3.15 matrix, the demo, the flow gate,
  gitleaks, standards conformance).
- The gitleaks gate caught one finding on the first CI run:
  `tests/test_zobrist.py`'s pinned `START_KEY` constant — the
  start-position hash, a game constant, not a credential; the
  generic-api-key rule sees KEY followed by a long hex and trips. Inspected
  before anything else, no credential involved, so no revoke/rotate path:
  the `gitleaks:allow` comment was folded into the introducing commit and
  the branch force-pushed (`f7536f8` -> `bff4104`), after which the
  full-history scan passed. The local pre-commit hook had scanned
  per-commit clean — the full-history scan was what saw the bare line.
- `release.sh cut` tagged `v0.4.2` on `main`; release.yml ran green (run
  52642970132): the gate, then the GitHub Release with all four artifacts
  and both PyPI publishes.
- The install smoke ran from PyPI, not the checkout: a fresh venv installs
  `pykrieg==0.4.2` and `pykrieg-console==0.4.2`; the shipped wheel's start
  key answers `0x398d8f2baa605f10` — the pinned key, outliving the process
  that drew it — the orders render (`phase pass endturn`), 139 legal
  moves, and `python -m pykrieg_console` answers.
- pr.sh merge did the rebase-merge and the branch deletion but was cut off
  before the gitea mirror sync (the operator's 30-second tool cap); the
  mirror follows its pull cycle, as its dev_log notes have it.

## 2026-12-29 — the ladder to 0.5.0: researched, sequenced and filed

The research pass behind the 0.4.2 amendment, now written down and filed
as four epics with sub-issues.

- What the research said: python-chess's scope is the API bar (core, pgn,
  the chess.engine client, polyglot books, the tablebase probes; a fuzz
  directory and perft-pinned counts are the testing bar — plain unittest,
  the discipline not the framework). A Stockfish-class engine needs async
  go, time controls, ponder and rich info from the protocol (the 0.4.2
  entry's own deferral), plus fast make/unmake, an incremental key and
  repetition detection from the library. fishtest decides patches by SPRT
  with paired games and recorded bounds (0/5, alpha = beta = 0.05).
- What the benchmark said (0.4.2, this machine): fresh movegen 5 ms start
  and 38.6 ms developed, zobrist 376 us, cached ops 425-540 us, push+pop
  576 us, copy 72 us, fen 1.58 ms, depth-2 ~3,990 leaves/s, self-play ~39
  actions/s — 100-250x off python-chess. The baseline and the staged
  targets live in ROADMAP's ladder section; the harness (#40) makes them
  checkable.
- What got filed: #52 (0.4.3: #34, #41, #33, #35), #54 (0.4.4: #40, #42,
  #44), #53 (0.4.5: #46, #43, #45, #49, #39), #55 (0.5.0: #47, #48, #50,
  #51, and #32's removal). ROADMAP's Now/Next/Later carries the sequence;
  the deprecation line and the staged targets are rulings in decisions.md.

## 2026-12-29 — the 0.4.2 amendment: the console on the intended surface, the internals private

The research pass (python-chess's API scope, the UCI requirements of a
Stockfish-class engine, python-chess's test practices) set the bar; this
entry records what the amendment changed to meet it before the PR.

- **The console plays through the intended surface only.** Every legacy
  spelling left it: `tuple_to_spreadsheet` → `square_name`, `get_unit` →
  `unit_at`, `current_phase` → `phase`, `make_turn_move`/`make_turn_attack`
  → `rejection_for()` + `push(Move(...))` / `push(Move.attack())`, the
  move counters → `moves_left`/`attacks_left`, `get_units_must_retreat` →
  `pending_retreats`, `get_terrain` → `terrain_at` (new), and the console's
  reach into the LOC machinery (`calculate_network` after every action,
  `enable_networks` on load aside) is gone — the board recalculates the
  network lazily, as usage.md already promised. The save path no longer
  clears the undo history through the manager: the history belongs to the
  game, not the save. `victory_result`'s dict became `outcome()`. The
  `phase movement` command takes the switch back with `undo()` — the raw
  phase write (`current_phase = "M"`) is gone, and with it a latent
  inconsistency where the recorded phase change pointed at a state the
  board had left by hand.
- **The internals went private; the legacy verbs warn.** The rule the
  owner ruled: a spelling that was ever user-documented warns
  (`DeprecationWarning`, removal in 0.5.0 — issue #32's path); everything
  undocumented was underscored. Twenty-five shims now warn and delegate —
  the `make_turn_*` pair, the `get_unit*` family, the counters, the
  `validate_*` family, the coordinate converters. The underscored set is
  the retreat bookkeeping, the turn machinery, the LOC calculation (the
  board recalculates lazily; `enable_networks` stays public and taught),
  `check_victory`, the arsenal destruction mechanics, `get_terrain` (the
  square-based `terrain_at` is the canonical read). The raw state writes
  left the surface: `current_phase` and the `turn_number` setter are gone
  (KFEN reconstruction writes the private attributes within the package),
  as are the `undo_redo_manager`, `game_state` and `victory_result`
  properties.
- **`pending_retreats` lied.** The taught property read the pre-turn
  pending list, but the law (`phase_switch_rejection`) reads
  `_units_must_retreat` — after an `end_turn` carrying an owed retreat the
  property answered `[]` while the engine refused the phase switch. It
  reads `get_retreats_owed()` now — every retreat still owed, whichever
  list holds it — pinned by a test.
- `terrain_at(square)` joins the square-based accessors (`unit_at`,
  `remove_unit`, `unit_map`); usage.md's tour shows it. `pykrieg.__version__`
  had drifted — it said 0.4.0 through the 0.4.1 ship; a test now pins it to
  the installed distribution's metadata.
- The test suite still calls the warning shims at ~600 sites; migrating
  those call sites to the canonical spellings is a 0.4.3 chore, tracked
  with #32's removal. `random_selfplay.py` is migrated already. The gate
  is green with the warnings visible — they are the migration signal, not
  a failure.

## 2026-12-29 — the 0.4.2 branch: the search primitives hold (seven commits)

An engine-readiness pass against python-chess as the bar, run on `0.4.0`
before any of this: 1,061 tests green, the rules sound, but a
Stockfish-style search broke within milliseconds. Two reproducers and a
probe drove the surface the way a search would and found what follows;
each fix is one commit on `0.4.2`, each with tests that fail on the old
code.

- `pop()` after `push(Move.attack(...))` rewound three actions, not one:
  it stopped at the first *movement* record, and an attack records an
  `AttackAction`. Every recorded action now carries a sequence number
  beside its stack entry; `push()` remembers its own, `pop()` rewinds
  through everything above it and then it, and refuses with a clear
  `IndexError` when the record has already left through `undo()` or a
  capped history. KFEN reconstruction, which builds a history by hand,
  goes through the manager's `restore()` so a loaded game is stamped too.
- The history trimmer evicted by value. Undone actions stay in
  `action_history`, so a push/pop loop fills it with equal copies; at the
  first overflow of the cap the trimmer removed the *live* record of the
  move just played, and `pop()` raised at cycle 101. It now finds the
  expired entry by identity.
- The history was capped at 100 actions by default, and KFEN writes its
  turn history from that list: a 55-turn game saved with 20 of them, the
  opening gone from the file. The default is unlimited now (the cap stays
  for a caller that wants one; a document carries the cap it was written
  under and a loading board takes it up again). A test saves a long game
  and counts every turn.
- `legal_moves` was not a complete action set: a turn's pass, phase
  switch and turn end were board methods outside `legal_moves`, `push()`
  and `pop()`. In the battle phase with no target the generator was empty
  while the game went on. These three orders are `Move`s now,
  `Move.pass_attack()`, `Move.to_battle_phase()` and `Move.end_turn()`,
  listed after the moves, played by `push()`, taken back by `pop()`, read
  as words and rendered as the protocol's `pass`/`endturn`/`phase`.
  `phase_switch_rejection()` joins the refusals; `rejection_for(move)` is
  one door to all of them. A test drives a whole game through
  `legal_moves` and `push()` alone and unwinds it exactly with `pop()`.
  The protocol spec goes to 1.1 for the new `bestmove` tokens.
- No position identity. `pykrieg.zobrist_hash(board)` folds every
  rule-bearing field into a 64-bit key from a fixed table (the start
  key is pinned and read back from a fresh interpreter in a test), and
  `Board.is_repetition(count)` walks the undo history for a search that
  wants to see a shuffle. `Board` keeps its identity hash: it is mutable,
  and python-chess's board does the same.
- `len()`, iteration and membership each regenerated the whole list
  (about 5 ms apiece). The board keeps each list under the position's
  Zobrist key, so the common per-node pattern costs one generation plus
  three hashes (18 ms to 0.6 ms on the start position), and no mutator
  has to remember to clear anything: a test walks every kind of change
  and checks the cached list against a fresh generation after each.
- `copy()` was `copy.deepcopy`: 2 ms at the start, growing with the
  game. It clones the position's containers by hand now (units, moves
  and recorded actions shared as immutable), flat in the history at about
  0.1–0.25 ms, and `copy(stack=False)` leaves the history for a search
  that copies at a root.

Left for 0.5, by the roadmap's own division: hot-path move generation
and combat (the 5 ms is still 200× python-chess), the asynchronous `go`
and time controls in the protocol, inline KFEN in `position`, and the
GUI-side client. Numbers in this entry are from one sandboxed machine and
are indicative.

## 2026-12-29 — the KFEN round trip: the stored record survives (0.4.1, for #30)

- `Board.kfen()` never fed `set_kfen_metadata()`'s record to the
  serializer, and `created_date` regenerated on every save — the live
  repro from the audit. Root cause: `build_kfen_document` stamped fresh
  `KFENMetadata()` (both dates default to now) whenever no metadata was
  passed, and the load path (`from_kfen` ->
  `reconstruct_board_from_history`) never restored the record onto the
  board.
- The fix sits at the choke point: `build_kfen_document` now resolves
  metadata from the board's stored record when none is passed — identity
  fields carried, `created_date` born at the first save and persisted
  back onto the board, `save_date` always fresh. `reconstruct_board_from_history`
  restores the identity fields on load (`save_date` excluded: it
  describes saves, not the game). `transform()` stops nulling the
  record: game identity survives the remap. `Board.kfen()` itself needed
  no change.
- The console's workaround had the same hole — its hand-built metadata
  dropped `created_date`, so demo saves regenerated it too. Both
  workarounds retire: the save path calls `write_kfen(self.board,
  filename)` and the load path's manual store is gone (the engine
  restores on reconstruct, and both console load branches run it).
- Both distributions bump to 0.4.1 together and the console's floor
  rises to `pykrieg>=0.4.1,<0.5` — its simplified save needs the fixed
  engine.
- Seven round-trip tests pin it: the repro inverted, `created_date`
  stability, explicit metadata winning, the file and full round trips,
  mirror keeping identity. `test_kfen_integration`'s metadata tests pass
  untouched.

## 2026-12-29 — the README wears the template (for #31)

- `template_lint` had been reporting six findings on the README (six H2
  sections outside the canon, the missing `## Usage` anchor) and
  CONTRIBUTING drift — all advisory: exit 0 by design plus `|| true` in
  standards-check. The strict-flip ask is recorded as standards#139; the
  vendor audit that surfaced it is standards#138.
- The README carries the template's exact H2 set now: CI/CD, Usage,
  Credits, Licenses. About, Installation, Features, Quick Start, Rule
  Options and Testing folded into Usage or died; the CI/CD slot holds the
  exact ci.yml commands; the Python quickstart teaches the canonical
  surface (`create_default_game`, `legal_moves`, `push`/`pop`) instead of
  the legacy verbs; the status line reads shipped at 0.4.0. The author
  wrote the prose; the agent moved structure and code.
- CONTRIBUTING.md returns to canon verbatim (its copy had kept two
  em-dash lines the template has since scrubbed).
- Linter quirk found while landing this: `markdown_lint` reads `#`
  comment lines inside fenced code as headings (no fence awareness), so
  a code comment trips the heading-order rule. Noted on standards#139 —
  the strict flip needs fence awareness first.

## 2026-12-29 — the ship: 0.4.0 is on PyPI, both distributions (the #5 series closes)

- `v0.4.0` (annotated) cut on `main` @ `8a47e1e` by `release.sh cut`; the
  tag and the manifest agree (`release.sh verify` OK). The GitHub Release
  carries all four artifacts; the notes are the sanctioned machine shape.
- First release run: the gate passed; the engine publish 403'd — "OIDC
  scoped token is not valid for project 'pykrieg'" — the publisher was
  configured-but-never-proven (0.3.0 went up via twine). The publisher was
  added on PyPI (owner `leftcoastgames`, repo `pykrieg`, workflow
  `release.yml`, no environment) and `gh run rerun --failed` went green.
  `pykrieg-console`'s pending publisher fired on the same run: the project
  was created by its first publish, metadata as specified.
- The install smoke ran from PyPI, not the checkout: a fresh venv installs
  `pykrieg==0.4.0` and `pykrieg-console==0.4.0`, and the `pykrieg-console`
  entry point, `python -m pykrieg_console` and the engine import all
  answer.
- Sequencing note: the merge verb closed #5 at PR-merge time, not at the
  tag — earlier than the tag-at-release moment, recorded here as evidence;
  the ship was complete and verified when the close-out comment landed.
- `pre-standardization` deleted from origin (checklist item; the snapshot
  role died with the reconstructed `v*` history). `2-console-demo-split`
  stays: its 22 pre-merge SHAs are unreachable from `main`, and deleting
  the ref would orphan them — pinned for the post-release sweep.
- Follow-up, same session: the pin resolved — `2-console-demo-split`
  deleted (origin; the mirror follows its pull cycle) at the owner's call.
  Tip `e75ec9ae2f7a9459c36293b7256cd2e2152c6831`
  ("refactor(console): the console demo becomes its own distribution
  (phase 2)", 2026-12-20) recorded here for provenance; its content had
  already landed through the `0.4.0` branch's own phase-2 commits, so the
  orphaned SHAs are the superseded pre-merge copies.

## 2026-12-28 — the release prep: both distributions in the pipeline (for #5)

- Correction of record: the 2026-12-24 entry says the tag `v0.4.0` cuts at
  the merge. It never did — no v0.4.0 tag, no release, PyPI still at 0.3.0.
  The ship happens as a deliberate act under #5: `release.sh cut` on green
  `main`, `release.yml` taking the rest.
- `release.yml` carries both distributions now: the gate job runs the full
  `make check` (it ran a lone engine pytest on 3.13), and the publish job
  builds engine and console separately, attaches both to the GitHub
  Release, and publishes engine-then-console to PyPI — two
  trusted-publishing steps, one project each. The release body is the
  helper's sanctioned shape: the version and the two PyPI links.
- `pykrieg-console` comes to PyPI through a pending publisher (owner
  `leftcoastgames`, repo `pykrieg`, workflow `release.yml`, no environment
  — matching the workflow, which declares none); the first publish creates
  the project. `pykrieg`'s publisher is configured but unproven: 0.3.0 was
  uploaded with twine, so the 0.4.0 run is its first live use.
- The engine's vestigial `console` extra leaves `pyproject.toml` — it was
  only `windows-curses`, and `pip install pykrieg[console]` has delivered
  no console since the split (the 0.3.0 PyPI page still advertised it).
- instructions.md and the ROADMAP lose the stale `0.4.0`-branch framing:
  the series is closed, `main` is the trunk, tags are cut on `main`.

## 2026-12-24 — the version closes

- `main` merged in (`1e581a3`): the flat-tree law wins on `AGENTS.md`/
  `.clinerules`; every other conflicted file resolves to this branch's
  layer — the curated API surface, the two-distribution packaging, the
  full gate and the docs set.
- `gen_api_docs.py` classifies type aliases by `inspect.isroutine`, not
  `callable()` — typing aliases answer `callable()` on ≤3.13 and not on
  3.14+ (`IntoSquare` flipped), so the matrix legs disagreed on
  `docs/api.rst`. Regenerated: one directive changed (autofunction →
  data, its correct form for an alias), and the output is byte-identical
  on 3.13/3.14/3.15.
- The branch lands on `main` as a merge commit, not a rebase: a
  42-commit series with internal merge commits cannot replay across the
  diverged standards layer, and the PR's CI runs on the merge tree —
  protection judges exactly what lands. The rebase law stays for
  feature PRs; the deviation is recorded here.
- The tag `v0.4.0` cuts at merge; `release.yml` builds both wheels,
  creates the GitHub Release and publishes to PyPI via trusted
  publishing. The version then closes #2; #7 rode the branch
  (`class: shipped` landed with c8db4ae).

## 2026-12-24 — phase 3.6/3.7: the docs land (3-docs)

- `docs/api.rst` is generated now: `scripts/gen_api_docs.py` emits one
  section per module from the curated `pykrieg.__all__` — autoclass for
  classes, autofunction for functions, data for the type aliases — and the
  gate audits it (`gen_api_docs.py --check`), the way it audits the
  project map. The hand-written api.rst died with it, including a phantom
  `pykrieg.pieces.Arsenal` class that has not existed since 0.2.1.
- Read the Docs installs the package (`.readthedocs.yaml` gains the
  `pip install .` step), so autodoc documents the real distribution.
- `docs/usage.md` is rewritten wholesale as the python-chess-style tour of
  the actual API — squares, the turn law, push/pop, attacks, outcome and
  status, formats, the game record, the protocol, undo/redo, rule options.
  Every example in it runs: the tour was verified as one continuous
  doctest session (44 examples, zero failures), and the tour itself caught
  the law teaching the writer — a battle phase cannot end without an
  attack or a pass.
- `docs/index.rst` is regenerated: the 0.4.0 feature set, a quickstart
  using the real API, and a toctree that brings the markdown canon onto
  the site (usage, rules, KFEN and protocol specifications) through
  `myst-parser` — the site was GitHub-only fragments before. The memory
  bank is excluded from the site build.
- `docs/kfen-specification.md`'s three `Fen.` examples refreshed to the
  module functions and board methods (the debt booked in 3.5).
- Coverage: the engine stands at 91% lines against the 90% bar of 3.7
  (measured under the gate's coverage tracing). A gate flake was also
  fixed here: the serialization sanity ceiling moved from 1.0s to 3.0s —
  see the 3.2 entry.
- The scripted e2e pass over the console caught the `surrender` command
  dead: parsed and dispatched, but `validate_command` had no SURRENDER
  branch, so every surrender answered "Invalid command". Fixed with the
  missing branch and three regression tests in the console's parser
  suite (`5a6093e`). The pass also proved the cold start (`play.sh`
  bootstrapping both distributions from a fresh clone) and both release
  wheels playing a game from a clean venv.

## 2026-12-24 — phase 3.5: the clean break lands (3-clean-break)

- **Removed:** `Board.get_piece`/`Board.set_piece` (deprecated 0.1.2, "removed
  in 0.4.0" — the warnings said so themselves). Nothing in the engine, the
  console or the game record called them; five test files and one console
  test migrated to `get_unit`/`place_unit`/`create_and_place_unit`.
- **Removed:** the dict-shaped pieces — `types.Piece` (a TypedDict with no
  importers) and the 0.1.0-era tests that cemented accepting dicts, strings
  and integers as pieces (`TestPieceStructureValidation`, `test_non_dict_piece_values`
  in test_gaps.py). Units are real; `place_unit` stores a Unit, full stop.
- **Removed:** the `Fen` static class. Its two methods are module functions
  now — `pykrieg.fen.board_to_fen(board, include_turn_state=True)` and
  `pykrieg.fen.fen_to_board(string, ruleset=None)` — with `board.fen()`/
  `set_fen()`/`from_fen()` as the primary surface. The console's FEN
  save/load migrated (`board.fen()` / `Board.from_fen`), as did ten test
  files. The class's format essay already lives in docs/kfen-specification.md.
- **`__all__` curated to the engine vocabulary:** the fifteen package names,
  the board vocabulary (`Board`, `Move`, `LegalMoveGenerator`, the Square
  family), the units and `create_piece`, `RuleSet`, the classic-board data
  and constructors, the refusals (`RejectionReason`, `IllegalActionError`,
  `Status`, `describe_rejection`), the end-of-game pair (`Outcome`,
  `Termination`) and the game record (`Game`, `read_game`, `write_game`).
  Out of `__all__` but still importable from their modules: the movement,
  combat, turn and victory function layers, `GameState`/`VictoryCondition`/
  `VictoryResult` (superseded by `Outcome`), the KFEN document functions,
  `CombatOutcome`, `RuleOption` and `RULE_OPTIONS`. Deliberate re-exports
  are marked with the redundant-alias form, per ruff.
- `RULE_OPTIONS` also left the top-level namespace (the curated-out legacy
  spelling; `pykrieg.ruleset.OPTIONS` remains).
- Migration tooling note: the ~250-site test migration ran as a scripted
  pass, per the owner's scope clarification for the no-heredocs rule
  (standards#89) — repeated similar edits are the scripted case. The manual
  tail that followed: the doc-assertion tests, the dict-acceptance tests and
  the deprecation-warning tests above.
- New suite `tests/test_clean_break.py` pins the retired names retired and
  the curated `__all__` exact.

## 2026-12-24 — phase 3.4: the typed protocol lands (3-protocol)

- `pykrieg.protocol` speaks in typed objects now: fourteen frozen command
  dataclasses (`Uci`, `Debug`, `SetOption`, `Position`, `Go`, `Status`...)
  in `protocol/commands.py`, each rendering exactly the wire line the
  specification writes, and `ProtocolParser.parse()` returning them
  instead of `ParsedCommand` with its `Dict[str, Any]` payload.
- The replies mirror it: `protocol/responses.py` replaces the string-
  returning `ResponseGenerator` with typed responses — `IdResponse`,
  `OptionResponse`, `BestMoveResponse` (carrying Move objects, rendering
  the compact square form, the attack repeating its target),
  `InfoResponse`, `StatusResponse`, `NetworkResponse`, `VictoryResponse`,
  `PhaseResponse`, `RetreatsResponse`, `ErrorResponse`. The wire text is
  the specification's, unchanged; a 22-command parse/render round-trip
  battery pins it.
- `UCIEngine` dispatches: `handle(command)` returns the replies to render.
  Handlers are typed end to end — `position(position: Position)` with
  Move objects, `go(params) -> Optional[Move]` — and the board-less ABC
  declares the five pykrieg queries (`status`, `network`, `victory`,
  `phase`, `retreats`) for subclasses with a board to answer.
- Gone with the plumbing: `ParsedCommand` and the legacy `_apply_move`,
  which read the compact move form backwards (letter-for-row) against the
  specification; `Move.parse_notation` is the one reader now, and it
  reads it right. `Move.compact()` renders the wire form.
- The chess.engine-style client helper stays out per the owner's call —
  0.5, alongside response parsing (the frontend direction).

## 2026-12-24 — phase 3.3: the formats and the game record land (3-formats-game)

- The board gains the format methods: `fen()`/`set_fen()`/`from_fen()` and
  `kfen()`/`set_kfen()`/`from_kfen()`. A FEN names a position — `set_fen`
  keeps the rule options the table carries and resets the history. A KFEN
  names a game — `set_kfen` takes the rule options and the history from
  the document, wholesale.
- `kfen.py` factors its write and read halves into public string forms:
  `build_kfen_document(board, metadata)`, `kfen_dumps(document)` and
  `kfen_loads(text)`; `write_kfen`/`read_kfen` become thin file wrappers
  over them. The files written are byte-identical (the existing KFEN
  battery guards it, and the new suite pins file-vs-string agreement).
- `pykrieg.game` is new: `Game` over a KFEN document — `headers` (the
  metadata as a plain dict), `mainline()` (the moves that were played,
  attacks in the attack form), `board()` (the final position via the
  reconstruction), `result()`, `from_board()` — with `read_game`/
  `write_game` carrying records between paths and open files, chess.pgn
  style.
- The ten `KFEN*` dataclasses leave the top-level namespace, per the
  roadmap's clean break. Nothing imported them from there — the console
  and every test already speak to `pykrieg.kfen` directly — so the
  extraction breaks nothing; they remain importable from `pykrieg.kfen`.
  The document functions stay top-level until the 3.5 curation.
- The map lists 34 modules. New suites: `tests/test_formats.py` and
  `tests/test_game.py`.

## 2026-12-23 — phase 3.2: the python-chess surface lands (3-board-api)

- `Board.push(move)` plays either form: a movement-form `Move` moves a unit
  (`make_turn_move`), an attack-form `Move` fires at its target
  (`make_turn_attack`) — the board's phase dispatches, a mismatch raises,
  rejections raise `IllegalActionError` and consume nothing. `pop()`
  rewinds the undo history to just before the pushed move (phase changes
  the push did not make stay undone with it); `peek()` and `move_stack`
  complete the python-chess trio. Phase transitions and turn ends stay
  explicit verbs — Debord's turn timing is the player's choice.
- `legal_moves` yields every action the side to move may play now
  (movement: unit-and-destination pairs under the turn law; battle: one
  attack Move per attackable target), `pseudo_legal_moves` the geometry
  without the turn law; both iterable with `len`, `in` and truthiness
  (`LegalMoveGenerator` in `pykrieg.moves`). `is_legal`/`is_pseudo_legal`
  agree with the `*_rejection` family — the rejections stay for the why.
- The attack form took a decision: an attack names its target square
  (`Move.attack(target)`, from == to), because the rules fire every unit
  able to reach it — there is no firer to name. `Move`'s from==to guard
  retired (same-square moves are refused by the board's movement
  validation); `notation()` renders the lone square and `parse_notation()`
  reads it.
- `Outcome`/`Termination` land in `victory.py` and `board.outcome()` maps
  the verdict — a network-collapse defeat is `ARSENALS_CAPTURED` when the
  loser lost both arsenals, `NETWORK_COLLAPSE` for the house rule;
  `board.result()` scores '1-0'/'0-1'/'1/2-1/2' or '*'. `Status` flags land
  in `validation.py` and `board.status()` reports position problems
  (unit on a mountain, arsenal without owner, an owed retreat without its
  unit) instead of raising.
- The turn model surfaces as properties: `phase`, `moves_left`,
  `attacks_left`, `pending_retreats` beside the existing `turn` and
  `turn_number`. Unit access: `unit_at`, `remove_unit`, `unit_map`
  (Square-keyed) and `place_unit` grows the (square, unit) form beside the
  legacy (row, col, unit).
- `copy()` deep-copies; `transform(mapping)` remaps squares in place and
  `mirror()` swaps North and South (squares flip, owners and the side to
  move swap, arsenals travel). Immutable objects now declare
  `__copy__`/`__deepcopy__` returning themselves — `RuleSet` and `Unit`
  were un-deep-copyable without it. `__str__` renders the 20x25 grid from
  the core; rich rendering stays with the frontends.
- Immutable units meant the doctest reprs again: the six phase-1 sites
  updated in 3.1 held. New suite `tests/test_board_api.py`; the map lists
  33 modules; engine line coverage holds.
- The gate's serialization sanity ceiling moved from 1.0s to 3.0s: the
  gate runs pytest under coverage tracing, which alone costs ~1s of that
  budget — the test flaked at 1.015s twice while passing in isolation at
  0.2-0.3s. The intent (a slowdown detector, not a benchmark) is unchanged.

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

## 2026-12-24 — the release branch joins the current law

- The LAYOUT set lands on the release branch: `SECURITY.md`, `.clineignore`,
  `.github/dependabot.yml`, the PR template and the `docs/ROADMAP.md`
  skeleton. `docs/instructions.md` carries `class: shipped library` and
  the gates manifest — the map rides `stub(#2)` (the release branch's
  gate is the trio; the real map arrives with 0.4.0) — and the retired
  `**mode: build**` line is gone.
- `ci.yml` gains the flow job so the required `flow / gate` context
  reports on PRs; it had never reported, so every PR to `main` was
  structurally unmergeable regardless of content.
- The fleet leak gate went red fleet-wide: raw.githubusercontent.com
  served a Fastly 503 HTML page as `.gitleaks.toml` and gitleaks died
  parsing it (`invalid character at start of key: <`). Fixed upstream in
  standards (#96 via PR #97, merged `34eba84`): the fleet config rides a
  sparse checkout now, and standards' `ci.yml` trials its own workflows
  via local paths. This branch's failed gitleaks job re-ran against the
  fixed workflow and went green.

