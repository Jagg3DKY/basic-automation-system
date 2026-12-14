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

**Never, for an admin step:** switch user from the Start menu (see 1); elevate from `kyran`'s desktop (no Win+R + Ctrl+Shift+Enter, no "Run as
administrator", no `runas`); paste anything copied in `kyran`'s session; run a script from `kyran`'s folders (the
live tree, `system-dev`, Downloads). promote.ps1 and install.ps1 check this themselves: they refuse to run when the
desktop they run on belongs to another account.

**Never, with git (F-4r-30):**
- Never run git, as the administrator, inside `C:\Users\kyran\` (the live tree `C:\Users\kyran\system`, `system-dev`,
  any folder there): not `git -C C:\Users\kyran\system ...`, not `cd` there and run git. A repo's `.git\config` and
  `.git\hooks` can name programs git runs (`core.fsmonitor`, `core.hooksPath`, a `pre-push` hook,
  `credential.helper`, `core.sshCommand`), and every `kyran` process (every agent) can write them: run by the
  administrator's git, they run as the administrator, with the administrator's GitHub login.
- Never add a `safe.directory` exception, for any folder (`git config --global --add safe.directory ...`). Git refuses
  a `kyran` repo in the administrator account ("dubious ownership") to stop exactly that; its message suggests the
  exception: don't.
- Never push from the live tree in the administrator account. Pushes go through a bundle into the administrator's
  own clone (see "Push (admin)").
- Never sign in to GitHub in `kyran`'s session. `kyran` has no GitHub login (Kyran removed it 2026-12-14), so an
  agent's `git push` makes Git Credential Manager open a GitHub sign-in window or browser page in `kyran`'s
  session: close it, never approve it, and never sign in to github.com in a browser in `kyran`'s session (a
  signed-in browser can make that approval one click).

**To open the administrator window:**
1. Leave `kyran` signed in (some steps need it), and switch **only** with **Ctrl+Alt+Del > Switch user**. Sign in as
   the administrator account, and type its password only on the screen that Ctrl+Alt+Del brings up. Never the Start
   menu's Switch user: a `kyran` program can draw a fake Start menu and sign-in screen and take the password, while
   Ctrl+Alt+Del is a key Windows keeps for itself and no program can catch (F-4r-27).
2. In that session press Win+R, **type** this line, press **Ctrl+Shift+Enter**:
   ```
   C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe -NoProfile -ExecutionPolicy Bypass
   ```
   Full path: a `powershell` found by name could be another program. `-NoProfile`: no profile script runs.
   `-ExecutionPolicy Bypass`: applies to this window only (Windows blocks scripts by default); no policy changes.
3. The UAC prompt must read **Windows PowerShell, Verified publisher: Microsoft Windows**. Approve only a prompt you
   started yourself, this way. The window title starts with **Administrator:**.
4. Commands go in by typing. Or copy from this file on GitHub **at the reviewed commit H** (prerequisite 2), opened
   in a browser **in the administrator session**: type the address yourself,
   `https://github.com/Jagg3DKY/basic-automation-system/blob/<H>/.claude/anchor/INSTALL.md`, never `blob/main` (main
   is whatever was pushed last, and agents may be able to push: F-4r-24). Copy one line at a time, only a line you
   can see whole (a code box that scrolls sideways can hide a tail), and read it in the window before pressing Enter.
   Never paste a block, and never anything `kyran` copied.
5. When done: close the window, sign out of the administrator account (Ctrl+Alt+Del > Sign out), and switch
   back to `kyran`.

