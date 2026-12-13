# CLAUDE.md: Household System

*Project contract. Read after `system/CLAUDE.md`, which always applies.*

## Scope
Household management: food, stock, storage, budget.

## What applies here (in order)
1. `system/CLAUDE.md`: the overall contract.
2. `system/rules/`: engineering and writing rules.
3. `system/protocols/`: how all work is done.
4. `household-system/rules/`: standing conventions specific to this project.
5. `household-system/protocols/`: how work is done in this project.
6. `system/state.md`, last: it holds the newest decisions. Where it disagrees with a rule or protocol, flag the conflict to Kyran.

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
