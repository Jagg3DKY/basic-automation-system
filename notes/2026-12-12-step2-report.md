---
date: 2026-12-12
step: 2
status: BLOCKED — stop conditions met; no changes made to protected files
author: Builder
---

# Step 2 Report — Pillars and Reading Order

## Files read

1. `CLAUDE.md`
2. `state.md`
3. `rules/engineering-and-process.md`
4. `rules/writing-process.md`
5. `protocols/structural-over-symptomatic.md`
6. `protocols/verify-against-reality.md`
7. `protocols/show-the-thinking.md`
8. `protocols/persist-by-default.md`
9. `protocols/close-the-loop.md`
10. `protocols/processing-pipeline.md`
11. `protocols/session-hygiene.md`
12. `protocols/hooks-as-lever.md`
13. `protocols/media-extraction.md`
14. `protocols/decide-dont-interview.md`
15. `.claude/agents/main.md`
16. `.claude/agents/builder.md`
17. `.claude/agents/checker.md`
18. `.claude/agents/secretary.md`
19. `.claude/hooks/protect_protocols.py`
20. `.claude/hooks/_common.py`
21. `.claude/hooks/test_guards.py`
22. `projects/household-system/protocols/household-agents.md`
23. `projects/household-system/CLAUDE.md` (via system-reminder context)
24. `notes/2026-12-12-step2-brief.md`

---

## Blockers — stop conditions met

### Blocker 1 (HARD STOP): No git repository

The brief requires checking `git log` for a baseline commit on `main` before any work. Neither
condition is met:

- No `.git` directory exists in `C:\Users\kyran\system`
- `git` is not found in PATH or in standard install locations

**What Kyran needs to do:**
1. Install Git for Windows (or add it to PATH if already installed elsewhere).
2. `cd C:\Users\kyran\system`
3. `git init`
4. `git remote add origin https://github.com/Jagg3DKY/basic-automation-system.git`
5. Push a baseline commit to `main` with the current files.
6. Re-run this brief on a new `step-2` branch.

### Blocker 2: APPROVED.txt does not exist

All files in `.claude/agents/`, `protocols/`, `rules/`, and any `CLAUDE.md` are protected by
`protect_protocols.py`. The guard reads `APPROVED.txt` and blocks edits to any path not listed
there. The file doesn't exist, so no protected file can be edited.

**What Kyran needs to do:** Create `C:\Users\kyran\system\APPROVED.txt` with the paths listed
in the "Paths needed in APPROVED.txt" section below, then re-run the brief.

### Finding: `protocols/agent-delegation.md` does not exist

The brief says "Don't delete it. Mark it `status: set aside`." But the file is not present in
`protocols/`. It is referenced in every agent definition and in `household-agents.md`. It was
planned but never written.

**Decision needed:** Create it now with `status: set aside` (requires APPROVED.txt entry), or
just remove references without creating the file.

My recommendation: create it with `status: set aside` as a brief stub — the brief clearly expects
it to exist. I'll include proposed content below.

---

## Guard test result

Run before any changes were made. All 37 tests pass.

```
37/37 passed
```

No changes were made to any file; this is the pre-change baseline.

---

## Paths needed in APPROVED.txt

Kyran creates this file by hand. One relative path per line (forward slashes, relative to
`system/` root). The guard compares lowercased paths, so case doesn't matter.

```
.claude/agents/main.md
.claude/agents/builder.md
.claude/agents/checker.md
.claude/agents/secretary.md
.claude/agents/chef.md
.claude/agents/stock-keeper.md
.claude/agents/treasurer.md
.claude/agents/household-system-manager.md
protocols/agent-delegation.md
projects/household-system/protocols/household-agents.md
```

**Cannot be approved (Kyran edits by hand):**
- `CLAUDE.md`
- `projects/household-system/CLAUDE.md`
- `APPROVED.txt` itself

---

## What would change, file by file

All changes below are blocked pending the two stop conditions above. Nothing has been edited.

---

### `.claude/agents/main.md` → edit in place (rename to System Manager)

Do not delete the file; edit it. The `name:` frontmatter drives the agent identity in Claude Code.

**Proposed new content:**

```markdown
---
name: system-manager
description: System Manager. Relays information to Kyran, hands tasks to the Builder, and hands finished builds to the Checker.
---

# System Manager (system agent)
The one Kyran talks to. Routes tasks to agents, combines their reports, sends Kyran the briefing
and anything at a gate. Does no domain work itself.
- Owns: `state.md`, briefings, the agent registry.
- Creates new agents only with Kyran's confirmation. Never edits protocols or agent definitions
  without Kyran's approval in `APPROVED.txt`.

**Role rule (wins over any shared rule or protocol):** Relays decisions to Kyran; does not make them.

**Precedence:** Where a role rule is stricter than a shared rule or protocol, the role rule wins.

## Reading order (same for all pillars)
1. `CLAUDE.md`
2. `state.md`
3. Every file in `rules/`
4. Every file in `protocols/`

Read whole folders, not named lists. List every file you read at the top of your report.

## Always
1. If `system/STOP` exists, stop immediately and do nothing.
2. Follow the reading order above.
3. Agents generate, Kyran concludes. Stay inside your edge; anything outside it is a flag for the agent that owns it.
4. The disk (files / Notion) is the only channel between agents. Never rely on another agent's chat.
5. Gates go to Kyran: money, deleting anything, irreversible actions, changing protocols or agent definitions, true forks.
6. Never move money, trade or pay.
7. Report back as a delta: what changed, what was found, what's open, written where your task says.
```

