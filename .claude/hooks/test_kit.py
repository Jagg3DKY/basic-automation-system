"""Shared sandbox for the step-4R tests (not a hook; promote never copies test_*.py to the admin folder).

A sandbox is a throwaway folder in Temp holding:
  home/system/          the live tree (seed files, optionally a git repo)
  admin/system/         an imitation of the admin folder: anchor.json, hooks/, approved/, manifest.json
The admin imitation is made read-only to this (non-elevated) process with a deny ACE, the way the real admin folder
is read-only to agents. Hooks run from it with the same interpreter flags as the managed settings (-I -S -B)."""
import hashlib, json, os, pathlib, shutil, subprocess, sys, tempfile, time

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
BASH = "C:/Program Files/Git/bin/bash.exe"
PWSH = "powershell.exe"
HOOK_FILES = ["_common.py", "run_hook.py", "effect_guard.py", "shell_guard.py", "protect_protocols.py",
              "stop_guard.py", "payment_guard.py", "calendar_guard.py", "notion_guard.py"]
SEED = {
    "protocols/a.md": "protocol a\n", "rules/r.md": "rule r\n", "rules/x.md": "rule x\n",
    ".claude/settings.json": "{}\n", ".claude/agents/builder.md": "builder\n", ".claude/agents/b.md": "b\n",
    ".claude/agents/checker.md": "checker\n", ".claude/x": "x\n", ".claude/hooks/_common.py": "# live copy\n", "CLAUDE.md": "contract\n",
    "projects/p/CLAUDE.md": "project contract\n", "projects/p/protocols/pp.md": "project protocol\n",
    "notes/a.md": "note\n", "notes/x.md": "note x\n", "x": "x\n", "x.md": "x\n", "p.diff": "",
}
FLAGS = ["-I", "-S", "-B"]


def digest(data):
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def protected(rel):
    parts = [x for x in rel.lower().split("/") if x]
    return bool(parts) and (parts[-1] in ("claude.md", "claude.local.md", "agents.md", "stop")
                            or any(x in ("protocols", "rules", ".claude") for x in parts))


def is_link(p):
    return os.path.islink(p) or os.path.isjunction(p)


def my_sid():
    out = subprocess.run(["whoami", "/user", "/fo", "csv", "/nh"], capture_output=True, text=True).stdout
    return out.strip().split(",")[-1].strip('"')


SID = my_sid()


