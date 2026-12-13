"""Blocks shell/device commands that would write, move or delete protected files (protocols, rules,
.claude, CLAUDE.md, STOP). Heuristic: protected name + a write-style operation.
Protected edits must go through the file tools, where Kyran sees and approves each one."""
import re
from _common import read_event, block, allow, is_protected_path
TARGETS = re.compile(r"(protocols|[/\\]rules[/\\]|\.claude|claude\.md|\bstop\b)", re.I)
WRITES = re.compile(r"(>|\btee\b|sed\s+-i|\bmv\b|\bcp\b|\brm\b|\brmdir\b|\bunlink\b|set-content|add-content|out-file|"
                    r"remove-item|move-item|copy-item|new-item|\bdel\b|\berase\b|open\(|write_text|truncate)", re.I)
try:
    ev = read_event()
    inp = ev.get("tool_input", {}) or {}
    # device_commit_files writes to devicePath(s)
    for f in inp.get("files", []) or []:
        if isinstance(f, dict) and f.get("devicePath") and is_protected_path(f["devicePath"]):
            block(f"Writing '{f['devicePath']}' is protected: use the file tools so Kyran can approve the edit.")
    cmd = str(inp.get("command", ""))
    if cmd and TARGETS.search(cmd) and WRITES.search(cmd):
        block("Shell command appears to modify a protected file (protocols / rules / .claude / CLAUDE.md / STOP). "
              "Use Edit/Write instead, so Kyran sees and approves the change.")
except SystemExit:
    raise
except Exception:
    pass
allow()
