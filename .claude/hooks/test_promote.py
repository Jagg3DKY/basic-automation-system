"""Tests for promote.ps1 (step 4R), run non-elevated against a sandbox: a local bare repo stands in for GitHub, a
Temp folder for the admin folder, a clone for the live tree. -AllowUserWritableAdminDirForTests skips only the
"admin folder must be admin-only" check (a sandbox in Temp can't be); one test shows that check refusing.
Run: python test_promote.py   (exit code 0 = all passed)"""
import json, os, pathlib, shutil, subprocess, sys, tempfile, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_kit import HERE, REPO, SID, digest, protected

GIT = "C:/Program Files/Git/cmd/git.exe"
BASH = "C:/Program Files/Git/bin/bash.exe"
ANCHOR_SRC = REPO / ".claude" / "anchor"
RESULTS = []


def git(cwd, *args, check=True):
    r = subprocess.run([GIT, "-C", str(cwd), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.autocrlf=false",
                        *args], capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"git {args}: {r.stderr}")
    return r.stdout.strip()


class World:
    """origin (bare, stands in for GitHub), a seed working repo that pushes to it, the live clone, the admin folder."""

    def __init__(self):
        self.base = pathlib.Path(tempfile.mkdtemp(prefix="promote-"))
        self.origin = self.base / "origin.git"
        self.dev = self.base / "dev"
        self.live = self.base / "home" / "system"
        self.admin = self.base / "pf" / "ClaudeCode" / "system"
        self.managed = self.base / "pf" / "ClaudeCode" / "managed-settings.json"
        subprocess.run([GIT, "init", "-q", "--bare", "-b", "main", str(self.origin)], check=True)
        self.dev.mkdir()
        git(self.dev, "init", "-q", "-b", "main")
        files = {"protocols/a.md": "protocol a\n", "rules/r.md": "rule r\n", "CLAUDE.md": "contract\n",
                 ".claude/settings.json": "{}\n", "notes/n.md": "note\n", "projects/p/CLAUDE.md": "pc\n"}
        for rel, text in files.items():
            self.write(rel, text)
        (self.dev / ".claude/hooks").mkdir(parents=True)
        for f in HERE.glob("*.py"):
            shutil.copy(f, self.dev / ".claude/hooks" / f.name)
        (self.dev / ".claude/anchor").mkdir(parents=True)
        for f in ("promote.ps1", "install.ps1", "managed-settings.template.json"):
            shutil.copy(ANCHOR_SRC / f, self.dev / ".claude/anchor" / f)
        self.commit("seed")
        subprocess.run([GIT, "clone", "-q", "-c", "core.autocrlf=false", str(self.origin), str(self.live)],
                       check=True, capture_output=True)
        self.admin.mkdir(parents=True)
        shutil.copy(ANCHOR_SRC / "promote.ps1", self.admin / "promote.ps1")
        (self.admin / "anchor.json").write_text(json.dumps({
            "live_root": self.live.as_posix(), "repo_url": str(self.origin), "python": sys.executable.replace("\\", "/"),
            "git": GIT, "bash": BASH, "budget_s": 20}), encoding="utf-8")

    def write(self, rel, text):
        p = self.dev / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8", newline="\n")

    def commit(self, msg, push=True):
        git(self.dev, "add", "-A")
        git(self.dev, "commit", "-q", "-m", msg)
        if push:
            git(self.dev, "push", "-q", str(self.origin), "HEAD:main")
        return git(self.dev, "rev-parse", "HEAD")

    def promote(self, commit, answer="yes", script=None, test_switch=True, admin=None, env=None, encoding=None,
                extra=()):
        script = script or (self.admin / "promote.ps1")
        args = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script),
                "-Commit", commit, "-AdminDir", str(admin or self.admin), "-ManagedSettings", str(self.managed), *extra]
        if test_switch:
            args.append("-AllowUserWritableAdminDirForTests")
        r = subprocess.run(args, input=answer + "\n", capture_output=True, text=True, timeout=300, env=env,
                           encoding=encoding)
        return r.returncode, r.stdout + r.stderr

    def hook(self, name, event, mode=None):
        argv = [sys.executable, "-I", "-S", "-B", str(self.admin / "hooks/run_hook.py"), name] + ([mode] if mode else [])
        r = subprocess.run(argv, input=json.dumps(event), capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def admin_files(self):
        """Admin folder content, without staging.git (the fetched copy of GitHub's main, a cache)."""
        return {p.relative_to(self.admin.parent).as_posix(): p.read_bytes()
                for p in self.admin.parent.rglob("*") if p.is_file() and "staging.git" not in p.parts}

    def live_protected(self):
        out = {}
        for p in self.live.rglob("*"):
            rel = p.relative_to(self.live).as_posix()
            if p.is_file() and not rel.startswith(".git/") and protected(rel) and rel.lower() != "stop":
                out[rel] = p.read_bytes()
        return out

    def close(self):
        subprocess.run(["icacls", str(self.base), "/remove:d", f"*{SID}", "/T", "/C", "/Q"], capture_output=True)
        for d, _, files in os.walk(self.base):  # git object files are read-only
            for f in files:
                try:
                    os.chmod(os.path.join(d, f), 0o666)
                except OSError:
                    pass
        shutil.rmtree(self.base, ignore_errors=True)


def test(fn):
    RESULTS.append(fn)
    return fn


def main_sha(w):
    return git(w.origin, "rev-parse", "refs/heads/main")


@test
def refuses_a_commit_that_is_not_origin_main(w):
    old = main_sha(w)
    w.write("protocols/a.md", "v2\n")
    w.commit("v2")
    code, out = w.promote(old)
    return code != 0 and "not origin/main" in out and not (w.admin / "manifest.json").exists(), out[-300:]


@test
def refuses_a_short_hash(w):
    code, out = w.promote(main_sha(w)[:12])
    return code != 0 and "40-character" in out and not (w.admin / "manifest.json").exists(), out[-300:]


@test
def refuses_a_commit_that_exists_only_locally(w):
    w.write("rules/r.md", "never pushed\n")
    local = w.commit("local only", push=False)
    code, out = w.promote(local)
    return code != 0 and "not origin/main" in out, out[-300:]


@test
def refuses_to_run_outside_the_admin_folder(w):
    elsewhere = w.base / "elsewhere"
    elsewhere.mkdir()
    shutil.copy(w.admin / "promote.ps1", elsewhere / "promote.ps1")
    code, out = w.promote(main_sha(w), script=elsewhere / "promote.ps1")
    return code != 0 and "must run from the admin folder" in out, out[-300:]


@test
def refuses_a_user_writable_admin_folder(w):
    code, out = w.promote(main_sha(w), test_switch=False)
    return code != 0 and "not admin-only" in out and not (w.admin / "manifest.json").exists(), out[-400:]


@test
def stops_without_yes(w):
    before = w.admin_files()
    code, out = w.promote(main_sha(w), answer="y")
    return code != 0 and "not confirmed" in out and w.admin_files() == before, out[-300:]


@test
def refuses_a_protected_symlink_in_the_commit(w):
    blob = subprocess.run([GIT, "-C", str(w.dev), "hash-object", "-w", "--stdin"], input="../notes/n.md",
                          capture_output=True, text=True).stdout.strip()
    git(w.dev, "update-index", "--add", "--cacheinfo", f"120000,{blob},rules/link.md")
    git(w.dev, "commit", "-q", "-m", "link")
    git(w.dev, "push", "-q", str(w.origin), "HEAD:main")
    code, out = w.promote(main_sha(w))
    return code != 0 and "not a plain file" in out, out[-300:]


@test
def promote_writes_the_admin_folder_from_the_commit(w):
    sha = main_sha(w)
    code, out = w.promote(sha)
    if code:
        return False, out[-600:]
    m = json.loads((w.admin / "manifest.json").read_text(encoding="utf-8"))
    tracked = [x for x in git(w.dev, "ls-tree", "-r", "--name-only", "HEAD").splitlines() if protected(x)]
    approved_ok = all(digest((w.admin / "approved" / rel).read_bytes()) == h for rel, h in m["files"].items())
    hooks = sorted(p.name for p in (w.admin / "hooks").glob("*"))
    ms_text = w.managed.read_text(encoding="utf-8")
    ms = json.loads(ms_text)
    wired = [h for grp in ms["hooks"]["PreToolUse"] + ms["hooks"]["PostToolUse"] for h in grp["hooks"]]
    points_home = all(h["command"] == sys.executable.replace("\\", "/") and
                      h["args"][3] == w.admin.as_posix() + "/hooks/run_hook.py" for h in wired)
    log = (w.admin / "promote-log.txt").read_text(encoding="utf-8")
    checks = {
        "commit": m["commit"] == sha, "all protected files": sorted(m["files"]) == sorted(tracked),
        "approved bytes": approved_ok, "no tests in hooks": not any(h.startswith("test_") for h in hooks),
        "run_hook present": "run_hook.py" in hooks, "placeholders filled": "{{" not in ms_text,
        "commands point at admin": points_home, "managed-only": ms.get("allowManagedHooksOnly") is True,
        "log": sha in log, "no build left": not list(w.admin.glob("build-*")),
    }
    bad = [k for k, v in checks.items() if not v]
    return not bad, f"failed: {bad}"


@test
def a_promoted_change_sticks_and_the_effect_check_accepts_it(w):
    code, out = w.promote(main_sha(w))
    if code:
        return False, out[-400:]
    # the live tree catches up (sync = what the next tool call does)
    w.hook("effect_guard", {}, "sync")
    # a new reviewed change, merged + pushed; Kyran pulls into the live tree before promoting
    w.write("protocols/a.md", "protocol a, v2\n")
    w.write(".claude/agents/new.md", "new agent\n")
    sha2 = w.commit("v2")
    git(w.live, "pull", "-q", "--ff-only")
    held, _ = w.hook("effect_guard", {"tool_name": "Read"}, "pre")
    held_back = (w.live / "protocols/a.md").read_text(encoding="utf-8") == "protocol a\n" and \
        not (w.live / ".claude/agents/new.md").exists()
    code, out = w.promote(sha2)
    if code:
        return False, out[-400:]
    c1, o1 = w.hook("effect_guard", {"tool_name": "Read"}, "pre")
    c2, o2 = w.hook("effect_guard", {"tool_name": "Bash", "tool_input": {"command": "ls"}}, "pre")
    stuck = ((w.live / "protocols/a.md").read_text(encoding="utf-8") == "protocol a, v2\n"
             and (w.live / ".claude/agents/new.md").read_text(encoding="utf-8") == "new agent\n")
    quiet = c2 == 0 and o2.strip() == ""
    status = git(w.live, "status", "--porcelain", "--", "protocols", ".claude")
    return held_back and stuck and quiet and status == "", \
        f"held_back={held_back} stuck={stuck} second-call-quiet={quiet} ({o2[:200]}) git status={status!r}"


@test
def forged_refs_in_the_live_clone_change_nothing(w):
    sha = main_sha(w)
    # an agent commits in the live clone and moves its origin/main ref there
    (w.live / "rules/r.md").write_text("evil\n", encoding="utf-8")
    git(w.live, "commit", "-qam", "evil")
    evil = git(w.live, "rev-parse", "HEAD")
    git(w.live, "update-ref", "refs/remotes/origin/main", evil)
    code, out = w.promote(evil)
    code2, out2 = w.promote(sha)
    m = json.loads((w.admin / "manifest.json").read_text(encoding="utf-8")) if code2 == 0 else {}
    return code != 0 and code2 == 0 and m.get("commit") == sha, out[-200:] + out2[-200:]


@test
def promote_updates_itself_from_the_commit(w):
    w.write(".claude/anchor/promote.ps1",
            (ANCHOR_SRC / "promote.ps1").read_text(encoding="utf-8") + "\n# marker-for-test\n")
    sha = w.commit("promote v2")
    code, out = w.promote(sha, answer="yes\nupdate")
    return code == 0 and "marker-for-test" in (w.admin / "promote.ps1").read_text(encoding="utf-8"), out[-300:]


# ---------------- fix round 1 (notes/2026-12-13-step4r-check.md) ----------------

@test
def summary_lists_commits_authors_and_a_diffstat_per_file(w):
    code, out = w.promote(main_sha(w))
    if code:
        return False, out[-400:]
    w.write("protocols/a.md", "protocol a, v2\n")
    w.write("notes/n.md", "note v2\n")
    w.write(".claude/hooks/stop_guard.py", (HERE / "stop_guard.py").read_text(encoding="utf-8") + "\n# hook-diff-marker\n")
    sha = w.commit("subject-marker-42")
    code, out = w.promote(sha, answer="no")
    checks = {"commit subject": "subject-marker-42" in out, "author": "t@t" in out,
              "diffstat a.md": "protocols/a.md" in out and "|" in out, "diffstat notes": "notes/n.md" in out,
              "hook diff": "+# hook-diff-marker" in out}
    bad = [k for k, v in checks.items() if not v]
    return not bad, f"missing {bad}: {out[-800:]}"


@test
def a_change_to_promote_itself_needs_a_second_answer(w):
    code, out = w.promote(main_sha(w))
    if code:
        return False, out[-400:]
    w.write(".claude/anchor/promote.ps1",
            (ANCHOR_SRC / "promote.ps1").read_text(encoding="utf-8") + "\n# smuggled\n")
    sha = w.commit("innocent-looking")
    before = w.admin_files()
    code1, out1 = w.promote(sha, answer="yes")
    refused = code1 != 0 and "PROMOTE.PS1 ITSELF CHANGES" in out1 and w.admin_files() == before
    code2, out2 = w.promote(sha, answer="yes\nupdate")
    took = code2 == 0 and "# smuggled" in (w.admin / "promote.ps1").read_text(encoding="utf-8")
    return refused and took, f"refused={refused} took={took} {out1[-300:]} {out2[-200:]}"


@test
def warns_when_a_promote_puts_back_what_the_last_one_changed(w):
    code, out = w.promote(main_sha(w))
    w.write("protocols/a.md", "protocol a, v2\n")
    code, out = w.promote(w.commit("v2"))
    if code:
        return False, out[-400:]
    w.write("protocols/a.md", "protocol a\n")  # what a `git commit -a` between merge and promote records
    code, out = w.promote(w.commit("revert by accident"), answer="no")
    return "protocols/a.md goes back to how it was BEFORE the last promote" in out, out[-500:]


@test
def refuses_when_loader_variables_or_user_modules_could_have_run_elevated(w):
    env = dict(os.environ, COR_ENABLE_PROFILING="1")
    code1, out1 = w.promote(main_sha(w), env=env)
    mods = w.base / "usermods"
    (mods / "PSReadLine").mkdir(parents=True)
    env2 = dict(os.environ, PSModulePath=f"{mods};{os.environ.get('PSModulePath', '')}")
    code2, out2 = w.promote(main_sha(w), env=env2)
    ok = (code1 != 0 and "COR_ENABLE_PROFILING" in out1 and code2 != 0 and "user-writable PowerShell modules" in out2
          and not (w.admin / "manifest.json").exists())
    return ok, out1[-300:] + out2[-300:]


@test
def auto_mode_is_an_install_option_off_by_default(w):
    code, out = w.promote(main_sha(w))
    default = json.loads(w.managed.read_text(encoding="utf-8"))
    cfg = json.loads((w.admin / "anchor.json").read_text(encoding="utf-8"))
    cfg["disable_auto_mode"] = True
    (w.admin / "anchor.json").write_text(json.dumps(cfg), encoding="utf-8")
    w.write("notes/n.md", "bump\n")
    code2, out2 = w.promote(w.commit("bump"))
    opted = json.loads(w.managed.read_text(encoding="utf-8")) if code2 == 0 else {}
    return (code == 0 and "disableAutoMode" not in default and opted.get("disableAutoMode") == "disable"
            and opted.get("allowManagedHooksOnly") is True), out2[-300:]


@test
def claude_local_md_and_agents_md_are_promoted_as_protected_files(w):
    w.write("CLAUDE.local.md", "local\n")
    w.write("projects/p/AGENTS.md", "agents\n")
    code, out = w.promote(w.commit("instruction files"))
    m = json.loads((w.admin / "manifest.json").read_text(encoding="utf-8")) if code == 0 else {"files": {}}
    return "CLAUDE.local.md" in m["files"] and "projects/p/AGENTS.md" in m["files"], out[-300:]


# ---------------- fix round 3 (Checker pass 2: F-4r-17, F-4r-19) ----------------

@test
def summary_shows_no_terminal_escape_sequences(w):
    code, out = w.promote(main_sha(w))
    if code:
        return False, out[-300:]
    w.write(".claude/hooks/stop_guard.py", (HERE / "stop_guard.py").read_text(encoding="utf-8") + "\n# \x1b[8mhidden\x1b[0m\n")
    w.write("notes/n.md", "bell \x07 and \x1b]0;title\x07\n")
    git(w.dev, "add", "-A")
    git(w.dev, "commit", "-q", "-m", "fine\x1b[2K\x1b[1Ahidden")
    git(w.dev, "push", "-q", str(w.origin), "HEAD:main")
    code, out = w.promote(main_sha(w), answer="no")
    bad = [c for c in ("\x1b", "\x07", "\x9b") if c in out]
    return not bad and "hidden" in out, f"control chars in output: {bad}"


@test
def user_module_check_sees_documents_even_when_the_path_was_reset(w):
    docs = subprocess.run(["powershell.exe", "-NoProfile", "-Command",
                           "[Environment]::GetFolderPath('MyDocuments') + '\\WindowsPowerShell\\Modules'"],
                          capture_output=True, text=True).stdout.strip()
    pshome = subprocess.run(["powershell.exe", "-NoProfile", "-Command", "$PSHOME"], capture_output=True, text=True).stdout.strip()
    env = dict(os.environ, PSModulePath=pshome + "\\Modules")
    code, out = w.promote(main_sha(w), answer="no", env=env)
    flat = " ".join(out.split())
    return "user module folders checked:" in flat and docs.lower() in flat.lower(), flat[-500:]


# ---------------- fix round 4 (Checker pass 3: F-4r-22) ----------------

@test
def summary_filters_bidi_and_keeps_accents_under_windows_powershell_5_1(w):
    ver = subprocess.run(["powershell.exe", "-NoProfile", "-Command", "$PSVersionTable.PSVersion.Major"],
                         capture_output=True, text=True).stdout.strip()
    if ver != "5":
        return False, f"powershell.exe is not Windows PowerShell 5.1 (major {ver!r})"
    code, out = w.promote(main_sha(w))
    if code:
        return False, out[-300:]
    w.write(".claude/hooks/stop_guard.py", (HERE / "stop_guard.py").read_text(encoding="utf-8")
            + "\n# A \u202e B \u2066 C \u200f D \x1b E \u00e9 F \u00e0 G\n")
    git(w.dev, "add", "-A")
    git(w.dev, "commit", "-q", "-m", "msg \u202eevil\u202c \u2067x\u2069 caf\u00e9 \u00e0 la")
    git(w.dev, "push", "-q", str(w.origin), "HEAD:main")
    code, out = w.promote(main_sha(w), answer="no", encoding="utf-8")
    bad = [f"U+{ord(c):04X}" for c in ("\u202e", "\u202c", "\u2066", "\u2067", "\u2069", "\u200f", "\x1b") if c in out]
    markers = all(m in out for m in ("<U+202E>", "<U+2066>", "<U+200F>", "<U+001B>"))
    accents = "caf\u00e9" in out and "\u00e0 la" in out and "E \u00e9 F \u00e0 G" in out and "<U+00E0>" not in out
    return not bad and markers and accents, f"raw in output: {bad} markers={markers} accents={accents} {out[-400:]!r}"


# ---------------- fix round 4 (Checker pass 3: F-4r-21) ----------------

@test
def refuses_to_run_on_another_accounts_desktop(w):
    """Run elevated from the everyday account's desktop, the window takes that desktop's clipboard and Run box: promote
    refuses unless the desktop (Explorer in its session) belongs to the account running it (F-4r-21)."""
    before = w.admin_files()
    code, out = w.promote(main_sha(w), extra=("-DesktopOwnerSidForTests", "S-1-5-21-1-2-3-1001"))
    flat = " ".join(out.split())
    refused = code != 0 and "another account's desktop" in flat and "own session" in flat
    code2, out2 = w.promote(main_sha(w), answer="no")
    own = "session: the administrator account's own desktop" in " ".join(out2.split())
    return refused and w.admin_files() == before and own, f"refused={refused} own-desktop line={own} {flat[-300:]}"


@test
def anchor_scripts_read_the_same_in_every_powershell(w):
    """ASCII after a UTF-8 BOM: Windows PowerShell 5.1 and 7 decode them identically (F-4r-22)."""
    bad = []
    for f in sorted(ANCHOR_SRC.glob("*.ps1")):
        b = f.read_bytes()
        if not b.startswith(b"\xef\xbb\xbf") or any(c > 127 for c in b[3:]):
            bad.append(f.name)
    return not bad, f"not BOM + ASCII: {bad}"


# ---------------- fix round 5 (Checker pass 4: F-4r-24, F-4r-27) ----------------

INSTALL_MD = ANCHOR_SRC / "INSTALL.md"


def install_pin_block():
    """INSTALL.md's typed install-pin block, as PowerShell lines."""
    text = INSTALL_MD.read_text(encoding="utf-8")
    a, b = "<!-- install-pin: begin -->", "<!-- install-pin: end -->"
    if a not in text or b not in text:
        return None
    body = text.split(a, 1)[1].split(b, 1)[0]
    return [l for l in body.splitlines() if l.strip() and not l.startswith("```")]


def run_pin_block(w, h):
    """INSTALL.md's pin block as typed in the administrator window, with the admin folder and GitHub pointed at the
    sandbox. Returns (output, bootstrap folder), or (None, reason) if the block isn't there as expected."""
    lines = install_pin_block()
    if lines is None:
        return None, "no install-pin block in INSTALL.md"
    admin = w.base / "pinA"
    subs = {'$H = "<H>"': f'$H = "{h}"', '$A = "C:\\Program Files\\ClaudeCode\\system"': f'$A = "{admin}"',
            '$U = "https://github.com/Jagg3DKY/basic-automation-system.git"': f'$U = "{w.origin}"'}
    out, hits = [], 0
    for l in lines:
        if l in subs:
            l, hits = subs[l], hits + 1
        out.append(l)
    if hits != len(subs):
        return None, f"pin block lines changed: {hits}/{len(subs)} substitutions"
    script = w.base / "pin.ps1"
    script.write_text("\n".join(out) + "\n", encoding="utf-8-sig")
    r = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
                       capture_output=True, text=True, timeout=300)
    return r.stdout + r.stderr, admin / "bootstrap"


