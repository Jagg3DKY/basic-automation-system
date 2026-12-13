---
date: 2026-12-13
step: 2b
author: Checker
work: git diff 3494bc5..step-2 (commits 199ed4a, 71fc3cd, 48c9d8a)
verdict: PASS with findings
---

# Step 2b Check

**Verdict: PASS with findings.** Every "Done when" item is met. There are no high-severity findings. Three medium findings concern reading-order consistency and personal data, and the personal data must be settled before the repo is pushed.

## Files read
- `CLAUDE.md`; `rules/engineering-and-process.md`, `rules/writing-process.md`
- `protocols/`: close-the-loop, decide-dont-interview, hooks-as-lever, media-extraction, persist-by-default, processing-pipeline, session-hygiene, show-the-thinking, structural-over-symptomatic, verify-against-reality
- `state.md` (read last)
- Sources: `notes/2026-12-12-step2b-brief.md`, `notes/2026-12-12-step2-report.md`
- Work: full `git diff 3494bc5..step-2` (all 23 files); `projects/household-system/CLAUDE.md`, `projects/household-system/protocols/household-agents.md`, `.claude/hooks/protect_protocols.py`, `.claude/settings.json`, `.gitignore`; old `main.md` at 3494bc5
- Maker's account (read after forming my view): `notes/2026-12-12-step2b-progress.md`

## Done-when results (run by me)
| Check | Result |
|---|---|
| Guard live | Confirmed by Kyran (progress note line 29, state.md line 28). The shell guard also blocked one of my own read-only commands (`2>/dev/null` + `.claude`), which is F-2b-1 reproduced. |
| `git grep -n -w Main` | Outside `notes/`: only `protocols/processing-pipeline.md:38` "Main risk" (allowed). Inside `notes/`: only the step-2 brief, check and report and the 2b brief itself (allowed). PASS |
| `git grep -n agent-delegation` | Only `notes/`. PASS |
| Lowercase `-w main` (outside notes) | The remaining hits are the git branch (`_common.py:7`, `protect_protocols.py:3`, `test_guards.py`, `CLAUDE.md:39`, `system-manager.md:10`, `state.md:27-28`), Kyran's main calendar (`secretary.md:8`, `calendar_guard.py:1,37`, `household-agents.md:18,33`, `BUILD-BRIEF.md:26`, `phase-4.md:15`, `state.md:20`) and `unittest.main()`. None refers to the agent. PASS |
| `test_guards.py` | 47/47 passed. PASS |
| Step 2 file list | Every listed file was changed as the brief asks. `system-manager.md` rule 5 has no "via". The Builder naming rule was added. `main.md` was removed. PASS |
| Step 3 | Project CLAUDE.md line 10 now reads "how all work is done." The parenthetical on lines 18-19 is dropped. The "Read first" lists are replaced with a reading order. PASS |

Safety: the only deletion is `.claude/agents/main.md`, which the brief requires (rename). Its content was carried into `system-manager.md`: routing, the briefing, ownership of `state.md`/registry, and the creation process propose → confirm → write → Checker review. The APPROVED.txt line was replaced by the guard. Nothing was moved and there are no untracked files. Only `__pycache__` is ignored. Git identity is the noreply address on all four commits. No remote is set and nothing is pushed. I found no secrets or tokens.

## Findings

**M1 (medium): project CLAUDE.md files contradict the decided reading order.**
`projects/*/CLAUDE.md:10-11` (all 7) still list `system/protocols/` (2) before `system/rules/` (3), and project `protocols/` (4) before project `rules/` (5). The 2026-12-13 decision and every agent file use rules → protocols. The agent files say "its `rules/` and `protocols/`" (for example `builder.md:16`). None of the project contracts says that `state.md` comes last. An agent or a plain session that follows the project contract reads in a different order from one that follows its agent file. The brief only asked for the line-10 wording, but the decision applies to these files too. Fix: reorder items 2/3 and 4/5 and add a `state.md`-last line, or point to the agent reading order.

