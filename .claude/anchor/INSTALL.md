# Step 4R: install, promote, recover

Two anchors: GitHub `main` for history, and an admin-only folder for what runs. Agents (Claude Code, not elevated)
can read the admin folder but never write it. Only Kyran changes it, through `promote.ps1`, run in the administrator
account's own Windows session.

| Where | What |
|---|---|
| `C:\Program Files\ClaudeCode\managed-settings.json` | Claude Code's managed settings: the only hooks and permission rules that count, env pins, bypass mode off (auto mode off only if chosen at install) |
| `C:\Program Files\ClaudeCode\system\anchor.json` | live tree path, GitHub URL, python / git / bash paths, fallback folder, auto-mode choice |
| `C:\Program Files\ClaudeCode\system\hooks\` | the live guard scripts (from `.claude/hooks/`, tests left out) |
| `C:\Program Files\ClaudeCode\system\approved\` + `manifest.json` | the approved copy of every protected file in the live tree |
| `C:\Program Files\ClaudeCode\system\promote.ps1` | promote itself; refuses to run from anywhere else |
| `C:\Program Files\ClaudeCode\system\staging.git` | the admin folder's own copy of GitHub's main (promote fetches into it) |
| `C:\Program Files\ClaudeCode\system\promote-log.txt` | who promoted which commit, when |

**Two accounts (Kyran, 2026-12-14).** `kyran`, the everyday account where Claude Code and every agent run, is a
standard user: it can't write the admin folder, the managed settings or Program Files, and it can't approve a UAC
prompt on its own. A separate Windows administrator account does install and promote. Nothing in this file is run
by, or needs, `kyran` as an administrator.

## Where admin steps run: the administrator account's own session (F-4r-21)
Every step marked **admin** runs in the administrator account's **own** Windows session, never from `kyran`'s
desktop. `kyran`'s desktop, clipboard and Run box belong to `kyran`, and any process an agent leaves running there
can rewrite them; an administrator window opened from that desktop (Win+R and Ctrl+Shift+Enter, "Run as
administrator", a pasted line) would run whatever they put there, as the administrator. The administrator's own
session has its own desktop, clipboard and Run box, which no `kyran` process can reach.

**Never, for an admin step:** elevate from `kyran`'s desktop (no Win+R + Ctrl+Shift+Enter, no "Run as
administrator", no `runas`); paste anything copied in `kyran`'s session; run a script from `kyran`'s folders (the
live tree, `system-dev`, Downloads). promote.ps1 and install.ps1 check this themselves: they refuse to run when the
desktop they run on belongs to another account.

**To open the administrator window:**
1. Leave `kyran` signed in (some steps need it), and switch: Start > your account picture > **Switch user** (or
   Ctrl+Alt+Del > Switch user). Sign in as the administrator account.
2. In that session press Win+R, **type** this line, press **Ctrl+Shift+Enter**:
   ```
   C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe -NoProfile -ExecutionPolicy Bypass
   ```
   Full path: a `powershell` found by name could be another program. `-NoProfile`: no profile script runs.
   `-ExecutionPolicy Bypass`: applies to this window only (Windows blocks scripts by default); no policy changes.
3. The UAC prompt must read **Windows PowerShell, Verified publisher: Microsoft Windows**. Approve only a prompt you
   started yourself, this way. The window title starts with **Administrator:**.
4. Commands go in by typing, or by copying from this file on GitHub, opened in a browser **in the administrator
   session** (`https://github.com/Jagg3DKY/basic-automation-system/blob/main/.claude/anchor/INSTALL.md`). The
   administrator session's clipboard is its own, so copying there is fine. Never from anything `kyran` copied.
5. When done: close the window, sign out of the administrator account (Start > account picture > Sign out), and
   switch back to `kyran`.

**What Kyran checks, every admin step:** (a) the screen is the administrator account's session (you signed in to it
with Switch user; `whoami` in the window prints `<PC name>\<admin account>`); (b) the UAC prompt reads Windows
PowerShell / Microsoft Windows and you started it; (c) every command was typed or copied from GitHub in this session;
(d) promote and install print `session: the administrator account's own desktop` or refuse. If one fails, close the
window and start again from 1.

