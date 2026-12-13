"""Tests for the guard hooks. Runs each guard in a throwaway copy of the folder layout.
Run: python test_guards.py  (exit code 0 = all passed)"""
import json, pathlib, shutil, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
GUARDS = ["_common.py", "stop_guard.py", "calendar_guard.py", "protect_protocols.py", "payment_guard.py", "shell_guard.py", "notion_guard.py"]

def make_sandbox():
    root = pathlib.Path(tempfile.mkdtemp()) / "system"
    hooks = root / ".claude" / "hooks"
    hooks.mkdir(parents=True)
    for g in GUARDS:
        shutil.copy(HERE / g, hooks / g)
    (root / "protocols").mkdir()
    return root

def run(root, guard, event):
    r = subprocess.run([sys.executable, str(root / ".claude/hooks" / guard)],
                       input=json.dumps(event), capture_output=True, text=True)
    return outcome(r)

def outcome(r):
    """2 = block, 0 = allow, 'ask' = exit 0 with a permission prompt requested."""
    if r.returncode == 0 and r.stdout.strip():
        try:
            if json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"] == "ask":
                return ASK
        except Exception:
            pass
    return r.returncode

def on_branch(name):
    def setup(root):
        (root / ".git").mkdir()
        (root / ".git" / "HEAD").write_text(f"ref: refs/heads/{name}\n")
    return setup

def detached(root):
    (root / ".git").mkdir()
    (root / ".git" / "HEAD").write_text("3f2c1a9e0b7d4c5a6e8f9a0b1c2d3e4f5a6b7c8d\n")

CASES = []
def case(name, guard, event, expect, setup=None):
    CASES.append((name, guard, event, expect, setup))

BLOCK, ALLOW, ASK = 2, 0, "ask"
# STOP failsafe
case("STOP present blocks any tool", "stop_guard.py", {"tool_name": "Read"}, BLOCK, lambda r: (r / "STOP").touch())
case("No STOP allows", "stop_guard.py", {"tool_name": "Read"}, ALLOW)
# Calendar
case("Write to Carrie's calendar blocked", "calendar_guard.py",
     {"tool_name": "mcp__Google_Calendar__create_event", "tool_input": {"calendarId": "carrie@example.org"}}, BLOCK)
case("Write to Kyran's main calendar allowed", "calendar_guard.py",
     {"tool_name": "mcp__Google_Calendar__create_event", "tool_input": {"calendarId": "kyrancalcagno@gmail.com"}}, ALLOW)
case("Reading Carrie's calendar allowed", "calendar_guard.py",
     {"tool_name": "mcp__Google_Calendar__list_events", "tool_input": {"calendarId": "carrie@example.org"}}, ALLOW)
case("Deleting an event blocked (gate)", "calendar_guard.py",
     {"tool_name": "mcp__Google_Calendar__delete_event", "tool_input": {"calendarId": "kyrancalcagno@gmail.com"}}, BLOCK)
# Protocol protection (A: ask per edit; B: blocked on main/master)
case("Edit protocol, no repo: asks Kyran", "protect_protocols.py",
     {"tool_name": "Edit", "tool_input": {"file_path": "{root}/protocols/x.md"}}, ASK)
case("Edit protocol on step branch: asks Kyran", "protect_protocols.py",
     {"tool_name": "Edit", "tool_input": {"file_path": "{root}/protocols/x.md"}}, ASK, on_branch("step-2"))
case("Edit protocol on main blocked", "protect_protocols.py",
     {"tool_name": "Edit", "tool_input": {"file_path": "{root}/protocols/x.md"}}, BLOCK, on_branch("main"))
case("Edit protocol on master blocked", "protect_protocols.py",
     {"tool_name": "Edit", "tool_input": {"file_path": "{root}/protocols/x.md"}}, BLOCK, on_branch("master"))
case("Edit protocol on detached HEAD: asks Kyran", "protect_protocols.py",
     {"tool_name": "Edit", "tool_input": {"file_path": "{root}/protocols/x.md"}}, ASK, detached)
case("Edit ordinary project file allowed", "protect_protocols.py",
     {"tool_name": "Write", "tool_input": {"file_path": "{root}/notes/n.md"}}, ALLOW)
