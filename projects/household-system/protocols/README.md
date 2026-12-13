---
status: live
updated: 2026-12-12
---

# Household Protocols

Protocols that apply only to household management: food, stock, storage, budget, and how the
household agents (Builder, Chef, Stock Keeper, Treasurer, Secretary) do their jobs. Main and the Checker are
system agents defined in `system/protocols/agent-delegation.md`.

**System-wide protocols stay in `system/protocols/`** (how all work is done: decide-don't-interview,
verify-against-reality, agent-delegation including how new agents are created, etc.). This folder holds the household-specific rules that
sit on top of them. If a household protocol ever conflicts with a system protocol, the system one wins
and the conflict goes to Kyran.

## Index
| Protocol | Covers | Status |
|---|---|---|
| `household-agents.md` | Roster of household agents (Builder, Chef, Stock Keeper, Treasurer, Secretary), routing, weighting, Secretary calendar permissions | draft |

## Adding a protocol
One file per protocol, named for what it does (e.g. `restocking.md`, `labeling.md`). Add it to the
index above with its status (draft / live). New protocols start as drafts; Kyran ratifies.
