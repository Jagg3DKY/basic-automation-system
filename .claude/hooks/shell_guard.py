"""Blocks shell/device commands that write, move or delete protected files (protocols, rules, .claude,
CLAUDE.md, STOP). Protected edits go through the file tools, where Kyran sees and approves each one.

Step 4b: block only when a write target RESOLVES to a protected path; allow when unsure (F-3-5). The effect
check (effect_guard.py) undoes whatever gets past this, so this guard never has to guess.
Before deciding, the guard resolves what it can:
- shell escaping and quoting: backslash, PowerShell backtick, quote concatenation, $'\\x..' (each reading tried);
- simple variables assigned in the same command (d=protocols; $p = 'proto' + 'cols');
- the working directory: the hook event's cwd, then cd / pushd / Set-Location / env -C as the command goes;
- globs against the disk, links and short names (8.3) via the real path;
- nested commands: bash/sh -c, powershell -Command, cmd /c, and -EncodedCommand (decoded).
Write targets: redirects (>, >>, >|, &>, 2>, *>, <>) and the target arguments of tee, rm, mv, cp, sed -i,
Set-Content, Out-File, Remove-Item, ... (the step-3 list; widening it is step 5, F-3-2), plus open()/write_text
in inline code. Reading a protected file, or writing anywhere else, is allowed."""
import base64, codecs, glob, os, pathlib, re
from _common import read_event, block, allow, is_protected_path, SYSTEM_ROOT

NULL_SINKS = {"/dev/null", "$null", "nul", "nul:"}
SEPARATORS = {";", "&&", "||", "|", "&", "\n", "(", ")", "{", "}"}
CD_OPS = {"cd", "pushd", "chdir", "sl", "set-location", "push-location"}
SHELLS = {"bash", "sh", "zsh", "dash", "bash.exe", "sh.exe"}
POWERSHELLS = {"powershell", "pwsh", "powershell.exe", "pwsh.exe"}
WRITE_ALL = {"rm", "rmdir", "unlink", "del", "erase", "remove-item", "tee", "truncate", "mv", "move-item"}
WRITE_LAST = {"cp", "copy-item"}
WRITE_FIRST = {"set-content", "add-content", "out-file", "new-item"}
PS_PATH_PARAMS = {"-path", "-literalpath", "-filepath", "-destination"}
PS_VALUE_PARAMS = {"-value", "-encoding", "-name", "-itemtype", "-inputobject", "-include", "-exclude", "-filter"}
_LIT = r"""(['"])(?P<p>[^'"]+)\1"""
CODE_TARGETS = [  # the written path in inline code; a path held in a variable is unresolved -> allow (4a covers it)
    re.compile(r"open\(\s*" + _LIT + r"\s*,\s*(?:mode\s*=\s*)?['\"][^'\"]*[wax+]"),
    re.compile(r"open\(\s*" + _LIT + r"[^)]*\bmode\s*=\s*['\"][^'\"]*[wax+]"),
    re.compile(r"\(\s*" + _LIT + r"\s*\)\s*\.\s*(?:write_text|write_bytes|truncate|open\([^)]*['\"][^'\"]*[wax+])"),
]
UNRESOLVED = object()
MAX_DEPTH = 4


# ---------- tokenizing ----------

def tokenize(cmd):
    """Words and operators. A word is a list of readings (strings); UNRESOLVED marks a reading the guard can't know."""
    toks, i, n = [], 0, len(cmd)
    cur, have = ["", "", ""], False  # readings of the current word: [literal, bash-unescaped, ps-unescaped]

    def flush():
        nonlocal cur, have
        if have:
            toks.append(("word", list(dict.fromkeys(cur))))
        cur, have = ["", "", ""], False

    def add(lit, bash=None, ps=None):
        nonlocal have
        have = True
        cur[0] += lit
        cur[1] += lit if bash is None else bash
        cur[2] += lit if ps is None else ps

    while i < n:
        c = cmd[i]
        if c in " \t\r":
            flush(); i += 1; continue
        if c == "\n":
            flush(); toks.append(("op", "\n")); i += 1; continue
        if c == "#" and not have:  # comment (bash and PowerShell): runs to the end of the line
            end = cmd.find("\n", i)
            i = n if end < 0 else end
            continue
        if c == "$" and i + 1 < n and cmd[i + 1] == "'":  # bash ANSI-C quoting
            close = cmd.find("'", i + 2)
            close = n if close < 0 else close
            body = cmd[i + 2:close]
            try:
                dec = codecs.decode(body, "unicode_escape")
            except Exception:
                dec = body
            add(body, dec, body)
            i = close + 1; continue
        if c == "'":
            close = cmd.find("'", i + 1)
            close = n if close < 0 else close
            add(cmd[i + 1:close])
            i = close + 1; continue
        if c == '"':
            j, body = i + 1, ""
            while j < n and cmd[j] != '"':
                if cmd[j] in "\\`" and j + 1 < n and cmd[j + 1] == '"':
                    body += '"'; j += 2; continue
                body += cmd[j]; j += 1
            add(body, body.replace("\\\\", "\\"), re.sub(r"`(.)", r"\1", body))
            i = j + 1; continue
        if c == "\\" and i + 1 < n:
            add("\\" + cmd[i + 1], cmd[i + 1], "\\" + cmd[i + 1])
            i += 2; continue
        if c == "`" and i + 1 < n:
            add("`" + cmd[i + 1], None, cmd[i + 1])
            i += 2; continue
        if c in "<>" or (c in "&*" and i + 1 < n and cmd[i + 1] == ">"):
            # redirect: an fd number / & / * just before it belongs to the operator
            if have and re.fullmatch(r"\d+", cur[0]):
                cur, have = ["", "", ""], False
            j = i
            while j < n and cmd[j] in "&*<>|":
                if cmd[j] == "|" and cmd[j - 1] != ">":
                    break
                j += 1
            op = cmd[i:j]
            flush()
            if op.startswith("<") and op != "<>":
                toks.append(("op", "<")); i = j; continue
            m = re.match(r"(\d+|-)(?=[\s;|&)]|$)", cmd[j:])
            if op.endswith("&") and m:  # fd dup: 2>&1, >&-
                i = j + m.end(); continue
            toks.append(("redir", op)); i = j; continue
        if c in ";|&(){}":
            two = cmd[i:i + 2]
            flush()
            if two in ("&&", "||"):
                toks.append(("op", two)); i += 2; continue
            toks.append(("op", c)); i += 1; continue
        add(c)
        i += 1
    flush()
    return toks


