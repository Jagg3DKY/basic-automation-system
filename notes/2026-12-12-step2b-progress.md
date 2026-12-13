---
date: 2026-12-12
step: 2b
status: steps 1–3 done on `step-2`; waiting on Kyran to delete main.md, then Checker; push on Kyran's go
---

# Step 2b progress

## Step 1: guard live check
- Hooks load in this session (shell_guard fired on the first command).
- Shell write blocked: `New-Item .claude\agents\_probe.md` → blocked by shell_guard. PASS
- Protected file-tool edit: CLAUDE.md `.claude/agents/` row edited via Edit. Hook verified to return
  `permissionDecision: ask` for CLAUDE.md and .claude/agents/main.md, plain allow for state.md.
  **Whether Kyran actually saw a prompt: awaiting Kyran.** (Auto mode was active; edit succeeded.)
- `test_guards.py`: 47/47 PASS.
- CLAUDE.md row changed to: "Agent definitions (system-manager, checker, project agents). Protected: each
  edit asks Kyran; blocked on `main`." (Kyran to confirm wording; it replaces the decision-4 row.)

## Findings
- F-2b-1 (shell_guard false positive): `WRITES` matches a bare `>`, so read-only commands with `2>&1`,
  `2>/dev/null`, `->` etc. that mention `.claude`/`CLAUDE.md`/`protocols` are blocked. Fails closed, so safe,
  but noisy. Proposed fix: match `>` only as a redirect to a target (`(?<![0-9&])>{1,2}\s*[^&\s]` and not `2>&1`,
  `>/dev/null`, `>$null`), plus tests. Protected file: needs Kyran's approval; fold into step-2 branch.
- F-2b-2 (test harness note): piping JSON into a hook from PowerShell 5.1 yields empty stdin parse → fail-open
  allow. Not a live-path issue (Claude Code feeds stdin directly), but manual probes must use subprocess
  (scratch probe) or test_guards.py.

## Step 1 result
Kyran confirmed the approval prompt appeared (2026-12-13). Gate PASSED.

## Git
- Repo initialised; baseline `3494bc5` on `main` (70 files, `.gitignore` added: pycache, .env, *.local.json, STOP).
- Repo-local identity: `Jagg3DKY <Jagg3DKY@users.noreply.github.com>` (keeps Kyran's email out of public
  history; vetoable before push). No remote, nothing pushed.
- Deviations from `rules/engineering-and-process.md` § Git in the baseline: message not `type: description`,
  staged with `git add -A`. Step-2 commit follows the rule.

## Steps 2–3 (on `step-2`)
- `system-manager.md` written from the step-2 report base: no "via" in rule 5, APPROVED.txt line replaced by
  the guard, creation process kept inline (propose → confirm → write → Checker reviews).
- All agents: one reading order, `CLAUDE.md` → `rules/` → `protocols/` → (project `CLAUDE.md`, `rules/`,
  `protocols/`) → `state.md` last; Builder then reads `BUILD-BRIEF.md` as its task. Kyran's call (2026-12-13):
  state last because it holds the newest decisions; a state/protocol conflict is flagged to Kyran.
- Writing rules applied: role lines kept verbatim; only orchestrator name, reading order and rule 2 changed;
  "System Manager" used consistently (no synonyms).
- Builder: naming rule added (worded without the old name so the done-when grep stays clean).
- Project CLAUDE.md ×7, household-agents.md, household README, BUILD-BRIEF, phase-4 note, calendar_guard
  message, CLAUDE.md + state.md header aligned to the new reading order.
- **Open: `.claude/agents/main.md` still exists.** Deleting is a gate and shell deletes of protected paths
  are blocked by design: Kyran removes it by hand (`! git rm .claude/agents/main.md`).

## Checks
- `test_guards.py` 47/47 PASS after the calendar_guard edit.
- Old-agent-name grep (capitalised, whole word): only "risk" row in processing-pipeline.md (allowed).
- `agent-delegation` grep: only `notes/`.
- `main.md` deleted by Kyran 2026-12-13 (`71fc3cd`).
- Lowercase `main`: only the git branch, Kyran's main calendar, `unittest.main()`.

## Not done (out of 2b scope, noted)
- Household System Manager proposal from the step-2 report: not created.
- F-2b-1 shell_guard fix: proposed only.
- Push: waits for Kyran's go. Checker review: after main.md is removed.
- F-2b-3 (role gap): system-level builds have no owning agent. `builder.md` scopes the Builder to
  `projects/household-system/`; the System Manager does no domain work. This session acted as maker for 2b
  (Kyran agreed 2026-12-13). Next step: promote the Builder to a system agent (household = one of its
  projects), as the step-2 report proposed. Agent-definition change: through the guard.