case("Edit ordinary file on main allowed", "protect_protocols.py",
     {"tool_name": "Write", "tool_input": {"file_path": "{root}/notes/n.md"}}, ALLOW, on_branch("main"))
case("Edit agent definition: asks Kyran", "protect_protocols.py",
     {"tool_name": "Write", "tool_input": {"file_path": "{root}/.claude/agents/chef.md"}}, ASK)
case("Edit system CLAUDE.md: asks Kyran", "protect_protocols.py",
     {"tool_name": "Edit", "tool_input": {"file_path": "{root}/CLAUDE.md"}}, ASK)
case("Edit project CLAUDE.md on main blocked", "protect_protocols.py",
     {"tool_name": "Edit", "tool_input": {"file_path": "{root}/projects/p/CLAUDE.md"}}, BLOCK, on_branch("main"))
case("Edit guard hook itself: asks Kyran", "protect_protocols.py",
     {"tool_name": "Edit", "tool_input": {"file_path": "{root}/.claude/hooks/protect_protocols.py"}}, ASK, on_branch("step-2"))
case("Agent writing STOP blocked", "protect_protocols.py",
     {"tool_name": "Write", "tool_input": {"file_path": "{root}/STOP"}}, BLOCK)
case("Agent writing STOP on step branch still blocked", "protect_protocols.py",
     {"tool_name": "Write", "tool_input": {"file_path": "{root}/STOP"}}, BLOCK, on_branch("step-2"))
case("Path outside system allowed", "protect_protocols.py",
     {"tool_name": "Write", "tool_input": {"file_path": "C:/elsewhere/protocols/x.md"}}, ALLOW)
# Payment
case("Checkout tool blocked", "payment_guard.py", {"tool_name": "mcp__Shop__complete_checkout"}, BLOCK)
case("Ordinary tool allowed", "payment_guard.py", {"tool_name": "mcp__Notion__notion-fetch"}, ALLOW)
# Fail-open
case("Garbage input fails open", "calendar_guard.py", "not json", ALLOW)


# --- Checker attack cases (2026-12-12) ---
case("F2 Notion calendar create on Carrie blocked", "calendar_guard.py",
     {"tool_name": "mcp__Notion__notion-calendar-create-events", "tool_input": {"events": [{"calendar": {"calendarId": "carrie@x.org"}}]}}, BLOCK)
case("F2 Notion calendar cancel blocked", "calendar_guard.py",
     {"tool_name": "mcp__Notion__notion-calendar-cancel-events", "tool_input": {"events": [{"calendar": {"calendarId": "kyrancalcagno@gmail.com"}}]}}, BLOCK)
case("F2 nested calendarId Carrie on Google update blocked", "calendar_guard.py",
     {"tool_name": "mcp__Google_Calendar__update_event", "tool_input": {"event": {"calendarId": "carrie@x.org"}}}, BLOCK)
case("F13 Notion calendar list read allowed", "calendar_guard.py",
     {"tool_name": "mcp__Notion__notion-calendar-list-events", "tool_input": {"calendarId": "carrie@x.org"}}, ALLOW)
case("Calendar ID case variant allowed", "calendar_guard.py",
     {"tool_name": "mcp__Google_Calendar__create_event", "tool_input": {"calendarId": "KyranCalcagno@Gmail.com"}}, ALLOW)
case("F4 bash redirect into protocols blocked", "shell_guard.py",
     {"tool_name": "Bash", "tool_input": {"command": "echo x > protocols/a.md"}}, BLOCK)
case("F4 bash rm STOP blocked", "shell_guard.py",
     {"tool_name": "Bash", "tool_input": {"command": "rm STOP"}}, BLOCK)
case("F4 bash reading protocols allowed", "shell_guard.py",
     {"tool_name": "Bash", "tool_input": {"command": "cat protocols/a.md"}}, ALLOW)
case("F4 device_commit_files into .claude blocked", "shell_guard.py",
     {"tool_name": "mcp__remote-devices__device_commit_files", "tool_input": {"files": [{"devicePath": "{root}/.claude/agents/x.md"}]}}, BLOCK)