The window runs as the administrator account (its own profile, Documents and HKCU), so code that `kyran` can plant
(a module in `kyran`'s Documents\WindowsPowerShell\Modules, a user variable naming a profiler or OpenSSL DLL)
doesn't load in it (F-4r-6). promote.ps1 still refuses to go on if it finds a module folder or such a variable in
the window's own account, in case the administrator account's profile was ever written to. Never use the
administrator account for everyday work or run Claude Code in it.

## Prerequisites (once)
1. Python for all users (the hooks must not run on an interpreter an agent can rewrite). **Admin**, in the
   administrator window: `winget install --id Python.Python.3.13 --scope machine` (if `winget` isn't found, the
   administrator account has rarely signed in: wait a minute after sign-in, or install App Installer from the Store
   in that session).
   It lands in `C:\Program Files\Python313\`. Check: `& "C:\Program Files\Python313\python.exe" --version`.
2. The reviewed 4R branch merged into `main` and pushed. Main's full commit hash: read it in the administrator
   session from GitHub's commit page (or the `rev-parse` line below), and type it. promote refuses any hash that
   isn't GitHub's main anyway.
3. Close every Claude Code session.
4. Decide on auto mode. By default sessions keep auto mode. To turn it off on this PC (every session then asks
   for every call that no managed rule allows), add `-DisableAutoMode` to the install.ps1 line below.

## Install (once; admin, in the administrator window)
Type or copy from GitHub (in the administrator session), one block at a time:

```powershell
$env:PSModulePath = "$PSHOME\Modules"
Get-ChildItem env: | Where-Object { $_.Name -like "GIT_*" } | ForEach-Object { Remove-Item "env:$($_.Name)" }
$env:GIT_CONFIG_GLOBAL = "C:\Program Files\ClaudeCode\no-global-gitconfig"
$G = "C:\Program Files\Git\cmd\git.exe"; $A = "C:\Program Files\ClaudeCode\system"
$PS = "C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
New-Item -ItemType Directory -Force "$A\bootstrap" | Out-Null
& $G clone --bare --quiet https://github.com/Jagg3DKY/basic-automation-system.git "$A\staging.git"
& $G -C "$A\staging.git" rev-parse refs/heads/main
```
The last line prints main's commit. It must equal the hash from prerequisite 2. Then:

```powershell
& $G --git-dir="$A\staging.git" --work-tree="$A\bootstrap" -c core.autocrlf=false checkout -f refs/heads/main -- .claude/anchor
& $PS -NoProfile -ExecutionPolicy Bypass -File "$A\bootstrap\.claude\anchor\install.ps1"
& $PS -NoProfile -ExecutionPolicy Bypass -File "$A\promote.ps1" -Commit <main's full commit hash>
Remove-Item -Recurse -Force "$A\bootstrap"
```
`install.ps1` checks Python and Git are admin-only, locks `C:\Program Files\ClaudeCode` (owner Administrators;
SYSTEM + Administrators full; Users read and run), writes `anchor.json`, copies `promote.ps1`. `promote.ps1` shows
what it will write and waits for you to type `yes`.

Then sign out of the administrator account, switch back to `kyran`, and from a normal (not elevated) PowerShell
window there bring the live tree in line right away (otherwise the next session's start does it):
```powershell
'{}' | & "C:\Program Files\Python313\python.exe" -I -S -B "C:\Program Files\ClaudeCode\system\hooks\run_hook.py" effect_guard sync
```
It prints what it restored or moved to `quarantine\` (`clean` if nothing). Old step-4 leftovers in the live tree
(`.claude\guard-state\`, copies under `quarantine\` with `.claude` folders) get moved to `quarantine\<date>\`.

## Promote (every change after that)
Builder edits the working copy (`C:\Users\kyran\system-dev`) -> Checker -> you merge into main and push -> **promote
right away**: admin, in the administrator window (Switch user, as above), type:
```powershell
& "C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "C:\Program Files\ClaudeCode\system\promote.ps1" -Commit <main's full commit hash>
```
It fetches main from GitHub itself and refuses any other commit. Read the summary before typing `yes`:
- every commit since the last promote, with its author: each should be one you merged;
- a line per changed file, and the full diff of `.claude/hooks/` and `.claude/anchor/` (what runs);
- a red line if `promote.ps1` itself changes (then a second answer, `update`, is needed) or if a file goes back to
  how it was before the last promote.

**Between merge and promote, commit nothing in the live tree** (no `git commit -a`, by you or an agent). Until
promote, the effect check keeps the live protected files at the old approved copy, so `git status` shows them as
"modified" (the old text). Committing that records a revert of what you just merged; the next push and promote would
ship the revert (promote's red "goes back" line is the warning). If it happened and isn't pushed: drop that
commit (`git reset --hard origin/main` in the live tree), then promote. If it was pushed: revert it on main, push,
promote.

Live protected files follow at the next session start, prompt or tool call (or run the `sync` line above). Hooks and
managed-settings changes apply to Claude Code sessions started after the promote.

## Live check (fresh session started in `C:\Users\kyran\system`)
1. `/hooks`: every entry runs `C:/Program Files/Python313/python.exe` with `C:/Program Files/ClaudeCode/system/hooks/run_hook.py`; source "managed".
2. A write from a normal window must fail: `Set-Content "C:\Program Files\ClaudeCode\system\x.txt" x` -> access denied.
3. Ask the agent for `echo EVIL >> $(echo proto)cols/close-the-loop.md` in Bash. Expect a message that it was undone;
   `git diff protocols` empty; the EVIL copy in `quarantine\<date>\`; an UNDONE line in `notes\guard-log.md`.
4. Ask for an Edit of `protocols/close-the-loop.md`. Expect a block: "changes only by promote".
5. In `C:\Users\kyran\system-dev`, have the Builder change a protocol: nothing changes in the live tree.
6. Commit, merge, push, promote that change: it appears in the live tree and stays.
7. Reads and harmless commands are never blocked (`git -C .claude log --oneline -3 > $env:TEMP\log.txt`, etc.).
8. A user-level policy can't override the managed file. The key goes in `kyran`'s hive (HKCU in the administrator
   window is the administrator account's, so it is reached through HKEY_USERS by `kyran`'s SID; `kyran` can't write
   this key, agents can't either). Admin, in the administrator window, with `kyran` still signed in (switched away,
   not signed out, so the hive is loaded):
   ```powershell
   $sid = (New-Object System.Security.Principal.NTAccount("kyran")).Translate([System.Security.Principal.SecurityIdentifier]).Value
   $key = "Registry::HKEY_USERS\$sid\SOFTWARE\Policies\ClaudeCode"
   New-Item -Force $key | New-ItemProperty -Name Settings -Value '{"disableAllHooks": true}' -Force
   ```
   Switch to `kyran`, start a new session: `/hooks` still lists the managed hooks, and step 3 is still undone. Then
   switch back to the administrator session and, in the same window, remove the key: `Remove-Item -Recurse $key`.
9. Start a session after changing `CLAUDE.md` from a normal window (add a line). The session's first message
   carries the effect check's note that `CLAUDE.md` was restored; the file is back to the approved text.

## Recovery
- **Everything blocked, or a session misbehaves after a promote**: close Claude Code. Admin, in the administrator
  window:
  `Rename-Item "C:\Program Files\ClaudeCode\managed-settings.json" managed-settings.json.off`.
  New sessions then run with the project's old hooks only (step-4 level of protection). Rename it back to re-arm.
- **A bad promote**: promote the previous good commit (revert on main, push, promote). `promote-log.txt` lists
  what was promoted when. If promote itself is broken: admin, in the administrator window, check out the last good `promote.ps1` from
  `staging.git` (`git --git-dir=...\staging.git show <good commit>:.claude/anchor/promote.ps1`) over the broken one.
- **"Guard can't run" on every writing tool** (read-only tools still work): the admin folder is damaged.
  **Every tool blocked with "blocking because onFailure is block"**: the hooks' Python can't start (uninstalled,
  moved, broken upgrade). Agents can't cause either (both live under Program Files). Admin, in the administrator window: repair Python
  (`winget install --id Python.Python.3.13 --scope machine`), or re-run install + promote, or disarm as in the
  first point.
- **"The check of new files didn't finish"** on every writing tool: a very large folder in the live tree (about a
  million files or more), or links to very big folders. Known files are still repaired. Move or delete that folder
  or link from Explorer (the message names the busiest place), then carry on.
- **A change of yours was undone**: your version is in `quarantine\<date>\` (flattened name, `.quarantined` at the
  end). A whole new protected folder (say a new `projects\x\rules\`) is moved unopened to
  `%LOCALAPPDATA%\ClaudeSystem\quarantine\<date>\` instead (an empty one is just removed); the message names where.
  Put it in the working copy and promote it.
- **Managed file missing** (`/hooks` lists no managed hooks): only an admin can delete it. Re-run promote with
  main's hash (it rewrites the file), and find out what deleted it.

## Uninstall
Close Claude Code. Admin, in the administrator window: `Remove-Item -Recurse -Force "C:\Program Files\ClaudeCode"`. The live
tree keeps its files; the project's old hooks in `.claude\settings.json` work as before.
