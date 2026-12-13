"""STOP failsafe: while system/STOP exists, block every agent action."""
from _common import SYSTEM_ROOT, block, allow
try:
    if (SYSTEM_ROOT / "STOP").exists():
        block("STOP file present in system/: all agent actions are paused. Delete system/STOP to resume.")
except SystemExit:
    raise
except Exception:
    pass
allow()