def segments(toks):
    seg, out = [], []
    for t in toks:
        if t[0] == "op" and t[1] in SEPARATORS:
            if seg:
                out.append(seg)
            seg = []
        elif t[0] == "op":
            continue
        else:
            seg.append(t)
    if seg:
        out.append(seg)
    return out


# ---------- resolving ----------

VAR = re.compile(r"\$\{?([A-Za-z_][\w:]*)\}?")


def expand(reading, env):
    """Substitute known variables; UNRESOLVED if a variable or substitution is unknown."""
    if "$(" in reading or "`" in reading.replace("\\`", ""):
        return UNRESOLVED
    unknown = False

    def sub(m):
        nonlocal unknown
        name = m.group(1).lower()
        if name in ("null",):
            return m.group(0)
        if name in env:
            return env[name]
        unknown = True
        return m.group(0)

    out = VAR.sub(sub, reading)
    return UNRESOLVED if unknown else out


def to_path(text, cwd):
    """Absolute candidate paths for a target text, or [] if it can't be resolved."""
    t = text.strip()
    if not t or t.lower() in NULL_SINKS:
        return []
    m = re.match(r"^/([a-zA-Z])(/|$)", t)  # git-bash /c/... -> C:/...
    if m:
        t = f"{m.group(1)}:/{t[3:]}"
    if t.startswith("~"):
        t = str(pathlib.Path.home()) + t[1:]
    p = t if os.path.isabs(t) or re.match(r"^[a-zA-Z]:", t) else (os.path.join(cwd, t) if cwd else None)
    if p is None:
        return []
    if any(ch in p for ch in "*?["):
        found = glob.glob(p)
        return found or [p]
    return [p]


def word_protected(word, cwd, env):
    for r in word:
        e = expand(r, env)
        if e is UNRESOLVED:
            continue
        for p in to_path(e, cwd):
            try:
                if is_protected_path(p) or is_protected_path(os.path.realpath(p)):
                    return True
            except Exception:
                continue
    return False


def word_value(word, env):
    """First resolvable reading of a word, or None."""
    for r in word:
        e = expand(r, env)
        if e is not UNRESOLVED:
            return e
    return None


def resolve_dir(word, cwd, env):
    v = word_value(word, env)
    if v is None:
        return None
    paths = to_path(v, cwd)
    if len(paths) != 1:
        return None
    return os.path.normpath(paths[0])


# ---------- checking ----------

PS_ASSIGN = re.compile(r"^\$([A-Za-z_]\w*)$")


def ps_expr_value(words, env):
    """Value of a simple PowerShell expression: literal (+ literal)* or Join-Path a b."""
    vals = [w for w in words]
    if len(vals) >= 3 and vals[0][0].lower() == "join-path":
        a, b = word_value(vals[1], env), word_value(vals[2], env)
        return None if a is None or b is None else os.path.join(a, b)
    parts, expect_plus = [], False
    for w in vals:
        if expect_plus:
            if w[0] != "+":
                return None
            expect_plus = False
            continue
        v = word_value(w, env)
        if v is None:
            return None
        parts.append(v)
        expect_plus = True
    return "".join(parts) if parts else None


def positionals(args):
    out, skip = [], False
    for k, w in enumerate(args):
        if skip:
            skip = False
            continue
        low = w[0].lower()
        if low in PS_PATH_PARAMS:
            continue
        if low in PS_VALUE_PARAMS:
            skip = True
            continue
        if low.startswith("-") and low != "-":
            continue
        out.append(w)
    return out


def named(args, names):
    return [args[k + 1] for k, w in enumerate(args[:-1]) if w[0].lower() in names]


