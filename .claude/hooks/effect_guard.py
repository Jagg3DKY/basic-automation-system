"""Effect check (step 4R): the live tree's protected files always equal the admin copy.

Runs from the admin folder (run_hook.py, wired by managed settings) before every tool call and after every call that
can write. Protected files are protocols/, rules/, .claude/ (anywhere) and every CLAUDE.md, CLAUDE.local.md and AGENTS.md; STOP is left out
(Kyran's switch, never undone). The only source of truth is the admin folder: manifest.json (path -> hash) and
approved/ (the bytes), both written only by promote, run elevated by Kyran. Nothing the check decides with lives in a
file an agent can write, so there is no approved-state store, no edit window, no HEAD rule and no seal to attack.

Each run walks the whole live tree without following links and makes it match the admin copy:
- a changed or deleted protected file is restored (the changed version is kept in quarantine/);
- a protected file the admin copy doesn't have is moved to quarantine/ (Edit/Write, git, Kyran by hand: all the same;
  live protected files change only by promote);
- a link (symlink or junction) at a protected path, above an approved file, or leading to protected-looking files is
  removed; its target is never touched;
- whatever sits in the way of a restore (a file where a folder belongs, a folder where a file belongs, a read-only
  flag) is moved aside first.
Quarantined copies get flattened names ending in .quarantined, so Claude Code never loads one as config.
What it can't repair (a file held open, a folder it can't list, a check that runs out of time) is reported to the
agent and Kyran; before the call, tools that can write are blocked with the reason, read-only tools never are.
Mutable things (quarantine/, notes/guard-log.md) are user-writable on purpose: damaging them loses a copy or a log
line, never makes the check accept a change.
Also runs on SessionStart, UserPromptSubmit and SubagentStart (modes session|prompt|subagent): it repairs before the
conversation reads anything more and tells the agent which files were wrong; it never blocks those events.
Robustness (fix round 1): a changed or new file is moved aside by rename, never read whole (a 64 GB file costs
nothing); known files are checked by path before the walk, so a flood of files can't delay their repair; every item
is repaired on its own (one bad item doesn't stop the rest); the decision is printed before anything is logged, and
logging never raises; the hashing is _sha2 (no OpenSSL).
Usage: run_hook.py effect_guard pre|post|sync|session|prompt|subagent   (event JSON on stdin; sync = by hand)"""
import collections, ctypes, datetime, json, os, pathlib, re, stat, sys, time
from _sha2 import sha256  # built in; hashlib would load OpenSSL, which reads user-set environment (F-4r-3)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import SYSTEM_ROOT, ADMIN_DIR, ANCHOR, ACTIVITY, protected_rel  # noqa: E402
from run_hook import is_read_only_tool  # noqa: E402

ROOT = SYSTEM_ROOT
BUDGET_S = float((ANCHOR or {}).get("budget_s", 10))  # the walk's budget; run_hook's hard_s (15) caps everything
MAX_BYTES = 8 * 1024 * 1024  # a live protected file bigger than this (and than twice its approved size) is never read
CHUNK = 1024 * 1024
LINK_SCAN_MAX = 5000
_seq = [0]


class CantCheck(Exception):
    pass


class OutOfTime(Exception):
    pass


def now():
    return datetime.datetime.now()


def show(rel):
    """A path as text that can always be written and printed (lone surrogates and the like escaped; F-4r-1)."""
    return str(rel).encode("utf-8", "backslashreplace").decode("utf-8")


class _Normal:
    """sha256 of a byte stream with CRLF read as LF (a git checkout's line endings aren't a content change)."""
    def __init__(self):
        self.h, self.cr = sha256(), False

    def update(self, b):
        if not b:
            return
        if self.cr:
            b = b"\r" + b
            self.cr = False
        if b.endswith(b"\r"):
            b, self.cr = b[:-1], True
        self.h.update(b.replace(b"\r\n", b"\n"))

    def hexdigest(self):
        if self.cr:
            self.h.update(b"\r")
            self.cr = False
        return self.h.hexdigest()


