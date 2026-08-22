"""Call lifecycle state machine with guarded transitions."""

from __future__ import annotations

TERMINAL_STATUSES = frozenset(
    {"completed", "failed", "cancelled", "voicemail", "no_answer", "disconnected"}
)
PROTECTED_STATUSES = frozenset({"handoff_pending", "handoff_active"})
FAILURE_STATUSES = frozenset({"failed", "cancelled", "voicemail", "no_answer", "disconnected"})

CONVERSATION_STATES = (
    "queued",
    "dialing",
    "ringing",
    "connected",
    "greeting",
    "listening",
    "thinking",
    "speaking",
    "tool_execution",
    "interrupted",
    "completed",
    "failed",
    "voicemail",
    "no_answer",
    "disconnected",
)

# Monotonic progression rank — higher means further in lifecycle.
STATUS_RANK: dict[str, int] = {
    "queued": 0,
    "initiating": 1,
    "initiated": 1,
    "dialing": 1,
    "ringing": 2,
    "in_progress": 3,
    "connected": 3,
    "greeting": 3,
    "listening": 3,
    "thinking": 3,
    "speaking": 3,
    "tool_execution": 3,
    "handoff_pending": 4,
    "handoff_active": 5,
    "completed": 10,
    "failed": 10,
    "cancelled": 10,
    "voicemail": 10,
    "no_answer": 10,
    "disconnected": 10,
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
            "dialing",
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
