# dev_log.md — pykrieg

Append-only. Dated entries: what changed and why — evidence, not law.

## 2026-12-15 — the standards adoption

- Adopted the LCG standards: `AGENTS.md`/`.clinerules` symlinks, the
  `docs/` memory set (projectMap → generated `PROJECT_MAP.md`), CI
  consolidation (`test`+`gates`+`publish`+`testpypi`+`release` → one
  `ci.yml` gate + one `release.yml`), and the identity sweep
  (`Corey Dunaway <corey@dunaway.io>`, `leftcoastgames` URLs).
- Supersession: the old `test.yml`'s `continue-on-error` lint/mypy steps
  are gone — the gate is hard, per the universal law.

A probe line, added only to test whether pull_request CI fires (#24).