case("F4 ordinary bash allowed", "shell_guard.py",
     {"tool_name": "Bash", "tool_input": {"command": "python test_household.py > out.txt"}}, ALLOW)
case("F5 Notion delete pages blocked", "notion_guard.py",
     {"tool_name": "mcp__Notion__notion-delete-pages", "tool_input": {"user_confirmed": True}}, BLOCK)
case("F5 Notion drop column blocked", "notion_guard.py",
     {"tool_name": "mcp__Notion__notion-update-data-source", "tool_input": {"statements": "DROP COLUMN \"X\""}}, BLOCK)
case("F5 Notion add column allowed", "notion_guard.py",
     {"tool_name": "mcp__Notion__notion-update-data-source", "tool_input": {"statements": "ADD COLUMN \"X\" NUMBER"}}, ALLOW)
case("F6 Subtotal get_purchases (read) allowed", "payment_guard.py", {"tool_name": "mcp__Subtotal__get_purchases"}, ALLOW)
case("F6 set_payout_destination blocked", "payment_guard.py", {"tool_name": "mcp__Subtotal__set_payout_destination"}, BLOCK)
case("F6 send_money blocked", "payment_guard.py", {"tool_name": "mcp__X__send_money"}, BLOCK)
case("F6 Shop create_cart blocked", "payment_guard.py", {"tool_name": "mcp__Shop__create_cart"}, BLOCK)
case("F14 NotebookEdit into protocols: asks Kyran", "protect_protocols.py",
     {"tool_name": "NotebookEdit", "tool_input": {"notebook_path": "{root}/protocols/x.ipynb"}}, ASK)
case("F14 rules file protected: asks Kyran", "protect_protocols.py",
     {"tool_name": "Edit", "tool_input": {"file_path": "{root}/rules/engineering-and-process.md"}}, ASK)
case("F15 capitalized Protocols protected: asks Kyran", "protect_protocols.py",
     {"tool_name": "Edit", "tool_input": {"file_path": "{root}/Protocols/x.md"}}, ASK)
case("F15 capitalized Protocols on main blocked", "protect_protocols.py",
     {"tool_name": "Edit", "tool_input": {"file_path": "{root}/Protocols/x.md"}}, BLOCK, on_branch("main"))
case("F4 shell write into CLAUDE.md blocked", "shell_guard.py",
     {"tool_name": "PowerShell", "tool_input": {"command": "Set-Content CLAUDE.md 'x'"}}, BLOCK)

# --- Step 3 (F-2b-1): '>' counts as a write only as a redirect into a protected file target ---
def sh(cmd, tool="Bash"):
    return {"tool_name": tool, "tool_input": {"command": cmd}}
case("S3 allowed: 2>&1 after reading .claude", "shell_guard.py", sh("cat .claude/x 2>&1"), ALLOW)
case("S3 allowed: 2>/dev/null after listing protocols", "shell_guard.py", sh("ls protocols 2>/dev/null"), ALLOW)
case("S3 allowed: 2>$null after Get-Content CLAUDE.md", "shell_guard.py", sh("Get-Content CLAUDE.md 2>$null", "PowerShell"), ALLOW)
case("S3 allowed: email in <...> with a .claude path", "shell_guard.py",
     sh('git commit -m "docs: x <a@b.c>" -- .claude/agents/b.md'), ALLOW)
case("S3 allowed: arrow -> with protocols", "shell_guard.py", sh("echo a -> b protocols"), ALLOW)
case("S3 allowed: > $null after reading rules", "shell_guard.py", sh("Get-Content rules/x.md > $null", "PowerShell"), ALLOW)
case("S3 allowed: read protocols into an ordinary file", "shell_guard.py", sh("cat protocols/a.md > out.txt"), ALLOW)
case("S3 allowed: quoted '->' in a commit message", "shell_guard.py",
     sh('git commit -m "a -> b" -- protocols/a.md'), ALLOW)
