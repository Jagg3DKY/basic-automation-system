# State

*Where things stand. Read after the rules and protocols, before the task: it holds the newest decisions. Keep small and true — update on every state change.*

**Updated:** 2026-12-13

## Current focus
- Building informational structures geared toward organizing a household.

## Active threads
- `projects/household-system/` — Python model of the household data: Room, Item, Food, StorageSystem, Recipe/Ingredient. 7 tests pass (`python -m unittest test_household`). Household-specific protocols: `projects/household-system/protocols/`. Build brief: `projects/household-system/BUILD-BRIEF.md` (draft, awaiting ratify). Design diagrams: FigJam board "Life System - Workflow" (v5 is current; v6 discarded).

## Decisions / notes
- System scaffolded 2026-06-14.
- 2026-12-12: Agents = System Manager, Chef (owns Recipe Book), Stock Keeper (inventory) + Treasurer (budget); STOP-file failsafe drafted. Notion = live data hub; GitHub planned for protocols/backups.
- 2026-12-12 (vetoable): times in minutes, room dimensions in feet, ingredient units not modeled yet.
- 2026-12-12: Agents generate, Kyran concludes; disk is the only channel between agents; Builder agent assigned to the household project.
- 2026-12-12 (draft): System Manager + Checker are SYSTEM agents (agent creation: System Manager proposes, Kyran confirms). Builder, Chef, Stock Keeper, Treasurer are HOUSEHOLD agents (`projects/household-system/protocols/household-agents.md`).
- 2026-12-13 (follow-up to the line above): the Builder is now a SYSTEM agent (step 3, F-2b-3): builds what the System Manager tasks it with, in any project; a project build follows that project's brief.
- 2026-12-12: New projects scaffolded with the same architecture (CLAUDE.md + protocols/ + rules/): game-development-system, education-system, research-system, investment-system, vault, app-development-system. household-system got CLAUDE.md + rules/ to match. No project agents yet.
- 2026-12-12: Secretary added as a household agent (calendar; System Manager <-> Secretary <-> calendar). Edits only Kyran's main + Birthdays calendars; all others view-only. Checker review pending.
- 2026-12-12: BUILD phase 2 done (Notion mirror, check passed; see projects/household-system/notes/2026-12-12-phase-2.md). TEST rows left pending Kyran's OK to delete.
- 2026-12-12: BUILD phase 3 BLOCKED: no GitHub account linked to Claude (Kyran to connect + create private repo; local git also needs delete permission for lock files).
- 2026-12-12: BUILD phase 4 done in sandbox (agents + 4 guard hooks, 13/13 tests). Needs live Windows test. See projects/household-system/notes/2026-12-12-phase-4.md.
- 2026-12-12: CHECKER: phase 2 PASS w/ findings, phase 4 FAIL. Fix attempt 1 done (35/35 tests). Build STOPPED pending Kyran decisions F3, F7-F11 (see phase-4 note). Phase 5 not started.
- 2026-12-12: Kyran decisions: Builder (maker) + Checker run locally in Claude Code; other agents get a startup protocol; scheduled cloud runs start by reading the rules. Agents get only the tools their tasks need. NEXT: design each agent's individual rules, then implement tool limits. Secretary invite/RSVP rule added (ask Kyran via System Manager; RSVP guard, 37/37 tests). Python 3.13 found on PC; hooks now use its full path. Notion structure (finding F11) paused for a joint rethink. Kyran connecting GitHub himself.
- 2026-12-12: STEP 2 handed to Builder: brief at notes/2026-12-12-step2-brief.md (pillars = System Manager, Builder, Checker on call; one reading order; precedence rule). Report -> notes/2026-12-12-step2-report.md, Checker -> notes/2026-12-12-step2-check.md.
- 2026-12-12: STEP 2 report BLOCKED (no repo, no APPROVED.txt). Kyran decisions: APPROVED.txt retired, replaced by A+B guard (per-edit approval prompt + protected edits blocked on main; installed, 47/47 tests). The planned delegation protocol file dropped: remove all references. Orchestrator renamed system-manager (System Manager) everywhere, and in all future Builder output. `.claude/agents/` row added to CLAUDE.md. Guard NOT yet confirmed live: hooks only load when Claude Code starts in system/. NEXT: notes/2026-12-12-step2b-brief.md in a session started from system/.
- 2026-12-13: STEP 2b: guard confirmed live (Kyran saw the prompt; shell write blocked). Local git: baseline on `main`, work on `step-2` (not pushed). Rename applied; delegation-protocol references removed. Kyran decision: reading order is CLAUDE.md → rules/ → protocols/ → project files → state.md last (newest decisions; a conflict with a protocol is flagged to Kyran). Progress: notes/2026-12-12-step2b-progress.md.
- 2026-12-13: Checker on step 2b: PASS with findings, 3 passes (notes/2026-12-12-step2b-check.md); fix rounds 1 + 2 applied, then a closeout of the final low findings. Kyran approved: `step-2` merged into `main` (04f98bf); remote `origin` = private repo Jagg3DKY/basic-automation-system, pushed 2026-12-13 (repo recreated as SHA-1: GitHub had made it SHA-256, which can't take a SHA-1 push and is poorly supported by third-party tools). Pushes go through Kyran (`! git push`): the auto-mode classifier blocks agent pushes of this repo. Kyran decisions: GitHub repo stays private; conflicts are flagged against a "rule or protocol"; the Household System Manager stays open, with a framework of general instructions only (placeholder agent). NEXT, all open: Kyran confirms the CLAUDE.md agents-row wording · restart the session from system/ so new agent definitions load · STEP 3 (brief: notes/2026-12-13-step3-brief.md): promote Builder to a system agent (F-2b-3) + narrow the shell guard (F-2b-1) · step-2 pillar content still unapplied: Checker on-call, Checker "never commits or pushes", precedence line for Builder/Checker · define the Household System Manager's role (placeholder agent created 2026-12-13 with general instructions only, at Kyran's request; does no work until then).