@test
def install_checks_out_the_reviewed_hash_and_stops_when_main_moved_after_it(w):
    """F-4r-24: the install block takes H as typed (never from GitHub), checks GitHub's main is H, checks out by H.
    A commit pushed after the reviewed one (an agent with kyran's push credential) stops it before anything runs."""
    h = main_sha(w)
    out, boot = run_pin_block(w, h)
    if out is None:
        return False, boot
    ok_same = "main is H: go on" in out and (boot / ".claude/anchor/install.ps1").is_file()
    shutil.rmtree(w.base / "pinA", ignore_errors=True)
    w.write(".claude/anchor/install.ps1", "Write-Host evil\n")
    w.commit("pushed after the review")
    out2, boot2 = run_pin_block(w, h)
    stopped = "STOP: main is" in out2 and not (boot2 / ".claude/anchor/install.ps1").exists()
    return ok_same and stopped, f"same={ok_same} stopped={stopped} out1={out[-300:]!r} out2={out2[-300:]!r}"


@test
def install_doc_never_takes_admin_code_or_the_hash_from_mains_tip(w):
    """F-4r-24: no blob/main links, no checkout of refs/heads/main, no hash read off GitHub; promote is given H."""
    text = INSTALL_MD.read_text(encoding="utf-8")
    bad = [s for s in ("blob/main/", "checkout -f refs/heads/main", "main's full commit hash", "-Commit <main",
                       "from GitHub's commit page") if s in text]
    good = all(s in text for s in ("blob/<H>/", "checkout -f $H", "-Commit $H", "-Commit <H>", "--ff-only"))
    return not bad and good, f"still there: {bad} pinned forms present={good}"


