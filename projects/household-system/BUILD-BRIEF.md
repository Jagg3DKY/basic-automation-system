---
status: draft (Kyran ratifies before the Builder starts)
updated: 2026-12-13
assigned-to: Builder
---

# Build Brief: the household system

*Packet for the Builder (a system agent, see `.claude/agents/builder.md`).*

**Write scope:** `projects/household-system/` and the household's Notion databases. Anything else is a flag
for the System Manager.

## Reading list (read before starting)
`CLAUDE.md` · `state.md` · `projects/household-system/protocols/household-agents.md` · `protocols/decide-dont-interview.md` ·
`protocols/verify-against-reality.md` · `protocols/close-the-loop.md` · `rules/engineering-and-process.md` ·
everything in `projects/household-system/` (including its `protocols/` folder for household-specific protocols).

## Goal
Build the full household system, one working phase at a time. Each phase is done only when its
check passes and a Checker has verified it.

## Phases
| # | Phase | Done when |
|---|---|---|
| 1 | Data model in Python (Room, Item, Food, StorageSystem, Recipe) | ✅ Done 2026-12-12: 7 tests pass |
| 2 | Mirror the model in Notion (Rooms, Items, Recipe Book databases; type field for subclasses) | Every class/field exists in Notion; a sample row round-trips |
| 3 | GitHub repo for protocols, briefs and the code | Private repo exists; history visible; Kyran can roll back a file |
| 4 | Agent definitions (Chef, Stock Keeper, Treasurer, Secretary; System Manager + Checker as system agents) **+ guard hooks**: STOP failsafe · calendar guard (writes only to Kyran's main + Birthdays calendars) · protocol/agent-definition protection · payment-tool deny list. All fail-open, tightly scoped (`hooks-as-lever.md`) | Kyran ratified; each guard tested twice: blocks an action it should block, allows one it should allow |
| 5 | Morning run as a scheduled task | Runs once end to end; briefing lands in Notion; problems reach Kyran's phone |
| 6 | Checker pass over phases 2–5 | Audit report with no open high-severity findings |

Order: build one agent end to end (Chef) before the others.

## When a check fails
A phase is not done until its check passes **and** the Checker verifies it.
- If the Checker finds a problem, the Builder fixes it and re-runs the check, **at most 2 attempts.**
- Still failing after 2 attempts, or the fix would touch a gate → the Builder **stops**, writes what
  failed and what it tried, and the System Manager reports it to Kyran. No later phase starts until it's resolved.
- A guard hook that fails its test is never switched on.

## Gates (stop and ask Kyran)
- Creating anything public, or anything involving money or bank data
- Deleting anything
- Writing agent definitions or other behavior-config (phase 4)
- Changing the data model beyond what Kyran has defined (new classes or fields)
- Agent names are set: Stock Keeper (inventory), Treasurer (budget)

## Open decisions (Builder may assume these defaults, recorded so they can be overruled)
- Times in minutes; room dimensions in feet; ingredient units not modeled yet
- Room on an Item is derived (`get_room()`), never stored

## Return format
After each phase: a short delta in `state.md` (done / open / next) plus a phase note in
`projects/household-system/notes/YYYY-MM-DD-phase-N.md`.