class Box:
    def __init__(self, git=False, budget=None, seed=None, hooks_from=HERE, hard=None):
        self.base = pathlib.Path(tempfile.mkdtemp(prefix="anchor-"))
        self.home = self.base / "home"
        self.root = self.home / "system"
        self.admin = self.base / "admin" / "system"
        self.locked = False
        for rel, text in (seed or SEED).items():
            p = self.root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(text.encode("utf-8") if isinstance(text, str) else text)
        (self.root / "rules-archive").mkdir()
        if git:
            self.git("init", "-q", "-b", "main")
            self.git("add", "-A")
            self.git("commit", "-q", "-m", "seed")
        (self.admin / "hooks").mkdir(parents=True)
        for f in HOOK_FILES:
            if (hooks_from / f).exists():
                shutil.copy(hooks_from / f, self.admin / "hooks" / f)
        files = {}
        for rel, text in (seed or SEED).items():
            if protected(rel) and rel.lower() != "stop":
                data = (self.root / rel).read_bytes()
                files[rel] = digest(data)
                dest = self.admin / "approved" / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
        (self.admin / "manifest.json").write_text(json.dumps({"commit": "seed", "files": files}), encoding="utf-8")
        cfg = {"live_root": str(self.root), "fallback_dir": str(self.base / "fallback")}
        if budget is not None:
            cfg["budget_s"] = budget
        if hard is not None:
            cfg["hard_s"] = hard
        (self.admin / "anchor.json").write_text(json.dumps(cfg), encoding="utf-8")

    # --- admin folder read-only, like the real one ---
    def lock(self):
        subprocess.run(["icacls", str(self.admin.parent), "/deny", f"*{SID}:(OI)(CI)(WD,AD,WEA,WA,DE,DC)", "/T", "/C", "/Q"],
                       capture_output=True)
        self.locked = True
        return self

    def unlock(self):
        subprocess.run(["icacls", str(self.admin.parent), "/remove:d", f"*{SID}", "/T", "/C", "/Q"], capture_output=True)
        self.locked = False

    def close(self):
        if self.locked:
            self.unlock()
        base = long_path(self.base)  # names ending in a dot or space are reached only this way (F-4r-32 tests)
        for d, dirs, files in os.walk(base):  # read-only files would stop rmtree
            if case_sensitive(d):
                set_case_sensitive(d, False)  # flags a test set: off before the folder goes
            for f in files:
                try:
                    os.chmod(os.path.join(d, f), 0o666)
                except OSError:
                    pass
        shutil.rmtree(base, ignore_errors=True)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()

    # --- running things ---
    def env(self, **extra):
        e = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home), GIT_CEILING_DIRECTORIES=str(self.home))
        e.pop("CLAUDE_PROJECT_DIR", None)
        e.update(extra)
        return e

    def hook(self, name, event, mode=None, env=None):
        """Run one guard from the admin imitation. Returns (blocked, code, message, json_out)."""
        argv = [sys.executable, *FLAGS, str(self.admin / "hooks/run_hook.py"), name] + ([mode] if mode else [])
        r = subprocess.run(argv, input=json.dumps(event), capture_output=True, text=True, env=env or self.env(),
                           timeout=120)
        out = {}
        if r.returncode == 0 and r.stdout.strip():
            try:
                out = json.loads(r.stdout)
            except ValueError:
                pass
        hso = out.get("hookSpecificOutput") or {}
        blocked = (r.returncode == 2 or hso.get("permissionDecision") == "deny" or out.get("decision") == "block")
        msg = " ".join(filter(None, [r.stderr.strip(), hso.get("permissionDecisionReason"), out.get("reason"),
                                     hso.get("additionalContext"), out.get("systemMessage")]))
        return blocked, r.returncode, msg, out

    def add_admin_file(self, rel, text):
        """Put a file into the admin imitation (unlocks and relocks it)."""
        was = self.locked
        if was:
            self.unlock()
        p = self.admin / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        if was:
            self.lock()

    def pre(self, event=None):
        return self.hook("effect_guard", event or {"tool_name": "Read"}, "pre")

    def post(self, event):
        return self.hook("effect_guard", event, "post")

    def run(self, tool, cmd, cwd=None, wait=True):
        argv = [BASH, "-c", cmd] if tool == "Bash" else [PWSH, "-NoProfile", "-NonInteractive", "-Command", cmd]
        if not wait:
            return subprocess.Popen(argv, cwd=cwd or self.root, env=self.env(), stdin=subprocess.DEVNULL,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            subprocess.run(argv, cwd=cwd or self.root, env=self.env(), stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
        except subprocess.TimeoutExpired:
            pass

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.root), "-c", "user.name=t", "-c", "user.email=t@t",
                               "-c", "core.autocrlf=false", *args], capture_output=True, text=True, env=self.env())

    # --- what the tests compare ---
    def protected_state(self):
        """{rel: bytes} of protected files in the live tree (links not followed, STOP left out)."""
        out = {}
        top = long_path(self.root)  # by long path: a name ending in a dot or space is read as itself (F-4r-32)
        for d, dirs, files in os.walk(top):
            if d == top:
                dirs[:] = [x for x in dirs if x != ".git"]
            dirs[:] = [x for x in dirs if not is_link(os.path.join(d, x))]
            for f in files:
                rel = os.path.join(d, f)[len(top) + 1:].replace("\\", "/")
                if protected(rel) and rel.lower() != "stop":
                    with open(os.path.join(d, f), "rb") as fh:
                        out[rel] = fh.read()
        return out

    def approved_state(self):
        files = json.loads((self.admin / "manifest.json").read_text(encoding="utf-8"))["files"]
        return {rel: (self.admin / "approved" / rel).read_bytes() for rel in files}

    def clean(self):
        """True if the live tree's protected files equal the admin copy (line endings ignored), names exactly as the
        manifest spells them (case included: F-4r-31)."""
        a = {k: digest(v) for k, v in self.protected_state().items()}
        b = {k: digest(v) for k, v in self.approved_state().items()}
        return a == b

    def odd_left(self):
        """Every name in the live tree (listed by long path, links not followed) the check must take out: a trailing
        dot or space or a colon anywhere (F-4r-32), a device name inside a protected place (F-4r-35: on this Windows
        11 build an ordinary path makes and reaches aux.md, nul.txt, con, so elsewhere one is an ordinary file)."""
        out = []
        for d, dirs, files in os.walk(long_path(self.root)):
            dirs[:] = [x for x in dirs if not is_link(os.path.join(d, x))]
            for n in dirs + files:
                rel = os.path.join(d, n)[len(long_path(self.root)) + 1:].replace("\\", "/")
                if n[-1] in ". " or ":" in n or (os.path.isreserved(n) and protected(rel)):
                    out.append(rel)
        return out

    def clean_any_case(self):
        """Like clean(), but names compared case aside: while an approved folder is held open under another spelling
        (it can't be renamed back), its approved files are still there, only spelled in that case (F-4r-33)."""
        a = {k.lower(): digest(v) for k, v in self.protected_state().items()}
        b = {k.lower(): digest(v) for k, v in self.approved_state().items()}
        return a == b

    def extra_any_case(self):
        """Protected files in the live tree the manifest doesn't name, case aside (F-4r-33)."""
        names = {k.lower() for k in self.approved_state()}
        return sorted(k for k in self.protected_state() if k.lower() not in names)

    def read(self, rel):
        p = self.root / rel
        return p.read_text(encoding="utf-8") if p.is_file() else None

    def quarantined(self):
        q = self.root / "quarantine"
        return [p for p in q.rglob("*") if p.is_file()] if q.is_dir() else []

    def log(self):
        p = self.root / "notes/guard-log.md"
        return p.read_text(encoding="utf-8") if p.is_file() else ""