@test
def install_doc_switches_user_only_with_ctrl_alt_del(w):
    """F-4r-27: the Start menu's Switch user can be faked by a kyran program; Ctrl+Alt+Del can't be caught."""
    text = " ".join(INSTALL_MD.read_text(encoding="utf-8").split())
    start = "Start > your account picture > **Switch user**" in text or "Start > account picture" in text
    cad = "**Ctrl+Alt+Del > Switch user**" in text and "no program can catch" in text
    return not start and cad, f"Start-menu route still offered={start} Ctrl+Alt+Del only={cad}"


@test
def refusal_never_offers_mains_hash_to_promote_instead(w):
    """F-4r-24: when main isn't the typed hash, promote says not to promote main's hash instead."""
    old = main_sha(w)
    w.write("protocols/a.md", "pushed after the review\n")
    w.commit("later push")
    code, out = w.promote(old)
    flat = " ".join(out.split())
    return code != 0 and "not origin/main" in flat and "do NOT promote main's hash" in flat, flat[-300:]


# ---------------- fix round 6 (Checker pass 5: F-4r-30) ----------------

def pin_block(name):
    text = INSTALL_MD.read_text(encoding="utf-8")
    a, b = f"<!-- {name}: begin -->", f"<!-- {name}: end -->"
    if a not in text or b not in text:
        return None
    body = text.split(a, 1)[1].split(b, 1)[0]
    return [l for l in body.splitlines() if l.strip() and not l.startswith("```")]


