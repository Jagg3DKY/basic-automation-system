"""Blocks shell/device commands that would write, move or delete protected files (protocols, rules,
.claude, CLAUDE.md, STOP). Protected edits must go through the file tools, where Kyran sees and approves each one.

Two checks:
- Redirects: '>' / '>>' (also 2>, &>, >|, >&file) count as a write only into a file target. The command is
  blocked when that target is a protected name, or can't be classified (a variable, glob or subshell) while
  the command names a protected file, or is any relative file while the command runs in a protected folder
  (the hook event's cwd) or changes directory in any form (cd, pushd, Set-Location, -C, ...) and names a
  protected file. Absolute targets that name no protected file are allowed. Not writes: fd dups (2>&1), null sinks (/dev/null, $null, nul), and
  '>' inside quotes, though quoted text is also scanned as its own command (bash -c "...", powershell -Command '...').
- Other write-style operations (tee, sed -i, mv, cp, rm, Set-Content, Out-File, ...): heuristic, a protected
  name anywhere in the command + the operation, or the operation alone while the command runs in a protected folder."""
import re
from _common import read_event, block, allow, is_protected_path

TARGETS = re.compile(r"(protocols|\brules\b|\.claude|claude\.md|\bstop\b)", re.I)
WRITES = re.compile(r"(\btee\b|sed\s+-i|\bmv\b|\bcp\b|\brm\b|\brmdir\b|\bunlink\b|set-content|add-content|out-file|"
                    r"remove-item|move-item|copy-item|new-item|\bdel\b|\berase\b|open\(|write_text|truncate)", re.I)
NULL_SINKS = {"/dev/null", "$null", "nul", "nul:"}
WORD_END = set(" \t\r\n;|&<>()")
UNRESOLVED = re.compile(r"[$`*?{\[]")  # variable, subshell or glob: the real target is unknown
MAX_DEPTH = 4

PROTECTED, UNKNOWN, FILE = "protected", "unknown", "file"
# Any directory change, in any form the guard can see (F-3-1). Its target isn't parsed: a command that changes
# directory and names a protected file treats every relative file redirect as a protected write (fail-closed).
CHDIR = re.compile(r"(?:^|[^\w-])(?:cd|pushd|chdir|sl|set-location|push-location)(?![\w-])|(?:^|\s)(?:-C|--chdir|--directory)(?=[\s=])", re.I)
ABSOLUTE = re.compile(r"^(?:[a-z]:[/\\]|/|~|\\\\)", re.I)


def read_word(cmd, i):
    """Shell word starting at i (quoted parts unquoted); returns (word, end index)."""
    out = []
    while i < len(cmd) and cmd[i] not in WORD_END:
        c = cmd[i]
        if c in "\"'":
            close = cmd.find(c, i + 1)
            close = len(cmd) if close < 0 else close
            out.append(cmd[i + 1:close])
            i = close + 1
        else:
            out.append(c)
            i += 1
    return "".join(out), i


def classify_target(word):
    """None = harmless; PROTECTED = writes a protected file; UNKNOWN = target can't be resolved; FILE = other file."""
    w = word.strip()
    if not w or w.lower() in NULL_SINKS:
        return None
    if TARGETS.search(w):
        return PROTECTED
    if UNRESOLVED.search(w):
        return UNKNOWN
    if ABSOLUTE.match(w):  # absolute and names no protected file: the current directory doesn't matter (F-3-11)
        return None
    return FILE


def redirect_targets(cmd, depth=0):
    """Classifications of every redirect in cmd, including inside quoted strings (scanned as commands)."""
    found, i, n = [], 0, len(cmd)
    while i < n:
        c = cmd[i]
        if c in "\"'":
            close = cmd.find(c, i + 1)
            close = n if close < 0 else close
            if depth < MAX_DEPTH:
                found += redirect_targets(cmd[i + 1:close], depth + 1)
            i = close + 1
            continue
        if c != ">":
            i += 1
            continue
        i += 1
        while i < n and cmd[i] in ">|":
            i += 1
        if i < n and cmd[i] == "&":
            i += 1
            m = re.match(r"\s*(\d+|-)(?![^\s;|&<>()])", cmd[i:])
            if m:  # fd dup such as 2>&1 or >&-
                i += m.end()
                continue
        while i < n and cmd[i] in " \t":
            i += 1
        if i < n and cmd[i] == "(":  # process substitution >( ... ): its contents are scanned as we go
            continue
        word, i = read_word(cmd, i)
        kind = classify_target(word)
        if kind:
            found.append(kind)
    return found


def check_command(cmd, cwd=""):
    """Reason to block, or None."""
    names_protected = bool(TARGETS.search(cmd))
    cwd_protected = bool(cwd and is_protected_path(cwd))
    may_be_in_protected_dir = cwd_protected or (names_protected and bool(CHDIR.search(cmd)))
    kinds = redirect_targets(cmd)
    if (PROTECTED in kinds or (UNKNOWN in kinds and names_protected)
            or (FILE in kinds and may_be_in_protected_dir)):
        return "Shell command redirects output into a protected file (protocols / rules / .claude / CLAUDE.md / STOP)."
    if (names_protected or cwd_protected) and WRITES.search(cmd):
        return "Shell command appears to modify a protected file (protocols / rules / .claude / CLAUDE.md / STOP)."
    return None


try:
    ev = read_event()
    inp = ev.get("tool_input", {}) or {}
    # device_commit_files writes to devicePath(s)
    for f in inp.get("files", []) or []:
        if isinstance(f, dict) and f.get("devicePath") and is_protected_path(f["devicePath"]):
            block(f"Writing '{f['devicePath']}' is protected: use the file tools so Kyran can approve the edit.")
    cmd = str(inp.get("command", ""))
    reason = check_command(cmd, str(ev.get("cwd", "") or "")) if cmd else None
    if reason:
        block(reason + " Use Edit/Write instead, so Kyran sees and approves the change.")
except SystemExit:
    raise
except Exception:
    pass
allow()
