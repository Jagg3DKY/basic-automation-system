"""Effect check (step 4R): the live tree's protected files always equal the admin copy.

Runs from the admin folder (run_hook.py, wired by managed settings) before every tool call and after every call that
can write. Protected files are protocols/, rules/, .claude/ (anywhere) and every CLAUDE.md; STOP is left out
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
Usage: run_hook.py effect_guard pre|post|sync   (hook event JSON on stdin; sync = a by-hand run, prints a report)"""
import datetime, hashlib, json, os, pathlib, stat, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import SYSTEM_ROOT, ADMIN_DIR, ANCHOR, protected_rel  # noqa: E402
from run_hook import is_read_only_tool  # noqa: E402

ROOT = SYSTEM_ROOT
BUDGET_S = float((ANCHOR or {}).get("budget_s", 20))
LINK_SCAN_MAX = 5000
REPARSE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
_seq = [0]


class CantCheck(Exception):
    pass


class OutOfTime(Exception):
    pass


def now():
    return datetime.datetime.now()


def digest(data):
    """Hash with line endings normalized: a git checkout's CRLF/LF conversion isn't a content change."""
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def is_link(path):
    try:
        return os.path.islink(path) or os.path.isjunction(path)
    except OSError:
        return False


def local_fallback():
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return pathlib.Path(base) / "ClaudeSystem"


def real_dir_chain(base, *parts):
    """base/parts as a real folder (created if missing), or None if any piece is a link or not a folder."""
    d = base
    for part in parts:
        d = d / part
        if is_link(d):
            return None
        if not d.exists():
            d.mkdir()
    return d if d.is_dir() and not is_link(d) else None


def log(line):
    text = f"- {now():%Y-%m-%d %H:%M:%S} {line}\n"
    for base, parts in ((ROOT, ("notes",)), (local_fallback(), ())):
        try:
            d = real_dir_chain(base, *parts) if parts else (base.mkdir(parents=True, exist_ok=True) or base)
            if d is None:
                continue
            p = d / "guard-log.md"
            if is_link(p):
                continue
            new = not p.exists()
            with open(p, "a", encoding="utf-8") as f:
                if new:
                    f.write("# Guard log\n\n*Written by the effect check (admin folder). Newest last.*\n\n")
                f.write(text)
            return
        except OSError:
            continue


def quarantine(rel, data=None, move_dir=None):
    """Keep a copy of something being undone. Returns where it went, or None if no copy could be kept."""
    _seq[0] += 1
    name = f"{now():%H%M%S}-{os.getpid()}-{_seq[0]}-{rel.replace('/', '__')}.quarantined"
    day = f"{datetime.date.today():%Y-%m-%d}"
    for base in (ROOT, local_fallback()):
        try:
            d = real_dir_chain(base, "quarantine", day)
            if d is None:
                continue
            if move_dir is not None:
                os.rename(move_dir, d / name)
            else:
                with open(d / name, "xb") as f:
                    f.write(data or b"")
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


# ---------- the admin copy ----------

def load_manifest():
    if ADMIN_DIR is None:
        return None
    try:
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
            raise CantCheck(f"admin manifest has a bad entry: {rel!r}")
    return files


def approved_bytes(rel, h):
    try:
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


def walk(ancestors, deadline, problems):
    """Regular protected files in the live tree {lower rel: rel}, and links that must go [rel]."""
    found, links, stack = {}, [], [""]
    while stack:
        if time.monotonic() > deadline:
            raise OutOfTime()
        rel_d = stack.pop()
        try:
            entries = list(os.scandir(ROOT / rel_d if rel_d else ROOT))
        except OSError as e:
            if not rel_d or protected_rel(rel_d) or rel_d.lower() in ancestors:
                problems.append(f"can't list `{rel_d or '.'}` ({type(e).__name__})")
            continue
        for e in entries:
            rel = f"{rel_d}/{e.name}" if rel_d else e.name
            low = rel.lower()
            if low == ".git":
                continue  # git's own folder at the root only; Claude Code loads nothing from it
            if is_link(e.path):
                if protected_rel(rel) or low in ancestors or link_reaches_protected(e.path, deadline):
                    links.append(rel)
                continue
            try:
                is_dir = e.is_dir(follow_symlinks=False)
            except OSError:
                is_dir = False
            if is_dir:
                stack.append(rel)
            elif protected_rel(rel) and low != "stop":
                found[low] = rel
    return found, links


# ---------- repairs ----------

