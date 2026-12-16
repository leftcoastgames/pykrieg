# decisions.md — pykrieg

Rulings with dates and the why. Append-only; supersessions noted inline.

| Date | Decision | Why |
|:---|:---|:---|
| 2026-12-15 | Adopt the shared LCG standards; consolidate CI to `ci.yml` + `release.yml` | one law across every repo; five overlapping workflows had soft and hard lint gates disagreeing |
| 2026-12-15 | Keep `0.4.0` as the unmerged development branch | owner ruling — the version is not done; standards also land on `main` so branch protection holds |