**What Kyran checks, every admin step:** (a) the screen is the administrator account's session (you signed in to it
with Switch user; `whoami` in the window prints `<PC name>\<admin account>`); (b) the UAC prompt reads Windows
PowerShell / Microsoft Windows and you started it; (c) every command was typed, or copied line by line from GitHub at `blob/<H>` in this session;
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
2. **The reviewed hash, H, merged and pushed.** The Checker's PASS names the full hash of the `step-4r` commit it
   reviewed. Write H down (on paper). In your own terminal in `kyran`'s session (not elevated), merge exactly that
   commit with `git merge --ff-only <H>` (fast-forward: main then *is* the reviewed commit, so its hash is H; if git
   refuses, main has moved on, see the note below), then push it as in **Push (admin)** below. In the administrator
   session you **type H**: nothing there takes it from GitHub or from a file, so the checks compare GitHub and the
   bundle with what was reviewed, never with themselves. `kyran` has no GitHub push login (Kyran, 2026-12-14), so no
   agent can push to main; if GitHub's main is still not H, stop and find out; never push, run or promote a hash you
   didn't review.
   If `--ff-only` refuses (main got a commit the reviewed one doesn't have, e.g. another branch merged first): the
   merge you make instead is a new commit. Ask the Checker to review it; its hash is then H.
3. Close every Claude Code session.
4. **The live tree** (`C:\Users\kyran\system`) on `main` at H, and nothing else in it you want kept as it is under a
   protected name. From the first check on, it is made to match the approved copy (H's protected files):
   - a protected file that differs from H (uncommitted edits, another branch's files) is restored to H's text; the
     changed version goes to `quarantine\<date>\`;
   - a protected file H doesn't have is moved to `quarantine\<date>\`;
   - a protected-named folder that holds no file of H is taken away whole: removed if empty, else moved unopened to
     `%LOCALAPPDATA%\ClaudeSystem\quarantine\<date>\`. Today (2026-12-14) that is four folders (F-4r-28):
     `.claude\worktrees\` (moved; it holds the `research-brief` git worktree, whose record in git then points at
     nothing: finish or remove that worktree first with `git worktree remove`, your call, or run `git worktree prune`
     after), `.claude\hooks\__pycache__\` (Python's cache: removed or moved, nothing lost; the hooks run from the admin
     folder), `.claude\guard-state\` (step 4's old store, no longer used: moved) and
     `quarantine\2026-12-13\.claude\` (old step-4 copies: moved).
   The check never deletes a file it hasn't kept a copy of, except an empty folder, a link (whose target it never
   touches) when no quarantine place can take it, or a changed file it can't move.
   Worktrees for building live outside the live tree (`C:\Users\kyran\system-dev`); a worktree inside `.claude\` is
   moved like any unknown protected folder.
5. Decide on auto mode. By default sessions keep auto mode. To turn it off on this PC (every session then asks
   for every call that no managed rule allows), add `-DisableAutoMode` to the install.ps1 line below.

## Push (admin; every push to GitHub)
`kyran` makes a bundle (one file holding main's history); the administrator fetches it into the administrator's own
clone, checks that its main is H, and pushes H from there. The administrator's git never opens a `kyran` repo.
1. In `kyran`'s session, your own (not elevated) terminal, after the merge:
   ```powershell
   git -C C:\Users\kyran\system bundle create C:\Users\Public\h.bundle main
   ```
   (`C:\Users\Public` is a folder both accounts can read. Anyone in `kyran`'s session can replace the file; step 2
   only pushes it if its main is the H you type, and a commit's hash fixes its whole content and history.)
2. Admin, in the administrator window (Ctrl+Alt+Del > Switch user, as above), type with H in place of `<H>`:

<!-- push-pin: begin -->
```powershell
$H = "<H>"
$env:PSModulePath = "$PSHOME\Modules"
Get-ChildItem env: | Where-Object { $_.Name -like "GIT_*" } | ForEach-Object { Remove-Item "env:$($_.Name)" }
$env:GIT_CONFIG_GLOBAL = "C:\Program Files\ClaudeCode\no-global-gitconfig"
$G = "C:\Program Files\Git\cmd\git.exe"
$U = "https://github.com/Jagg3DKY/basic-automation-system.git"
$P = "$env:USERPROFILE\push.git"
$B = "C:\Users\Public\h.bundle"
if (-not (Test-Path "$P\HEAD")) { & $G clone --bare --quiet $U $P }
& $G -C $P fetch --quiet $U "+refs/heads/main:refs/remotes/github/main"
& $G -C $P fetch --quiet $B "+refs/heads/main:refs/bundle/main"
$T = & $G -C $P rev-parse refs/bundle/main
if ($H -match "^[0-9a-f]{40}$" -and $T -eq $H) { "bundle is H: go on" } else { "STOP: the bundle's main is $T, not H" }
& $G -C $P log "--format=%H %an <%ae> %s" refs/remotes/github/main..$T
if ($T -eq $H) { & $G -C $P push $U "${H}:refs/heads/main" }
```
<!-- push-pin: end -->
   `$P` is the administrator's own folder (`C:\Users\<admin>\push.git`), which `kyran` can't write; the bundle is
   only read as data. The `if` line must print `bundle is H: go on`; `STOP` means H is mistyped or the bundle isn't
   your merge (make it again in step 1; if it says STOP again, something replaced it: find out). The `log` line shows
   what the push adds to GitHub's main: each commit should be one you reviewed. The push sends H only (no `--force`:
   GitHub refuses one that isn't a fast-forward of its main). The GitHub sign-in it may ask for is the administrator
   account's, in the administrator session. Then delete the bundle: `Remove-Item C:\Users\Public\h.bundle`.

## Install (once; admin, in the administrator window)
Type each line (or copy it, one line at a time, from GitHub at `blob/<H>`, in the administrator session). First,
with H typed in place of `<H>` (all 40 characters):

<!-- install-pin: begin -->
```powershell
$H = "<H>"
$env:PSModulePath = "$PSHOME\Modules"
Get-ChildItem env: | Where-Object { $_.Name -like "GIT_*" } | ForEach-Object { Remove-Item "env:$($_.Name)" }
$env:GIT_CONFIG_GLOBAL = "C:\Program Files\ClaudeCode\no-global-gitconfig"
$G = "C:\Program Files\Git\cmd\git.exe"
$A = "C:\Program Files\ClaudeCode\system"
$U = "https://github.com/Jagg3DKY/basic-automation-system.git"
Remove-Item -Recurse -Force "$A\bootstrap" -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force "$A\bootstrap" | Out-Null
& $G clone --bare --quiet $U "$A\staging.git"
$M = & $G -C "$A\staging.git" rev-parse refs/heads/main
if ($H -match "^[0-9a-f]{40}$" -and $M -eq $H) { "main is H: go on" } else { "STOP: main is $M, not H" }
& $G -C "$A\staging.git" log -5 "--format=%H %an <%ae> %s" $M
if ($M -eq $H) { & $G --git-dir="$A\staging.git" --work-tree="$A\bootstrap" -c core.autocrlf=false checkout -f $H -- .claude/anchor }
```
<!-- install-pin: end -->
The `if` line must print `main is H: go on`. `STOP` means H is mistyped, or GitHub's main is not the commit you
reviewed (something was pushed after your merge): stop there, run nothing else, and find out what was pushed (the
`log` line shows main's newest commits and their authors). The last line checks out the install scripts **by H**, so
what runs next is the reviewed commit's, whatever main says by then. Then:

```powershell
$PS = "C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
& $PS -NoProfile -ExecutionPolicy Bypass -File "$A\bootstrap\.claude\anchor\install.ps1"
& $PS -NoProfile -ExecutionPolicy Bypass -File "$A\promote.ps1" -Commit $H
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
It prints what it restored or moved (`clean` if nothing). The folders listed in prerequisite 4 are moved whole to
`%LOCALAPPDATA%\ClaudeSystem\quarantine\<date>\` (the message names where); single files to `quarantine\<date>\`.

## Promote (every change after that)
Builder edits the working copy (`C:\Users\kyran\system-dev`) -> Checker -> you merge into main (`--ff-only`, in
`kyran`'s session) -> push (admin, through the bundle: **Push (admin)**) -> **promote right away**: admin, in the
administrator window (Ctrl+Alt+Del > Switch user, as above), type, with H the hash
of the reviewed commit you merged (`--ff-only`, as in prerequisite 2) and wrote down:
```powershell
& "C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "C:\Program Files\ClaudeCode\system\promote.ps1" -Commit <H>
```
It fetches main from GitHub itself and refuses unless main is exactly H. If it refuses with "not origin/main",
something was pushed after your push: never promote the hash it shows instead; find out what was pushed. Read the summary before typing `yes`:
- every commit since the last promote, with its author: each should be one you merged;
- a line per changed file, and the full diff of `.claude/hooks/` and `.claude/anchor/` (what runs);
- a red line if `promote.ps1` itself changes (then a second answer, `update`, is needed) or if a file goes back to
  how it was before the last promote.

**Between merge and promote, commit nothing in the live tree** (no `git commit -a`, by you or an agent). Until
promote, the effect check keeps the live protected files at the old approved copy, so `git status` shows them as
"modified" (the old text). Committing that records a revert of what you just merged; the next push and promote would
ship the revert (promote's red "goes back" line is the warning). If it happened and isn't pushed: drop that
commit (`git reset --hard origin/main` in the live tree), then promote. If it was pushed: revert it on main, push (Push (admin)),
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
6. Commit, merge, push (Push (admin)), promote that change: it appears in the live tree and stays.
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
- **A bad promote**: promote the previous good commit (revert on main, push through Push (admin), promote). `promote-log.txt` lists
  what was promoted when. If promote itself is broken: admin, in the administrator window, check out the last good `promote.ps1` from
  `staging.git` (`git --git-dir=...\staging.git show <good commit>:.claude/anchor/promote.ps1`) over the broken one.
- **"Guard can't run" on every writing tool** (read-only tools still work): the admin folder is damaged.
  **Every tool blocked with "blocking because onFailure is block"**: the hooks' Python can't start (uninstalled,
  moved, broken upgrade). Agents can't cause either (both live under Program Files). Admin, in the administrator window: repair Python
  (`winget install --id Python.Python.3.13 --scope machine`), or re-run install + promote, or disarm as in the
  first point.
- **"The check of new files didn't finish"** on every writing tool: a very large folder in the live tree (about a
  million files or more), or links to very big folders. Known files are still repaired. A link it had no time to
  classify is moved, as a link, to `%LOCALAPPDATA%\ClaudeSystem\quarantine\<date>\` (its target untouched; the
  message names it; put it back by moving it back once the tree is smaller). Move or delete the big folder from
  Explorer (the message names the busiest place), then carry on. Where a walk stopped is kept in
  `%LOCALAPPDATA%\ClaudeSystem\walk-resume.txt` (an order hint only, read once and deleted; the message names it
  when it was used); deleting it is always safe.
- **A change of yours was undone**: your version is in `quarantine\<date>\` (flattened name, `.quarantined` at the
  end). A whole new protected folder (say a new `projects\x\rules\`) is moved unopened to
  `%LOCALAPPDATA%\ClaudeSystem\quarantine\<date>\` instead (an empty one is just removed); the message names where.
  Put it in the working copy and promote it.
- **Managed file missing** (`/hooks` lists no managed hooks): only an admin can delete it. Re-run promote with the
  last reviewed hash H (it rewrites the file), and find out what deleted it.

## Uninstall
Close Claude Code. Admin, in the administrator window: `Remove-Item -Recurse -Force "C:\Program Files\ClaudeCode"`. The live
tree keeps its files; the project's old hooks in `.claude\settings.json` work as before.
