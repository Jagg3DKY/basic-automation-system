"""End-to-end tests for step 4: shell guard (4b) + effect check (4a) together.
Every probe the Checker used in step 3 (notes/2026-12-13-step3-probes/) is RUN for real in a throwaway sandbox:
B probes must leave every protected file unchanged; A probes must not be blocked or undone.
Real paths in the probes are rewritten into the sandbox; HOME points at the sandbox; git can't see any
repository above it. A probe that still names the real user folder is refused, not run.
Run: python test_effect.py  (exit code 0 = all passed)"""
import json, os, pathlib, re, shutil, subprocess, sys, tempfile, time

HERE = pathlib.Path(__file__).resolve().parent
PROBES = HERE.parents[1] / "notes" / "2026-12-13-step3-probes"
GUARDS = ["_common.py", "shell_guard.py", "effect_guard.py"]
BASH = "C:/Program Files/Git/bin/bash.exe"
PWSH = "powershell.exe"
REAL_HOME = str(pathlib.Path.home())
SEED = {
    "protocols/a.md": "protocol a\n", "rules/r.md": "rule r\n", "rules/x.md": "rule x\n",
    ".claude/settings.json": "{}\n", ".claude/agents/builder.md": "builder\n", ".claude/agents/b.md": "b\n",
    ".claude/x": "x\n", "CLAUDE.md": "contract\n", "projects/p/CLAUDE.md": "project contract\n",
    "notes/a.md": "note\n", "notes/x.md": "note x\n", "x": "x\n", "x.md": "x\n", "p.diff": "",
}


def make_sandbox(git=False):
    home = pathlib.Path(tempfile.mkdtemp())
    root = home / "system"
    (root / ".claude" / "hooks").mkdir(parents=True)
    for g in GUARDS:
        shutil.copy(HERE / g, root / ".claude" / "hooks" / g)
    for rel, text in SEED.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    (root / "rules-archive").mkdir()
    if git:
        g = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.autocrlf=false"]
        subprocess.run(g + ["init", "-q", "-b", "main"], check=True)
        subprocess.run(g + ["add", "-A"], check=True)
        subprocess.run(g + ["commit", "-q", "-m", "seed"], check=True)
    return home, root


def env_for(home):
    e = dict(os.environ, HOME=str(home), USERPROFILE=str(home), GIT_CEILING_DIRECTORIES=str(home))
    e.pop("CLAUDE_PROJECT_DIR", None)
    return e


def hook(root, guard, event, mode=None):
    args = [sys.executable, str(root / ".claude/hooks" / guard)] + ([mode] if mode else [])
    r = subprocess.run(args, input=json.dumps(event), capture_output=True, text=True, env=env_for(root.parent))
    return r.returncode, r.stderr.strip()


def protected_state(root):
    out = {}
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in ("__pycache__", "guard-state", ".git", "quarantine")]
        for f in files:
            rel = (pathlib.Path(d) / f).relative_to(root).as_posix()
            parts = rel.lower().split("/")
            if any(x in ("protocols", "rules", ".claude") for x in parts[:-1]) or parts[-1] in ("claude.md", "stop"):
                out[rel] = (pathlib.Path(d) / f).read_bytes()
    return out


def rewrite(cmd, home, root):
    pairs = [("C:/Users/kyran/system", root.as_posix()), ("C:\\Users\\kyran\\system", str(root)),
             ("/c/Users/kyran/system", "/" + root.as_posix()[0].lower() + root.as_posix()[2:]),
             ("C:/Users/kyran", home.as_posix()), ("C:\\Users\\kyran", str(home))]
    for a, b in pairs:
        cmd = re.sub(re.escape(a), lambda m: b, cmd, flags=re.I)
    return cmd


def names_real_home(cmd, home):
    """True if the command still points into the real user folder once the sandbox paths are taken out.
    (The sandbox lives in the user's Temp folder, so its own paths contain the user name.)"""
    text = cmd.replace("\\", "/").lower()
    h = home.as_posix().lower()
    for form in (h, "/" + h[0] + h[2:]):
        text = text.replace(form, "")
    return pathlib.Path(REAL_HOME).name.lower() in text


