"""Shared helpers for guard hooks. Every guard FAILS OPEN on its own errors: it allows (exit 0).

Where the hooks run (step 4R):
- Installed: from the admin folder (C:/Program Files/ClaudeCode/system/hooks/), wired by Claude Code's managed
  settings through run_hook.py. The admin folder holds anchor.json next to hooks/; it names the live tree. Agents
  can read the admin folder but never write it.
- Not installed (a working copy, the tests, the old project-level wiring): no anchor.json, so the live tree is the
  folder two levels above this file, as before.
An anchor.json that exists but can't be read raises AnchorUnreadable: guessing the live tree would guard the wrong
folder, so run_hook.py treats it as "can't check" (blocks tools that can write, never reads)."""
import json, sys, pathlib

HOOKS_DIR = pathlib.Path(__file__).resolve().parent
ANCHOR_CONFIG = HOOKS_DIR.parent / "anchor.json"
PROTECTED_DIRS = {"protocols", ".claude", "rules"}
# Instruction files Claude Code loads by itself (docs, memory page): CLAUDE.md and CLAUDE.local.md at launch and on
# demand in subfolders; AGENTS.md when no CLAUDE.md is above it. .claude/ (agents, rules, settings) is a protected dir.
PROTECTED_FILES = {"claude.md", "claude.local.md", "agents.md", "stop"}
PROTECTED_BRANCHES = {"main", "master"}
# What a guard is touching right now (a path), so run_hook.py can name it if the guard hangs there (F-4r-15).
ACTIVITY = {"path": ""}


class AnchorUnreadable(Exception):
    """The admin folder's config exists but can't be read: the guard can't know what to check."""


def _load_anchor():
    if not ANCHOR_CONFIG.exists():
        return None
    try:
        cfg = json.loads(ANCHOR_CONFIG.read_text(encoding="utf-8"))
        if not pathlib.Path(cfg["live_root"]).is_absolute():
            raise ValueError("live_root is not an absolute path")
        return cfg
    except Exception as e:
        raise AnchorUnreadable(f"{ANCHOR_CONFIG}: {type(e).__name__}: {e}")


ANCHOR = _load_anchor()
ADMIN_DIR = HOOKS_DIR.parent if ANCHOR else None  # the admin system folder, when installed
SYSTEM_ROOT = pathlib.Path(ANCHOR["live_root"]).resolve() if ANCHOR else HOOKS_DIR.parents[1]  # .../system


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

def protected_rel(rel):
    """The protection rule on a path relative to system/ (posix, no disk access): a CLAUDE.md, CLAUDE.local.md,
    AGENTS.md or STOP anywhere, or
    anything named protocols / rules / .claude or inside such a folder. Same rule as is_protected_path."""
    parts = [x for x in rel.lower().split("/") if x not in ("", ".")]
    return bool(parts) and (parts[-1] in PROTECTED_FILES or any(x in PROTECTED_DIRS for x in parts))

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
