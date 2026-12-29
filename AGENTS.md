# AGENTS.md — Universal Agent Conventions

> **The one rules file for every Left Coast Games repository.** Every repo's
> `.clinerules` points here; repo-specific facts live in that repo's
> `docs/instructions.md`. When this file and a repo's instructions disagree,
> the repo's instructions govern *per-repo facts*; this file governs *law*.
>
> Maintained in the `standards` repo — edit it there, never in a symlink.

---

## 0. Category

Every repo declares its **category** on the `class:` line at the top of
`docs/instructions.md` — where the repo sits on the shipping path:

- `maintenance` — shipped, but no longer being actively developed
  (reserved; nothing carries it today).
- `shipped` — a shipped or deployed product, still actively developed.
- `in-development` — plans to ship or deploy in the future (ruled
  2026-12-25: was `production`, which outsiders read as "finished
  product" — the archive review's finding).
- `infrastructure` — supports the fleet (the old `class: infra`).
- `experimental` — no current plans to ship anything.

The line is two-token: `class: <category> [<kind>]` — the optional
**kind** (`game`, `library`, `docs-only`) carries the kind bindings
(a game owes `LICENSE.ASSETS` and its README hero capture). The line is
machine-read by the conformance check; the category topics mirror it on
github. Categories are NOT modes — there is no mode system (ruled
2026-12-23: modes were reference-only and died; the category is the one
shipping-status label). The permission gates, the dev flow, and the gate
families apply identically in every category.

## 1. Boot order (read at session start, in this order)

1. `docs/instructions.md` — the repo's canonical rules: class, canon docs,
   the `check` command, repo laws. It governs; everything else is detail.
2. The issue tracker — the active backlog and what's in flight
   (`gh issue list` / `gh issue view`). Issues sequence the present;
   `docs/ROADMAP.md` (the standardized Now/Next/Later skeleton)
   sequences the horizon. There is no plan file: `docs/current_plan.md`
   is only the retired stub pointing at the tracker.
3. `docs/PROJECT_MAP.md` — the generated map of every module and function
   with its docstring. Generated; never hand-edit it.
4. `docs/dev_log.md` — the development log: session rulings, changelogs,
   supersessions. Evidence, not law; consult when provenance matters.
5. The repo's design canon (GDD/spec/world docs — `docs/instructions.md`
   names them). When behavior and design disagree, the design wins and the
   code is wrong; surface the conflict, never guess.
6. `docs/archive/` — long-term verbatim archive. On-demand reference only.

## 2. The comment law (one law, four skins)

Every source module and every function is documented the same way, in the
language's native syntax. **Every tracked script file — any language, any
directory — wears its skin**: `standards/tools/comment_lint.py` audits
them all (vendored third-party code is exempt, like third-party assets),
and the per-stack rows below are the skin reference, not the scope. The
gate fails on violation.

| Language | Module header (exactly 3 lines) | Per function/class | Inside bodies |
|:---|:---|:---|:---|
| GDScript | `## name` · `## Produces: …` · `## Consumes: …` | exactly one `##` line directly above | single `#` one-liners only, never 2+ consecutive |
| TypeScript / JavaScript | `/** name · Produces: … · Consumes: … */` (exactly 3 content lines) | one `/** … */` one-liner directly above; no multi-line docstrings; `constructor` exempt | one-liners only |
| Rust | 3-line `//!` block (produces / consumes) | one `///` one-liner above every `pub` item (attributes may sit between) | `//` one-liners, one line max; license blocks exempt |
| Python | 3-line module docstring (name, then two lines of purpose — starting on the opening quotes; no keyword framing) | one-line docstring per function/class, summary on the opening quotes; full type annotations | comments sparingly; `ruff` + `mypy` audit types, `comment_lint.py` audits the docstrings |
| Shell (tools/, deploy scripts) | `# <script name> — <purpose>` within the first four lines (a sourced library carries the header without a shebang — and without the exec bit; a shebang script carries the bit) | one `#` one-liner above functions | one-liners; `shell_lint.py` is the auditor |

## 3. The gate

- Every repo exposes **one `check` verb** — the exact command lives in
  `docs/instructions.md` (e.g. `npm run check`, `./tools/check.sh`,
  `make check`). It runs typecheck, lint, tests, the build, the
  map/audit pass, and any repo law (purity greps, attribution lints).
- **The build belongs in `check` wherever the stack has one** — what
  ships is always built from current sources, so the gate proves it.
