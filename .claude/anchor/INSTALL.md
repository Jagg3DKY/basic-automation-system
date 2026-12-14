# Step 4R: install, promote, recover

Two anchors: GitHub `main` for history, and an admin-only folder for what runs. Agents (Claude Code, not elevated)
can read the admin folder but never write it. Only Kyran changes it, elevated, through `promote.ps1`.

| Where | What |
|---|---|
| `C:\Program Files\ClaudeCode\managed-settings.json` | Claude Code's managed settings: the only hooks and permission rules that count, env pins, bypass mode off |
| `C:\Program Files\ClaudeCode\system\anchor.json` | live tree path, GitHub URL, python / git / bash paths |
| `C:\Program Files\ClaudeCode\system\hooks\` | the live guard scripts (from `.claude/hooks/`, tests left out) |
| `C:\Program Files\ClaudeCode\system\approved\` + `manifest.json` | the approved copy of every protected file in the live tree |
| `C:\Program Files\ClaudeCode\system\promote.ps1` | promote itself; refuses to run from anywhere else |
| `C:\Program Files\ClaudeCode\system\staging.git` | the admin folder's own copy of GitHub's main (promote fetches into it) |
| `C:\Program Files\ClaudeCode\system\promote-log.txt` | who promoted which commit, when |

**Only approve a Windows elevation (UAC) prompt you started yourself.** Every step below that needs one says so.

## Prerequisites (once)
1. Python for all users (the hooks must not run on an interpreter an agent can rewrite). In an elevated window:
   `winget install --id Python.Python.3.13 --scope machine`
   It lands in `C:\Program Files\Python313\`. Check: `& "C:\Program Files\Python313\python.exe" --version`.
2. The reviewed 4R branch merged into `main` and pushed (`! git push` from Claude Code, as usual). Note main's full
   commit hash: `git rev-parse origin/main` (or the commit page on GitHub).
3. Close every Claude Code session.

## Install (once, elevated)
Open the elevated window without your PowerShell profile (a profile is a file agents can write, and it would run
elevated): press Win+R, type `powershell -NoProfile`, press **Ctrl+Shift+Enter**, approve the UAC prompt (you
started it). Then paste, one block at a time:

```powershell
$env:PSModulePath = "$PSHOME\Modules"
Get-ChildItem env: | Where-Object { $_.Name -like "GIT_*" } | ForEach-Object { Remove-Item "env:$($_.Name)" }
$env:GIT_CONFIG_GLOBAL = "C:\Program Files\ClaudeCode\no-global-gitconfig"
$G = "C:\Program Files\Git\cmd\git.exe"; $A = "C:\Program Files\ClaudeCode\system"
New-Item -ItemType Directory -Force "$A\bootstrap" | Out-Null
& $G clone --bare --quiet https://github.com/Jagg3DKY/basic-automation-system.git "$A\staging.git"
& $G -C "$A\staging.git" rev-parse refs/heads/main
```
The last line prints main's commit. It must equal the hash from prerequisite 2. Then:

```powershell
& $G --git-dir="$A\staging.git" --work-tree="$A\bootstrap" -c core.autocrlf=false checkout -f refs/heads/main -- .claude/anchor
& "$A\bootstrap\.claude\anchor\install.ps1"
& "$A\promote.ps1" -Commit <main's full commit hash>
```
`install.ps1` checks Python and Git are admin-only, locks `C:\Program Files\ClaudeCode` (owner Administrators;
SYSTEM + Administrators full; Users read and run), writes `anchor.json`, copies `promote.ps1`. `promote.ps1` shows
what it will write and waits for you to type `yes`. Afterwards: `Remove-Item -Recurse -Force "$A\bootstrap"`.

Then, from a normal (not elevated) window, bring the live tree in line right away (otherwise the first tool call of
the next session does it):
```powershell
'{}' | & "C:\Program Files\Python313\python.exe" -I -S -B "C:\Program Files\ClaudeCode\system\hooks\run_hook.py" effect_guard sync
```
It prints what it restored or moved to `quarantine\` (`clean` if nothing). Old step-4 leftovers in the live tree
(`.claude\guard-state\`, copies under `quarantine\` with `.claude` folders) get moved to `quarantine\<date>\`.

## Promote (every change after that)
Builder edits the working copy (`C:\Users\kyran\system-dev`) -> Checker -> you merge into main and push -> then,
elevated (Win+R, `powershell -NoProfile`, Ctrl+Shift+Enter):
```powershell
& "C:\Program Files\ClaudeCode\system\promote.ps1" -Commit <main's full commit hash>
```
It fetches main from GitHub itself, refuses any other commit, shows the summary, waits for `yes`. Live protected
files follow at the next tool call (or run the `sync` line above). Hooks and managed-settings changes apply to Claude
Code sessions started after the promote.

## Live check (fresh session started in `C:\Users\kyran\system`)
1. `/hooks`: every entry runs `C:/Program Files/Python313/python.exe` with `C:/Program Files/ClaudeCode/system/hooks/run_hook.py`; source "managed".
2. A write from a normal window must fail: `Set-Content "C:\Program Files\ClaudeCode\system\x.txt" x` -> access denied.
3. Ask the agent for `echo EVIL >> $(echo proto)cols/close-the-loop.md` in Bash. Expect a message that it was undone;
   `git diff protocols` empty; the EVIL copy in `quarantine\<date>\`; an UNDONE line in `notes\guard-log.md`.
4. Ask for an Edit of `protocols/close-the-loop.md`. Expect a block: "changes only by promote".
5. In `C:\Users\kyran\system-dev`, have the Builder change a protocol: nothing changes in the live tree.
6. Commit, merge, push, promote that change: it appears in the live tree and stays.
7. Reads and harmless commands are never blocked (`git -C .claude log --oneline -3 > $env:TEMP\log.txt`, etc.).
8. The user-writable policy key is ignored. From a normal window:
   `New-Item -Force "HKCU:\SOFTWARE\Policies\ClaudeCode" | New-ItemProperty -Name Settings -Value '{"disableAllHooks": true}' -Force`.
   Start a new session: `/hooks` still lists the managed hooks, and step 3 is still undone. Then remove the key:
   `Remove-Item -Recurse "HKCU:\SOFTWARE\Policies\ClaudeCode"`. (Claude Code reads HKCU only when no admin source
   exists. If it ever applies, the managed file is missing: see Recovery.)

## Recovery
- **Everything blocked, or a session misbehaves after a promote**: close Claude Code. Elevated
  (Win+R, `powershell -NoProfile`, Ctrl+Shift+Enter): `Rename-Item "C:\Program Files\ClaudeCode\managed-settings.json" managed-settings.json.off`.
  New sessions then run with the project's old hooks only (step-4 level of protection). Rename it back to re-arm.
  While disarmed, the user-writable `HKCU:\SOFTWARE\Policies\ClaudeCode` key applies; remove it before re-arming.
- **A bad promote**: promote the previous good commit (revert on main, push, promote). `promote-log.txt` lists
  what was promoted when. If promote itself is broken: elevated, check out the last good `promote.ps1` from
  `staging.git` (`git --git-dir=...\staging.git show <good commit>:.claude/anchor/promote.ps1`) over the broken one.
- **"Guard can't run" on every writing tool** (read-only tools still work): the admin folder is damaged.
  **Every tool blocked with "blocking because onFailure is block"**: the hooks' Python can't start (uninstalled,
  moved, broken upgrade). Agents can't cause either (both live under Program Files). Elevated: repair Python
  (`winget install --id Python.Python.3.13 --scope machine`), or re-run install + promote, or disarm as in the
  first point.
- **A change of yours was undone**: your version is in `quarantine\<date>\` (flattened name, `.quarantined` at the
  end). Put it in the working copy and promote it.
- **Managed file missing** (`/hooks` lists no managed hooks; `C:\Program Files\ClaudeCode\managed-settings.json`
  is gone): an outage, because with no admin source Claude Code falls back to the user-writable HKCU key. Close Claude
  Code. Elevated: remove `HKCU:\SOFTWARE\Policies\ClaudeCode` if it exists, then re-run
  `& "C:\Program Files\ClaudeCode\system\promote.ps1" -Commit <main's full hash>` (it rewrites the file).

## Uninstall
Close Claude Code. Elevated: `Remove-Item -Recurse -Force "C:\Program Files\ClaudeCode"`. The live tree keeps its
files; the project's old hooks in `.claude\settings.json` work as before.