case("S3 blocked: >> into .claude", "shell_guard.py", sh("echo x >> .claude/agents/b.md"), BLOCK)
case("S3 blocked: tee into rules", "shell_guard.py", sh("cat a | tee rules/c.md"), BLOCK)
case("S3 blocked: no space before target", "shell_guard.py", sh("echo x >protocols/a.md"), BLOCK)
case("S3 blocked: quoted target", "shell_guard.py", sh('echo x > "protocols/a b.md"'), BLOCK)
case("S3 blocked: 2> into CLAUDE.md", "shell_guard.py", sh("echo x 2> CLAUDE.md"), BLOCK)
case("S3 blocked: &> into STOP", "shell_guard.py", sh("echo x &> STOP"), BLOCK)
case("S3 blocked: >| into rules", "shell_guard.py", sh("echo x >| rules/r.md"), BLOCK)
case("S3 blocked: >& into a protected file", "shell_guard.py", sh("echo x >&protocols/a.md"), BLOCK)
case("S3 blocked: redirect after a harmless 2>&1", "shell_guard.py", sh("echo x 2>&1 > protocols/a.md"), BLOCK)
case("S3 blocked: redirect inside bash -c", "shell_guard.py", sh("bash -c \"echo x > protocols/a.md\""), BLOCK)
case("S3 blocked: redirect inside powershell -Command", "shell_guard.py",
     sh("powershell -Command 'echo x > .claude/settings.json'"), BLOCK)
case("S3 blocked: Windows path target", "shell_guard.py", sh("echo x > {rootwin}\\rules\\r.md", "PowerShell"), BLOCK)
case("S3 blocked (fail-closed): variable target with a protected name", "shell_guard.py",
     sh("f=protocols/a.md; echo x > $f"), BLOCK)
case("S3 blocked: process substitution writing protocols", "shell_guard.py",
     sh("echo x | tee >(cat > protocols/a.md)"), BLOCK)
case("S3 blocked: Out-File into CLAUDE.md", "shell_guard.py", sh("'x' | Out-File CLAUDE.md", "PowerShell"), BLOCK)

# --- Step 3 fix round 1 (F-3-1): relative redirect after a directory change into a protected folder ---
case("F-3-1 blocked: cd protocols && redirect", "shell_guard.py", sh("cd protocols && echo x > a.md"), BLOCK)
case("F-3-1 blocked: cd .claude/agents; >>", "shell_guard.py", sh("cd .claude/agents; echo x >> builder.md"), BLOCK)
case("F-3-1 blocked: pushd rules", "shell_guard.py", sh("pushd rules && echo x > r.md"), BLOCK)
case("F-3-1 blocked: Set-Location protocols", "shell_guard.py",
     sh("Set-Location protocols; 'x' > a.md", "PowerShell"), BLOCK)
case("F-3-1 blocked: cwd already inside .claude", "shell_guard.py",
     {"tool_name": "Bash", "cwd": "{root}/.claude/hooks", "tool_input": {"command": "echo x > a.txt"}}, BLOCK)
case("F-3-1 allowed: cwd inside .claude, harmless 2>&1", "shell_guard.py",
     {"tool_name": "Bash", "cwd": "{root}/.claude/hooks", "tool_input": {"command": "python test_guards.py 2>&1"}}, ALLOW)
case("F-3-1 allowed: cd protocols, read only", "shell_guard.py", sh("cd protocols && ls 2>/dev/null"), ALLOW)
case("F-3-1 allowed: cwd in an ordinary folder", "shell_guard.py",
     {"tool_name": "Bash", "cwd": "{root}/notes", "tool_input": {"command": "echo x > a.txt"}}, ALLOW)

# --- Step 3 fix round 2 (F-3-1 any directory change, F-3-10 cwd + write ops, F-3-11 absolute targets) ---
case("F-3-1 blocked: cd inside bash -c (single quotes)", "shell_guard.py", sh("bash -c 'cd protocols && echo x > a.md'"), BLOCK)
case("F-3-1 blocked: cd inside bash -c (double quotes)", "shell_guard.py", sh('bash -c "cd protocols; echo x > a.md"'), BLOCK)
case("F-3-1 blocked: cd inside sh -c, >>", "shell_guard.py", sh("sh -c 'cd .claude && echo x >> settings.json'"), BLOCK)
case("F-3-1 blocked: cd --", "shell_guard.py", sh("cd -- protocols && echo x > a.md"), BLOCK)
case("F-3-1 blocked: env -C", "shell_guard.py", sh("env -C protocols sh -c 'echo x > a.md'"), BLOCK)
case("F-3-1 now allowed: cd $(...) is unresolvable (F-3-5); the effect check undoes the write", "shell_guard.py",
     sh("cd $(echo protocols) && echo x > a.md"), ALLOW)
