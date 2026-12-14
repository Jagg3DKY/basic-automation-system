"""Runs one guard hook from the admin folder (step 4R). Managed settings call:
    <admin python> -I -S -B <admin>/system/hooks/run_hook.py <guard> [mode]
-I: no PYTHON* variables, no user site-packages, no script folder on sys.path (an agent can set environment
variables through project settings); -S: no site-packages at all; -B: no bytecode written.

Two kinds of failure, handled differently:
- The guard itself has a bug: the guard fails open (allow), as every guard does (F-3-5, hooks-as-lever.md).
- The guard can't be run or can't read what it checks against (a locked admin file, a missing module, an
  unreadable anchor.json): that is not "unsure", it is "can't check", and an agent can cause it on purpose (a file
  held open with no sharing needs only read access). Then tools that can write are blocked with the reason, and
  read-only tools are allowed, so the session never wedges (brief: "never block reads")."""
import sys

HERE = __file__.replace("\\", "/").rsplit("/", 1)[0]
READ_ONLY_TOOLS = {
    "Read", "Glob", "Grep", "LS", "NotebookRead", "WebFetch", "WebSearch", "ToolSearch", "AskUserQuestion",
    "TodoRead", "TodoWrite", "TaskList", "TaskGet", "TaskOutput", "TaskStop", "KillShell", "KillBash", "BashOutput",
    "ListMcpResourcesTool", "ReadMcpResourceTool", "EnterPlanMode", "ExitPlanMode", "Agent", "Task", "SendMessage",
    "Skill", "Monitor",
}
READ_ONLY_MCP_PREFIXES = ("get", "list", "search", "read", "fetch", "query", "lookup", "find", "view", "describe")


def is_read_only_tool(name):
    """Tools that can't write local files. Never blocked when the check can't run (and never by the effect check)."""
    name = str(name or "")
    if name in READ_ONLY_TOOLS:
        return True
    if name.startswith("mcp__"):
        tail = name.rsplit("__", 1)[-1].lower()
        for prefix in ("notion-", "claude_ai_"):
            tail = tail[len(prefix):] if tail.startswith(prefix) else tail
        return tail.startswith(READ_ONLY_MCP_PREFIXES)
    return False


def cant_check(tool, reason):
    if is_read_only_tool(tool):
        sys.exit(0)
    print(f"Guard can't run, so this call is blocked (read-only tools still work): {reason}. "
          "Kyran: if this persists with no agent running, see the step-4R recovery steps.", file=sys.stderr)
    sys.exit(2)


def tool_of(raw):
    try:
        import json
        return json.loads(raw or "{}").get("tool_name", "")
    except Exception:
        return ""


def main():
    raw = sys.stdin.buffer.read().decode("utf-8", "replace")
    tool = tool_of(raw)
    if len(sys.argv) < 2 or not sys.argv[1].replace("_", "").isalnum():
        cant_check(tool, "run_hook.py called without a guard name")
    name = sys.argv[1]
    path = f"{HERE}/{name}.py"
    try:
        sys.path.insert(0, HERE)
        import base64, codecs, datetime, glob, hashlib, io, json, os, pathlib, re, shutil, stat, time  # noqa: F401
        with open(path, "rb") as f:
            source = f.read()
        code = compile(source, path, "exec")
        import _common  # noqa: F401  (raises AnchorUnreadable if the admin config can't be read)
    except SystemExit:
        raise
    except BaseException as e:
        cant_check(tool, f"{name}: {type(e).__name__}: {e}")
    sys.argv = [path] + sys.argv[2:]
    sys.stdin = io.StringIO(raw)
    try:
        exec(code, {"__name__": "__main__", "__file__": path, "__builtins__": __builtins__})
    except SystemExit:
        raise
    except (ImportError, MemoryError) as e:
        cant_check(tool, f"{name}: {type(e).__name__}: {e}")
    except OSError as e:
        where = str(getattr(e, "filename", "") or "").replace("\\", "/").lower()
        if where.startswith((HERE.rsplit("/", 1)[0].lower(), sys.prefix.replace("\\", "/").lower())):
            cant_check(tool, f"{name}: {type(e).__name__}: {e}")
        sys.exit(0)  # a guard error on a live-tree path: the guard was unsure; it fails open
    except Exception:
        sys.exit(0)  # a bug in the guard: fail open (F-3-5)
    sys.exit(0)


if __name__ == "__main__":
    main()