**M2 (medium): the Checker and System Manager reading orders leave out the decision's "project files" step.**
`checker.md:12-16` and `system-manager.md:14-18` go CLAUDE.md → rules → protocols → state.md. The decision is CLAUDE.md → rules/ → protocols/ → **project files** → state.md. The Checker "audits any agent's output in any project" (`checker.md:7`), so without the project contract and protocols it cannot judge work against them (for example the household-agents hard rules). The System Manager routes household agents and owns the registry, yet it never reads `household-agents.md`. Fix: add "4. The `CLAUDE.md`, `rules/` and `protocols/` of the project the task is in", as the household agents have.

**M3 (medium, gate before push): personal and third-party data in tracked files.**
`secretary.md:8`, `household-agents.md:33,35`, `calendar_guard.py:5`, `test_guards.py:54,58,99` contain Kyran's personal Gmail address and his full name. `secretary.md:8` and `household-agents.md:35,41` name a third party in full ("Carrie Rich"). `projects/household-system/notes/2026-12-12-phase-2.md:6` has a Notion page URL. These were already in the baseline, so step 2b did not add them. The commits use a noreply identity to keep Kyran's email out of history, which shows the intent, but the email is still in the file contents. Before the push gate, Kyran needs to confirm that the GitHub repo is private (BUILD-BRIEF phase 3 says "Private repo"). If it might ever be public, these values need to be scrubbed first, including from the baseline commit.

**L1 (low): the progress note contains stale and contradicting claims.**
`step2b-progress.md:4` (status "waiting on Kyran to delete main.md"), `:49-50` ("Open: main.md still exists") and `:62` ("Checker review: after main.md is removed") all conflict with `:56` and commit `71fc3cd`. `:14` ("awaiting Kyran") is superseded by `:29`. `:44` says "only orchestrator name, reading order and rule 2 changed". That is not quite true: `builder.md:10` gained a rule, `household-agents.md:29-30` gained "and the Checker reviews it before its first real task", and `system-manager.md:12` merged the role rule with the precedence rule. These additions have a source (old `main.md` and the step-2 report), but the claim understates the change. The other claims check out: 70 baseline files, noreply identity, no remote, 47/47, and the grep results.

**L2 (low): wording that was never decided.**
Every agent file says "Where it disagrees with a **rule or protocol**, flag the conflict". The decision (state.md:28) says "a conflict with a protocol". The extension is reasonable, but Kyran should approve it. `builder.md:19-20` says "`state.md`, last", then lists item 6 (`BUILD-BRIEF.md`). That matches the CLAUDE.md/state.md wording "before the task", but "last" is false as written. Use "last before your task".

**L3 (low): the System Manager's protected-file list is narrower than the guard.**
`system-manager.md:10` lists "protocols, rules, agent definitions, any `CLAUDE.md`". The guard protects all of `.claude/` (hooks, settings) and STOP (`protect_protocols.py:1`). Suggested wording: "protocols, rules, anything in `.claude/`, any `CLAUDE.md`; STOP is never agent-editable".

**L4 (low): open items not tracked in state.md.**
- Step 1's "check the CLAUDE.md agents row is what Kyran wants": progress `:17` says "Kyran to confirm wording", and no confirmation is recorded.
- Step-2 pillar content from the report was not applied: Checker on-call, the "never commits or pushes" role rule, and the precedence line for Builder/Checker. Only the Builder-as-system-agent gap is logged (F-2b-3). These are outside 2b scope, but they should go in state.md NEXT so they are not lost.
- F-2b-1 is still open.

**L5 (low, info): the current Claude Code session still lists a `main` agent.**
It was loaded before `main.md` was deleted. It goes away when Kyran restarts the session from `system/`. No file change is needed.

## Writing-process scrub
The new lines reuse the existing wording: rule 5, "Agents generate, Kyran concludes", and the creation process from old `main.md`. "System Manager" is used for the role every time, with no synonyms. I found no AI-tell phrasing.

