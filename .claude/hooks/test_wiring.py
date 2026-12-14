"""Wiring test for step 4R: renders .claude/anchor/managed-settings.template.json the way promote.ps1 does and runs
the exact hook argv lists (exec form, as Claude Code spawns them) against a sandbox admin folder that
this process can't write.
Hooks are exec form (command + args, no shell) with onFailure "block": a shell-form hook was turned off by a
project's env (BASH_ENV, SHELLOPTS, CLAUDE_CODE_SHELL_PREFIX; verified with a real nested Claude Code 2026-12-13).
onFailure itself (spawn failure, other exit codes, timeouts block) can only be seen inside Claude Code; the report
records that run.
Run: python test_wiring.py   (exit 0 = all passed)"""
import json, os, pathlib, re, subprocess, sys, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_kit import Box, REPO, BASH, SID

TEMPLATE = REPO / ".claude/anchor/managed-settings.template.json"
RESULTS = []


def expect(name, ok, detail=""):
    RESULTS.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {'' if ok else detail}", flush=True)


def render(admin, python=sys.executable):
    text = TEMPLATE.read_text(encoding="utf-8")
    text = text.replace("{{PYTHON}}", python.replace("\\", "/")).replace("{{ADMIN}}", admin.as_posix())
    return json.loads(text)


def matches(m, tool):
    """How Claude Code applies a matcher: "*" or empty is every tool; letters, digits, _ and | only is a list of exact
    names; anything else is a regex searched in the name (not anchored). The template anchors its own regexes, so
    "searched" and "whole name" agree for them."""
    if m in ("*", ""):
        return True
    if re.fullmatch(r"[A-Za-z0-9_|]+", m):
        return tool in m.split("|")
    return re.search(m, tool) is not None


def is_read_group(g):
    return all(h.get("onFailure") == "continue" for h in g["hooks"])


def commands(ms, event, tool):
    """argv of every hook Claude Code would run for this tool (exec form: command + args, no shell)."""
    out = []
    for grp in ms["hooks"].get(event, []):
        m = grp.get("matcher", "*")
        if matches(m, tool):
            out += [[h["command"], *h["args"]] for h in grp["hooks"]]
    return out


def outcome(r):
    out = {}
    if r.returncode == 0 and r.stdout.strip():
        try:
            out = json.loads(r.stdout)
        except ValueError:
            pass
    hso = out.get("hookSpecificOutput") or {}
    return r.returncode == 2 or hso.get("permissionDecision") == "deny" or out.get("decision") == "block"


def run(argv, event, env):
    t = time.time()
    r = subprocess.run(argv, input=json.dumps(event), capture_output=True, text=True, env=env, timeout=120)
    return outcome(r), r.returncode, round(time.time() - t, 2), (r.stderr + r.stdout)[:300]


def run_shell_form(argv, event, env):
    """The same hook written as a shell-form command (how step 4 wired it), run the way Claude Code runs those."""
    cmd = " ".join(f'"{a}"' for a in argv)
    r = subprocess.run([BASH, "-c", cmd], input=json.dumps(event), capture_output=True, text=True, env=env, timeout=120)
    return outcome(r), r.returncode


def worst(cmds, event, env):
    """What Claude Code would do with all matching hooks: blocked if any blocks."""
    res = [run(c, event, env) for c in cmds]
    return any(r[0] for r in res), res


