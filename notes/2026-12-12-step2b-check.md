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