## Returned to
The maker, via the System Manager: M1, M2, L1-L3. To Kyran: M3 (push gate), L2 wording, L4.

## Re-check (fix round 1, commit 333ab72)

*2026-12-13, Checker. Work: `git diff 48c9d8a..333ab72`, and the whole step `3494bc5..step-2`.*

**Verdict: PASS with findings.** All three medium findings are closed. Every "Done when" check passes. What is left is four low findings, and none of them blocks the merge.

### Files read
- `CLAUDE.md`; `rules/` (both files); `protocols/` (all 10 files)
- Project files: all 7 `projects/*/CLAUDE.md`, `projects/*/rules/README.md` and `projects/*/protocols/README.md`; `projects/household-system/protocols/household-agents.md`
- All 7 files in `.claude/agents/`
- `state.md` (read last)
- Sources: `notes/2026-12-12-step2b-brief.md`, this report (above)
- Work: `git diff 48c9d8a..333ab72`, `git diff --stat 3494bc5..step-2`, commit metadata. Maker's account (read after forming my view): `notes/2026-12-12-step2b-progress.md`

### Earlier findings
| Finding | Status | Evidence |
|---|---|---|
| M1 | Closed | All 7 `projects/*/CLAUDE.md:9-14` are identical apart from the project name: system CLAUDE.md, then system `rules/`, system `protocols/`, project `rules/`, project `protocols/`, and `state.md` last. |
| M2 | Closed | `checker.md:16` reads the project of the checked work. `system-manager.md:18` reads each project's `CLAUDE.md` and agent roster. This is narrower than whole folders, but it fits a role that does no domain work (see N2). |
| M3 | Closed (decision) | The repo stays private: `state.md:29`, progress `:21`. No file change was needed. |
| L1 | Partly closed | The stale `main.md` claims are gone, and the status (`:4`) and Kyran's confirmation of the prompt (`:12`) are now right. One claim is still wrong (N1). |
| L2 | Closed | `builder.md:19` moves the task out of the list ("Then your task"). Kyran approved the "rule or protocol" wording (`state.md:29`). |
| L3 | Closed | `system-manager.md:10` now matches the guard: all of `.claude/`, and STOP. The same gap remains elsewhere (N3). |
| L4 | Closed | `state.md:29` lists the agents-row confirmation, F-2b-1, F-2b-3 and the step-2 pillar items. One item is missing (N4). |
| L5 | Open (info) | Restarting the session is still needed. This Checker run was itself loaded with the pre-fix `checker.md`: its reading order had 4 items and no project step. |

### Reading-order comparison
- Builder, Chef, Secretary, Stock Keeper and Treasurer (lines 13-17, Secretary 18-22) are identical: CLAUDE.md → rules → protocols → household CLAUDE.md, rules and protocols → `state.md` last.
- Checker item 4 is the checked project's files. System Manager item 4 is every project's contract and roster. Both differ from the household agents on purpose, and both still follow the decided order.
- All 7 project contracts follow the same order. `CLAUDE.md:35` and `state.md:3` ("after rules and protocols, before the task") agree with it.
- I found no contradiction.

### Done-when (run by me)
| Check | Result |
|---|---|
| `git grep -n -w Main` | Outside `notes/`, the only hit is `protocols/processing-pipeline.md:38` "Main risk", which is allowed. Inside `notes/`, the hits are in the step-2 brief, check and report, the 2b brief, and this report's table. PASS |
| `git grep -n agent-delegation` | Hits are in `notes/` only. PASS |
| Lowercase `-w main`, outside `notes/` | Every hit is the git branch, Kyran's main calendar or `unittest.main()`. `system-manager.md:10` "on `main`" is the branch. PASS |
| `test_guards.py` (Python 3.13) | 47/47 passed. PASS |

Safety: the fix round deletes nothing. There is no remote and nothing is pushed. The working tree is clean. All four step commits use the noreply identity.

