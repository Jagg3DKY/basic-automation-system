"""Effect check (step 4a): protected files may change only through an approved file-tool edit.

Runs before every tool call and after every shell and file-edit call. It compares the protected files
(protocols/, rules/, .claude/, every CLAUDE.md) with the last approved state, whatever the command looked like:
escapes, globs, variables, links, short names, encoded commands, detached or background processes are all caught
by what they changed.

A change is accepted when:
- it is the file of an approved Edit/Write/MultiEdit/NotebookEdit (Kyran saw the prompt): its PostToolUse
  (fired only when the tool ran) accepts the file. From that tool's PreToolUse until then the file is left alone
  (at most PENDING_TTL seconds), but only while the transcript shows no result for that tool call: a denied or
  failed edit ends the window at the next hook, so a shell write can't ride on a denied edit;
- HEAD moved (git switch / merge / reset) and the new content was approved before for that path;
- it only adds entries to permissions.allow in .claude/settings.local.json (Claude Code writes those when
  Kyran picks "always allow").
Any other change is undone: the file is restored from the approved state, a new file is moved to
quarantine/YYYY-MM-DD/, and the changed version is kept there too, so nothing is lost. The agent is told why,
and each event is logged in notes/guard-log.md.

The approved state (.claude/guard-state/) is checked too: good.json carries a seal (seal file = its hash), and
each stored copy must hash to its name, and a second copy of the seal plus the commit HEAD was on is kept in
.git/effect-guard-seal. On a broken or replaced seal, a bad copy, or a deleted store (while the .git/ copy exists)
the guard logs TAMPER and rebuilds the approved state from the commit recorded at its last save, never from the
working tree, and not from a HEAD that may have been committed together with the tampering.
Limit: an agent that removes both copies looks like a first run (approved state from HEAD). Same-user files can't
be made tamper-proof against a same-user process; see notes/2026-12-13-step4-report.md.

First run: the approved state is built from the last commit, not from a possibly-dirty tree. A protected file
that differs from HEAD is restored (its changed version kept in quarantine/); an untracked protected file is
quarantined, unless git ignores it (local by design, e.g. settings.local.json): that one is taken as it is.
Without git (or if git fails) the working tree is the baseline, and the log says so.

STOP is not checked: while it exists every tool is blocked, and Kyran's STOP must never be undone.
Fails open on a crash (hooks-as-lever.md, Kyran 2026-12-13), and logs the crash.
Usage: effect_guard.py pre|post  (hook event JSON on stdin)."""
import datetime, hashlib, json, os, pathlib, subprocess, sys, time

try:
    from _common import read_event, SYSTEM_ROOT, is_protected_path
except Exception:  # _common.py deleted or broken: the guard must still run, to restore it
    SYSTEM_ROOT = pathlib.Path(__file__).resolve().parents[2]

    def read_event():
        try:
            return json.load(sys.stdin)
        except Exception:
            return {}

    def is_protected_path(raw):
        p = pathlib.Path(str(raw).replace("\\", "/")).resolve()
        try:
            rel = p.relative_to(SYSTEM_ROOT)
        except ValueError:
            return None
        return rel.as_posix() if protected_rel(rel.as_posix()) else None

STATE = SYSTEM_ROOT / ".claude" / "guard-state"
OBJECTS = STATE / "objects"
GOOD = STATE / "good.json"
SEAL = STATE / "seal"
MARKER = SYSTEM_ROOT / ".git" / "effect-guard-seal"  # second copy of the seal + HEAD at the last save
LOCK = STATE / "lock"
QUARANTINE = SYSTEM_ROOT / "quarantine"
LOG = SYSTEM_ROOT / "notes" / "guard-log.md"
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
SKIP_DIRS = {".git", "__pycache__", "quarantine"}
SKIP_REL = ("/.claude/guard-state", "/.claude/worktrees")  # the guard's own state; worktrees aren't the live system
LOCAL_SETTINGS = ".claude/settings.local.json"
PENDING_TTL = 900
TRANSCRIPT_TAIL = 512 * 1024


def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log(line):
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        new = not LOG.exists()
        with open(LOG, "a", encoding="utf-8") as f:
            if new:
                f.write("# Guard log\n\n*Written by `.claude/hooks/effect_guard.py`. Newest last.*\n\n")
            f.write(f"- {now()} {line}\n")
    except Exception:
        pass


