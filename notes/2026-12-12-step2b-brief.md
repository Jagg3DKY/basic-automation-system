---
date: 2026-12-12
step: 2b
status: ready — run in a Claude Code session started from C:\Users\kyran\system (so the guard hooks load)
supersedes: open items in notes/2026-12-12-step2-report.md
---

# Step 2b Brief: guard check, Main → system-manager, agent-delegation cleanup

## Kyran's decisions (2026-12-12)
1. **APPROVED.txt is retired.** Replaced by A+B guard (installed in `.claude/hooks/`, 47/47 tests):
   - A: every edit to a protected file (`protocols/`, `rules/`, `.claude/`, any `CLAUDE.md`) asks Kyran in a permission prompt.
   - B: once the repo exists, protected edits on `main`/`master` are blocked; work on a `step-N` branch, Kyran approves by merging.
   - `STOP` is never agent-editable. Shell writes to protected files stay blocked (use Edit/Write).
2. **`protocols/agent-delegation.md` is dropped.** Remove every reference; don't create the file.
3. **Main is renamed `system-manager`** (display name: System Manager). Nothing may refer to a "Main" agent anymore,
   including history lines. Everything the Builder builds from now on uses system-manager.
4. **`.claude/agents/` row added** to `system/CLAUDE.md` Structure table (done 2026-12-12, before the guard was confirmed live).

## Step 1 — confirm the guard is live (gate: do nothing else until this passes)
- Make one small protected edit. Kyran must see an approval prompt. If no prompt appears, STOP and report.
- Also confirm a shell write to a protected path is blocked (e.g. `New-Item .claude\agents\_probe.md`).
- Check the `CLAUDE.md` agents row from decision 4 is what Kyran wants (it went in unguarded).

## Step 2 — rename Main → system-manager
- `.claude/agents/main.md` → `.claude/agents/system-manager.md` (rename; `name: system-manager`). Use the
  proposed content in `notes/2026-12-12-step2-report.md` § main.md as the base. Its rule 5 must not route
  gates "via" itself.
- Replace "Main" (the agent) with "System Manager" in:
  - `.claude/agents/`: builder, checker, chef, secretary, stock-keeper, treasurer
  - `.claude/hooks/calendar_guard.py` line 29 (message text; re-run `test_guards.py`)
  - all 7 project `CLAUDE.md` files (app-development, education, game-development, household, investment, research, vault)
  - `projects/household-system/protocols/household-agents.md`, `projects/household-system/protocols/README.md`
  - `projects/household-system/BUILD-BRIEF.md` lines 26, 36
  - `projects/household-system/notes/2026-12-12-phase-4.md` line 6 (agent list "main")
- **Do NOT change:** "Kyran's main Google Calendar" / "main + Birthdays calendars" (a calendar, not the agent);
  "Main risk" in `protocols/processing-pipeline.md` (ordinary English); the git branch `main`.
- `builder.md`: add a rule that everything it builds names the orchestrator `system-manager` / System Manager, never Main.
- `state.md` already updated 2026-12-12.

## Step 3 — remove agent-delegation references
Same files as above; the "Read first" lists in agent files become the standard reading order from the step-2 report.
Project `CLAUDE.md` line 10 becomes "`system/protocols/`: how all work is done." Line 18–19 drop the parenthetical.

## Step 4 — git (gate: Kyran says go before any push)
`git init` in `system/` (git 2.56.1 is at `C:\Program Files\Git\cmd\git.exe`) → baseline commit on `main` →
remote `https://github.com/Jagg3DKY/basic-automation-system.git` → push (only on Kyran's go) → branch `step-2`.
Steps 2–3 may be done before git exists (guard asks per edit) or on `step-2` after (B also applies). Prefer: git first, then steps 2–3 on `step-2`, so Kyran gets both gates.

## Done when
- Guard verified live (prompt seen, shell write blocked).
- `grep -rn "\bMain\b"` over `system/` (excluding `notes/` older than this brief) returns only the allowed exceptions above.
- `grep -rn agent-delegation` returns only `notes/`.
- `test_guards.py` passes. Checker reviews the step-2 branch; report to `notes/2026-12-12-step2b-check.md`.
