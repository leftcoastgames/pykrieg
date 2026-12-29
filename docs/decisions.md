# decisions.md — pykrieg

Rulings with dates and the why. Append-only; supersessions noted inline.

| Date | Decision | Why |
|:---|:---|:---|
| 2026-12-15 | Adopt the shared LCG standards; consolidate CI to `ci.yml` + `release.yml` | one law across every repo; five overlapping workflows had soft and hard lint gates disagreeing |
| 2026-12-15 | Keep `0.4.0` as the unmerged development branch | owner ruling — the version is not done; standards also land on `main` so branch protection holds |
| 2026-12-20 | The console demo ships as its own distribution (`pykrieg-console`); its opening position is regenerated from `pykrieg.layout` with no shipped KFEN; its debug log is opt-in (`--debug`) and lives in the system cache directory | phase 2 of the roadmap, landed — the shipped save had drifted from the layout tables once already, so one source of truth wins; the demo's log inside its install tree is what put a 630 KB `pykrieg_debug.log` in git |
| 2026-12-29 | The deprecation line: documented legacy spellings warn until 0.5.0, undocumented internals go private outright (landed in 0.4.2) | the suite calls the shims at ~600 sites and the pre-0.4.1 README taught make_turn_*; warnings keep the bar honest without a mass break |
| 2026-12-29 | The ladder to 0.5.0: 0.4.3 the review backlog (#52), 0.4.4 the hot path (#54), 0.4.5 UCI parity + the engine SDK (#53), 0.5.0 the engine + the ML platform (#55); the staged perf targets recorded in ROADMAP | the research pass against python-chess's scope, the UCI requirements and fishtest's SPRT practice; the baseline numbers are measured, the targets staged |