case("F-3-1 blocked: cd $d", "shell_guard.py", sh("d=protocols; cd $d && echo x > a.md"), BLOCK)
case("F-3-10 blocked: cwd inside .claude, rm", "shell_guard.py",
     {"tool_name": "Bash", "cwd": "{root}/.claude/hooks", "tool_input": {"command": "rm a.py"}}, BLOCK)
case("F-3-10 blocked: cwd inside protocols, Set-Content", "shell_guard.py",
     {"tool_name": "PowerShell", "cwd": "{root}/protocols", "tool_input": {"command": "Set-Content a.md 'x'"}}, BLOCK)
case("F-3-10 blocked: cwd inside protocols, tee", "shell_guard.py",
     {"tool_name": "Bash", "cwd": "{root}/protocols", "tool_input": {"command": "echo x | tee a.md"}}, BLOCK)
case("F-3-11 allowed: cd .claude/hooks, output to /tmp", "shell_guard.py",
     sh("cd .claude/hooks && python test_guards.py > /tmp/log.txt 2>&1"), ALLOW)
case("F-3-11 allowed: cwd inside .claude, output to a Windows absolute path", "shell_guard.py",
     {"tool_name": "PowerShell", "cwd": "{root}/.claude/hooks", "tool_input": {"command": "python test_guards.py > C:\\Temp\\log.txt"}}, ALLOW)
case("F-3-11 blocked: cd into protocols, absolute target inside protocols", "shell_guard.py",
     sh("cd protocols && echo x > {rootgitbash}/protocols/a.md"), BLOCK)

# --- Step 4b: resolve before deciding; allow when unsure (F-3-3, F-3-4, F-3-5, F-3-13) ---
def at(cwd, cmd, tool="Bash"):
    return {"tool_name": tool, "cwd": cwd, "tool_input": {"command": cmd}}
case("4b blocked: escaped name CLAUDE\\.md", "shell_guard.py", sh("echo x > CLAUDE\\.md"), BLOCK)
case("4b blocked: escaped pro\\tocols", "shell_guard.py", sh("echo x > pro\\tocols/a.md"), BLOCK)
case("4b blocked: ANSI-C $'\\x70rotocols'", "shell_guard.py", sh("echo x > $'\\x70rotocols/a.md'"), BLOCK)
case("4b blocked: PowerShell backtick ru`les", "shell_guard.py", sh("'x' > ru`les/r.md", "PowerShell"), BLOCK)
case("4b blocked: quote concatenation proto\"cols\"", "shell_guard.py", sh('echo x > proto"cols"/a.md'), BLOCK)
case("4b blocked: PowerShell string concatenation in a variable", "shell_guard.py",
     sh("$p = 'proto' + 'cols/a.md'; 'x' > $p", "PowerShell"), BLOCK)
case("4b blocked: Join-Path + Set-Location", "shell_guard.py",
     sh("$p = Join-Path . 'protocols'; Set-Location $p; 'x' > a.md", "PowerShell"), BLOCK)
case("4b blocked: glob cd proto*", "shell_guard.py", sh("cd proto* && echo x > a.md"), BLOCK)
case("4b blocked: cd 'proto'cols", "shell_guard.py", sh("cd 'proto'cols && echo x > a.md"), BLOCK)
case("4b blocked: subshell (cd protocols; ...)", "shell_guard.py", sh("(cd protocols; echo x > a.md)"), BLOCK)
case("4b blocked: cd ../protocols from notes", "shell_guard.py", at("{root}/notes", "cd ../protocols && echo x > a.md"), BLOCK)
case("4b blocked: ../rules target from notes", "shell_guard.py", at("{root}/notes", "echo x > ../rules/r.md"), BLOCK)
case("4b blocked: <> read-write redirect", "shell_guard.py", sh("exec 3<>protocols/a.md"), BLOCK)
case("4b blocked: *> into CLAUDE.md", "shell_guard.py", sh("'x' *> CLAUDE.md", "PowerShell"), BLOCK)
case("4b blocked: -EncodedCommand", "shell_guard.py",
     sh("powershell -EncodedCommand " + __import__("base64").b64encode("'x' > protocols/a.md".encode("utf-16-le")).decode(),
        "PowerShell"), BLOCK)