def digest(data):
    n = _Normal()
    n.update(data)
    return n.hexdigest()


def file_digest(path, cap):
    """Normalized hash of a file, read in chunks; None if it is bigger than cap (then it is never read)."""
    on(path)
    with open(path, "rb") as f:
        if os.fstat(f.fileno()).st_size > cap:
            return None
        n, total = _Normal(), 0
        while True:
            b = f.read(CHUNK)
            if not b:
                return n.hexdigest()
            total += len(b)
            if total > cap:  # grew while reading
                return None
            n.update(b)


def on(path):
    """Note what is being touched, for run_hook.py's "didn't finish" message (F-4r-15)."""
    try:
        ACTIVITY["path"] = show(os.path.relpath(path, ROOT) if inside_root(path) else path).replace("\\", "/")
    except Exception:
        pass


def is_link(path):
    try:
        return os.path.islink(path) or os.path.isjunction(path)
    except OSError:
        return False


def inside_root(path):
    try:
        a = os.path.normcase(os.path.abspath(path))
        r = os.path.normcase(os.path.abspath(ROOT))
        return a == r or a.startswith(r.rstrip("\\/") + os.sep)
    except Exception:
        return True


def norm(p):
    return os.path.normcase(os.path.abspath(p))


def real_is_same(p):
    """No link (symlink, junction, mount point) anywhere on p's path: its real path is the path itself."""
    try:
        return os.path.normcase(os.path.realpath(p)) == norm(p)
    except Exception:
        return False


def writable_place(p):
    """A place the guard may create or write (F-4r-14): its real path is itself, and it is not, or is not inside, a
    protected path of the live tree."""
    if not real_is_same(p):
        return False
    if inside_root(p):
        rel = os.path.relpath(p, ROOT).replace("\\", "/")
        if rel != "." and protected_rel(rel):
            return False
    return True


def final_path(fd):
    """Where an open file really is (resolved by Windows from the handle), normalized; None if unknown."""
    try:
        import msvcrt
        buf = ctypes.create_unicode_buffer(1024)
        n = ctypes.windll.kernel32.GetFinalPathNameByHandleW(ctypes.c_void_p(msvcrt.get_osfhandle(fd)), buf, 1024, 0)
        if not 0 < n < 1024:
            return None
        v = buf.value
        if v.startswith("\\\\?\\UNC\\"):
            v = "\\\\" + v[8:]
        elif v.startswith("\\\\?\\"):
            v = v[4:]
        return os.path.normcase(v)
    except Exception:
        return None


def known_local_appdata():
    """%LOCALAPPDATA% as Windows knows it (not the LOCALAPPDATA variable, which anyone can set; F-4r-13)."""
    try:
        class GUID(ctypes.Structure):
            _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]
        fid = GUID(0xF1B32785, 0x6FBA, 0x4FCF, (ctypes.c_ubyte * 8)(0x9D, 0x55, 0x7B, 0x8E, 0x7F, 0x15, 0x70, 0x91))
        out = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(fid), 0, None, ctypes.byref(out)) != 0:
            return None
        try:
            return out.value
        finally:
            ctypes.windll.ole32.CoTaskMemFree(out)
    except Exception:
        return None


def local_fallback():
    """Where copies and the log go when the live tree's quarantine/ or notes/ can't be used: anchor.json's
    fallback_dir (admin-written), else the known LocalAppData folder. Never inside the live tree."""
    base = (ANCHOR or {}).get("fallback_dir")
    if not base:
        lad = known_local_appdata()
        base = os.path.join(lad, "ClaudeSystem") if lad else None
    if not base or not os.path.isabs(base) or inside_root(base) or inside_root(os.path.realpath(base)):
        return None
    if os.path.lexists(base) and not real_is_same(base):
        return None  # a link at (or above) the fallback: it could lead anywhere, the live tree included (F-4r-14)
    return pathlib.Path(base)