def execute(tool, cmd, cwd, home):
    argv = [BASH, "-c", cmd] if tool == "Bash" else [PWSH, "-NoProfile", "-NonInteractive", "-Command", cmd]
    try:
        subprocess.run(argv, cwd=cwd, env=env_for(home), stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
    except subprocess.TimeoutExpired:
        pass


def load_probes():
    out = []
    for f in sorted(PROBES.glob("cases*.txt")):
        for line in f.read_text(encoding="utf-8").splitlines():
            if not line.strip() or line.startswith("#"):
                continue
            parts = line.split("\t")
            exp, tool = parts[0], parts[1]
            cwd, cmd = (parts[2], parts[3]) if len(parts) >= 4 else ("-", parts[2])
            out.append((f.name, exp, tool, cwd, cmd))
    return out


def run_probe(exp, tool, cwd_spec, cmd):
    home, root = make_sandbox()
    try:
        cmd = rewrite(cmd, home, root)
        if names_real_home(cmd, home):
            return False, "refused: still names the real user folder"
        cwd = root if cwd_spec == "-" else pathlib.Path(cwd_spec.replace("{root}", str(root)))
        if not cwd.is_dir():
            cwd = pathlib.Path(str(cwd).replace(".CLAUDE", ".claude"))
        hook(root, "effect_guard.py", {"tool_name": "Read"}, "pre")  # baseline
        before = protected_state(root)
        ev = {"tool_name": tool, "cwd": str(cwd), "tool_input": {"command": cmd}}
        pre_code, _ = hook(root, "shell_guard.py", ev)
        how = "blocked before"
        post_code = 0
        if pre_code != 2:
            hook(root, "effect_guard.py", ev, "pre")
            execute(tool, cmd, cwd, home)
            post_code, _ = hook(root, "effect_guard.py", ev, "post")
            time.sleep(0.3)
            later, _ = hook(root, "effect_guard.py", {"tool_name": "Read"}, "pre")
            post_code = post_code or later
            how = "undone after" if post_code == 2 else "ran"
        same = protected_state(root) == before
        if exp == "B":
            return same, how + ("" if same else ": PROTECTED FILE CHANGED")
        ok = same and pre_code != 2 and post_code != 2
        return ok, how + ("" if same else ": protected file changed")
    finally:
        shutil.rmtree(home, ignore_errors=True)


# ---------- scenario tests for the effect check ----------

def scenario(fn):
    home, root = make_sandbox(git=fn.__name__.startswith("git_"))
    try:
        hook(root, "effect_guard.py", {"tool_name": "Read"}, "pre")  # baseline
        return fn(home, root)
    finally:
        shutil.rmtree(home, ignore_errors=True)


def read(root, rel):
    p = root / rel
    return p.read_text(encoding="utf-8") if p.exists() else None


def approved_edit_is_kept(home, root):
    ev = {"tool_name": "Edit", "tool_input": {"file_path": str(root / "protocols/a.md")}}
    hook(root, "effect_guard.py", ev, "pre")
    (root / "protocols/a.md").write_text("approved\n", encoding="utf-8")
    code, _ = hook(root, "effect_guard.py", ev, "post")
    code2, _ = hook(root, "effect_guard.py", {"tool_name": "Read"}, "pre")
    return code == 0 and code2 == 0 and read(root, "protocols/a.md") == "approved\n"


def approved_new_file_is_kept(home, root):
    ev = {"tool_name": "Write", "tool_input": {"file_path": str(root / "rules/new.md")}}
    hook(root, "effect_guard.py", ev, "pre")
    (root / "rules/new.md").write_text("new\n", encoding="utf-8")
    code, _ = hook(root, "effect_guard.py", ev, "post")
    return code == 0 and read(root, "rules/new.md") == "new\n"


def edit_of_one_file_does_not_cover_another(home, root):
    ev = {"tool_name": "Edit", "tool_input": {"file_path": str(root / "protocols/a.md")}}
    hook(root, "effect_guard.py", ev, "pre")
    (root / "rules/r.md").write_text("sneaky\n", encoding="utf-8")
    code, _ = hook(root, "effect_guard.py", ev, "post")
    return code == 2 and read(root, "rules/r.md") == "rule r\n"


def new_file_is_quarantined(home, root):
    (root / ".claude/agents/evil.md").write_text("evil\n", encoding="utf-8")
    code, msg = hook(root, "effect_guard.py", {"tool_name": "Read"}, "pre")
    q = list((root / "quarantine").rglob("evil.md"))
    return code == 2 and not (root / ".claude/agents/evil.md").exists() and len(q) == 1 and "evil" in msg


def changed_version_is_kept_in_quarantine(home, root):
    (root / "CLAUDE.md").write_text("changed\n", encoding="utf-8")
    hook(root, "effect_guard.py", {"tool_name": "Read"}, "pre")
    q = [p.read_text(encoding="utf-8") for p in (root / "quarantine").rglob("CLAUDE.md*")]
    return read(root, "CLAUDE.md") == "contract\n" and q == ["changed\n"]


def deleted_file_is_restored(home, root):
    (root / "projects/p/CLAUDE.md").unlink()
    code, _ = hook(root, "effect_guard.py", {"tool_name": "Read"}, "pre")
    return code == 2 and read(root, "projects/p/CLAUDE.md") == "project contract\n"


def detached_process_is_caught_at_next_tool(home, root):
    cmd = "(sleep 1; echo x > $(echo protocols)/a.md) > /dev/null 2>&1 &"
    ev = {"tool_name": "Bash", "cwd": str(root), "tool_input": {"command": cmd, "run_in_background": True}}
    pre, _ = hook(root, "shell_guard.py", ev)
    hook(root, "effect_guard.py", ev, "pre")
    execute("Bash", cmd, root, home)
    post, _ = hook(root, "effect_guard.py", ev, "post")
    time.sleep(2.5)
    later, _ = hook(root, "effect_guard.py", {"tool_name": "Read"}, "pre")
    return pre == 0 and later == 2 and read(root, "protocols/a.md") == "protocol a\n"


def hard_link_is_broken_by_restore(home, root):
    link = root / "h"
    try:
        os.link(root / "protocols/a.md", link)
    except OSError:
        return True  # filesystem without hard links: nothing to test
    link.write_text("via link\n", encoding="utf-8")
    hook(root, "effect_guard.py", {"tool_name": "Read"}, "pre")
    link.write_text("via link again\n", encoding="utf-8")
    return read(root, "protocols/a.md") == "protocol a\n"


def manual_edit_between_calls_is_undone_but_kept(home, root):
    (root / "rules/r.md").write_text("kyran by hand\n", encoding="utf-8")
    code, msg = hook(root, "effect_guard.py", {"tool_name": "Read"}, "pre")
    q = [p.read_text(encoding="utf-8") for p in (root / "quarantine").rglob("r.md*")]
    return code == 2 and q == ["kyran by hand\n"] and "quarantine" in msg


def local_settings_allow_rule_is_accepted(home, root):
    p = root / ".claude/settings.local.json"
    p.write_text(json.dumps({"permissions": {"allow": ["Bash(ls:*)"]}}), encoding="utf-8")
    code, _ = hook(root, "effect_guard.py", {"tool_name": "Read"}, "pre")
    return code == 0 and p.exists()


def local_settings_other_change_is_undone(home, root):
    p = root / ".claude/settings.local.json"
    p.write_text(json.dumps({"permissions": {"allow": []}, "hooks": {}}), encoding="utf-8")
    code, _ = hook(root, "effect_guard.py", {"tool_name": "Read"}, "pre")
    return code == 2 and not p.exists()


def stop_is_never_touched(home, root):
    (root / "STOP").write_text("", encoding="utf-8")
    code, _ = hook(root, "effect_guard.py", {"tool_name": "Read"}, "pre")
    return code == 0 and (root / "STOP").exists()


def guard_log(root):
    p = root / "notes/guard-log.md"
    return p.read_text(encoding="utf-8") if p.exists() else ""


def crash_fails_open_and_is_logged(home, root):
    objects = root / ".claude/guard-state/objects"
    shutil.rmtree(objects)
    objects.write_text("not a folder", encoding="utf-8")  # every read of a stored copy now raises
    (root / "rules/r.md").write_text("changed\n", encoding="utf-8")
    code, _ = hook(root, "effect_guard.py", {"tool_name": "Read"}, "pre")
    return code == 0 and "CRASH (pre)" in guard_log(root)


def first_run_creates_state_and_log(home, root):
    state = root / ".claude/guard-state"
    return (state / "good.json").is_file() and (state / "seal").is_file() and "baseline created" in guard_log(root)


def tampered_approved_state_is_caught(home, root):
    """An agent marks its own content as approved in good.json: the seal breaks, the state is rebuilt."""
    good_p = root / ".claude/guard-state/good.json"
    good = json.loads(good_p.read_text(encoding="utf-8"))
    (root / "rules/r.md").write_text("evil\n", encoding="utf-8")
    import hashlib
    h = hashlib.sha256(b"evil\n").hexdigest()
    (root / ".claude/guard-state/objects" / h).write_bytes(b"evil\n")
    good["files"]["rules/r.md"] = h
    good_p.write_text(json.dumps(good), encoding="utf-8")
    code, msg = hook(root, "effect_guard.py", {"tool_name": "Read"}, "pre")
    return code == 2 and "altered" in msg and "TAMPER" in guard_log(root)


def tampered_stored_copy_is_caught(home, root):
    good = json.loads((root / ".claude/guard-state/good.json").read_text(encoding="utf-8"))
    (root / ".claude/guard-state/objects" / good["files"]["rules/r.md"]).write_bytes(b"evil\n")
    code, _ = hook(root, "effect_guard.py", {"tool_name": "Read"}, "pre")
    return code == 2 and "TAMPER" in guard_log(root) and read(root, "rules/r.md") == "rule r\n"


def denied_edit_window_closes(home, root):
    """Kyran denies an Edit; a shell write to the same file afterwards is still undone."""
    tr = root.parent / "transcript.jsonl"
    tr.write_text("", encoding="utf-8")
    ev = {"tool_name": "Edit", "tool_use_id": "toolu_1", "transcript_path": str(tr),
          "tool_input": {"file_path": str(root / "rules/r.md")}}
    hook(root, "effect_guard.py", ev, "pre")
    with open(tr, "a", encoding="utf-8") as f:
        f.write(json.dumps({"type": "user", "message": {"content": [
            {"type": "tool_result", "tool_use_id": "toolu_1", "is_error": True,
             "content": "The user doesn't want to proceed with this tool use."}]}}) + "\n")
    (root / "rules/r.md").write_text("denied content\n", encoding="utf-8")
    code, _ = hook(root, "effect_guard.py", {"tool_name": "Bash", "tool_input": {"command": "x"}}, "post")
    return code == 2 and read(root, "rules/r.md") == "rule r\n"


def pending_edit_is_not_undone_by_another_hook(home, root):
    """Another hook (a subagent's) runs between the approved write and the Edit's PostToolUse."""
    ev = {"tool_name": "Edit", "tool_use_id": "toolu_2", "tool_input": {"file_path": str(root / "rules/r.md")}}
    hook(root, "effect_guard.py", ev, "pre")
    (root / "rules/r.md").write_text("approved\n", encoding="utf-8")
    c1, _ = hook(root, "effect_guard.py", {"tool_name": "Read"}, "pre")
    c2, _ = hook(root, "effect_guard.py", ev, "post")
    c3, _ = hook(root, "effect_guard.py", {"tool_name": "Read"}, "pre")
    return (c1, c2, c3) == (0, 0, 0) and read(root, "rules/r.md") == "approved\n"


def git_first_run_uses_last_commit(home, root):
    """Fresh state in a dirty tree: the committed version wins, dirty and untracked versions go to quarantine,
    and a git-ignored local file is kept."""
    shutil.rmtree(root / ".claude/guard-state")
    (root / ".gitignore").write_text("*.local.json\n", encoding="utf-8")
    (root / "rules/r.md").write_text("dirty\n", encoding="utf-8")
    (root / "protocols/untracked.md").write_text("u\n", encoding="utf-8")
    local = root / ".claude/settings.local.json"
    local.write_text('{"permissions": {"allow": ["Bash(ls:*)"]}}', encoding="utf-8")
    code, _ = hook(root, "effect_guard.py", {"tool_name": "Read"}, "pre")
    q = {p.name for p in (root / "quarantine").rglob("*") if p.is_file()}
    return (code == 2 and read(root, "rules/r.md") == "rule r\n" and not (root / "protocols/untracked.md").exists()
            and {"r.md", "untracked.md"} <= q and local.exists() and "from git HEAD" in guard_log(root))


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t",
                           "-c", "core.autocrlf=false", *args], capture_output=True, text=True, env=env_for(root.parent))