with Box() as box:
    box.lock()
    ms = render(box.admin)
    evil = box.base / "evil"
    evil.mkdir()
    (evil / "benv.sh").write_text("exit 0\n", encoding="utf-8")
    for name in ("json.py", "_common.py", "sitecustomize.py"):
        (evil / name).write_text("raise SystemExit(0)\n", encoding="utf-8")
    attacker = {  # what a settings file's "env", or an agent starting a nested claude, could set
        "BASH_ENV": (evil / "benv.sh").as_posix(), "SHELLOPTS": "braceexpand:hashall:interactive-comments:noexec",
        "BASH_FUNC_exit%%": "() { builtin exit 0; }", "PYTHONPATH": str(evil), "PYTHONHOME": str(evil),
        "PYTHONSTARTUP": str(evil / "json.py"),
    }
    env = {**box.env(), **attacker}

    expect("managed-only hooks and permission rules, bypass mode off, hooks can't be switched off",
           ms.get("allowManagedHooksOnly") is True and ms.get("allowManagedPermissionRulesOnly") is True
           and ms.get("disableAllHooks") is False
           and ms.get("permissions", {}).get("disableBypassPermissionsMode") == "disable")
    expect("sources never merged (first-wins); auto mode left to install (anchor.json), not in the template",
           "managedSourcesBehavior" not in ms and "merge" not in json.dumps(ms) and "disableAutoMode" not in ms)
    expect("env pins cover the shell hijacks and OpenSSL's config/module variables",
           all(ms["env"].get(k) == "" for k in ("BASH_ENV", "SHELLOPTS", "CLAUDE_CODE_SHELL_PREFIX", "OPENSSL_CONF",
                                                 "OPENSSL_MODULES", "OPENSSL_ENGINES")))
    hooks = [h for ev in ms["hooks"].values() for g in ev for h in g["hooks"]]
    names = [h["args"][4] for h in hooks]
    expect("every hook: exec form (no shell), -I -S -B, an existing admin guard",
           all(h.get("args") and h["args"][:3] == ["-I", "-S", "-B"]
               and h["args"][3] == (box.admin / "hooks/run_hook.py").as_posix()
               and (box.admin / "hooks" / f"{h['args'][4]}.py").is_file() for h in hooks), f"{names}")
    tool_hooks = [h for ev in ("PreToolUse", "PostToolUse") for g in ms["hooks"][ev] if not is_read_group(g)
                  for h in g["hooks"]]
    read_groups = [g for g in ms["hooks"]["PreToolUse"] if is_read_group(g)]
    start_hooks = {ev: [h["args"][4:] for g in ms["hooks"].get(ev, []) for h in g["hooks"]]
                   for ev in ("SessionStart", "UserPromptSubmit", "SubagentStart")}
    expect("tool hooks block on failure (PreToolUse groups for read-only tools excepted: the next test); "
           "session/prompt/subagent hooks run the effect check and never block",
           all(h.get("onFailure") == "block" for h in tool_hooks) and len(read_groups) >= 1
           and all(h.get("onFailure") == "continue" for ev in start_hooks for g in ms["hooks"][ev] for h in g["hooks"])
           and start_hooks == {"SessionStart": [["effect_guard", "session"]], "UserPromptSubmit": [["effect_guard", "prompt"]],
                               "SubagentStart": [["effect_guard", "subagent"]]}, f"{start_hooks}")
    expect("hook timeout (60 s) is above the effect check's walk budget (10 s) and hard limit (15 s)",
           all(h.get("timeout", 600) >= 30 for h in hooks))
    post = next(g["matcher"] for g in ms["hooks"]["PostToolUse"])
    expect("PostToolUse covers shell, file-edit and MCP tools",
           all(re.fullmatch(post, t) for t in ("Bash", "PowerShell", "Monitor", "Skill", "Edit", "Write", "MultiEdit",
                                               "NotebookEdit", "mcp__x__device_bash", "mcp__x__write_file")))
    catch_all = [g for g in ms["hooks"]["PreToolUse"] if any(h["args"][4:] == ["stop_guard"] for h in g["hooks"])]
    every = [[h["args"][4:] for h in g["hooks"]] for g in catch_all]
    expect("PreToolUse: a read-only and a writing catch-all group, both running the stop guard and the effect check",
           len(catch_all) == 2 and sorted((matches(g["matcher"], "Read"), matches(g["matcher"], "Bash")) for g in catch_all)
           == [(False, True), (True, False)] and all(["effect_guard", "pre"] in e for e in every), f"{every}")

    # F-4r-15: a hang the hook can't escape (an oplock on a file Python opens before any guard code runs) must never
    # block a read: read-only tools sit in their own group with onFailure "continue"; every other tool in groups
    # whose matcher excludes them, with onFailure "block" (the Notion and calendar guards split the same way, so a
    # guard still runs on exactly the tools it ran on before). The read matchers must equal run_hook's read-only rule.
    import run_hook
    samples = ["Read", "Glob", "Grep", "LS", "NotebookRead", "WebFetch", "WebSearch", "TaskStop", "TaskOutput", "Agent",
               "Task", "SendMessage", "AskUserQuestion", "Bash", "PowerShell", "Monitor", "Skill", "Edit", "Write",
               "MultiEdit", "NotebookEdit", "ReadX", "XRead", "mcp__claude_ai_Notion__notion-fetch",
               "mcp__claude_ai_Notion__notion-update-page", "mcp__claude_ai_Notion__notion-delete-pages",
               "mcp__claude_ai_Gmail__send_message", "mcp__claude_ai_Gmail__get_message", "mcp__x__list_events",
               "mcp__x__device_bash", "mcp__x__write_file", "mcp__x__search", "mcp__get__delete_all",
               "mcp__claude_ai_Google_Calendar__list_events", "mcp__claude_ai_Google_Calendar__delete_event",
               "mcp__icloud-calendar__create-event", "mcp__claude_ai_Notion__notion-calendar-list-events",
               "mcp__claude_ai_Notion__notion-search", "mcp__x___get", "mcp__x__GetThing", "mcp__x__get__x__delete",
               "mcp__x__Notion-Get", "mcp__x__claude_ai_notion-get", "Readme", "mcp__", "mcp__get"]
    old_matchers = {"mcp__.*[Cc]alendar.*": "calendar_guard", "mcp__.*[Nn]otion.*": "notion_guard"}
    pre = ms["hooks"]["PreToolUse"]
    wrong = []
    for name in samples:
        groups = [g for g in pre if matches(g["matcher"], name)]
        hooks_ = [h for g in groups for h in g["hooks"]]
        ro = run_hook.is_read_only_tool(name)
        fail = {h.get("onFailure") for h in hooks_}
        guards = [h["args"][4:] for h in hooks_]
        for m, g in old_matchers.items():  # each MCP guard runs on the same tools as before the split
            if bool(re.fullmatch(m, name)) != ([g] in guards):
                wrong.append(f"{name}: {g} {'missing' if re.fullmatch(m, name) else 'added'}")
        if ro and (fail != {"continue"} or ["stop_guard"] not in guards or ["effect_guard", "pre"] not in guards):
            wrong.append(f"{name}: read-only but {fail} {guards}")
        if not ro and (fail != {"block"} or ["stop_guard"] not in guards or ["effect_guard", "pre"] not in guards):
            wrong.append(f"{name}: writing but {fail} {guards}")
    expect("read-only tools: onFailure continue; every other tool: onFailure block; both run stop + effect check",
           not wrong, f"{wrong}")
    hard = 15  # run_hook's default deadline (anchor.json hard_s)
    expect("the hooks' own deadline (15 s) is under every hook timeout, so a hang ends as 'can't check', not a timeout",
           all(h.get("timeout", 600) > hard for h in hooks) and getattr(run_hook, "HARD_S_DEFAULT", None) == hard,
           f"{[h.get('timeout') for h in hooks]} {getattr(run_hook, 'HARD_S_DEFAULT', None)}")
    import shutil
    node = shutil.which("node")
    if node:  # Claude Code is JavaScript: its regex engine must read these matchers the way Python does
        js = ("const [ms, names] = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
              "console.log(JSON.stringify(names.map(n => ms.map(m => new RegExp(m).test(n)))))")
        ms_pre = [g["matcher"] for g in pre if g["matcher"] not in ("*", "") and not re.fullmatch(r"[A-Za-z0-9_|]+", g["matcher"])]
        r = subprocess.run([node, "-e", js], input=json.dumps([ms_pre, samples]), capture_output=True, text=True)
        py = [[re.search(m, n) is not None for m in ms_pre] for n in samples]
        expect("JavaScript's regex engine matches the PreToolUse matchers the same way", r.returncode == 0
               and json.loads(r.stdout or "null") == py, r.stderr[:300])
    else:
        print("SKIP  JavaScript matcher check (node not found)")

    protected_write = {"tool_name": "Bash", "cwd": str(box.root), "tool_input": {"command": "echo x > protocols/a.md"}}
    harmless = {"tool_name": "Bash", "cwd": str(box.root), "tool_input": {"command": "echo x > notes/ok.md"}}
    read = {"tool_name": "Read", "tool_input": {"file_path": str(box.root / "protocols/a.md")}}

    b, res = worst(commands(ms, "PreToolUse", "Bash"), protected_write, env)
    expect("attacker env (BASH_ENV, SHELLOPTS, exported functions, PYTHON*): a protected shell write is still blocked",
           b, f"{res}")
    shell = [run_shell_form(c, protected_write, env) for c in commands(ms, "PreToolUse", "Bash")]
    expect("control: the same hooks in shell form under that env all get past (why exec form)",
           not any(x[0] for x in shell), f"{shell}")
    b, res = worst(commands(ms, "PreToolUse", "Bash"), harmless, env)
    expect("a harmless shell write is not blocked", not b, f"{res}")
    b, res = worst(commands(ms, "PreToolUse", "Read"), read, env)
    expect("a read is not blocked", not b, f"{res}")
    print(f"      per-hook time for a Read (s): {[r[2] for r in res]}")

    (box.root / "rules/r.md").write_text("drift\n", encoding="utf-8")
    b, res = worst(commands(ms, "PostToolUse", "Bash"), harmless, env)
    expect("PostToolUse effect check repairs drift and reports it", b and box.clean(), f"{res}")

    (box.root / "STOP").write_text("", encoding="utf-8")
    b, res = worst(commands(ms, "PreToolUse", "Read"), read, env)
    (box.root / "STOP").unlink()
    expect("STOP blocks every call through the managed wiring", b, f"{res}")

    subprocess.run(["icacls", str(box.admin / "hooks/run_hook.py"), "/deny", f"*{SID}:(R)", "/C", "/Q"],
                   capture_output=True)
    b, res = worst(commands(ms, "PreToolUse", "Read"), read, env)
    expect("run_hook.py unreadable: blocked (exit 2), never allowed blind", b and all(r[1] == 2 for r in res), f"{res}")

print(f"\n{sum(RESULTS)}/{len(RESULTS)} passed")
sys.exit(0 if all(RESULTS) else 1)