- **Nothing is done until `check` is green.** The gate is the only court;
  "it works on my machine" is not a verdict.
- CI runs the same gate on GitHub for every push and PR. A red CI on `main`
  blocks all other work until fixed.
- **Verdicts run hosted; the lab serves the dev loop** (ruled
  2026-12-28, superseding the 2026-12-25 home-lab rule). Every check
  that gates work — the PR gate, the push-to-main verification, tag
  releases — runs on GitHub-hosted runners: a verdict never waits on
  owned infrastructure, and the public fleet's hosted minutes are
  free. The home lab's CI job is the on-demand gate run: the full
  check verb, builds, and headless batteries that would otherwise
  grind the laptop for an hour per slice dispatch to the lab when a
  runner is available (`gh workflow run ci.yml --ref <branch>`);
  when no runner picks the job up, cancel the dispatch and take the
  fallback — push the branch and let the hosted PR gate answer, or
  run locally when a red needs a fast loop. The laptop stays the
  editing surface; lightweight passes — a single linter, one test
  file — stay local: they are editing, not CI.
- **Untrusted refs never touch the lab** (ruled 2026-12-25, standards
  #113; the lane narrowed 2026-12-28): the lab serves workflow_dispatch
  and the colocated deploy runners (space-vector's c16 — the copy IS
  the deploy) only; PRs, pushes, tags, and schedules all run hosted.
  Dispatch requires write access, so the actor is trusted; the
  per-repo approval firewall ("require approval for all external
  contributors") remains the backstop.
- Long deliberate runs (20M-hand sims, full regression batteries) are
  separate deliberate acts, never part of `check`.
- **The universal gates (ruled 2026-12-19 — no exemptions):** every
  repo runs all five families — tests, map, comments, a11y, credits —
  declared in `docs/instructions.md`'s `gates:` manifest, each family
  `on` or `stub(#N)`. A stub runs trivially, announces itself in the
  check output, and **must cite its open hand-roll issue**; there is
  no `off`. The per-stack meanings live in `LAYOUT.md`'s gate table;
  the shared auditors live in `standards/tools/` (`markdown_lint`,
  `docs_map`, `asset_attribution_check`, `godot_a11y_audit`,
  `comment_lint`). standards-check and health.sh fail an incomplete
  manifest or a stub whose issue is closed.

## 4. The deploy ritual

1. `check` is green.
2. Build. What ships is always built from current sources.
3. Announce from git: the short rev, and whether the tree is dirty (the log
   deserves the truth; deploying dirty is allowed, hiding it is not).
4. Ship (`--dry-run` first when the target changed).
5. Verify the live target (smoke checks, HTTP code, headers).
6. Purge caches where an edge exists.

Deploying repos ship a **thin `deploy.sh` that sources
`standards/deploy/deploy-lib.sh`** — the ritual is a library, not a
copy-paste. Multi-target deploys (several games, sites, or containers
from one script) are the sanctioned shape: the wrapper owns its
transport, targeting, and dry-run modes; the library still owns
announce, the leak precheck, config resolution, ship, verify, and purge
(the space-vector model — sanctioned 2026-12-18).

Targets and secrets live in **git-ignored** config only: `deploy.local.json`
in the repo root, or the machine-shared `~/projects/shared/deploy.local.json`
(the repo script falls back to it). `deploy.local.example.json` documents the
schema in-repo. **A credential never enters a repo, a commit, or a log line.**

## 5. Secret law

- No credentials in any repo, ever: no keys in code, no tokens in scripts,
  no `.env` files committed, no examples containing real values.
- Secrets live in `~/projects/shared/` (chmod 600) or untracked local files.
- The pre-commit hook (gitleaks) and CI (`secrets-scan`) enforce this; treat
  a gitleaks hit as a stop-everything event: revoke, rotate, scrub history,
  then and only then resume.

The disclosure law (ruled 2026-12-22, #46): **public repos publish
behavior, not runbooks.** A public README tells the reader what the
service does, how to run it against *their own* infrastructure, and
under what license — never where *ours* lives. Actual IPs, internal
tunnel hostnames (anything under the fleet domain that is not on
readme_lint's public allowlist), backup/repository ids, schedules, and
recovery procedures are runbook material: they live in `shared/` notes
or private docs, never in a public tree. `readme_lint.py` carries the
ops classes (internal hosts, restic ids, crontab lines) and
`hygiene_lint.py` owns the address forms; media-agent is the founding
violation.

## 6. Memory duty

`docs/` is the memory bank. Update it:

- at the end of every working session,
- whenever the human reports a milestone or ruling,
- whenever the bank has drifted from reality.

Conventions: **rulings** → `docs/decisions.md` (dated, with the why);
**state** (what the code IS) → generated `PROJECT_MAP.md` / instructions;
**activity** (what we're DOING) → the issue tracker (github issues —
opened, updated, and closed by the work); **history** →
`dev_log.md`. Superseded detail compresses: verbatim text moves to
`docs/archive/`, one-liners stay behind. Deep history lives in git.

Two rulings sharpen the duty (2026-12-18):

- **The bank is written for the bots.** The canonical set
  (instructions, dev_log, decisions, ROADMAP, PROJECT_MAP)
  exists for the agents working the repo. Any other document is made
  as needed — a run's notes, a brainstorm, a design spike — is
  kebab-case `.md` (see `LAYOUT.md`), and is not part of the bank.
- **There are no CHANGELOG files.** History is `dev_log`'s job; a
  released library's notes come from its release workflow, not a
  tracked changelog.

The tracker law (ruled 2026-12-22) — the tracker is the first thing an
outside contributor sees, and it is written for them:

- **Labels are a closed set.** The customs carry fleet meaning —
  `wave` (in flight), `deferred` (ruled, awaiting a scheduled wave),
  `future` (no commitment yet), `no-issue` (the flow-gate exemption) —
  and GitHub's defaults carry theirs. `good first issue` is reserved
  for work doable without codebase context (a docs fix, a lint rule,
  a single test); an epic never wears it. No repo owes a standing
  supply of them (ruled 2026-12-23 — the door-keeping duty bred
  seeded make-work; the label stays, the obligation is gone).
- **Titles are imperative + outcome.** "Add an alt-text check to the
  a11y gate" — never the session-journal style ("the 0.5.0 session's
  carried work — the e2e red").
- **Epics link children, not lists.** An epic uses sub-issues instead
  of embedding a bullet backlog that rots.
- **Duplicates die pointing.** A dupe closes labelled `duplicate`,
  its canonical sibling named in the closing comment.

## 7. Working agreements

- Small, scoped diffs; one concern per change.
- **How work reaches git depends on where the agent runs:**
  - **Self-contained environments** (z.ai and the like): the agent
    **creates a new feature branch for every change and does all of its
    work locally — it pushes that branch only when told**. A push can
    stall on verification while the human believes the agent is working
    in the background; the branch waits for the go instead. Never
    commits straight to `main` or a version branch.
  - **Coding IDEs** (the Cline plugin and the like): **ask before
    committing and pushing**; nothing is committed and nothing is pushed
    without an explicit human go.
- **The PR flow (§9) is the only door into `main`**: a feature branch,
  pushed, PR'd on github, green on CI, merged (rebase), and the merge
  verb syncs the gitea mirror. No direct push to `main` exists, for
  anyone — branch protection enforces it on both remotes.
- **GitHub operations ride per-machine SSH keys.** Every workstation
  carries its own ed25519 key registered to the leftcoastgames account,
  and `origin` remotes use the SSH form
  (`git@github.com:leftcoastgames/<repo>.git`) — fetch and push
  authenticate with the local key; no HTTPS tokens ride git. The gitea
  mirror keeps its own `gitea` SSH alias (read-only). (ruled 2026-12-20)
- **The dev flow is a one-way street:** brainstorm docs (unstandardized,
  kebab-case, made as needed) → `docs/ROADMAP.md` (the standardized map) →
  feature issues (the atoms) → a feature branch
  (`standards/tools/pr.sh start <issue>` names and links it) → PR → main.
  The flow gate enforces the PR leg: a conventional title, a kebab-case
  branch, and an issue in the body unless the PR carries `no-issue`.
- **A repeated result changes the action.** When a call returns what
  the previous one returned — the same unchanged file, the same red,
  the same empty search — the next move is a different tool, a
  different argument, a fix, or a question to the human; a near-copy
  of the last call is never next.
- **Long-running jobs follow the wait-once protocol** (ruled
  2026-12-28; it supersedes the background-wait protocol — the why
  lives in `docs/decisions.md`). A wait is a tool call, not a
  conversation: the whole sequence for a long job is kick, one wait,
  read, report.
  - **Kick it chained** — the job carries its own follow-ups (the
    verdict line, the next test, the artifact move), so what it
    leaves behind is a finished artifact, not a progress feed.
  - **Wait once, inside the call** — one blocking command absorbs
    the entire wait: `standards/tools/wait-for.sh <file> <sentinel>
    [budget-seconds]` loops internally and returns the moment the
    sentinel lands. The budget stays under the command timeout; a
    job that outlives one call gets a bigger chained job, never a
    second wait.
  - **A spent budget ends the turn** — a wait that returns without
    its sentinel closes the turn with a report (the job, the
    elapsed time, what it awaits), after at most one liveness check.
    The next look at that job is a new turn. One wait per job per
    turn — a count the agent can keep, not a similarity it must
    judge.
- **Batched work follows the decision-batching protocol** (adopted
  2026-12-25; founding incident: the 2026-12-25 fleet cleanup — eleven
  pins crossed one review pass instead of eleven mid-batch stalls).
  When an agent works a batch of tasks that do not depend on each
  other, a blocking decision on one task must not stall the rest:
  **pin it and move on.** A pin records the question, the evidence,
  the options, and the agent's recommendation — and it rides the whole
  flow:
  - **issue** — file it with the open question in the body; wear the
    `question` label when the answer changes the work;
  - **branch** — commit the covered work; only the uncovered part
    waits;
  - **PR** — open as a **draft** with the pin in the body: visible,
    reviewable, never mergeable by accident; flip to ready when the
    ruling lands;
  - **merge** — a green PR that waits on a ruling stays unmerged, its
    body stating the merge is one command after the ruling.
  The batch ends with **one review pass**: every pin presented with its
  evidence and recommendation; the human rules them in a single pass,
  and the rulings become the next batch's inputs. **A pin without a
  written record did not happen** — every pin leaves a report line or
  an issue/PR comment. The batch's explicit go covers the work it
  names; the protocol carries everything it doesn't.
- Design ambiguities: ask, never assume. The canon docs are the canonical
  vision, updateable by the human at any time.
- **File edits use the editor tools — for one-off edits.** Every single
  create/modify of a text file goes through the editor tool (or a direct
  IDE edit) — never shell heredocs, never `python -c` rewrites, never
  `sed -i`, never `cat > file`. The rule guards preference drift: an
  agent that reaches for a heredoc once tends to prefer it, and one-off
  shell rewrites are where edits go wrong. **Repeated similar edits are
  the sanctioned exception** — a bulk rename or mechanical migration
  over many sites rides a scripted pass (a codemod, `sed`, a heredoc'd
  script) when the pattern is fixed and the diff is reviewable. Shell
  commands read, grep, run, and test; beyond that pass, they do not
  write project files.
- **Commits carry conventional prefixes** — one concern per commit,
  subject line kept short and human-readable. The canonical types are
  closed and enumerated: `feat`, `fix`, `docs`, `ci`, `standards`,
  `tools`, `assets`, `style`, `refactor`, `test`, `chore`, `perf`, and
  `revert`; a scope is optional — `type` or `type(scope)` (e.g.
  `fix(deploy):`, `feat(sim):`). Per-repo domains ride the scope; they
  never invent a new top-level type. A shared `commit-msg` hook
  enforces this fleet-wide.
- **Dependencies ride carets by default.** `package.json` uses caret
  ranges (`^`); staying current is the norm and dependabot does the
  watching — an exact pin needs a documented reason. Anything an end
  user does not download alongside the package is a **devDependency**;
  a shipped app keeps its runtime libs out of `dependencies` unless
  the package itself is published (then `dependencies` is honest).
- Config files that carry machine-specific values (absolute paths, aliases)
  are either generic or git-ignored; repos must build on a fresh clone.
- Licenses are law: code is GPL-3.0-or-later, self-made assets are
  CC-BY-SA-4.0, third-party assets keep their own license (documented in
  `LICENSE.ASSETS` / attribution files). Never relicense third-party work.

## 8. Repo shape (summary — full law in `LAYOUT.md`)

`AGENTS.md` (this file, symlinked or vendored) · `LICENSE` · `README.md` ·
`CONTRIBUTING.md` (a stub linking the fleet guide in `standards/templates/`) ·
`SECURITY.md` (private vulnerability reporting) ·
`docs/` (instructions, dev_log, decisions, ROADMAP, the current_plan
stub, PROJECT_MAP, archive/ — activity lives in the issue tracker) ·
`.github/workflows/` (ci, release, secrets-scan, standards-check,
flow) ·
`.github/pull_request_template.md` + `.github/ISSUE_TEMPLATE/` ·
`.github/dependabot.yml` (the update watcher) · `.clineignore` ·
`.readthedocs.yaml` + `mkdocs.yml` (the docs site — #44) ·
the repo's stack directories · `deploy.local.example.json` where a deploy
exists.

---

## 9. Branches, versions, and tags

- `main` is the trunk and stays green. **All work rides a feature branch
  and lands through a pull request** — §7 says how an agent's work
  reaches a branch. The PR is the only door into `main`: pushed to the
  branch, PR'd on github, green on CI, merged with rebase (linear
  history, commits preserved), and `standards/tools/pr.sh merge` syncs
  the gitea mirror before the branch is deleted. Branch protection
  enforces this on both remotes — github strict for everyone, gitea
  whitelisted to the owner (the sync verb's ssh identity).
- Each new version gets a feature branch named for it — bare `X.Y.Z`
  (e.g. `0.5.0`) — and merges into `main` when the version is complete.
- Experimental branches are allowed and named descriptively in kebab-case
  (e.g. `expanded-character-customization`); they imply no version
  commitment.
- Versions are semantic. Closing a version: bump the manifest
  (`package.json` / `pyproject.toml` / `Cargo.toml`), tag `vX.Y.Z`
  (annotated) on `main`, dev_log entry, the plan rewritten.
- The tag and the manifest must agree.
- Versions are semver increments, never regressions: the version lint
  (`tools/version_lint.py`) validates the version against the highest
  `vX.Y.Z` tag and scrubs every `vX.Y.Z` reference in the root markdown,
  so the published docs never carry a stale number. The docs directory
  is exempt (the authorship bounds, §10).
- **Tag at release, by the helper — never by memory** (ruled
  2026-12-22, #45): every published version gets its annotated
  `v{version}` tag and its GitHub release at publish time, cut by
  `standards/tools/release.sh` (it verifies the tag–manifest
  agreement, refuses dirty trees, non-`main` branches, and existing
  tags, pushes the annotated tag, and creates the release — except
  where the repo's `release.yml` owns releases, per the c16 ruling).
  Python release notes link the PyPI entry. Releases can be
  reconstructed after the fact — tags are names on commits, releases
  are metadata on tags — but the ship date stays honest in the notes
  ("shipped to PyPI 2026-01-19; reconstructively tagged 2026-12-21"),
  and no draft release is left pointing at an old location.
  blackjacko is the reference implementation.

---

## 10. The authorship law

**The author must write every single user-facing sentence. No
exceptions, no laziness.** User-facing text is every sentence a reader
meets: READMEs, websites, UI strings, published docs, profiles, the
front door. AI systems may edit code, configuration, comments, and
structure; AI systems never author user-facing text. Not by generation,
not by rewrite, not by polish: an agent rewriting the sentence is still
AI authorship, and it does not clear the debt.

The em dash (U+2014) is the first detected signature of AI-authored
text; the word rides is banned with it. The linters flag both (advisory
while the per-repo authorship issues are open; strict after), and the
flow gate rejects both in PR titles and bodies. Every repo carries an
authorship issue listing its user-facing files; the issue closes only
on human authorship.

**The bounds are root-level markdown.** The authorship surface in every
repo is the markdown at the repo root: the README, SECURITY,
CONTRIBUTING, the changelog, the rules, the public reference. The docs/
directory is exempt: planning documents, brainstorm notes, the dev log,
decisions, roadmaps, generated maps, and developer guides are
development-side records; the linter and future issue creation ignore
them. AGENTS.md is the exception by nature: it is the law's own file,
it lives in every repo as a symlink to this document, and it is never
user-facing debt. Within the surface, the templates directory carries
the canon blocks: the README, CONTRIBUTING, and SECURITY shapes every
repo mirrors verbatim. A template's commented blocks are the flexible
slots; its uncommented text is the law, and the linter checks every
copy against it.

Ruled 2026-12-26 (standards#118), after the archive review found the
fleet's public voice carrying the signature at scale. The bounds ruled
2026-12-27 (standards#119 prep, the fleet sweep): root markdown is the
surface, the docs directory is ignored.

---

*Left Coast Games · Corey Dunaway · corey@dunaway.io*
*This file is the single source of truth: one edit updates every repo.*
