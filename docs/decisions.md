# decisions.md — pykrieg

Rulings with dates and the why. Append-only; supersessions noted inline.

| Date | Decision | Why |
|:---|:---|:---|
| 2026-12-15 | Adopt the shared LCG standards; consolidate CI to `ci.yml` + `release.yml` | one law across every repo; five overlapping workflows had soft and hard lint gates disagreeing |
| 2026-12-15 | Keep `0.4.0` as the unmerged development branch | owner ruling — the version is not done; standards also land on `main` so branch protection holds |
| 2026-12-20 | The console demo ships as its own distribution (`pykrieg-console`); its opening position is regenerated from `pykrieg.layout` with no shipped KFEN; its debug log is opt-in (`--debug`) and lives in the system cache directory | phase 2 of the roadmap, landed — the shipped save had drifted from the layout tables once already, so one source of truth wins; the demo's log inside its install tree is what put a 630 KB `pykrieg_debug.log` in git |
