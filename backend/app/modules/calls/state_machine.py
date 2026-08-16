"""Call lifecycle state machine with guarded transitions."""

from __future__ import annotations

TERMINAL_STATUSES = frozenset({"completed", "failed", "cancelled"})
PROTECTED_STATUSES = frozenset({"handoff_pending", "handoff_active"})
FAILURE_STATUSES = frozenset({"failed", "cancelled"})

# Monotonic progression rank — higher means further in lifecycle.
STATUS_RANK: dict[str, int] = {
    "queued": 0,
    "initiating": 1,
    "initiated": 1,
    "ringing": 2,
    "in_progress": 3,
    "handoff_pending": 4,
    "handoff_active": 5,
    "completed": 10,
    "failed": 10,
    "cancelled": 10,
}


def can_transition(current: str, new: str) -> bool:
    """Return True if transitioning from *current* to *new* is allowed."""
    if current == new:
        return True
    if current in TERMINAL_STATUSES:
        return False
    if new in FAILURE_STATUSES:
        return True
    if current in PROTECTED_STATUSES and new not in TERMINAL_STATUSES:
        return False
    current_rank = STATUS_RANK.get(current, -1)
    new_rank = STATUS_RANK.get(new, -1)
    if new in TERMINAL_STATUSES:
        return current_rank >= STATUS_RANK["in_progress"] or current in {
            "queued",
            "initiating",
            "initiated",
            "ringing",
            "in_progress",
            *PROTECTED_STATUSES,
        }
    return new_rank > current_rank


def apply_transition(current: str, new: str) -> str:
    """Apply transition or keep *current* if *new* is invalid."""
    if can_transition(current, new):
        return new
    return current