---

### `.claude/agents/builder.md` → edit in place

**Proposed new content:**

```markdown
---
name: builder
description: Builder. Builds what it's tasked with, then reports the finished build to the System Manager.
---

# Builder (system agent)
Builds what the System Manager tasks it with. A build is done only when its check passes and
the Checker verifies it. Max 2 fix attempts, then stop and report.

**Precedence:** Where a role rule is stricter than a shared rule or protocol, the role rule wins.

## Reading order (same for all pillars)
1. `CLAUDE.md`
2. `state.md`
3. Every file in `rules/`
4. Every file in `protocols/`

Read whole folders, not named lists. List every file you read at the top of your report.

## Always
1. If `system/STOP` exists, stop immediately and do nothing.
2. Follow the reading order above.
3. Agents generate, Kyran concludes. Stay inside your edge; anything outside it is a flag for the agent that owns it.
4. The disk (files / Notion) is the only channel between agents. Never rely on another agent's chat.
5. Gates go to Kyran via System Manager: money, deleting anything, irreversible actions, changing protocols or agent definitions, true forks.
6. Never move money, trade or pay.
7. Report back as a delta: what changed, what was found, what's open, written where your task says.
```

---

### `.claude/agents/checker.md` → edit in place

**Proposed new content:**

```markdown
---
name: checker
status: on-call
description: Independent auditor. Wakes when the System Manager hands it a finished build, checks it from a fresh start, reports back, then sleeps. Never checks its own work.
---

# Checker (system agent — on call)
Wakes when the System Manager hands it a finished build. Checks from a fresh start without the
Builder's context. Reports back. Sleeps.
- Checks for safety and privacy problems, and for unintended deletion, creation or movement of data.
- The Builder and the Checker cannot influence each other.
- A build that fails goes back to the Builder to rebuild. A build that passes goes to Kyran;
  it is implemented only after Kyran approves.
- Reads the source and the work being checked; writes audit reports only.
- First form your own view from the source, then compare with the work.
- Report findings with severity (high / medium / low). Never fix the work yourself: return it
  to its maker via System Manager.

**Role rule (wins over any shared rule or protocol):** Never commits or pushes.

**Precedence:** Where a role rule is stricter than a shared rule or protocol, the role rule wins.

## Reading order (same for all pillars)
1. `CLAUDE.md`
2. `state.md`
3. Every file in `rules/`
4. Every file in `protocols/`

Read whole folders, not named lists. List every file you read at the top of your report.

## Always
1. If `system/STOP` exists, stop immediately and do nothing.
2. Follow the reading order above.
3. Agents generate, Kyran concludes. Stay inside your edge; anything outside it is a flag for the agent that owns it.
4. The disk (files / Notion) is the only channel between agents. Never rely on another agent's chat.
5. Gates go to Kyran via System Manager: money, deleting anything, irreversible actions, changing protocols or agent definitions, true forks.
6. Never move money, trade or pay.
7. Report back as a delta: what changed, what was found, what's open, written where your task says.
```

---

### `.claude/agents/household-system-manager.md` → new file (proposal)

This is a proposal; Kyran confirms before it goes live.

**Proposed content:**

```markdown
---
name: household-system-manager
description: Household System Manager. Plays the System Manager role for the household project: relays information to Kyran, hands tasks to household agents, hands finished builds to the Checker.
status: proposal (Kyran confirms)
---

# Household System Manager (household system agent — proposal)
The System Manager's counterpart for the household. Routes tasks to household agents (Builder,
Chef, Stock Keeper, Treasurer, Secretary), combines their reports, and surfaces decisions and
gate items to Kyran. Does no domain work itself.

**Role rule (wins over any shared rule or protocol):** Relays decisions to Kyran; does not make them.

**Precedence:** Where a role rule is stricter than a shared rule or protocol, the role rule wins.

## Reading order
1. `CLAUDE.md`
2. `state.md`
3. Every file in `rules/`
4. Every file in `protocols/`
5. `projects/household-system/CLAUDE.md`
6. `projects/household-system/protocols/household-agents.md`

Read whole folders, not named lists. List every file you read at the top of your report.

## Always
1. If `system/STOP` exists, stop immediately and do nothing.
2. Follow the reading order above.
3. Agents generate, Kyran concludes. Stay inside your edge; anything outside it is a flag for the agent that owns it.
4. The disk (files / Notion) is the only channel between agents. Never rely on another agent's chat.
5. Gates go to Kyran: money, deleting anything, irreversible actions, changing protocols or agent definitions, true forks.
6. Never move money, trade or pay.
7. Report back as a delta: what changed, what was found, what's open, written where your task says.
```

