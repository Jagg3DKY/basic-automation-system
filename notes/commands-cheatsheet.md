# Commands cheat-sheet

*Living reference. Updated 2026-06-14. Windows 11 + PowerShell.*

---

## Claude Code (how you talk to me)
Type these in the prompt. `/` opens the command menu.

| Command | Does |
|---------|------|
| `/help` | List all available commands |
| `/config` | Settings UI (theme, model, voice language, etc.) |
| `/clear` | Wipe the current conversation context and start fresh |
| `/voice` | Toggle voice dictation (hold Space to record) — currently ON |
| `/fast` | Toggle Fast mode (Opus with faster output) |
| `/code-review` | Review your current changes for bugs + cleanups |
| `/init` | Generate a `CLAUDE.md` describing a codebase |
| `/loop` | Run a prompt/command on a repeating interval |
| `/schedule` | Create scheduled cloud agents (cron-style jobs) |
| `! <command>` | Run a shell command yourself; output drops into the chat |

---

## winget (install / update software)
The package manager I used for clink and VS Code.

```powershell
winget search <name>            # find a package
winget install --id <Id> -e     # install (-e = exact id match)
winget list                     # what's installed
winget upgrade                  # show available updates
winget upgrade --all            # update everything
winget uninstall --id <Id> -e   # remove
```
Useful flags for unattended installs: `--silent --accept-package-agreements --accept-source-agreements`

---

## VS Code (`code`)
*Open a NEW terminal first so `code` is on PATH.*

```powershell
code .                  # open current folder
code <file>             # open a file
code C:\Users\kyran\system   # open your system folder
code --diff a.txt b.txt # compare two files
code --list-extensions  # installed extensions
```

---

## clink (better cmd.exe — auto-injects into new cmd windows)
```cmd
clink set                       # list all settings
clink set clink.logo            # show one setting (banner is set to 'none')
clink set <name> <value>        # change a setting
clink history                   # command history
clink info                      # paths + version
```
GitHub: https://github.com/chrisant996/clink

---

## PowerShell basics
| Task | Command |
|------|---------|
| Where am I | `Get-Location` (`pwd`) |
| Go to folder | `Set-Location <path>` (`cd`) |
| List files | `Get-ChildItem` (`ls`, `dir`) |
| Read a file | `Get-Content <file>` (`cat`) |
| New folder | `New-Item -ItemType Directory <path>` (`mkdir`) |
| New empty file | `New-Item -ItemType File <path>` |
| Copy / move / delete | `Copy-Item` / `Move-Item` / `Remove-Item` |
| Find text in files | `Select-String "pattern" *.md` |
| Find files | `Get-ChildItem -Recurse -Filter *.md` |
| Open folder in Explorer | `explorer .` |

---

## git (version history — optional, not yet set up)
```powershell
git init                # start tracking a folder
git status              # what changed
git add .               # stage changes
git commit -m "message" # save a snapshot
git log --oneline       # history
git diff                # see unstaged changes
```
Run `git init` inside `C:\Users\kyran\system` if you ever want history on it.