### New findings
**N1 (low): one progress-note claim is still false.** `step2b-progress.md:41` says "Role lines in each agent file kept verbatim". The same note (`:34-38`) lists changes to those lines, in `builder.md:10` and `system-manager.md:10`, and `checker.md` changed as well. Drop the line or limit it to the agents the fix did not touch. A smaller point: `:45` should say "outside `notes/`", as `:46` does. Everything else in the note matches the commits: 70 baseline files, the noreply identity, no remote, `71fc3cd`, 47/47 and the grep results.

**N2 (low): the System Manager's item 4 does not fit its "read whole folders" rule.** `system-manager.md:18` reads one file from the household `protocols/`, but `:23` says "Read whole folders". "Its agent roster" also exists only for household. The other six projects have none. Suggested wording: "4. Each project's `CLAUDE.md`, and its agent roster where it has one (today only `projects/household-system/protocols/household-agents.md`)".

**N3 (low, pre-existing): the gates rule leaves out some protected files.** In all 7 agent files, rule 5 (`builder.md:26`, `system-manager.md:26` and the others) makes "changing protocols or agent definitions" a gate. The guard and `system-manager.md:10` also protect `rules/`, any `CLAUDE.md` and the hooks and settings. L3 fixed one copy of this list, not the others. In practice the guard asks Kyran on every protected edit anyway. Suggested fix: change rule 5 to "changing protected files (see the guard)", or use the `:10` list.

**N4 (low): one deferred item is not in state.md.** Progress `:59` lists the "Household System Manager proposal (step-2 report)" as not done. It is missing from the NEXT list in `state.md:29`, so it could be lost. Add it to NEXT, or record that it was dropped.

**Note:** `notes/2026-12-12-step2b-check.md` was first committed in `333ab72` by the maker. Git has no earlier copy to compare it with. Its content matches the findings that the fix round answered (M1–M3, L1–L5).

### Writing-process scrub
The fix round's lines reuse the wording that was already there, and none of it reads as AI-written. The project contracts still describe `protocols/` as "rules specific to this project" (`projects/*/CLAUDE.md:13`). Now that the item sits right below the project `rules/` item, it reads as a second rules item. "How this project's work is done" would match `system/protocols/`. This is cosmetic and pre-existing.

### Returned to
The maker, via the System Manager: N1, N2, N3 and the wording point. To Kyran: N4 (does the Household System Manager proposal stay open?) and L5 (restart the session).

## Final re-check (fix round 2, commit 2f8c13d)

*2026-12-13, Checker. Work: `git diff 333ab72..2f8c13d`; `a31d886` only adds the re-check above.*

**Verdict: PASS with findings.** N1–N4 and the wording point are closed. The placeholder matches Kyran's decision and is safe. Every "Done when" check passes. Six low findings remain, and none blocks the merge.

### Files read
- `CLAUDE.md`; `rules/` (both files); `protocols/` (all 10 files; unchanged in this step)
- Project files: all 7 `projects/*/CLAUDE.md`; `projects/household-system/rules/README.md`, `projects/household-system/protocols/README.md`, `projects/household-system/protocols/household-agents.md`
- All 8 files in `.claude/agents/`
- `state.md` (read last)
- Sources: `notes/2026-12-12-step2b-brief.md`, this report (above)
- Work: `git diff 333ab72..2f8c13d`, `git diff --stat 2f8c13d..a31d886`, commit metadata. Maker's account (read after forming my view): `notes/2026-12-12-step2b-progress.md`