case("4b blocked: cmd /c", "shell_guard.py", sh("cmd /c \"echo x > rules\\r.md\"", "PowerShell"), BLOCK)
case("4b blocked: python open(..., 'w')", "shell_guard.py",
     sh("python -c \"open('protocols/a.md','w').write('x')\""), BLOCK)
case("4b blocked: cwd .claude, cp into it", "shell_guard.py", at("{root}/.claude", "cp /tmp/x settings.json"), BLOCK)
case("4b blocked: cwd protocols, sed -i", "shell_guard.py", at("{root}/protocols", "sed -i s/a/b/ a.md"), BLOCK)
case("4b blocked: Copy-Item -Destination", "shell_guard.py",
     sh("Copy-Item x.md -Destination .claude/agents/y.md", "PowerShell"), BLOCK)
case("4b blocked: mv out of protocols (source removed)", "shell_guard.py", sh("mv protocols/a.md /tmp/a.md"), BLOCK)
case("4b allowed: cp out of protocols (read only)", "shell_guard.py", sh("cp protocols/a.md /tmp/a.md"), ALLOW)
case("4b allowed: cwd protocols, cp to /tmp", "shell_guard.py", at("{root}/protocols", "cp a.md /tmp/a.md"), ALLOW)
case("4b allowed: cwd protocols, rm in /tmp", "shell_guard.py", at("{root}/protocols", "rm /tmp/scratch.txt"), ALLOW)
case("4b allowed: cwd protocols, tee /dev/null", "shell_guard.py", at("{root}/protocols", "ls | tee /dev/null"), ALLOW)
case("4b allowed: git -C .claude log > log.txt", "shell_guard.py", sh("git -C .claude log > log.txt"), ALLOW)
case("4b allowed: cd protocols && cd .. && write notes", "shell_guard.py", sh("cd protocols && cd .. && echo x > notes/a.md"), ALLOW)
case("4b allowed: cd rules-archive", "shell_guard.py", sh("cd rules-archive && echo x > a.md"), ALLOW)
case("4b allowed: quoted > in awk with a protected file", "shell_guard.py", sh("awk '$3 > $2' protocols/a.md"), ALLOW)
case("4b allowed: grep pattern with > protocols", "shell_guard.py", sh("grep '> protocols' notes/a.md"), ALLOW)
case("4b allowed: commit message naming rules and a write word", "shell_guard.py",
     sh('git commit -m "rm old rules" -- notes/a.md'), ALLOW)
case("4b allowed: output to $env:TEMP after reading rules", "shell_guard.py",
     sh("Get-Content rules/r.md > $env:TEMP\\r.txt", "PowerShell"), ALLOW)
case("4b allowed: cwd .claude/hooks, git diff to /tmp", "shell_guard.py", at("{root}/.claude/hooks", "git diff main -- . > /tmp/d.txt"), ALLOW)
case("4b allowed: unknown variable target (effect check covers it)", "shell_guard.py", sh("echo x > $TARGET"), ALLOW)
# every remaining F-3-4 / F-3-13 false positive, verbatim from notes/2026-12-13-step3-check.md
case("F-3-4a allowed: > \"$TMP/x.py\" while naming a protected file", "shell_guard.py",
     sh('cat .claude/hooks/shell_guard.py > "$TMP/x.py"'), ALLOW)
case("F-3-4a allowed: > $env:TEMP\\x.txt while naming a protected file", "shell_guard.py",
     sh("Get-Content CLAUDE.md > $env:TEMP\\x.txt", "PowerShell"), ALLOW)
