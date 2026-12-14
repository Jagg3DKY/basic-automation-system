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
  read-only tools are allowed, so the session never wedges (brief: "never block reads").
- The guard hangs (an agent's process holds an oplock on a file it opens and never lets go: F-4r-15). The guard
  runs in a worker thread; if it hasn't decided within hard_s (anchor.json, default 15 s, under every hook timeout),
  that is "can't check" too, naming the file it was on, and the process ends at once. A hang before this file runs
  (an oplock on python's own files or on run_hook.py) can't be caught here: the managed settings give read-only tools
  onFailure "continue" for that, so reads still go through after the hook timeout."""
import os, sys

# The environment is the user's (settings "env", setx, a parent process): anything native code reads from it could
# steer the guard (OPENSSL_CONF loads a DLL; F-4r-3). Keep only what Windows itself needs, before anything else loads.
ENV_ALLOWED = {"SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "USERPROFILE", "USERNAME", "PATHEXT", "NUMBER_OF_PROCESSORS",
               "PROCESSOR_ARCHITECTURE"}


HARD_S_DEFAULT = 15


def windows_dir():
    """The Windows folder as Windows reports it (not the SystemRoot variable, which the user can set; F-4r-18)."""
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(260)
        n = ctypes.windll.kernel32.GetSystemWindowsDirectoryW(buf, 260)
        if 0 < n < 260:
            return buf.value
    except Exception:
        pass
    return "C:\\Windows"


def scrub_env():
    for k in list(os.environ):
        if k.upper() not in ENV_ALLOWED:
            del os.environ[k]
    root = windows_dir()
    os.environ["SYSTEMROOT"] = root
    os.environ["WINDIR"] = root
    os.environ["SYSTEMDRIVE"] = root[:2]
    os.environ["PATH"] = f"{root}\\System32;{root}"
    os.environ["COMSPEC"] = f"{root}\\System32\\cmd.exe"


if __name__ == "__main__":
    scrub_env()  # only when run as the hook; a test importing this module keeps its own environment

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


def finish(code):
    """End the process now, whatever other threads are doing (a hung worker must not keep it alive)."""
    try:
        sys.stdout.flush()
        sys.stderr.flush()
    finally:
        os._exit(code)


def cant_check(tool, reason, event="", hard_exit=False):
    if hard_exit:
        try:
            _cant_check(tool, reason, event)
        except SystemExit as e:
            finish(e.code if isinstance(e.code, int) else 0)
    _cant_check(tool, reason, event)


def _cant_check(tool, reason, event=""):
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


class _Watched:
    """stdout that remembers whether the guard has written its decision yet."""
    def __init__(self, inner):
        self.inner, self.written = inner, False

    def write(self, text):
        if text:
            self.written = True
        return self.inner.write(text)

    def flush(self):
        return self.inner.flush()

    def __getattr__(self, name):
        return getattr(self.inner, name)


def run_guard(name, raw, tool, event, result):
    """The whole guard, in the worker thread: load it, run it, record its exit code in result."""
    path = f"{HERE}/{name}.py"
    try:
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
    except SystemExit as e:
        result["code"] = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)


def hard_limit():
    """anchor.json's hard_s, read in a thread of its own (the file could be held too); the default if that stalls."""
    out = {}

    def read():
        try:
            import json
            with open(f"{HERE}/../anchor.json", "rb") as f:
                out["v"] = float(json.loads(f.read()).get("hard_s", HARD_S_DEFAULT))
        except Exception:
            pass
    import threading
    t = threading.Thread(target=read, daemon=True)
    t.start()
    t.join(1.0)
    return out.get("v", HARD_S_DEFAULT)


def main():
    import threading, time
    start = time.monotonic()
    raw = sys.stdin.buffer.read().decode("utf-8", "replace")
    tool, event = tool_of(raw)
    if len(sys.argv) < 2 or not sys.argv[1].replace("_", "").isalnum():
        cant_check(tool, "run_hook.py called without a guard name", event, hard_exit=True)
    name = sys.argv[1]
    limit = hard_limit()
    sys.stdout = _Watched(sys.stdout)
    result = {}
    worker = threading.Thread(target=run_guard, args=(name, raw, tool, event, result), daemon=True)
    worker.start()
    worker.join(max(0.5, limit - (time.monotonic() - start)))
    if "code" in result:
        finish(result["code"])
    if sys.stdout.written:
        finish(0)  # the decision is out; only something after it (a log line) is stuck
    common = sys.modules.get("_common")
    on = (getattr(common, "ACTIVITY", {}) or {}).get("path", "") if common else ""
    cant_check(tool, f"{name} didn't finish within {limit:g}s" + (f"; it was waiting on `{on}` (held open by another "
               "process?)" if on else " (a file it reads may be held by another process)"), event, hard_exit=True)


if __name__ == "__main__":
    main()