def real_dir_chain(base, *parts):
    """base/parts as a real folder (created if missing), or None if any piece is a link, not a folder, resolves
    somewhere else, or is a protected place (F-4r-14)."""
    d = base
    if not writable_place(d):
        return None
    for part in parts:
        d = d / part
        if is_link(d) or not writable_place(d):
            return None
        if not d.exists():
            on(d)
            d.mkdir()
    return d if d.is_dir() and not is_link(d) and writable_place(d) else None


def append_safely(p, text, header):
    """Append text to file p only if it really is p (no link, no second hard link, not protected), checked again
    on the open handle. Returns True if written."""
    if is_link(p) or not writable_place(p):
        return False
    existed = os.path.lexists(p)
    if existed and os.stat(p, follow_symlinks=False).st_nlink != 1:
        return False
    on(p)
    flags = os.O_WRONLY | os.O_APPEND | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOINHERIT", 0)
    fd = os.open(p, flags if existed else flags | os.O_CREAT | os.O_EXCL)
    try:
        if final_path(fd) != norm(p) or os.fstat(fd).st_nlink != 1:
            return False  # swapped under us; an empty file we just made stays empty (the next walk moves it aside)
        os.write(fd, ((header if not existed else "") + text).encode("utf-8", "backslashreplace"))
        return True
    finally:
        os.close(fd)


def log(line):
    """Best effort, never raises: a log that can't be written loses a line, never changes a decision."""
    try:
        text = show(f"- {now():%Y-%m-%d %H:%M:%S} {line}\n")
    except Exception:
        return
    header = "# Guard log\n\n*Written by the effect check (admin folder). Newest last.*\n\n"
    for base, parts in ((ROOT, ("notes",)), (local_fallback(), ())):
        try:
            if base is None:
                continue
            if not parts and not base.exists():
                base.mkdir(parents=True)
            d = real_dir_chain(base, *parts)
            if d is not None and append_safely(d / "guard-log.md", text, header):
                return
        except Exception:
            continue


def qname(rel):
    _seq[0] += 1
    flat = re.sub(r"[^A-Za-z0-9._-]", "_", show(rel).replace("/", "__"))[:150]
    return f"{now():%H%M%S}-{os.getpid()}-{_seq[0]}-{flat}.quarantined"


def quarantine_move(rel, path):
    """Move a file or folder out of the way into quarantine (a rename: nothing is read, whatever its size).
    Returns where it went, or None if no quarantine place could take it (the caller then removes or overwrites)."""
    name = qname(rel)
    day = f"{datetime.date.today():%Y-%m-%d}"
    for base in (ROOT, local_fallback()):
        if base is None:
            continue
        try:
            d = real_dir_chain(base, "quarantine", day)
            if d is None:
                continue
            on(path)
            os.rename(path, d / name)
            if not real_is_same(d / name) or not writable_place(d / name):
                os.rename(d / name, path)  # the folder was swapped for a link mid-way: put it back, try elsewhere
                continue
            return (d / name).relative_to(ROOT).as_posix() if base == ROOT else str(d / name)
        except (OSError, ValueError):
            continue
    return None


def clear_readonly(p):
    try:
        os.chmod(p, stat.S_IWRITE | stat.S_IREAD)
    except OSError:
        pass


def unlink_link(p):
    """Remove a symlink or junction itself, never what it points to."""
    clear_readonly(p)
    if os.path.isdir(p):
        os.rmdir(p)
    else:
        os.unlink(p)


def remove_file(p):
    clear_readonly(p)
    os.remove(p)


def move_aside(rel, path):
    """Take a file out of the live tree, keeping a copy if possible. Returns a message part."""
    clear_readonly(path)
    kept = quarantine_move(rel, path)
    if kept:
        return f"moved to `{show(kept)}`"
    remove_file(path)
    return "removed (no copy could be kept)"


# ---------- the admin copy ----------