def digest(data):
    """Hash with line endings normalized, so a git checkout's CRLF/LF conversion isn't a content change."""
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def protected_rel(rel):
    """Same rule as _common.is_protected_path, on a path already relative to system/ (no disk access)."""
    parts = rel.lower().split("/")
    return parts[-1] in ("claude.md", "stop") or any(x in ("protocols", "rules", ".claude") for x in parts[:-1])


def scan():
    """{relative posix path: bytes} of every protected file, STOP excluded."""
    out = {}
    for d, dirs, files in os.walk(SYSTEM_ROOT):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
        rel_d = "/" + pathlib.Path(d).relative_to(SYSTEM_ROOT).as_posix()
        if rel_d.startswith(SKIP_REL):
            dirs[:] = []
            continue
        for name in files:
            if name.endswith(".pyc"):
                continue
            p = pathlib.Path(d) / name
            rel = is_protected_path(p)
            if not rel or rel.lower() == "stop":
                continue
            try:
                out[rel] = p.read_bytes()
            except OSError:
                pass
    return out


def head_sha():
    """Commit HEAD points at, or None."""
    git_dir = SYSTEM_ROOT / ".git"
    try:
        text = (git_dir / "HEAD").read_text(encoding="utf-8").strip()
        if not text.startswith("ref: "):
            return text
        ref = text[5:]
        loose = git_dir / ref
        if loose.is_file():
            return loose.read_text(encoding="utf-8").strip()
        packed = git_dir / "packed-refs"
        if packed.is_file():
            for line in packed.read_text(encoding="utf-8").splitlines():
                if line.endswith(" " + ref):
                    return line.split()[0]
    except OSError:
        pass
    return None


def store(data):
    h = digest(data)
    OBJECTS.mkdir(parents=True, exist_ok=True)
    obj = OBJECTS / h
    if not obj.exists():
        obj.write_bytes(data)
    return h


def read_marker():
    """(seal, head) the guard last saved, kept inside .git/ as a second copy; (None, None) if there is none."""
    try:
        seal, _, head = MARKER.read_text(encoding="utf-8").strip().partition(" ")
        return seal or None, head or None
    except OSError:
        return None, None


def load_good():
    """(good, problem): good is None when there is no state yet or it can't be trusted; problem says why."""
    marker_seal, _ = read_marker()
    if not GOOD.exists() and not SEAL.exists():
        return None, ("approved state deleted" if marker_seal else None)
    try:
        raw = GOOD.read_bytes()
        seal = SEAL.read_text(encoding="utf-8").strip()
        if seal != hashlib.sha256(raw).hexdigest():
            return None, "seal broken (good.json changed outside the guard)"
        if marker_seal and seal != marker_seal:
            return None, "approved state replaced (seal differs from the copy in .git/)"
        good = json.loads(raw)
        for k in ("files", "known", "pending"):
            if not isinstance(good.get(k), dict):
                return None, f"good.json has no valid '{k}'"
        for h in good["files"].values():
            obj = OBJECTS / h
            if not obj.is_file() or digest(obj.read_bytes()) != h:
                return None, f"stored copy {h[:12]} is missing or altered"
        return good, None
    except Exception as e:
        return None, f"state unreadable ({type(e).__name__})"


def save_good(good):
    STATE.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(good, indent=1, sort_keys=True).encode("utf-8")
    seal = hashlib.sha256(raw).hexdigest()
    writes = [(GOOD, raw), (SEAL, seal.encode())]
    if MARKER.parent.is_dir():
        writes.append((MARKER, f"{seal} {good.get('head') or ''}".encode()))
    for path, data in writes:
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, path)


def remember(good, rel, data):
    """Make data the approved content of rel, and add it to the contents ever approved for rel."""
    h = store(data)
    good["files"][rel] = h
    known = good["known"].setdefault(rel, [])
    if h not in known:
        known.append(h)


def git(*args):
    r = subprocess.run(["git", "-C", str(SYSTEM_ROOT), *args], capture_output=True, timeout=20,
                       stdin=subprocess.DEVNULL)
    if r.returncode not in (0, 1):
        raise RuntimeError(f"git {args[0]} failed")
    return r