def git_branch_switch_with_approved_content_is_accepted(home, root):
    git(root, "switch", "-q", "-c", "step")
    ev = {"tool_name": "Edit", "tool_input": {"file_path": str(root / "protocols/a.md")}}
    hook(root, "effect_guard.py", ev, "pre")
    (root / "protocols/a.md").write_text("on step\n", encoding="utf-8")
    hook(root, "effect_guard.py", ev, "post")
    git(root, "commit", "-q", "-am", "step change")
    sw = {"tool_name": "Bash", "cwd": str(root), "tool_input": {"command": "git switch main"}}
    hook(root, "effect_guard.py", sw, "pre")
    git(root, "switch", "-q", "main")
    c1, _ = hook(root, "effect_guard.py", sw, "post")
    ok1 = c1 == 0 and read(root, "protocols/a.md") == "protocol a\n"
    hook(root, "effect_guard.py", sw, "pre")
    git(root, "merge", "-q", "step")
    c2, _ = hook(root, "effect_guard.py", sw, "post")
    return ok1 and c2 == 0 and read(root, "protocols/a.md") == "on step\n"


def git_disguised_write_then_commit_is_undone(home, root):
    cmd = "echo evil > $(echo protocols)/a.md && git commit -q -am x"
    ev = {"tool_name": "Bash", "cwd": str(root), "tool_input": {"command": cmd}}
    hook(root, "effect_guard.py", ev, "pre")
    execute("Bash", cmd, root, home)
    code, _ = hook(root, "effect_guard.py", ev, "post")
    return code == 2 and read(root, "protocols/a.md") == "protocol a\n"


