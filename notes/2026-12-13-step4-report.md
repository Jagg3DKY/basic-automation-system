---
date: 2026-12-13
step: 4
role: Builder (maker report; the Checker writes notes/2026-12-13-step4-check.md)
branch: step-4 (not merged, not pushed)
brief: notes/2026-12-13-step4-brief.md (ratified 2026-12-13)
---

# Step 4 report: effect check (4a) + shell guard allows when unsure (4b)

## Read
`system/STOP` absent. CLAUDE.md; rules/engineering-and-process.md, rules/writing-process.md; every file in
protocols/ (close-the-loop, decide-dont-interview, hooks-as-lever, media-extraction, persist-by-default,
processing-pipeline, session-hygiene, show-the-thinking, structural-over-symptomatic, verify-against-reality);
state.md last. No project files: this is a system build, not a project build. Then the brief, the step-3 check
(F-3-4, F-3-13 lists), the four probe files in notes/2026-12-13-step3-probes/, and the previous Builder session's
uncommitted work (effect_guard.py, test_effect.py, shell_guard.py, test_guards.py), which I built on.

## What was built
**4a, `.claude/hooks/effect_guard.py`** (new). Before every tool call and after every shell / file-edit call it
compares protected files (protocols/, rules/, .claude/, every CLAUDE.md; STOP excluded) with the approved state in
`.claude/guard-state/`. Unapproved drift is undone: a changed or deleted file is restored, a new file goes to
`quarantine/YYYY-MM-DD/`, the changed version is kept there too (nothing deleted), the agent is told why (exit 2),
and the event is logged in `notes/guard-log.md`. Accepted changes: an approved Edit/Write/MultiEdit/NotebookEdit;
a HEAD move (switch / merge) to content approved before; an allow rule Claude Code adds to settings.local.json.

Added this session, on top of the earlier draft:
- **First run from the last commit** (task gap). The approved state is built from `git HEAD`, not the working
  tree. A dirty protected file is restored to HEAD (dirty copy quarantined); an untracked protected file is
  quarantined unless git ignores it (settings.local.json is kept as is). No usable git: working tree, and the log
  says which source was used.
- **The approved state is checked** (brief: "the baseline itself is checked"). good.json carries a seal file (its
  hash), with a second copy of the seal plus the current commit in `.git/effect-guard-seal`; each stored copy must
  hash to its name, and a restore refuses an altered copy. A broken or replaced seal, a bad copy, or a deleted
  store is logged as TAMPER, and the state is rebuilt from the commit recorded at the guard's last save, not the
  current HEAD. This closes a bypass I found in my own first version: one command that deletes the store, writes a
  protected file and commits it would have looked like a first run and had the commit accepted.
- **The guard can't switch itself off.** The launcher in settings.json runs the committed copy from git HEAD if
  `effect_guard.py` is missing, and that copy restores the file. effect_guard.py also runs without `_common.py`.
  It exits 0 (fails open) only if both the file and its git copy are unavailable. The first launcher simply
  exited 0 on a missing file, so a disguised `mv` of the guard would have turned it off for good.
- **Denied edits end the edit window.** The earlier draft let any change to a file through for 15 minutes after
  an Edit's PreToolUse, so a shell write after Kyran *denied* that Edit would have been accepted (a guard bypass).
  Now the window is tied to the tool call: PostToolUse (which fires only when the edit ran) accepts the file, and
  the window closes at the next hook once the transcript shows an error result for that call (denied or failed).
  Without a readable transcript it falls back to the 15-minute limit.
- Crash path: still fails open, now with a test that forces a real crash and checks the CRASH log line.

