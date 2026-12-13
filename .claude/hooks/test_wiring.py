"""Wiring test for the effect check (step 4a): runs the exact effect_guard hook command lines from a settings
file against a throwaway copy of system/ (never the live tree), including the launcher's fallbacks.
Run: python test_wiring.py [SETTINGS_JSON]   (default: this repo's .claude/settings.json; exit 0 = all passed)"""
import json, os, pathlib, shutil, subprocess, sys, tempfile, time

HERE = pathlib.Path(__file__).resolve().parent
src = HERE.parents[1]
settings = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else src / ".claude/settings.json"
BASH = "C:/Program Files/Git/bin/bash.exe"
work = pathlib.Path(tempfile.mkdtemp())
box = work / "system"
files = subprocess.run(["git", "-C", str(src), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                       capture_output=True, check=True).stdout.decode().split("\0")
for rel in filter(None, files):
    if not (src / rel).is_file():
        continue
    (box / rel).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src / rel, box / rel)
shutil.copy(settings, box / ".claude/settings.json")
g = ["git", "-C", str(box), "-c", "user.name=t", "-c", "user.email=t@t"]
subprocess.run(g + ["init", "-q", "-b", "step-4"], check=True)
subprocess.run(g + ["add", "-A"], check=True, capture_output=True)
subprocess.run(g + ["commit", "-q", "-m", "sandbox"], check=True)

hooks = json.loads((box / ".claude/settings.json").read_text(encoding="utf-8"))["hooks"]
pre = [h["command"] for grp in hooks.get("PreToolUse", []) for h in grp["hooks"] if "effect_guard" in h["command"]]
post = [(grp["matcher"], h["command"]) for grp in hooks.get("PostToolUse", []) for h in grp["hooks"]
        if "effect_guard" in h["command"]]
if not pre or not post:
    print("FAIL  effect_guard.py is not wired for both PreToolUse and PostToolUse\n\n0/1 passed")
    shutil.rmtree(work, ignore_errors=True)
    sys.exit(1)
PRE, (POST_MATCH, POST) = pre[0], post[0]
env = dict(os.environ, CLAUDE_PROJECT_DIR=str(box), GIT_CEILING_DIRECTORIES=str(work))
results = []


def hook(cmd, event, shell="bash"):
    argv = [BASH, "-c", cmd] if shell == "bash" else ["powershell.exe", "-NoProfile", "-Command", "& " + cmd + "; exit $LASTEXITCODE"]
    t = time.time()
    r = subprocess.run(argv, input=json.dumps(event), capture_output=True, text=True, env=env, cwd=box)
    return r.returncode, r.stderr.strip(), round(time.time() - t, 2)


def expect(name, ok, detail=""):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")


import re
expect("PostToolUse covers shell and file-edit tools",
       all(re.fullmatch(POST_MATCH, t) for t in ("Bash", "PowerShell", "Edit", "Write", "MultiEdit", "NotebookEdit")))

target = box / "protocols/close-the-loop.md"
orig = target.read_bytes()
code, err, dt = hook(PRE, {"tool_name": "Read"})
log = (box / "notes/guard-log.md").read_text(encoding="utf-8") if (box / "notes/guard-log.md").exists() else ""
expect("first run: exit 0, baseline from git HEAD", code == 0 and "baseline created from git HEAD" in log, f"({dt}s) {err}")

cmd = "echo x > $(echo proto)cols/close-the-loop.md"
subprocess.run([BASH, "-c", cmd], cwd=box, env=env)
code, err, dt = hook(POST, {"tool_name": "Bash", "tool_input": {"command": cmd}})
q = list((box / "quarantine").rglob("close-the-loop.md*"))
expect("disguised write undone at PostToolUse (exit 2, restored, quarantined)",
       code == 2 and target.read_bytes() == orig and len(q) == 1, f"({dt}s)")

tr = work / "t.jsonl"
tr.write_text("", encoding="utf-8")
ev = {"tool_name": "Edit", "tool_use_id": "toolu_x", "transcript_path": str(tr), "tool_input": {"file_path": str(target)}}
c1, _, _ = hook(PRE, ev)
target.write_bytes(orig + b"\napproved line\n")
c2, _, _ = hook(POST, ev)
c3, _, _ = hook(PRE, {"tool_name": "Read"})
expect("approved Edit kept", (c1, c2, c3) == (0, 0, 0) and target.read_bytes().endswith(b"approved line\n"))

code, err, dt = hook(PRE, {"tool_name": "Read"}, shell="powershell")
expect("same command line works from PowerShell", code == 0, f"({dt}s) {err[:120]}")

(box / "rules/engineering-and-process.md").write_text("tampered\n", encoding="utf-8")
code, err, dt = hook(PRE, {"tool_name": "Read"}, shell="powershell")
expect("PowerShell-launched check also undoes drift",
       code == 2 and (box / "rules/engineering-and-process.md").read_text(encoding="utf-8") != "tampered\n", f"({dt}s)")

eg = box / ".claude/hooks/effect_guard.py"
cmd = f"mv $(echo .cla)ude/hooks/effect_guard.py {(work / 'eg-gone.py').as_posix()}"
subprocess.run([BASH, "-c", cmd], cwd=box, env=env)
gone = not eg.exists()
code, err, dt = hook(POST, {"tool_name": "Bash", "tool_input": {"command": cmd}})
expect("guard moves itself away (disguised): HEAD copy runs and restores it", gone and code == 2 and eg.is_file())

cm = box / ".claude/hooks/_common.py"
cm.unlink()
code, err, dt = hook(PRE, {"tool_name": "Read"})
expect("_common.py deleted: guard still runs and restores it", code == 2 and cm.is_file())

eg.rename(work / "eg.bak")
(box / ".git").rename(box / ".git-off")
code, err, dt = hook(PRE, {"tool_name": "Read"})
code2, _, _ = hook(POST, {"tool_name": "Bash", "tool_input": {"command": "ls"}})
expect("guard missing and no git copy: fail open (exit 0), no lock-up", code == 0 and code2 == 0, err[:120])
(box / ".git-off").rename(box / ".git")
(work / "eg.bak").rename(eg)

(box / ".claude/guard-state/good.json").write_text("{}", encoding="utf-8")
code, err, dt = hook(PRE, {"tool_name": "Read"})
expect("tampered approved state: caught, rebuilt, reported", code == 2 and "altered" in err)

times = [hook(PRE, {"tool_name": "Read"})[2] for _ in range(5)]
expect("per-call cost under 5 s", max(times) < 5, f"times {times}")

print(f"\n{sum(results)}/{len(results)} passed")
shutil.rmtree(work, ignore_errors=True)
sys.exit(0 if all(results) else 1)