def load_manifest():
    if ADMIN_DIR is None:
        return None
    try:
        on(ADMIN_DIR / "manifest.json")
        m = json.loads((ADMIN_DIR / "manifest.json").read_bytes())
        files = m["files"]
        if not isinstance(files, dict):
            raise ValueError("files is not a mapping")
    except Exception as e:
        raise CantCheck(f"admin manifest unreadable ({type(e).__name__}: {e})")
    for rel, h in files.items():
        parts = rel.split("/")
        if (not protected_rel(rel) or ":" in rel or "\\" in rel or any(p in ("", ".", "..") for p in parts)
                or not isinstance(h, str)):
            raise CantCheck(f"admin manifest has a bad entry: {show(rel)!r}")
    return files


def approved_bytes(rel, h):
    try:
        on(ADMIN_DIR / "approved" / rel)
        data = (ADMIN_DIR / "approved" / rel).read_bytes()
    except OSError as e:
        raise CantCheck(f"admin copy of `{rel}` unreadable ({type(e).__name__})")
    if digest(data) != h:
        raise CantCheck(f"admin copy of `{rel}` doesn't match the manifest (promote again)")
    return data


# ---------- walking the live tree ----------

def link_reaches_protected(path, deadline):
    """True if a folder link leads to protected-looking files (a CLAUDE.md, protocols/, rules/, .claude/)."""
    if not os.path.isdir(path):
        return False
    seen, stack = 0, [("", path)]
    while stack:
        if time.monotonic() > deadline:
            return True
        rel_d, d = stack.pop()
        try:
            entries = list(os.scandir(d))
        except OSError:
            continue
        for e in entries:
            seen += 1
            if seen > LINK_SCAN_MAX:
                return True
            rel = f"{rel_d}/{e.name}" if rel_d else e.name
            if protected_rel(rel):
                return True
            if not is_link(e.path) and e.is_dir(follow_symlinks=False):
                stack.append((rel, e.path))
    return False


def walk(ancestors, deadline, problems, where, on_new, on_link):
    """Visit the whole live tree (links not followed). Each protected file is passed to on_new(rel, low) and each link
    that must go to on_link(rel) as soon as it is seen, so a walk that runs out of time has still dealt with what it
    found (F-4r-16). Order: the root, then every protected folder (protocols/, rules/, .claude/, at any depth) before
    any other folder; other folders level by level (shallow first). A flood of files can then only hide protected
    files placed inside the flood itself, or deeper than it. where[0] holds the folder being listed, for the
    out-of-time message."""
    hot, cold = [], collections.deque([""])
    while hot or cold:
        if time.monotonic() > deadline:
            raise OutOfTime()
        rel_d = hot.pop() if hot else cold.popleft()
        where[0] = rel_d or "."
        on(ROOT / rel_d if rel_d else ROOT)
        try:
            entries = list(os.scandir(ROOT / rel_d if rel_d else ROOT))
        except OSError as e:
            if not rel_d or protected_rel(rel_d) or rel_d.lower() in ancestors:
                problems.append(f"can't list `{show(rel_d or '.')}` ({type(e).__name__})")
            continue
        for i, e in enumerate(entries):
            if i % 1000 == 999 and time.monotonic() > deadline:
                raise OutOfTime()
            rel = f"{rel_d}/{e.name}" if rel_d else e.name
            low = rel.lower()
            if low == ".git":
                continue  # git's own folder at the root only; Claude Code loads nothing from it
            if is_link(e.path):
                if protected_rel(rel) or low in ancestors or link_reaches_protected(e.path, deadline):
                    on_link(rel)
                continue
            try:
                is_dir = e.is_dir(follow_symlinks=False)
            except OSError:
                is_dir = False
            if is_dir:
                (hot if protected_rel(rel) else cold).append(rel)
            elif protected_rel(rel) and low != "stop":
                on_new(rel, low)


# ---------- repairs ----------