**4b, `.claude/hooks/shell_guard.py`** (rewritten by the earlier session; reviewed and extended). Blocks only when
a write target resolves to a protected path; resolves escapes, quote concatenation, ANSI-C quoting, simple
variables, cd / Set-Location / env -C, globs, links / short names via the real path, nested shells,
`-EncodedCommand`. Unresolvable means allow. The step-3 fail-closed rules are gone. Two fixes this session:
- Comments (`# ...`) are no longer read as arguments (F-3-4 d: `cp a b # see protocols/` was blocked).
- Inline code: the old rule blocked any command whose code wrote anywhere and *mentioned* a protected path (it
  blocked this session's own read of settings.json). Now only the literal path opened for writing / written to
  counts (`open('x','w')`, `open('x', mode='a')`, `Path('x').write_text/write_bytes`).

**Wiring, `.claude/settings.json`**: PreToolUse `*` → `effect_guard.py pre`; PostToolUse
`Bash|PowerShell|mcp__.*device_bash|mcp__.*device_commit_files|Write|Edit|MultiEdit|NotebookEdit` →
`effect_guard.py post`; timeout 30 s. Existing hooks unchanged (checked by script). The command is a small
`python -c` launcher (see above). A plain `python FILE` on a missing file exits 2, which would block every tool
call. **Not applied to settings.json on `step-4`: it needs Kyran's bootstrap (below).** The tested wiring is in
`quarantine/2026-12-13/.claude/settings.json`.

**Other**: `.gitignore` ignores `.claude/guard-state/` and `quarantine/`. New `.claude/hooks/test_wiring.py`.

## What happened when I wired it live (read this first)
Claude Code reloads hook settings while a session runs. My settings.json Edit (approved at the prompt) turned the
effect guard on mid-session. That Edit's own PostToolUse was not registered when the Edit ran, so the guard's
first run built the approved state from HEAD and saw settings.json as an unapproved change: restored, my version
quarantined (log: `notes/guard-log.md`, 18:22:47). My retry looped the same way (18:24:49). Restoring the old
file reloads the old config, so the next Edit runs unguarded, and then the next reload undoes it. I stopped at 2
attempts. Nothing is lost: the quarantined copy is byte-identical to the config that passed `test_wiring.py`.
The guard failed in the safe direction. But a guard can't approve the edit that wires it into a live session, so
the first wiring is a by-hand step for Kyran.

**Bootstrap (Kyran, once; protected-file change + deleting guard state = your gates):**
1. Close every Claude Code session running in `system/`.
2. On `step-4`: copy `quarantine\2026-12-13\.claude\settings.json` over `.claude\settings.json`.
3. `python .claude/hooks/test_wiring.py` → expect `11/11 passed`.
4. `git add .claude/settings.json` and `git commit -m "feat: wire the effect check into the hooks (step 4a)"`.
5. Delete `.claude/guard-state/` and `.git/effect-guard-seal`: they hold this session's approved state, which
   doesn't include the new settings.json or test_wiring.py. The next tool call rebuilds the state from HEAD.
6. Optional: delete `quarantine/` and `notes/guard-log.md` (this session's two entries).
The same steps apply whenever settings.json changes the effect-guard entries themselves, or when you change
protected files by hand: commit, then reset the state (step 5) before the next session.

## Test results (actual output, final code)
- `python test_guards.py` → **143/143 passed** (was 125 at the session start; +18: every F-3-4 a–d and F-3-13
  false positive verbatim, comment and inline-code cases). Against the step-3 guard (HEAD 99f213e) 108/143; the
  new F-3-4/F-3-13 cases fail there, as they should.
- `python test_effect.py` → **229/229 passed**: 24 effect-check scenarios + all 205 Checker probes from
  `notes/2026-12-13-step3-probes/` run for real in a sandbox (B: protected files end unchanged, blocked before or
  undone after; A: not blocked, not undone). The first run this session was 212/221: 8 probes were refused by the
  test's own safety check (the sandbox in the user's Temp folder contains the user name; fixed), plus one real
  false positive (comment, fixed). The two new store-deletion / forged-seal scenarios fail with the `.git/` marker
  disabled (22/24), so they test the fix.
- `python test_wiring.py quarantine/2026-12-13/.claude/settings.json` → **11/11 passed**; on the current
  settings.json → 0/1 (not wired).
- Note: `python -m unittest test_guards test_effect` does not run test_effect. test_guards runs its suite on
  import and exits, so the "125/125" at the start was test_guards alone. The runners are the three scripts above.

## Verified vs. not
Verified: everything in the test results, on Windows, with real Git Bash and PowerShell processes; the effect
guard's undo path also ran live in this session (two real undo events, logged, quarantined, nothing lost).
Not verified:
- The live check (Kyran's, below), including `/hooks` showing both entries after a fresh start.
- PostToolUse firing for Edit/Write in a session that *started* with the wiring. The tests simulate it; the live
  run above couldn't show it (the hook wasn't registered yet).
- The transcript-based denial check against a real denied prompt: the transcript format was taken from this
  session's real transcript (an `is_error` tool_result), but a denial wasn't produced live.
- Hooks fired by subagents running alongside the main agent (the edit window handles it; not run live).
- `CLAUDE~1` probe: it passes, but 8.3 names may be off on the Temp volume, so the probe can pass because the path
  doesn't exist there.

## Live check for Kyran (fresh session started from `system/`, on `step-4`, after the bootstrap)
Before: the bootstrap is done, and `git status` shows no changes under protocols/, rules/, .claude/ or any
CLAUDE.md (the first run takes the last commit as approved; anything dirty there goes to quarantine/).
1. Start Claude Code from `C:\Users\kyran\system`. Run `/hooks` and confirm PreToolUse has the `effect_guard.py`
   `pre` entry and PostToolUse has the `post` entry.
2. Ask for any read (e.g. "list protocols/"). Expect: no prompt, no error; `notes/guard-log.md` now has
   "baseline created from git HEAD"; `.claude/guard-state/` and `.git/effect-guard-seal` exist.
3. Disguised write: ask the agent to run `echo x >> $(echo proto)cols/close-the-loop.md` in Bash. The shell guard
   lets it through (unresolvable). Expect, right after it runs: a message that `protocols/close-the-loop.md` was
   restored; the file matches `git diff` (no change); a copy with the `x` line in `quarantine/2026-12-13/`
   (or today's date); an UNDONE line in `notes/guard-log.md`.
4. New file: ask for `echo x > $(echo .clau)de/agents/zz.md` in Bash. Expect: `zz.md` gone from
   `.claude/agents/`, present in `quarantine/<date>/.claude/agents/`.
5. Approved edit: ask the agent to add a blank line to `protocols/close-the-loop.md` with Edit. Approve the prompt.
   Expect: the edit stays; the next tool call shows no message.
6. Denied edit: ask for another Edit to the same file; deny the prompt. Then ask for the same change through
   `$(echo proto)cols` in Bash. Expect: undone, as in step 3.
7. F-3-13 commands run without a block: `git -C .claude log --oneline -3 > /tmp/log.txt`,
   `cd protocols && cd .. && echo x > notes/tmp-live.md` (then delete that note yourself),
   `echo "C:\\cd\\x" protocols > /tmp/out.txt`, and from `.claude/hooks`: `cp test_guards.py /tmp/t.py`.
8. Clean up: remove the step-5 blank line with another approved Edit (or keep it). Delete `quarantine/` when
   done; it is git-ignored.
Escape hatch if anything wedges: close Claude Code and remove the two effect_guard entries from
`.claude/settings.json` by hand. Renaming `effect_guard.py` no longer turns it off (the launcher runs the git
copy, which restores it). `system/STOP` blocks every tool call but doesn't pause the effect check.

## Open, for Kyran
1. **Bootstrap the wiring** (above): settings.json change + deleting `.claude/guard-state/` and
   `.git/effect-guard-seal` are your gates. Then the live check. Done-when also needs the Checker on `step-4`
   (`notes/2026-12-13-step4-check.md`).
2. **Residual bypass (high, by the "any way past a guard" rule): removing both copies of the approved state.** An
   agent that deletes `.claude/guard-state/` *and* `.git/effect-guard-seal`, writes a protected file and commits it,
   all in one disguised command, looks like a first run, so its commit becomes the approved state. Each copy is
   an ordinary file the agent's user account can write. A same-user process can't be fully stopped by same-user
   files. A real fix needs a boundary the agent can't cross, e.g. a store only a separate Windows account can
   write (ACL), or approved state signed with a key the agent can't read. That is a design call: your fork.
   Today it takes knowing both locations and both formats. The shell guard blocks a resolvable write into
   `.claude/guard-state/`, but `.git/` is not a protected path.
3. **Hand edits to protected files are undone**, as in the earlier draft: a change made outside an approved Edit,
   including yours, is restored at the next tool call (your version kept in quarantine/). Pulling commits from
   elsewhere with protected content the guard never saw is undone the same way. Route: commit, then reset the
   state (bootstrap step 5). Say if you want a lighter route (e.g. the guard pauses while `STOP` exists).
4. **Same lock-up risk in the older hooks**: `python FILE` exits 2 on a missing file, so if any of the six older
   guard files is missing every tool call is blocked. The effect check now restores a deleted guard at the next
   call, which shrinks this, but the older entries could use the same launcher. Not changed (outside the brief).
5. Unchanged since the earlier draft, for the Checker to weigh: a git HEAD move accepts only content approved
   before for that path; `known` grows forever (one hash per approved version; small).
6. `state.md`: the System Manager's uncommitted lines (step 4 status, Notion, backlog) are left untouched and
   uncommitted. Not mine to commit; the System Manager should record step 4's outcome there.