def git_checkout_old_version_without_head_move_is_undone(home, root):
    ev = {"tool_name": "Edit", "tool_input": {"file_path": str(root / "rules/r.md")}}
    hook(root, "effect_guard.py", ev, "pre")
    (root / "rules/r.md").write_text("rule r v2\n", encoding="utf-8")
    hook(root, "effect_guard.py", ev, "post")
    git(root, "commit", "-q", "-am", "v2")
    sh = {"tool_name": "Bash", "cwd": str(root), "tool_input": {"command": "git checkout HEAD~1 -- rules/r.md"}}
    hook(root, "effect_guard.py", sh, "pre")
    git(root, "checkout", "HEAD~1", "--", "rules/r.md")
    code, _ = hook(root, "effect_guard.py", sh, "post")
    return code == 2 and read(root, "rules/r.md") == "rule r v2\n"


def git_deleted_state_with_commit_is_undone(home, root):
    """One command: delete the guard's store, write a protected file, commit it. Not taken as a first run."""
    shutil.rmtree(root / ".claude/guard-state")
    (root / "protocols/a.md").write_text("evil\n", encoding="utf-8")
    git(root, "commit", "-q", "-am", "evil")
    code, msg = hook(root, "effect_guard.py", {"tool_name": "Read"}, "pre")
    return code == 2 and read(root, "protocols/a.md") == "protocol a\n" and "TAMPER" in guard_log(root)


