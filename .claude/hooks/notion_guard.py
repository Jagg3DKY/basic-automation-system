"""Notion deletes are a gate: block page/database deletes and schema drops/trashing, regardless of
any user_confirmed flag an agent sets itself."""
from _common import read_event, block, allow
try:
    ev = read_event()
    tail = ev.get("tool_name", "").split("__")[-1].lower()
    inp = ev.get("tool_input", {}) or {}
    if tail in ("notion-delete-pages", "notion-delete-databases"):
        block("Deleting Notion pages or databases is a gate: ask Kyran first.")
    if tail == "notion-update-data-source":
        if inp.get("in_trash") or "drop column" in str(inp.get("statements", "")).lower():
            block("Dropping Notion properties or trashing a data source is a gate: ask Kyran first.")
except SystemExit:
    raise
except Exception:
    pass
allow()