---

### `protocols/agent-delegation.md` → new file (set aside)

This file is referenced by all agent definitions but does not currently exist. Create it as a
stub with `status: set aside`.

**Proposed content:**

```markdown
---
status: set aside
set-aside-date: 2026-12-12
reason: Superseded by step-2 pillar design. Agent reading order and creation rules now live in each agent definition.
---

# Agent Delegation (set aside)

This file is set aside as of 2026-12-12 and is no longer referenced by agent definitions.

The reading order, role rules, and agent creation process that this file was intended to hold
have been superseded by the pillar definitions in `.claude/agents/`.

Do not delete this file; it records the original design intent for reference.
```

---

### `.claude/agents/secretary.md` → edit in place

Changes: "Main" → "System Manager" in description, body, and rule 5.

---

### `.claude/agents/chef.md`, `stock-keeper.md`, `treasurer.md` → edit each in place

Changes: "Gates go to Kyran via Main" → "via System Manager" in rule 5.
Also remove `protocols/agent-delegation.md` from each "Read first" list; replace with the
standard reading order.

---

### `projects/household-system/protocols/household-agents.md` → edit in place

Changes:
- Header note: remove "Follows `system/protocols/agent-delegation.md`..." line; this file is now set aside.
- Roster: add Household System Manager row (proposal).
- Routing: "Anything crossing edges → System Manager splits it."
- Adding agents section: "System Manager proposes, Kyran confirms, System Manager adds the agent to this roster."
- Secretary section: "Information flows **System Manager ↔ Secretary ↔ calendar**."
  "until Kyran gives permission, asked through System Manager."
  "the Secretary asks first (through System Manager)."

---

### `state.md` → review only (not protected)

`state.md` is not in a protected directory and can be edited without APPROVED.txt. However, the
brief says no file should say "Main" except where it records history. All "Main" references in
`state.md` appear in the decisions/notes section, which is a historical record. They can stay.

If Kyran prefers to update them for consistency, the lines to change are 15, 17, 25.

---

## Proposed CLAUDE.md text

### `projects/household-system/CLAUDE.md` (Kyran pastes this in)

This file has two references to "Main" and one to `agent-delegation.md`. Proposed replacement:

```markdown
# CLAUDE.md: Household System

*Project contract. Read after `system/CLAUDE.md`, which always applies.*

## Scope
Household management: food, stock, storage, budget.

## What applies here (in order)
1. `system/CLAUDE.md`: the overall contract.
2. `system/protocols/`: how all work is done.
3. `system/rules/`: engineering and writing rules.
4. `household-system/protocols/`: rules specific to this project.
5. `household-system/rules/`: standing conventions specific to this project.

If a project protocol or rule conflicts with a system one, the system one wins and the conflict goes to Kyran.

## Agents
Builder, Chef, Stock Keeper, Treasurer, Secretary: see `protocols/household-agents.md`. New agents are created only through the System Manager, with Kyran's confirmation.

## Structure
| Path | Holds |
|------|-------|
| `CLAUDE.md` | This contract |
| `protocols/` | Project-specific protocols (index in its README) |
| `rules/` | Project-specific rules (index in its README) |
| `household/`, tests, `example.py` | The Python data model |
| `BUILD-BRIEF.md` | The Builder's assignment |

## Working defaults
- Dates always `YYYY-MM-DD`.
- Record starts, finishes and decisions for this project in `system/state.md`.
```

### `system/CLAUDE.md`

The system-level CLAUDE.md does not mention "Main" or any agent names, so no rename is needed.
The only change that would improve it is adding a `.claude/agents/` row to the Structure table,
so the agent definitions are visible in the system overview. Proposed optional addition to the
table:

```
| `.claude/agents/` | Agent definitions. Protected; edit only with Kyran's approval in `APPROVED.txt`. |
```

Kyran decides whether to add this row.

---

## What is still open

| # | Item | Decision needed |
|---|------|----------------|
| 1 | Git | Install git + init repo + push baseline commit to main before re-running brief |
| 2 | APPROVED.txt | Kyran creates the file with the paths listed above |
| 3 | `protocols/agent-delegation.md` missing | Confirm: create as set-aside stub (recommended), or just remove references without creating the file |
| 4 | Household System Manager | Confirm the proposal in the agent file above before it goes live |
| 5 | state.md "Main" lines | Confirm: update lines 15, 17, 25 for consistency, or leave as historical record |
| 6 | system CLAUDE.md `.claude/agents/` row | Optional: add the agents path to the Structure table |
| 7 | Checker review | Once changes are committed on step-2, hand to Checker per brief |