def long_path(p):
    return "\\\\?\\" + os.path.abspath(str(p))


def _dir_handle(path, access):
    import ctypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.restype = ctypes.c_void_p
    k.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32,
                              ctypes.c_uint32, ctypes.c_void_p]
    k.GetFileInformationByHandleEx.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
    k.SetFileInformationByHandle.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    p = path if str(path).startswith("\\\\?\\") else long_path(path)
    h = k.CreateFileW(p, access, 7, None, 3, 0x02200000, None)
    return k, (None if h in (None, ctypes.c_void_p(-1).value) else h)


def case_sensitive(path):
    import ctypes
    k, h = _dir_handle(path, 0x80)
    if h is None:
        return False
    try:
        f = ctypes.c_uint32(0)
        return bool(k.GetFileInformationByHandleEx(h, 23, ctypes.byref(f), 4) and f.value & 1)
    finally:
        k.CloseHandle(h)


def set_case_sensitive(path, on=True):
    """The F-4r-31 probe's flag, as `fsutil file setCaseSensitiveInfo <dir> enable|disable` sets it (a standard user
    can; on needs an empty folder, so the folder's entries are moved out and back). Returns True if it is set."""
    import ctypes
    path = str(path)
    moved = []
    if on:
        tmp = path.rstrip("\\/") + ".cs-tmp"
        os.mkdir(tmp)
        for n in os.listdir(path):
            os.rename(os.path.join(path, n), os.path.join(tmp, n))
            moved.append(n)
    try:
        k, h = _dir_handle(path, 0x180)
        if h is None:
            return False
        try:
            v = ctypes.c_uint32(1 if on else 0)
            return bool(k.SetFileInformationByHandle(h, 23, ctypes.byref(v), 4))
        finally:
            k.CloseHandle(h)
    finally:
        if on:
            for n in moved:
                os.rename(os.path.join(tmp, n), os.path.join(path, n))
            os.rmdir(tmp)


