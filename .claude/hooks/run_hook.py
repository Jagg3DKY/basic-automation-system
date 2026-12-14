"""Runs one guard hook from the admin folder (step 4R). Managed settings call:
    <admin python> -I -S -B <admin>/system/hooks/run_hook.py <guard> [mode]
-I: no PYTHON* variables, no user site-packages, no script folder on sys.path (an agent can set environment
variables through project settings); -S: no site-packages at all; -B: no bytecode written.

Two kinds of failure, handled differently:
- The guard itself has a bug: the guard fails open (allow), as every guard does (F-3-5, hooks-as-lever.md), except
  the effect check: it is the backstop behind the others, so an exception in it is "can't check" (F-4r-1).
- The guard can't be run or can't read what it checks against (a locked admin file, a missing module, an
  unreadable anchor.json): that is not "unsure", it is "can't check", and an agent can cause it on purpose (a file
  held open with no sharing needs only read access). Then tools that can write are blocked with the reason, and
  read-only tools are allowed, so the session never wedges (brief: "never block reads")."""
import os, sys

# The environment is the user's (settings "env", setx, a parent process): anything native code reads from it could
# steer the guard (OPENSSL_CONF loads a DLL; F-4r-3). Keep only what Windows itself needs, before anything else loads.
ENV_ALLOWED = {"SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "USERPROFILE", "USERNAME", "PATHEXT", "NUMBER_OF_PROCESSORS",
               "PROCESSOR_ARCHITECTURE"}


def scrub_env():
    for k in list(os.environ):
        if k.upper() not in ENV_ALLOWED:
            del os.environ[k]
    root = os.environ.get("SYSTEMROOT") or "C:\\Windows"
    os.environ["PATH"] = f"{root}\\System32;{root}"
    os.environ["COMSPEC"] = f"{root}\\System32\\cmd.exe"


scrub_env()

HERE = __file__.replace("\\", "/").rsplit("/", 1)[0]
# Guards that must never fail open: the effect check is the backstop, so an exception in it means "can't check".
FAIL_CLOSED = {"effect_guard"}
TOOL_EVENTS = {"PreToolUse", "PostToolUse", ""}
READ_ONLY_TOOLS = {
    "Read", "Glob", "Grep", "LS", "NotebookRead", "WebFetch", "WebSearch", "ToolSearch", "AskUserQuestion",
    "TodoRead", "TodoWrite", "TaskList", "TaskGet", "TaskOutput", "TaskStop", "KillShell", "KillBash", "BashOutput",
    "ListMcpResourcesTool", "ReadMcpResourceTool", "EnterPlanMode", "ExitPlanMode", "Agent", "Task", "SendMessage",
}
# Not here on purpose: Monitor (runs shell commands) and Skill (a skill can run commands) (F-4r-8). Agent/Task stay:
# a subagent's own tool calls go through the same hooks.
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


def cant_check(tool, reason, event=""):
    if event not in TOOL_EVENTS:
        # SessionStart / UserPromptSubmit / SubagentStart: never block (a blocked prompt would wedge the session);
        # tell Kyran and the agent instead. The next tool call blocks writes for the same reason.
        import json
        msg = f"Effect check can't run: {reason}. Writing tools will be blocked until this is fixed."
        print(json.dumps({"systemMessage": msg[:500],
                          "hookSpecificOutput": {"hookEventName": event, "additionalContext": msg[:2000]}}))
        sys.exit(0)
    if is_read_only_tool(tool):
        sys.exit(0)
    print(f"Guard can't run, so this call is blocked (read-only tools still work): {reason}. "
          "Kyran: if this persists with no agent running, see the step-4R recovery steps.", file=sys.stderr)
    sys.exit(2)


def tool_of(raw):
    """(tool name, hook event name) of the event, ("", "") if it can't be parsed."""
    try:
        import json
        ev = json.loads(raw or "{}")
        return str(ev.get("tool_name", "") or ""), str(ev.get("hook_event_name", "") or "")
    except Exception:
        return "", ""


def main():
    raw = sys.stdin.buffer.read().decode("utf-8", "replace")
    tool, event = tool_of(raw)
    if len(sys.argv) < 2 or not sys.argv[1].replace("_", "").isalnum():
        cant_check(tool, "run_hook.py called without a guard name", event)
    name = sys.argv[1]
    path = f"{HERE}/{name}.py"
    try:
        sys.path.insert(0, HERE)
        import base64, codecs, datetime, glob, io, json, pathlib, re, shutil, stat, time  # noqa: F401  (no hashlib: OpenSSL)
        with open(path, "rb") as f:
            source = f.read()
        code = compile(source, path, "exec")
        import _common  # noqa: F401  (raises AnchorUnreadable if the admin config can't be read)
    except SystemExit:
        raise
    except BaseException as e:
        cant_check(tool, f"{name}: {type(e).__name__}: {e}", event)
    sys.argv = [path] + sys.argv[2:]
    sys.stdin = io.StringIO(raw)
    try:
        exec(code, {"__name__": "__main__", "__file__": path, "__builtins__": __builtins__})
    except SystemExit:
        raise
    except (ImportError, MemoryError) as e:
        cant_check(tool, f"{name}: {type(e).__name__}: {e!r}", event)
    except Exception as e:
        if name in FAIL_CLOSED:
            cant_check(tool, f"{name}: {type(e).__name__}: {e!r}", event)
        if isinstance(e, OSError):
            where = str(getattr(e, "filename", "") or "").replace("\\", "/").lower()
            if where.startswith((HERE.rsplit("/", 1)[0].lower(), sys.prefix.replace("\\", "/").lower())):
                cant_check(tool, f"{name}: {type(e).__name__}: {e!r}", event)
        sys.exit(0)  # a bug in a guard, or unsure about a live-tree path: fail open (F-3-5); the effect check backs it
    sys.exit(0)


if __name__ == "__main__":
    main()
