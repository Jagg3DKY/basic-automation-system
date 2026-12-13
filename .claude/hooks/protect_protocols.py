"""Guards file-tool edits to protected files (protocols/, rules/, .claude/, any CLAUDE.md, STOP).
Two gates (A+B):
  B. On main/master, protected edits are blocked outright: work happens on a step branch, and
     Kyran approves the step as a whole by merging it.
  A. Anywhere else, each protected edit pauses for Kyran's approval in a permission prompt.
STOP is never editable by an agent: it is Kyran's kill switch."""
from _common import read_event, block, ask, allow, is_protected_path, current_branch, PROTECTED_BRANCHES
try:
    inp = read_event().get("tool_input", {}) or {}
    for key in ("file_path", "path", "notebook_path"):
        raw = inp.get(key)
        if not raw:
            continue
        rel = is_protected_path(raw)
        if not rel:
            continue
        if rel.lower().split("/")[-1] == "stop":
            block("'STOP' is Kyran's kill switch: only Kyran creates or removes it, by hand.")
        branch = current_branch()
        if branch and branch.lower() in PROTECTED_BRANCHES:
            block(f"'{rel}' is protected and you are on '{branch}'. Make protected changes on a step branch; "
                  f"Kyran approves them by merging.")
        ask(f"Protected file: '{rel}'. Kyran approves or denies this edit.")
except SystemExit:
    raise
except Exception:
    pass
allow()
