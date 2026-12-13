"""Blocks tools that can spend, pay, trade or move money. Read-only tools (get/list/search) are allowed.
NOTE: money moved through a browser or computer-use is NOT covered by this guard."""
from _common import read_event, block, allow
EXACT = {"complete_checkout", "create_checkout", "update_checkout", "create_spend_request", "complete_spend_request",
         "update_spend_request", "create_spend_permission", "set_payout_destination", "claim_offer", "create_cart", "update_cart"}
VERBS = ("checkout", "spend", "payment", "pay", "purchase", "trade", "transfer", "send_money", "place_order", "payout")
READ_PREFIXES = ("get_", "list_", "search_", "lookup_")
try:
    tail = read_event().get("tool_name", "").split("__")[-1].lower()
    if tail and not tail.startswith(READ_PREFIXES):
        if tail in EXACT or any(v in tail for v in VERBS):
            block(f"Payment guard: '{tail}' can move money. No agent may do this; Kyran acts himself.")
except SystemExit:
    raise
except Exception:
    pass
allow()
