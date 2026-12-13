---
date: 2026-12-13
step: 3
branch: step-3
brief: notes/2026-12-13-step3-brief.md
check: notes/2026-12-13-step3-check.md
---

# Step 3 Report (maker)

**Read:** `CLAUDE.md` · `rules/engineering-and-process.md` · `rules/writing-process.md` · `state.md` ·
`notes/2026-12-13-step3-brief.md` · `.claude/agents/builder.md`, `system-manager.md`, `checker.md` ·
`.claude/hooks/shell_guard.py`, `_common.py`, `test_guards.py` · `.claude/settings.json` ·
`projects/household-system/CLAUDE.md`, `BUILD-BRIEF.md`, `protocols/household-agents.md`, `protocols/README.md`.

## Changed
- **3b** `shell_guard.py`: `>`/`>>` (also `2>`, `&>`, `>|`, `>&file`) count as a write only into a file target.
  Blocked: a protected target; an unresolvable target (variable, glob, subshell) in a command that names a
  protected file; any file target when the command runs in, or changes directory into, a protected folder.
  Not writes: fd dups, null sinks, `>` inside quotes (quoted text is still scanned as its own command).
  Other write operations keep the old heuristic.
- **3b** `test_guards.py`: 23 cases, then 8 for F-3-1. 9 failed on the old guard; 5 F-3-1 cases failed before the fix. Now 78/78.
- **3a** `builder.md`: system agent, system-agent reading order with the brief's step 4. The done/fix-attempt
  rule, naming rule and 7 Always rules unchanged.
- **3a** `household-agents.md`: Builder row removed, Builder named in the system-agents intro line. Routing line unchanged.
- **3a** `state.md`: 2026-12-13 follow-up entry under the 2026-12-12 line; NEXT line shows step 3 status.

## Choices (vetoable)
- `BUILD-BRIEF.md` line 9 and `projects/household-system/protocols/README.md` also called the Builder a household
  agent; fixed, to meet the Done-when. `BUILD-BRIEF.md` `updated:` → 2026-12-13.
- `builder.md` "Owns: what its task brief names." (the brief was silent).
- `rules` now matches as a bare word, like `protocols` already did. The old `[/\\]rules[/\\]` missed
  `tee rules/c.md` and `>| rules/r.md` (blocked by neither old nor brief-era guard until now).

## Fix round 1 (from the check)
- F-3-1 (high) fixed: relative redirect after `cd`/`pushd`/`chdir`/`sl`/`Set-Location`/`Push-Location` into a
  protected folder, or with the hook event's `cwd` inside one, is blocked.
- F-3-8, F-3-9 (low) fixed: this report; state NEXT line; BUILD-BRIEF date.

## Open, for Kyran
- F-3-2: write commands not on the list (PowerShell aliases `move`/`copy`/`ri`/`ni`/`sc`/`ac`, `Rename-Item`,
  `Clear-Content`, `touch`, `git checkout --`, `curl -o`, `write_bytes`) are allowed, on `main` too. Widen?
- F-3-5: the brief's "fail-closed" vs `protocols/hooks-as-lever.md` ("any uncertainty → exit 0 (allow)"). The guard
  now blocks unclassifiable redirect targets but still allows on a crash, as every guard does.
- F-3-4: remaining false positives (quoted `>` like `awk '$3 > $2'` in a command naming a protected file;
  bare "rules"/"stop" with a write word; variable targets like `$TMP` with a protected name). Accepted as fail-closed unless you say otherwise.
- F-3-3: deliberately escaped or assembled targets get past it (on `main` too). Out of reach for a regex guard.
- F-3-6: confirm `projects/household-system/notes/2026-12-12-phase-4.md` counts as a history note; the CLAUDE.md
  agents-row wording is already on your list.
