"""Shared helpers for guard hooks. Every guard FAILS OPEN: on any error it allows (exit 0)."""
import json, sys, pathlib

SYSTEM_ROOT = pathlib.Path(__file__).resolve().parents[2]  # .../system
PROTECTED_DIRS = {"protocols", ".claude", "rules"}
PROTECTED_FILES = {"claude.md", "stop"}
PROTECTED_BRANCHES = {"main", "master"}

def read_event():
    try:
        return json.load(sys.stdin)
    except Exception:
        return {}

def block(reason):
    print(reason, file=sys.stderr)
    sys.exit(2)  # exit 2 = block the tool call; reason is fed back to the agent

def ask(reason):
    """Hand the decision to Kyran: Claude Code shows a permission prompt for this one call."""
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "ask",
        "permissionDecisionReason": reason}}))
    sys.exit(0)

def allow():
    sys.exit(0)

def is_protected_path(raw):
    """Relative path if raw is inside system/ and is a protocol, rule, agent/hook config, CLAUDE.md or STOP; else None."""
    p = pathlib.Path(str(raw).replace("\\", "/")).resolve()
    try:
        rel = p.relative_to(SYSTEM_ROOT)
    except ValueError:
        return None
    parts = [x.lower() for x in rel.parts]
    if (parts and parts[-1] in PROTECTED_FILES) or any(x in PROTECTED_DIRS for x in parts):
        return rel.as_posix()
    return None

def current_branch():
    """Branch checked out in system/, or None if there is no repo or HEAD is detached."""
    head = SYSTEM_ROOT / ".git" / "HEAD"
    if not head.is_file():
        return None
    text = head.read_text(encoding="utf-8").strip()
    prefix = "ref: refs/heads/"
    return text[len(prefix):] if text.startswith(prefix) else None