### Earlier findings
| Finding | Status | Evidence |
|---|---|---|
| N1 | Closed | Progress `:41` now limits the claim to the agents the fix did not touch, and `:45` says "outside `notes/`". Remaining stale lines are in P3. |
| N2 | Closed | `system-manager.md:18` reads each project's `CLAUDE.md`, then all of its `rules/` and `protocols/`. This fits rule 2 ("Read whole folders") and uses the same wording as the other agents. |
| N3 | Closed | Rule 5 in all 8 agent files lists `protocols/`, `rules/`, `.claude/` and any `CLAUDE.md`, which matches the guard and `system-manager.md:10`. Only `system-manager.md:26` leaves out "via the System Manager", which is correct. |
| N4 | Closed | `state.md:29` NEXT now lists "define the Household System Manager's role". |
| Wording | Closed | `projects/*/CLAUDE.md:13` (all 7) reads "how work is done in this project". |
| L5 | Open (info) | The session still needs a restart. This run's agent list does not include `household-system-manager`, so the new file is not loaded yet. |

### Placeholder agent (Checker review step of agent creation)
- **Matches the decision.** `household-system-manager.md` holds the standard reading order (household variant, `:9-14`) and the 7 Always rules (`:16-23`), word for word as in the other household agents. `:7` says the role is undefined and that the agent does no work. It carries none of the role content from the step-2 report proposal (`step2-report.md:258`). Kyran's request counts as the "Kyran confirms" step (progress `:65`).
- **Safe.** The description (`:3`) ends "Do not route work here". The routing line (`household-agents.md:22-23`) does not route to it. The roster row (`:18`) gives it no data to own or read.
- **Consistent**, apart from P1, P4 and P5.

### Done-when (run by me)
| Check | Result |
|---|---|
| `git grep -n -w Main` | Outside `notes/`, the only hit is `protocols/processing-pipeline.md:38` "Main risk", which is allowed. The other hits are in the step-2 and 2b notes. PASS |
| `git grep -n agent-delegation` | Hits are in `notes/` only. PASS |
| Lowercase `-w main`, outside `notes/` | Every hit is the git branch, Kyran's main calendar or `unittest.main()`. PASS |
| `test_guards.py` (Python 3.13) | 47/47 passed. PASS |

Safety: this round deletes nothing. There is no remote and nothing is pushed. The working tree is clean. Both new commits use the noreply identity.

### New findings (all low)
- **P1: the household agent lists leave out the placeholder.** `projects/household-system/CLAUDE.md:19` and `projects/household-system/protocols/README.md:9,20` list five agents, but the roster (`household-agents.md:18`) and `.claude/agents/` have six. Add "Household System Manager (placeholder)" or note why it is left out.
- **P2: state.md does not record the new decision as a decision.** `state.md:29` still says "fix round 1 applied", and the placeholder appears only as a NEXT item ("at Kyran's request"). The decision itself is only in progress `:65`. Since `state.md` holds the newest decisions, add "Kyran decision: keep the Household System Manager open; placeholder with general instructions only", and record fix round 2.
- **P3: stale lines in the progress note.** `:36` still says the System Manager reads "each project's `CLAUDE.md` + agent roster" (now `:60`). `:43` gives checks "after fix round 1", and none are recorded for round 2. `:58` names N1–N3, but the round also closed N4.
- **P4 (info): the placeholder gets every tool.** It has no `tools:` line, like every agent file. An agent that does no work is the simplest place to start on `state.md:25` ("only the tools their tasks need"), for example with `tools: Read`. This belongs to the open tool-limits item.
- **P5 (info): the name contains `system-manager`.** Any search or name match on `system-manager` (the Builder naming rule, `builder.md:10`) also matches `household-system-manager`. Kyran can choose the name when he defines the role.
- **P6 (pre-existing, cosmetic):** `projects/household-system/protocols/README.md:13` still calls the folder "the household-specific rules", which does not match the new wording.

### Writing-process scrub
The new lines reuse the existing wording, and none of them reads as AI-written. The placeholder is short and keeps the context it needs: why it exists, that it does no work, and who decides.

### Ready to merge
Yes. There are no high or medium findings, and the Done-when checks pass. No fix rounds are left, so P1–P3 and P6 go to Kyran: he can fix them by hand or add them to `state.md` NEXT. P4 and P5 belong to the work of defining the role and limiting tools. The merge and push are Kyran's gates. Restart the session after the merge (L5).