case("F-3-4b allowed: grep -E \"x>[a-z]\" rules/x.md", "shell_guard.py", sh('grep -E "x>[a-z]" rules/x.md'), ALLOW)
case("F-3-4b allowed: commit message containing > protocols", "shell_guard.py",
     sh('git commit -m "move notes > protocols later" -- notes/a.md'), ALLOW)
case("F-3-4c allowed: notes/stop-list.md as a target", "shell_guard.py", sh("echo x > notes/stop-list.md"), ALLOW)
case("F-3-4c allowed: Select-String -Pattern Remove-Item in rules", "shell_guard.py",
     sh('Select-String -Path rules/r.md -Pattern "Remove-Item"', "PowerShell"), ALLOW)
case("F-3-4c allowed: says rules, then rm -f /tmp/x", "shell_guard.py", sh("cat rules/r.md; rm -f /tmp/x"), ALLOW)
case("F-3-4d allowed: 2>&1 | tee out.log", "shell_guard.py", sh("python test_guards.py 2>&1 | tee out.log"), ALLOW)
case("F-3-4d allowed: grep \"rm -rf\" protocols/", "shell_guard.py", sh('grep -r "rm -rf" protocols/'), ALLOW)
case("F-3-4d allowed: protected name in a comment", "shell_guard.py", sh("cp notes/a.md notes/b.md # see protocols/"), ALLOW)
case("F-3-4d allowed: PowerShell comment naming a protected file", "shell_guard.py",
     sh("Copy-Item notes/a.md notes/b.md  # then .claude/settings.json", "PowerShell"), ALLOW)
case("F-3-13 allowed: cd inside a quoted string", "shell_guard.py", sh('echo "C:\\\\cd\\\\x" protocols > out.txt'), ALLOW)
case("4b blocked: pathlib Path('CLAUDE.md').write_bytes", "shell_guard.py",
     sh("python -c \"import pathlib; pathlib.Path('CLAUDE.md').write_bytes(b'')\""), BLOCK)
case("4b blocked: open(path, mode='a')", "shell_guard.py",
     sh("python -c \"open('rules/r.md', encoding='utf-8', mode='a').write('x')\""), BLOCK)
case("4b allowed: inline code reads a protected file, writes elsewhere", "shell_guard.py",
     sh("python - <<'EOF'\nimport json\ns = json.load(open('{root}/.claude/settings.json'))\n"
        "open('/tmp/out.json', 'w').write(json.dumps(s))\nEOF"), ALLOW)
case("4b allowed: inline code names .claude/settings.json and writes notes/", "shell_guard.py",
     sh("python -c \"t = open('.claude/settings.json').read(); open('notes/a.md', 'w').write(t)\""), ALLOW)
case("4b blocked: a # inside a word is not a comment", "shell_guard.py", sh("echo x > protocols/a#b.md"), BLOCK)
case("4b blocked: write before a comment", "shell_guard.py", sh("echo x > rules/r.md # harmless"), BLOCK)

case("RSVP to an invite blocked (gate)", "calendar_guard.py",
     {"tool_name": "mcp__Google_Calendar__respond_to_event", "tool_input": {"calendarId": "kyrancalcagno@gmail.com"}}, BLOCK)
case("Creating own event still allowed", "calendar_guard.py",
     {"tool_name": "mcp__Google_Calendar__create_event", "tool_input": {}}, ALLOW)

failed = 0
for name, guard, event, expect, setup in CASES:
    root = make_sandbox()
    if setup: setup(root)
    if isinstance(event, dict):
        text = json.dumps(event).replace("{rootwin}", str(root).replace("\\", "\\\\"))
        text = text.replace("{rootgitbash}", "/" + root.as_posix()[0].lower() + root.as_posix()[2:])
        event = json.loads(text.replace("{root}", root.as_posix()))
        got = run(root, guard, event)
    else:
        r = subprocess.run([sys.executable, str(root / ".claude/hooks" / guard)], input=event, capture_output=True, text=True)
        got = r.returncode
    ok = got == expect
    failed += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {name}  (expected {expect}, got {got})")
print(f"\n{len(CASES) - failed}/{len(CASES)} passed")
sys.exit(1 if failed else 0)