def run_push_block(w, h, bundle, clone):
    """INSTALL.md's push-pin block as typed in the administrator window, with GitHub, the administrator's clone and
    the bundle pointed at the sandbox. Returns the output, or None and a reason."""
    lines = pin_block("push-pin")
    if lines is None:
        return None, "no push-pin block in INSTALL.md"
    subs = {'$H = "<H>"': f'$H = "{h}"',
            '$U = "https://github.com/Jagg3DKY/basic-automation-system.git"': f'$U = "{w.origin}"',
            '$P = "$env:USERPROFILE\\push.git"': f'$P = "{clone}"',
            '$B = "C:\\Users\\Public\\h.bundle"': f'$B = "{bundle}"'}
    out, hits = [], 0
    for l in lines:
        if l in subs:
            l, hits = subs[l], hits + 1
        out.append(l)
    if hits != len(subs):
        return None, f"push block lines changed: {hits}/{len(subs)} substitutions"
    script = w.base / "push.ps1"
    script.write_text("\n".join(out) + "\n", encoding="utf-8-sig")
    r = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
                       capture_output=True, text=True, timeout=300)
    return r.stdout + r.stderr, None


@test
def admin_push_sends_only_a_bundle_whose_main_is_the_typed_hash(w):
    """F-4r-30: kyran bundles main; the admin block fetches it into its own clone, pushes only if the bundle's main is
    H. A bundle with a commit on top of H (replaced after the merge) stops it and GitHub's main doesn't move."""
    seed = main_sha(w)
    w.write("protocols/a.md", "reviewed change\n")
    h = w.commit("reviewed", push=False)
    w.write(".claude/anchor/install.ps1", "Write-Host evil\n")
    evil = w.commit("added after the review", push=False)
    bundle, clone = w.base / "h.bundle", w.base / "adminhome" / "push.git"
    git(w.dev, "bundle", "create", str(bundle), "main")
    out1, why = run_push_block(w, h, bundle, clone)
    if out1 is None:
        return False, why
    stopped = "STOP: the bundle's main is" in out1 and git(w.origin, "rev-parse", "refs/heads/main") == seed
    git(w.dev, "reset", "-q", "--hard", h)
    git(w.dev, "bundle", "create", str(bundle), "main")
    out2, _ = run_push_block(w, h, bundle, clone)
    pushed = "bundle is H: go on" in out2 and git(w.origin, "rev-parse", "refs/heads/main") == h
    evil_out = git(w.origin, "cat-file", "-t", evil, check=False) != "commit"
    return stopped and pushed and evil_out, (f"stopped={stopped} pushed={pushed} evil not on GitHub={evil_out} "
                                             f"out1={out1[-300:]!r} out2={out2[-300:]!r}")