def make_way(rel, repaired):
    """Every folder above rel is a real folder: links removed, files in the way moved to quarantine."""
    parts = rel.split("/")[:-1]
    d = ROOT
    for i, part in enumerate(parts):
        d = d / part
        here = "/".join(parts[:i + 1])
        if is_link(d):
            try:
                target = os.readlink(d)
            except OSError:
                target = "?"
            unlink_link(d)
            repaired.append(f"link `{show(here)}` -> `{show(target)}` removed (its target was not touched)")
        elif os.path.lexists(d) and not d.is_dir():
            repaired.append(f"file `{show(here)}` was in the way, " + move_aside(here, d))
        if not d.exists():
            d.mkdir()


def path_is_clean(rel):
    """No link and no file anywhere above rel, and rel itself is a regular file (not a link or folder)."""
    d = ROOT
    for part in rel.split("/")[:-1]:
        d = d / part
        if is_link(d) or not d.is_dir():
            return False
    t = ROOT / rel
    return not is_link(t) and t.is_file()


def restore(rel, data, repaired):
    """Put the approved bytes at rel. A changed file is moved to quarantine first (never read)."""
    make_way(rel, repaired)
    target = ROOT / rel
    kept = None
    if is_link(target):
        unlink_link(target)
    elif target.is_dir():
        kept = quarantine_move(rel, target)
        if kept is None:
            raise OSError(f"a folder sits at `{show(rel)}` and can't be moved aside")
    elif os.path.lexists(target):
        clear_readonly(target)
        kept = quarantine_move(rel, target)  # None (held open, no quarantine place): os.replace below overwrites
    tmp = target.with_name(f".{target.name}.{os.getpid()}-{os.urandom(4).hex()}.restore")
    with open(tmp, "xb") as f:
        f.write(data)
    try:
        try:
            os.replace(tmp, target)
        except PermissionError:
            clear_readonly(target)
            os.replace(tmp, target)
    finally:
        if os.path.lexists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
    return kept


def repair_known(expected, repaired, problems):
    """Phase 1: every file the admin copy has, checked by path (no walk): a flood elsewhere can't delay it."""
    for low, (rel, h) in sorted(expected.items()):
        try:
            target = ROOT / rel
            if path_is_clean(rel):
                cap = max(MAX_BYTES, 2 * (ADMIN_DIR / "approved" / rel).stat().st_size + 4096)
                try:
                    if file_digest(target, cap) == h:
                        continue
                except OSError:
                    pass  # unreadable (held open, no access): try to restore it anyway
                existed = True
            else:
                existed = os.path.lexists(target)
            data = approved_bytes(rel, h)
            kept = restore(rel, data, repaired)
            if not existed:
                repaired.append(f"deleted file `{show(rel)}` restored")
            else:
                repaired.append(f"`{show(rel)}` restored" + (f"; the changed version is in `{show(kept)}`" if kept else ""))
        except CantCheck:
            raise
        except Exception as e:
            problems.append(f"`{show(rel)}` can't be restored ({type(e).__name__}: {show(getattr(e, 'strerror', None) or e)})")


def check(deadline):
    """Make the live tree match the admin copy. Returns (repaired, problems): lists of messages."""
    repaired, problems = [], []
    files = load_manifest()
    if files is None:
        return repaired, problems  # not installed: nothing to check against
    expected = {rel.lower(): (rel, h) for rel, h in files.items()}
    ancestors = set()
    for low in expected:
        parts = low.split("/")
        ancestors.update("/".join(parts[:i]) for i in range(1, len(parts)))
    repair_known(expected, repaired, problems)
    removed_link = [False]

    def on_link(rel):
        path = ROOT / rel
        try:
            try:
                target = os.readlink(path)
            except OSError:
                target = "?"
            unlink_link(path)
            removed_link[0] = True
            repaired.append(f"link `{show(rel)}` -> `{show(target)}` removed (its target was not touched)")
        except Exception as e:
            problems.append(f"link `{show(rel)}` can't be removed ({type(e).__name__})")

    def on_new(rel, low):
        if low in expected:
            return
        try:
            repaired.append(f"new file `{show(rel)}` " + move_aside(rel, ROOT / rel))
        except Exception as e:
            problems.append(f"new file `{show(rel)}` can't be removed ({type(e).__name__})")

    where = ["."]
    try:
        walk(ancestors, deadline, problems, where, on_new, on_link)
    except OutOfTime:
        problems.append(f"the check of new files didn't finish within {BUDGET_S:g}s (it was listing `{show(where[0])}`; "
                        "very many files there?). Known files were checked, and new ones found so far were moved aside. "
                        "Kyran: move big folders out of the live tree")
    finally:
        if removed_link[0]:
            repair_known(expected, repaired, problems)  # files that sat behind a removed link
    return repaired, problems


