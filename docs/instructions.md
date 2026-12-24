# instructions.md — Agent Rules for pykrieg

class: shipped library

gates: tests on, map on, comments on, a11y stub(#3), credits on

The universal law lives in `AGENTS.md` (the shared standards file this repo
symlinks): boot order, comment law, the gate, the deploy ritual, secret law,
memory duty, working agreements. This file adds pykrieg's specifics.

## Canon

- `docs/rules.md` — Debord's Le Jeu de la Guerre, the game this engine
  implements. The rules are LAW; rule options (§9) are the only extension
  surface.
- `docs/kfen-specification.md` / `docs/protocol-specification.md` — the
  save and protocol formats; byte-compatibility is law.
- `docs/ROADMAP.md` — the roadmap; `CONTRIBUTING.md` — the contributor
  stub linking the fleet guide.
- `docs/PROJECT_MAP.md` — the generated map (`scripts/projectmap.py
  --check` audits it in CI; regenerate with the same script).

## The check verb

```sh
make check
```

One verb, one gate (AGENTS.md §3): the engine suite with doctests, the
console demo's suite, ruff, mypy, the wheel audit (`scripts/check_packaging.py`
— no console in the engine wheel, no engine vendored in the console wheel),
the PROJECT_MAP audit, the API-docs audit (`scripts/gen_api_docs.py --check`
— docs/api.rst is generated from the curated `__all__`) and the short
self-play smoke — the `check` target in the `Makefile` runs them in that
order. CI (`.github/workflows/ci.yml`) runs the same gate on 3.11–3.15, plus
a demo job that installs both distributions and runs `python -m
pykrieg_console`.

## Repo-specific laws

- The engine is pure: deterministic, seedable, no I/O in the core —
  frontends own the I/O.
- Two distributions, one repo: `pykrieg` (the engine, under `src/`, zero
  runtime dependencies) and `pykrieg-console` (the terminal demo, under
  `console/`, depends on the engine). Nothing with a user interface ships in
  the engine wheel; the demo never writes inside its install tree.
- Releases: tag `v*` → `release.yml` builds, attaches to a GitHub Release,
  and publishes to PyPI via trusted publishing (the `leftcoastgames` PyPI
  account owns the project; the trusted publisher follows the GitHub repo).
- Branches: `main` is the integration default; `0.4.0` is the active
  development branch and merges to `main` when the version closes.