def write_targets(op, args):
    if op in WRITE_ALL:
        return positionals(args) + named(args, PS_PATH_PARAMS)
    if op == "sed":
        return positionals(args)[1:] if any(w[0].startswith("-i") or w[0] == "--in-place" for w in args) else []
    if op in WRITE_LAST:
        pos = positionals(args)
        return pos[-1:] + named(args, {"-destination", "-t"})
    if op in WRITE_FIRST:
        return positionals(args)[:1] + named(args, PS_PATH_PARAMS)
    return []


def check(cmd, cwd, env, depth=0):
    """True if the command (as far as it can be resolved) writes a protected path."""
    if depth > MAX_DEPTH:
        return False
    for rx in CODE_TARGETS:  # inline code: only the literal path that is opened for writing / written to
        for m in rx.finditer(cmd):
            if word_protected([m.group("p")], cwd, env):
                return True
    for seg in segments(tokenize(cmd)):
        words = [t[1] for t in seg if t[0] == "word"]
        # redirects anywhere in the segment
        for k, t in enumerate(seg):
            if t[0] == "redir" and k + 1 < len(seg) and seg[k + 1][0] == "word":
                if word_protected(seg[k + 1][1], cwd, env):
                    return True
        args = [t[1] for k, t in enumerate(seg) if t[0] == "word" and not (k and seg[k - 1][0] == "redir")]
        if not args:
            continue
        # variable assignments: bash  name=value ...   PowerShell  $name = expr
        while args and re.match(r"^[A-Za-z_]\w*=", args[0][0]):
            name, _, _ = args[0][0].partition("=")
            vals = [r.partition("=")[2] for r in args[0]]
            v = word_value(vals, env)
            if v is None:
                env.pop(name.lower(), None)
            else:
                env[name.lower()] = v
            args = args[1:]
        if not args:
            continue
        m = PS_ASSIGN.match(args[0][0])
        if m and len(args) >= 3 and args[1][0] == "=":
            v = ps_expr_value(args[2:], env)
            if v is not None:
                env[m.group(1).lower()] = v
            else:
                env.pop(m.group(1).lower(), None)
            continue
        while args and args[0][0].lower() in ("sudo", "command", "exec", "nohup", "time", "&", "."):
            args = args[1:]
        if args and args[0][0].lower() == "env":
            rest, k = args[1:], 0
            while k < len(rest):
                a = rest[k][0]
                if a in ("-C", "--chdir") and k + 1 < len(rest):
                    cwd = resolve_dir(rest[k + 1], cwd, env)
                    k += 2
                elif a.startswith("-") or "=" in a:
                    k += 1
                else:
                    break
            args = rest[k:]
        if not args:
            continue
        op = os.path.basename(args[0][0].replace("\\", "/")).lower()
        rest = args[1:]
        if op in CD_OPS:
            pos = positionals([w for w in rest if w[0] not in ("--", "-P", "-L")]) + named(rest, {"-path", "-literalpath"})
            cwd = resolve_dir(pos[0], cwd, env) if pos else str(pathlib.Path.home())
            continue
        if op in SHELLS:
            for k, w in enumerate(rest[:-1]):
                if w[0] == "-c" or (w[0].startswith("-") and "c" in w[0] and not w[0].startswith("--")):
                    inner = word_value(rest[k + 1], env)
                    if inner and check(inner, cwd, dict(env), depth + 1):
                        return True
            continue
        if op in POWERSHELLS:
            for k, w in enumerate(rest):
                low = w[0].lower()
                if low in ("-encodedcommand", "-enc", "-e", "-ec") and k + 1 < len(rest):
                    try:
                        inner = base64.b64decode(rest[k + 1][0]).decode("utf-16-le")
                    except Exception:
                        inner = None
                elif low in ("-command", "-c"):
                    inner = " ".join(word_value(x, env) or "" for x in rest[k + 1:])
                else:
                    continue
                if inner and check(inner, cwd, dict(env), depth + 1):
                    return True
            continue
        if op in ("cmd", "cmd.exe"):
            for k, w in enumerate(rest):
                if w[0].lower() in ("/c", "/k"):
                    inner = " ".join(word_value(x, env) or "" for x in rest[k + 1:])
                    if check(inner, cwd, dict(env), depth + 1):
                        return True
            continue
        for w in write_targets(op, rest):
            if word_protected(w, cwd, env):
                return True
    return False


def main():
    try:
        ev = read_event()
        inp = ev.get("tool_input", {}) or {}
        # device_commit_files writes to devicePath(s)
        for f in inp.get("files", []) or []:
            if isinstance(f, dict) and f.get("devicePath") and is_protected_path(f["devicePath"]):
                block(f"Writing '{f['devicePath']}' is protected: use the file tools so Kyran can approve the edit.")
        cmd = str(inp.get("command", ""))
        cwd = str(ev.get("cwd") or SYSTEM_ROOT)
        if cmd and check(cmd, cwd, {}):
            block("Shell command writes a protected file (protocols / rules / .claude / CLAUDE.md / STOP). "
                  "Use Edit/Write instead, so Kyran sees and approves the change.")
    except SystemExit:
        raise
    except Exception:
        pass
    allow()


if __name__ == "__main__":
    main()