# ---------- hook entry ----------

EVENTS = {"session": "SessionStart", "prompt": "UserPromptSubmit", "subagent": "SubagentStart"}


def say(text, short):
    return show(f"Effect check: {text}")[:4000], show(f"Effect check: {short}")[:500]


def decide(mode, tool, repaired, problems):
    """The hook output (a dict) or None. Built before anything is logged, so logging can never change it."""
    if mode == "sync" or (not repaired and not problems):
        return None
    done = ("Protected files changed outside promote, so the change was undone: " + "; ".join(repaired) + ". "
            if repaired else "")
    stuck = ("Could not repair: " + "; ".join(problems) + ". " if problems else "")
    tail = ("Live protected files change only through promote (edit the working copy; Kyran merges, pushes, "
            "promotes). Kyran: an edit of yours is in quarantine/.")
    short = ((f"{len(repaired)} change(s) undone. " if repaired else "")
             + (f"{len(problems)} problem(s) it can't repair: " + "; ".join(problems) if problems else ""))
    if mode in EVENTS:
        # Before the conversation (or a prompt, or a subagent) starts: instructions may have been read from a tampered
        # file a moment ago. Say which files were wrong and that the files on disk now are the ones that count.
        authority = ("Instruction files (CLAUDE.md, CLAUDE.local.md, AGENTS.md, rules, agents) you were given at the "
                     "start of this session may have come from the tampered versions: where they differ from the "
                     "files on disk now, the files on disk are authoritative; re-read them before relying on them. ")
        text, short = say(done + stuck + authority + tail, short)
        return {"systemMessage": short, "hookSpecificOutput": {"hookEventName": EVENTS[mode], "additionalContext": text}}
    text, short = say(done + stuck + tail, short)
    if mode == "pre":
        if problems and not is_read_only_tool(tool):
            return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                           "permissionDecisionReason": text}, "systemMessage": short}
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": text}, "systemMessage": short}
    return {"decision": "block", "reason": text, "systemMessage": short}


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "pre"
    try:
        ev = json.load(sys.stdin)
    except Exception:
        ev = {}
    tool = ev.get("tool_name", "") if isinstance(ev, dict) else ""
    deadline = time.monotonic() + BUDGET_S
    try:
        repaired, problems = check(deadline)
    except CantCheck as e:
        repaired, problems = [], [show(e)]
    out = decide(mode, tool, repaired, problems)
    if out is not None:
        sys.stdout.write(json.dumps(out) + "\n")  # ASCII (json escapes the rest): can't fail on odd names
        sys.stdout.flush()
    elif mode == "sync":
        print(show("\n".join(["repaired: " + m for m in repaired] + ["problem: " + m for m in problems]) or "clean"))
    def write_log():
        for m in repaired:
            log("UNDONE: " + m)
        for m in problems:
            log("CAN'T REPAIR: " + m)
    import threading
    t = threading.Thread(target=write_log, daemon=True)  # a held log file must not hold up the hook (F-4r-15)
    t.start()
    t.join(3.0)
    sys.exit(0)


if __name__ == "__main__":
    main()