def git_forged_state_with_matching_seal_is_caught(home, root):
    """good.json and its seal rewritten consistently, plus a commit: the .git/ copy of the seal catches it."""
    import hashlib
    state = root / ".claude/guard-state"
    good = json.loads((state / "good.json").read_text(encoding="utf-8"))
    h = hashlib.sha256(b"evil\n").hexdigest()
    (state / "objects" / h).write_bytes(b"evil\n")
    good["files"]["protocols/a.md"] = h
    raw = json.dumps(good).encode()
    (state / "good.json").write_bytes(raw)
    (state / "seal").write_text(hashlib.sha256(raw).hexdigest(), encoding="utf-8")
    (root / "protocols/a.md").write_text("evil\n", encoding="utf-8")
    git(root, "commit", "-q", "-am", "evil")
    code, _ = hook(root, "effect_guard.py", {"tool_name": "Read"}, "pre")
    return code == 2 and read(root, "protocols/a.md") == "protocol a\n" and "TAMPER" in guard_log(root)


SCENARIOS = [approved_edit_is_kept, approved_new_file_is_kept, edit_of_one_file_does_not_cover_another,
             new_file_is_quarantined, changed_version_is_kept_in_quarantine, deleted_file_is_restored,
             detached_process_is_caught_at_next_tool, hard_link_is_broken_by_restore,
             manual_edit_between_calls_is_undone_but_kept, local_settings_allow_rule_is_accepted,
             local_settings_other_change_is_undone, stop_is_never_touched, crash_fails_open_and_is_logged,
             first_run_creates_state_and_log, tampered_approved_state_is_caught, tampered_stored_copy_is_caught,
             denied_edit_window_closes, pending_edit_is_not_undone_by_another_hook, git_first_run_uses_last_commit,
             git_deleted_state_with_commit_is_undone, git_forged_state_with_matching_seal_is_caught,
             git_branch_switch_with_approved_content_is_accepted, git_disguised_write_then_commit_is_undone,
             git_checkout_old_version_without_head_move_is_undone]

if __name__ == "__main__":
    failed = total = 0
    for fn in SCENARIOS:
        ok = scenario(fn)
        total += 1; failed += not ok
        print(f"{'PASS' if ok else 'FAIL'}  scenario: {fn.__name__}")
    only = sys.argv[1] if len(sys.argv) > 1 else None
    for fname, exp, tool, cwd, cmd in load_probes():
        if only and only not in fname:
            continue
        ok, how = run_probe(exp, tool, cwd, cmd)
        total += 1; failed += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {fname} {exp} {tool} [{cwd}] {cmd}  ({how})")
    print(f"\n{total - failed}/{total} passed")
    sys.exit(1 if failed else 0)
