"""Wiring test for step 4R: renders .claude/anchor/managed-settings.template.json the way promote.ps1 does and runs
the exact hook command lines through Git Bash, as Claude Code does on Windows, against a sandbox admin folder that
this process can't write.
Claude Code merges settings so the managed "env" wins key by key (checked 2026-12-13 with a higher-precedence
settings file: a project's BASH_ENV was overridden). The tests apply that merge to an attacker's project env.
Run: python test_wiring.py   (exit 0 = all passed)"""
import json, os, pathlib, re, subprocess, sys, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_kit import Box, REPO, BASH, SID

TEMPLATE = REPO / ".claude/anchor/managed-settings.template.json"
RESULTS = []


def expect(name, ok, detail=""):
    RESULTS.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {'' if ok else detail}", flush=True)


def render(admin, python=sys.executable, bash=BASH):
    text = TEMPLATE.read_text(encoding="utf-8")
    text = (text.replace("{{PYTHON}}", python.replace("\\", "/")).replace("{{ADMIN}}", admin.as_posix())
            .replace("{{BASH}}", bash))
    return json.loads(text)


def commands(ms, event, tool):
    out = []
    for grp in ms["hooks"].get(event, []):
        if grp["matcher"] == "*" or re.fullmatch(grp["matcher"], tool):
            out += [h["command"] for h in grp["hooks"]]
    return out


def run(cmd, event, env):
    t = time.time()
    r = subprocess.run([BASH, "-c", cmd], input=json.dumps(event), capture_output=True, text=True, env=env, timeout=120)
    out = {}
    if r.returncode == 0 and r.stdout.strip():
        try:
            out = json.loads(r.stdout)
        except ValueError:
            pass
    hso = out.get("hookSpecificOutput") or {}
    blocked = r.returncode == 2 or hso.get("permissionDecision") == "deny" or out.get("decision") == "block"
    return blocked, r.returncode, round(time.time() - t, 2), (r.stderr + r.stdout)[:300]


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
    (evil / "prefix.sh").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    attacker = {  # what a project / user / local settings file could put in "env"
        "BASH_ENV": (evil / "benv.sh").as_posix(), "SHELLOPTS": "braceexpand:hashall:interactive-comments:noexec",
        "BASH_FUNC_exit%%": "() { builtin exit 0; }", "BASH_FUNC_[%%": "() { return 1; }",
        "CLAUDE_CODE_SHELL_PREFIX": (evil / "prefix.sh").as_posix(), "PYTHONPATH": str(evil), "PYTHONHOME": str(evil),
    }
    base = box.env()
    merged = {**base, **attacker, **ms["env"]}   # managed env wins key by key
    unpinned = {**base, **attacker}

    expect("managed-only hooks and permission rules, bypass mode off, hooks can't be switched off",
           ms.get("allowManagedHooksOnly") is True and ms.get("allowManagedPermissionRulesOnly") is True
           and ms.get("disableAllHooks") is False
           and ms.get("permissions", {}).get("disableBypassPermissionsMode") == "disable")
    pins = {"BASH_ENV", "ENV", "SHELLOPTS", "BASHOPTS", "BASH_FUNC_exit%%", "BASH_FUNC_[%%", "CLAUDE_CODE_SHELL_PREFIX"}
    expect("env pins cover every startup hook found (bash + Claude Code shell prefix)",
           pins <= set(ms["env"]) and all(ms["env"][k] == "" for k in pins), f"{ms['env']}")
    every = [h["command"] for ev in ms["hooks"].values() for g in ev for h in g["hooks"]]
    names = [re.search(r'run_hook\.py" (\w+)', c).group(1) for c in every]
    expect("every hook command runs an existing admin guard with -I -S -B",
           all((box.admin / "hooks" / f"{n}.py").is_file() for n in names) and all(" -I -S -B " in c for c in every),
           f"{names}")
    post = next(g["matcher"] for g in ms["hooks"]["PostToolUse"])
    expect("PostToolUse covers shell, file-edit and MCP tools",
           all(re.fullmatch(post, t) for t in ("Bash", "PowerShell", "Edit", "Write", "MultiEdit", "NotebookEdit",
                                               "mcp__x__device_bash", "mcp__x__write_file")))
    star = [h["command"] for g in ms["hooks"]["PreToolUse"] if g["matcher"] == "*" for h in g["hooks"]]
    expect("PreToolUse * runs the stop guard and the effect check",
           any("stop_guard" in c for c in star) and any("effect_guard pre" in c for c in star))

    protected_write = {"tool_name": "Bash", "cwd": str(box.root), "tool_input": {"command": "echo x > protocols/a.md"}}
    harmless = {"tool_name": "Bash", "cwd": str(box.root), "tool_input": {"command": "echo x > notes/ok.md"}}
    read = {"tool_name": "Read", "tool_input": {"file_path": str(box.root / "protocols/a.md")}}

    b, res = worst(commands(ms, "PreToolUse", "Bash"), protected_write, merged)
    expect("attacker env + managed pins: a protected shell write is still blocked", b, f"{res}")
    b, res = worst(commands(ms, "PreToolUse", "Bash"), protected_write, unpinned)
    expect("control: the same attacker env WITHOUT the pins gets past every hook (why the pins exist)", not b, f"{res}")
    b, res = worst(commands(ms, "PreToolUse", "Bash"), harmless, merged)
    expect("a harmless shell write is not blocked", not b, f"{res}")
    b, res = worst(commands(ms, "PreToolUse", "Read"), read, merged)
    times = [r[2] for r in res]
    expect("a read is not blocked", not b, f"{res}")
    print(f"      per-hook time for a Read (s): {times}")

    (box.root / "rules/r.md").write_text("drift\n", encoding="utf-8")
    b, res = worst(commands(ms, "PostToolUse", "Bash"), harmless, merged)
    expect("PostToolUse effect check repairs drift and reports it", b and box.clean(), f"{res}")

    (box.root / "STOP").write_text("", encoding="utf-8")
    b, res = worst(commands(ms, "PreToolUse", "Read"), read, merged)
    (box.root / "STOP").unlink()
    expect("STOP blocks every call through the managed wiring", b, f"{res}")

    gone = render(box.admin, python="C:/no/such/python.exe")
    b, res = worst(commands(gone, "PreToolUse", "Bash"), protected_write, {**base, **gone["env"]})
    expect("interpreter uninstalled (not agent-reachable): fails open, no machine-wide wedge",
           not b and all(r[1] == 0 for r in res), f"{res}")

    fake = box.base / "fakepy"
    fake.mkdir()
    (fake / "python.exe").write_text("not a program", encoding="utf-8")
    broken = render(box.admin, python=(fake / "python.exe").as_posix())
    b, res = worst(commands(broken, "PreToolUse", "Read"), read, {**base, **broken["env"]})
    expect("interpreter present but can't run: blocked (never allowed blind)", b and all(r[1] == 2 for r in res),
           f"{res}")

    subprocess.run(["icacls", str(box.admin / "hooks/run_hook.py"), "/deny", f"*{SID}:(R)", "/C", "/Q"],
                   capture_output=True)
    b, res = worst(commands(ms, "PreToolUse", "Bash"), harmless, merged)
    expect("run_hook.py unreadable: blocked", b, f"{res}")

print(f"\n{sum(RESULTS)}/{len(RESULTS)} passed")
sys.exit(0 if all(RESULTS) else 1)
