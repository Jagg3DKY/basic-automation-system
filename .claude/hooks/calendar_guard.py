"""Calendar guard. Reads always allowed. Google Calendar writes only to Kyran's main calendar.
Deletes/cancels are a gate. Notion calendar writes are blocked outright (Google Calendar is the calendar)."""
from _common import read_event, block, allow

ALLOWED_CALENDARS = {"kyrancalcagno@gmail.com", "primary"}
READ_WORDS = ("list", "get", "search", "suggest", "find", "query")
DELETE_WORDS = ("delete", "cancel", "remove")
RSVP_WORDS = ("respond", "rsvp")

def calendar_ids(obj):
    found = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k.lower() in ("calendarid", "calendar_id") and isinstance(v, str):
                found.append(v)
            else:
                found += calendar_ids(v)
    elif isinstance(obj, list):
        for v in obj:
            found += calendar_ids(v)
    return found

try:
    ev = read_event()
    tail = ev.get("tool_name", "").split("__")[-1].lower()
    if any(w in tail for w in DELETE_WORDS):
        block("Deleting or cancelling calendar events is a gate: ask Kyran first.")
    if any(w in tail for w in RSVP_WORDS):
        block("RSVPs and changes to invites are a gate: the Secretary asks Kyran through the System Manager first.")
    if any(w in tail for w in READ_WORDS):
        allow()
    if "notion" in ev.get("tool_name", "").lower():
        block("Notion calendar writes are not allowed: Google Calendar is the calendar (via the Secretary).")
    ids = calendar_ids(ev.get("tool_input", {}) or {}) or ["primary"]
    bad = [c for c in ids if c.lower() not in ALLOWED_CALENDARS]
    if bad:
        block(f"Calendar guard: {bad} view-only. The Secretary may only edit Kyran's main calendar.")
except SystemExit:
    raise
except Exception:
    pass
allow()
