# instructions.md — Agent Rules for pykrieg

class: shipped library

gates: tests on, map stub(#2), comments on, a11y stub(#3), credits on

The universal law lives in `AGENTS.md` (the shared standards file this repo
symlinks): boot order, comment law, the gate, the deploy ritual, secret law,
memory duty, working agreements. This file adds pykrieg's specifics.

## Canon

- `rules.md` — Debord's Le Jeu de la Guerre, the game this engine
  implements. The rules are LAW; rule options (§9) are the only extension
  surface.
- `KFEN-SPECIFICATION.md` / `PROTOCOL-SPECIFICATION.md` — the save and
  protocol formats; byte-compatibility is law.
- `ROADMAP.md` — the roadmap; `CONTRIBUTING.md` — contributor conventions
  (comment standards included).
- `docs/PROJECT_MAP.md` — the generated map (`scripts/projectmap.py
  --check` audits it in CI; regenerate with the same script).

## The check verb

```sh
python -m pytest tests/ --doctest-modules src/pykrieg -p no:cacheprovider
ruff check .
python -m mypy src/
```

CI (`.github/workflows/ci.yml`) runs this gate on 3.11–3.15. (The
`projectmap` and `random_selfplay` gates arrive with the `0.4.0` branch —
this release branch's gate is the trio above.)

## Repo-specific laws

- The engine is pure: deterministic, seedable, no I/O in the core —
  frontends own the I/O.
- Releases: tag `v*` → `release.yml` builds, attaches to a GitHub Release,
  and publishes to PyPI via trusted publishing (the `leftcoastgames` PyPI
  account owns the project; the trusted publisher follows the GitHub repo).
- Branches: `main` is the integration default; `0.4.0` is the active
  development branch and merges to `main` when the version closes.