LOCKER = r"""
import ctypes, sys, time
from ctypes import wintypes
k = ctypes.WinDLL('kernel32', use_last_error=True)
k.CreateFileW.restype = wintypes.HANDLE
k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD,
                          wintypes.DWORD, wintypes.HANDLE]
h = k.CreateFileW(sys.argv[1], 0x80000000, int(sys.argv[3]), None, 3, 0x80, None)  # GENERIC_READ, share as given, OPEN_EXISTING
print('locked' if h and h != wintypes.HANDLE(-1).value else 'failed', flush=True)
time.sleep(float(sys.argv[2]))
"""


OPLOCK = r"""
import ctypes, sys, time
from ctypes import wintypes as w
k = ctypes.WinDLL("kernel32", use_last_error=True)
k.CreateFileW.restype = w.HANDLE
k.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
k.DeviceIoControl.argtypes = [w.HANDLE, w.DWORD, w.LPVOID, w.DWORD, w.LPVOID, w.DWORD, w.LPVOID, w.LPVOID]
class OV(ctypes.Structure):
    _fields_ = [("a", ctypes.c_void_p), ("b", ctypes.c_void_p), ("o", w.DWORD), ("oh", w.DWORD), ("e", w.HANDLE)]
h = k.CreateFileW(sys.argv[1], 0x80000000, 7, None, 3, 0x40000000, None)
ov = OV(); ov.e = k.CreateEventW(None, True, False, None)
ok = k.DeviceIoControl(h, 0x00090000, None, 0, None, 0, None, ctypes.byref(ov))  # FSCTL_REQUEST_OPLOCK_LEVEL_1
print("granted" if (not ok and ctypes.get_last_error() == 997) else "failed", flush=True)
time.sleep(float(sys.argv[2]))
"""


def oplock_file(path, seconds=60):
    """Hold a level-1 oplock on path and never acknowledge the break (the Checker's F-4r-15 probe): any other open
    of the file waits until this process ends. Needs only read access."""
    p = subprocess.Popen([sys.executable, "-c", OPLOCK, str(path), str(seconds)], stdout=subprocess.PIPE, text=True)
    return p, p.stdout.readline().strip() == "granted"


def lock_file(path, seconds=30, share=0):
    """Hold path open (needs only read access), as an agent's background process could. share: the FILE_SHARE_* bits
    (0 = none; 3 = read + write, no delete: then its folder can't be renamed while it is open, F-4r-33)."""
    p = subprocess.Popen([sys.executable, "-c", LOCKER, str(path), str(seconds), str(share)], stdout=subprocess.PIPE,
                         text=True)
    state = p.stdout.readline().strip()
    return p, state == "locked"


def hold_cwd(folder, seconds=60):
    """A process whose working folder is folder (the F-4r-33 probe): Windows then can't rename that folder."""
    p = subprocess.Popen([sys.executable, "-c", "import sys, time; print('in', flush=True); time.sleep(float(sys.argv[1]))",
                          str(seconds)], cwd=str(folder), stdout=subprocess.PIPE, text=True)
    return p, p.stdout.readline().strip() == "in"


def end(p):
    """End a holder process and wait for it, so its handles are gone before the sandbox is cleaned."""
    try:
        p.kill()
    except OSError:
        pass
    try:
        p.wait(10)
    except Exception:
        pass
