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