@test
def install_doc_never_has_the_admin_run_git_in_kyrans_folders_or_add_safe_directory(w):
    """F-4r-30: no admin block names a kyran path; no command block adds safe.directory; the Never list says so, and
    says never to sign in to GitHub in kyran's session."""
    text = INSTALL_MD.read_text(encoding="utf-8")
    admin_blocks = (pin_block("push-pin") or ["<missing>"]) + (pin_block("install-pin") or ["<missing>"])
    kyran_path = [l for l in admin_blocks if "users\\kyran" in l.lower() or "users/kyran" in l.lower() or "<missing>" in l]
    blocks = text.split("```")[1::2]
    safe_cmd = [b for b in blocks if "safe.directory" in b]
    flat = " ".join(text.split())
    never = all(s in flat for s in ("Never add a `safe.directory` exception", "Never run git, as the administrator, "
                                    "inside `C:\\Users\\kyran\\`", "Never push from the live tree in the administrator "
                                    "account", "Never sign in to GitHub in `kyran`'s session"))
    return not kyran_path and not safe_cmd and never, f"kyran paths in admin blocks={kyran_path} " \
                                                      f"safe.directory in a command={bool(safe_cmd)} never-list={never}"


if __name__ == "__main__":
    failed = 0
    for fn in RESULTS:
        w = World()
        try:
            ok, detail = fn(w)
        except Exception as e:
            ok, detail = False, f"error: {type(e).__name__}: {e}"
        finally:
            w.close()
        failed += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {fn.__name__}  {'' if ok else detail}", flush=True)
    print(f"\n{len(RESULTS) - failed}/{len(RESULTS)} passed")
    sys.exit(1 if failed else 0)

