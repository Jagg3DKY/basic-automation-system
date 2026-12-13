---
date: 2026-12-12
step: 2b
status: done on `step-2` (not pushed); Checker fix round 2 (last) applied, re-check pending
---

# Step 2b progress

## Step 1: guard live check: PASSED
- Hooks load in a session started from `system/` (shell_guard fired on the first command).
- Shell write blocked: `New-Item .claude\agents\_probe.md` → blocked by shell_guard.
- Protected file-tool edit (CLAUDE.md `.claude/agents/` row): Kyran confirmed the approval prompt appeared (2026-12-13).
  Hook also verified directly: `permissionDecision: ask` for protected paths, plain allow for `state.md`.
- `test_guards.py`: 47/47 PASS.
- CLAUDE.md agents row now reads: "Agent definitions (system-manager, checker, project agents). Protected: each
  edit asks Kyran; blocked on `main`." Wording not yet confirmed by Kyran.

## Git
- Baseline `3494bc5` on `main` (70 files; `.gitignore`: pycache, .env, *.local.json, STOP).
- Repo-local identity `Jagg3DKY <Jagg3DKY@users.noreply.github.com>`. No remote, nothing pushed.
- Kyran decision (2026-12-13): the GitHub repo stays **private** (tracked files hold personal data: Checker M3).
- Baseline deviations from `rules/engineering-and-process.md` § Git: message not `type: description`, staged
  with `git add -A`. Later commits follow the rule.

## Steps 2–3 (on `step-2`)
- `main.md` → `system-manager.md`, from the step-2 report base. Rule 5 has no "via"; the APPROVED.txt line is
  replaced by the guard; the creation process is kept inline (propose → confirm → write → Checker reviews); the
  role rule and precedence rule are merged into one line. `main.md` deleted by Kyran by hand (`71fc3cd`).
- One reading order for every agent and project contract: `CLAUDE.md` → `rules/` → `protocols/` → project
  files → `state.md` last; the Builder then reads `BUILD-BRIEF.md` as its task. Kyran's call (2026-12-13): state
  last because it holds the newest decisions; a conflict with a **rule or protocol** is flagged to Kyran (Kyran
  approved the "rule or protocol" wording).
- Additions beyond a plain rename, each with a source:
  - `builder.md`: naming rule (brief, Step 2), worded without the old name.
  - `household-agents.md` § Adding: "the Checker reviews it before its first real task" (old `main.md` process).
  - `system-manager.md`: reads each project's `CLAUDE.md`, then every file in its `rules/` and `protocols/`; full
    protected-file list incl. `.claude/` and STOP (Checker M2, N2, L3).
  - `checker.md`: reads the project files of the work it checks (Checker M2).
- Also changed: project CLAUDE.md ×7 (delegation reference dropped, reading order, state last), household
  README, BUILD-BRIEF, phase-4 note, calendar_guard message, CLAUDE.md + state.md header.
- Apart from the additions listed above, each agent's own role lines are unchanged; "System Manager" is used consistently.

## Checks (after fix round 2 and the closeout; same results after round 1)
- `test_guards.py` 47/47.
- Old-agent-name grep (capitalised, whole word), outside `notes/`: only the "risk" row in processing-pipeline.md (allowed).
- `agent-delegation` grep: only `notes/`.
- Lowercase `main`: only the git branch, Kyran's main calendar, `unittest.main()`.

## Findings
- F-2b-1 (open): shell_guard matches any `>`, so read-only commands with `2>&1`, `>>` or an email in `<…>` that
  mention `.claude` / `CLAUDE.md` / `protocols` are blocked. Fails closed; reproduced by the Checker too.
  Proposed fix: match `>` only as a redirect to a file target, plus tests.
- F-2b-2 (note): piping JSON into a hook from PowerShell 5.1 parses as empty stdin → fail-open allow. Manual
  probes must use subprocess or `test_guards.py`.
- F-2b-3 (open): system-level builds have no owning agent (`builder.md` is scoped to household). Next step:
  promote the Builder to a system agent, as the step-2 report proposed.

## Fix round 2 (Checker re-check: N1–N4, wording)
- N1: this note's "role lines verbatim" claim and grep scope corrected.
- N2: System Manager reads each project's `CLAUDE.md`, then every file in its `rules/` and `protocols/`
  (whole folders, same wording as the other agents).
- N3: rule 5 in all agent files: the gate is "changing any protected file (`protocols/`, `rules/`, `.claude/`,
  any `CLAUDE.md`)", matching the guard.
- Wording: project `protocols/` described as "how work is done in this project" (was "rules specific to…").
- Kyran decision (2026-12-13): keep the Household System Manager open; set up its framework now with general
  instructions only. Created `.claude/agents/household-system-manager.md` as a placeholder (reading order +
  Always rules, no role; does no work until Kyran defines it) and a placeholder row in `household-agents.md`.

## Closeout (final re-check lows, approved by Kyran 2026-12-13)
- P1: household agent names no longer copied into `household-system/CLAUDE.md` and the protocols README; both
  point to the roster in `household-agents.md` (single source, so new agents can't leave stale lists).
- P2: `state.md` 2026-12-13 entry updated (rounds 1 + 2, Household System Manager decision recorded).
- P3: this note's stale lines corrected.
- P6: protocols README says "household-specific protocols"; same phrase fixed in `BUILD-BRIEF.md:14`.
- P4 (tools line) and P5 (agent name) left for the role and tool-limits work.

## Not done (outside 2b scope)
- Household System Manager role: not defined (placeholder only).
- Step-2 pillar content not applied: Checker on-call status, Checker "never commits or pushes" role rule,
  precedence line for Builder/Checker.
- Push and merge: Kyran's gates.