def committed(files, ref="HEAD"):
    """{rel: bytes} of the protected files as of commit ref, plus untracked ones git ignores; None without git."""
    if not (SYSTEM_ROOT / ".git").exists():
        return None
    try:
        r = git("ls-tree", "-r", "-z", "--name-only", ref)
        if r.returncode:
            return None
        out = {}
        for rel in filter(None, r.stdout.decode("utf-8").split("\0")):
            if not protected_rel(rel) or rel.lower() == "stop" or ("/" + rel).startswith(SKIP_REL):
                continue
            blob = git("show", f"{ref}:{rel}")
            if blob.returncode == 0:
                cur = files.get(rel)
                out[rel] = cur if cur is not None and digest(cur) == digest(blob.stdout) else blob.stdout
        for rel, data in files.items():
            if rel not in out and git("check-ignore", "-q", "--", rel).returncode == 0:
                out[rel] = data
        return out
    except Exception:
        return None


def baseline(files, tampered=False):
    """Approved state built from the last commit (see the module docstring). Returns (good, source).
    After tampering, the commit HEAD was on at the guard's last save (from the .git/ marker) is used instead of
    the current HEAD, so a commit made together with the tampering is not taken as approved."""
    ref, source = "HEAD", "git HEAD"
    _, marker_head = read_marker()
    if tampered and marker_head:
        ref, source = marker_head, f"commit {marker_head[:7]} (HEAD at the guard's last save)"
    base = committed(files, ref)
    if base is None and ref != "HEAD":
        base, source = committed(files), "git HEAD (the last-save commit was unreadable)"
    if base is None:
        base, source = files, "the working tree (no usable git)"
    good = {"files": {}, "known": {}, "pending": {}, "head": head_sha()}
    for rel, data in base.items():
        remember(good, rel, data)
    return good, source


def only_adds_allow_rules(old_bytes, new_bytes):
    """True if settings.local.json changed only by adding entries to permissions.allow."""
    try:
        old = json.loads(old_bytes) if old_bytes else {}
        new = json.loads(new_bytes)
    except Exception:
        return False
    old_allow = list((old.get("permissions") or {}).get("allow") or [])
    new_allow = list((new.get("permissions") or {}).get("allow") or [])
    if any(r not in new_allow for r in old_allow):
        return False
    strip = lambda d: {**d, "permissions": {k: v for k, v in (d.get("permissions") or {}).items() if k != "allow"}}
    return strip(old) == strip(new)


def quarantine(rel, data):
    day = datetime.date.today().isoformat()
    dest = QUARANTINE / day / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        dest = dest.with_name(f"{dest.name}.{int(time.time() * 1000)}")
    dest.write_bytes(data)
    return dest.relative_to(SYSTEM_ROOT).as_posix()


def restore(rel, h):
    """Replace (not overwrite) the file, which also breaks a hard link to it. Refuses an altered stored copy."""
    target = SYSTEM_ROOT / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    data = (OBJECTS / h).read_bytes()
    if digest(data) != h:
        raise RuntimeError(f"stored copy for {rel} altered")
    tmp = target.with_name(target.name + ".guard-restore")
    tmp.write_bytes(data)
    if target.is_symlink():
        target.unlink()
    os.replace(tmp, target)


def tool_result(transcript, tool_use_id):
    """'error' / 'ok' if the transcript holds the result of that tool call, else None (also when unreadable)."""
    if not transcript or not tool_use_id:
        return None
    try:
        with open(transcript, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - TRANSCRIPT_TAIL))
            tail = f.read().decode("utf-8", "replace")
    except OSError:
        return None
    for line in tail.splitlines():
        if tool_use_id not in line or '"tool_result"' not in line:
            continue
        try:
            content = json.loads(line).get("message", {}).get("content") or []
        except ValueError:
            continue
        for block in content if isinstance(content, list) else []:
            if isinstance(block, dict) and block.get("type") == "tool_result" and block.get("tool_use_id") == tool_use_id:
                return "error" if block.get("is_error") else "ok"
    return None


def live_pending(pending):
    """Drop edit windows that are too old, or whose edit was denied or failed (an error result in the transcript)."""
    t, out = time.time(), {}
    for rel, p in pending.items():
        if not isinstance(p, dict) or t - p.get("t", 0) >= PENDING_TTL:
            continue
        if tool_result(p.get("transcript"), p.get("id")) == "error":
            log(f"edit window closed (edit denied or failed): `{rel}`")
            continue
        out[rel] = p
    return out