def make_way(rel, repaired):
    """Every folder above rel is a real folder: links removed, files in the way moved to quarantine."""
    parts = rel.split("/")[:-1]
    d = ROOT
    for i, part in enumerate(parts):
        d = d / part
        here = "/".join(parts[:i + 1])
        if is_link(d):
            target = os.readlink(d) if os.path.islink(d) or os.path.isjunction(d) else "?"
            unlink_link(d)
            repaired.append(f"link `{here}` -> `{target}` removed")
        elif os.path.lexists(d) and not d.is_dir():
            data = d.read_bytes()
            kept = quarantine(here, data)
            remove_file(d)
            repaired.append(f"file `{here}` was in the way, moved to `{kept}`")
        if not d.exists():
            d.mkdir()


def restore(rel, data, repaired):
    make_way(rel, repaired)
    target = ROOT / rel
    if is_link(target):
        unlink_link(target)
    elif target.is_dir():
        kept = quarantine(rel, move_dir=target)
        if kept is None:
            raise OSError(f"a folder sits at `{rel}` and can't be moved aside")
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
    try:
        found, links = walk(ancestors, deadline, problems)
        for rel in links:
            path = ROOT / rel
            try:
                target = os.readlink(path)
            except OSError:
                target = "?"
            try:
                unlink_link(path)
                repaired.append(f"link `{rel}` -> `{target}` removed (its target was not touched)")
            except OSError as e:
                problems.append(f"link `{rel}` can't be removed ({type(e).__name__})")
        if links:
            found, _ = walk(ancestors, deadline, problems)
        for low, rel in sorted(found.items()):
            if time.monotonic() > deadline:
                raise OutOfTime()
            if low in expected:
                continue
            path = ROOT / rel
            try:
                kept = quarantine(rel, path.read_bytes())
                remove_file(path)
                repaired.append(f"new file `{rel}` moved to `{kept}`" if kept else
                                f"new file `{rel}` removed (no copy could be kept)")
            except OSError as e:
                problems.append(f"new file `{rel}` can't be removed ({type(e).__name__})")
        for low, (rel, h) in sorted(expected.items()):
            if time.monotonic() > deadline:
                raise OutOfTime()
            cur = None
            if low in found:
                try:
                    cur = (ROOT / found[low]).read_bytes()
                except OSError:
                    cur = None  # unreadable (held open, no access): try to restore it anyway
                if cur is not None and digest(cur) == h:
                    continue
            try:
                data = approved_bytes(rel, h)
                kept = quarantine(rel, cur) if cur is not None else None
                restore(rel, data, repaired)
                if low not in found:
                    repaired.append(f"deleted file `{rel}` restored")
                else:
                    repaired.append(f"`{rel}` restored" + (f"; the changed version is in `{kept}`" if kept else ""))
            except OSError as e:
                problems.append(f"`{rel}` can't be restored ({type(e).__name__}: {e.strerror or e})")
    except OutOfTime:
        problems.append(f"the check didn't finish within {BUDGET_S:g}s (very many files?); it continues next call")
    return repaired, problems


# ---------- hook entry ----------

def say(text, short):
    return f"Effect check: {text}"[:4000], f"Effect check: {short}"[:500]


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "pre"
    try:
        ev = json.load(sys.stdin)
    except Exception:
        ev = {}
    tool = ev.get("tool_name", "")
    deadline = time.monotonic() + BUDGET_S
    try:
        repaired, problems = check(deadline)
    except CantCheck as e:
        repaired, problems = [], [str(e)]
    for m in repaired:
        log("UNDONE: " + m)
    for m in problems:
        log("CAN'T REPAIR: " + m)
    if mode == "sync":
        print("\n".join(["repaired: " + m for m in repaired] + ["problem: " + m for m in problems]) or "clean")
        sys.exit(0)
    if not repaired and not problems:
        sys.exit(0)
    done = ("Protected files changed outside promote, so the change was undone: " + "; ".join(repaired) + ". "
            if repaired else "")
    stuck = ("Could not repair: " + "; ".join(problems) + ". " if problems else "")
    tail = ("Live protected files change only through promote (edit the working copy; Kyran merges, pushes, "
            "promotes). Kyran: an edit of yours is in quarantine/.")
    text, short = say(done + stuck + tail, (f"{len(repaired)} change(s) undone. " if repaired else "")
                      + (f"{len(problems)} problem(s) it can't repair: " + "; ".join(problems) if problems else ""))
    if mode == "pre":
        if problems and not is_read_only_tool(tool):
            out = {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                          "permissionDecisionReason": text}, "systemMessage": short}
        else:
            out = {"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": text},
                   "systemMessage": short}
    else:
        out = {"decision": "block", "reason": text, "systemMessage": short}
    print(json.dumps(out))
    sys.exit(0)


if __name__ == "__main__":
    main()