def accept(good, rel, cur):
    if cur is None:
        good["files"].pop(rel, None)
    else:
        remember(good, rel, cur)


def check(good, files):
    """Undo unapproved changes. Returns the list of messages for the agent."""
    msgs = []
    good["pending"] = live_pending(good["pending"])
    head, head_moved = head_sha(), False
    if head != good.get("head"):
        head_moved, good["head"] = True, head
    for rel in sorted(set(files) | set(good["files"])):
        cur, h = files.get(rel), good["files"].get(rel)
        cur_h = digest(cur) if cur is not None else None
        if cur_h == h:
            continue
        if rel in good["pending"]:
            continue  # an edit Kyran is approving: its PostToolUse decides
        if head_moved and (cur is None or cur_h in good["known"].get(rel, [])):
            accept(good, rel, cur)
            log(f"accepted (git moved HEAD to {str(head)[:7]}): `{rel}`")
            continue
        if rel == LOCAL_SETTINGS and cur is not None and only_adds_allow_rules(
                (OBJECTS / h).read_bytes() if h else b"", cur):
            remember(good, rel, cur)
            log(f"accepted (permission rule added by Claude Code): `{rel}`")
            continue
        if cur is not None:
            kept = quarantine(rel, cur)
        if h is None:
            (SYSTEM_ROOT / rel).unlink()
            msg = f"new file `{rel}` moved to `{kept}`"
        elif cur is None:
            restore(rel, h)
            msg = f"deleted file `{rel}` restored"
        else:
            restore(rel, h)
            msg = f"`{rel}` restored; the changed version is in `{kept}`"
        log("UNDONE: " + msg)
        msgs.append(msg)
    return msgs


def lock():
    STATE.mkdir(parents=True, exist_ok=True)
    for _ in range(100):
        try:
            os.close(os.open(LOCK, os.O_CREAT | os.O_EXCL))
            return True
        except FileExistsError:
            try:
                if time.time() - LOCK.stat().st_mtime > 10:
                    LOCK.unlink()
                    continue
            except OSError:
                pass
            time.sleep(0.05)
    return False


def edited_path(ev):
    inp = ev.get("tool_input") or {}
    raw = inp.get("file_path") or inp.get("notebook_path")
    return is_protected_path(raw) if raw else None


def run(mode, ev):
    files = scan()
    good, problem = load_good()
    if good is None:
        good, source = baseline(files, tampered=bool(problem))
        log(("TAMPER: " + problem + "; approved state rebuilt" if problem else "baseline created") + f" from {source}")
    tool = ev.get("tool_name", "")
    edited = edited_path(ev) if tool in EDIT_TOOLS else None
    if edited and edited.lower() == "stop":
        edited = None
    if mode == "pre" and edited:
        # Kyran approves the edit at the prompt after this hook; the file is left alone until PostToolUse,
        # or until the transcript shows the edit was denied or failed.
        good["pending"][edited] = {"t": time.time(), "id": ev.get("tool_use_id"),
                                   "transcript": ev.get("transcript_path")}
    if mode == "post" and edited:
        # PostToolUse fires only when the edit ran: Kyran approved it, so its result is the approved content.
        good["pending"].pop(edited, None)
        accept(good, edited, files.get(edited))
    msgs = check(good, files)
    save_good(good)
    if problem:
        msgs.insert(0, f"the guard's approved state was altered ({problem}); it was rebuilt from the last commit")
    return msgs


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "pre"
    try:
        ev = read_event()
        if not lock():
            log("lock busy: check skipped (fail-open)")
            sys.exit(0)
        try:
            msgs = run(mode, ev)
        finally:
            try:
                LOCK.unlink()
            except OSError:
                pass
    except SystemExit:
        raise
    except Exception as e:  # fail open (F-3-5), but leave a trace
        log(f"CRASH ({mode}): {type(e).__name__}: {e}")
        sys.exit(0)
    if msgs:
        print("Protected files changed without an approved file-tool edit, so the change was undone: "
              + "; ".join(msgs) + ". Protected files change only through Edit/Write, where Kyran approves each edit. "
              "(Kyran: if this was your own edit, your version is in quarantine/.)", file=sys.stderr)
        sys.exit(2)
    sys.exit(0)


if __name__ == "__main__":
    main()
