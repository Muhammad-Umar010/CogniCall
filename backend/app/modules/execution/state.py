"""Deterministic autonomous workflow state machine."""

from __future__ import annotations

WORKFLOW_STATES = (
    "created",
    "planning",
    "executing",
    "waiting",
    "verifying",
    "retrying",
    "completed",
    "failed",
    "cancelled",
)

ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "created": frozenset({"planning", "cancelled"}),
    "planning": frozenset({"executing", "failed", "cancelled"}),
    "executing": frozenset({"waiting", "verifying", "retrying", "completed", "failed", "cancelled"}),
    "waiting": frozenset({"executing", "cancelled", "failed"}),
    "verifying": frozenset({"executing", "retrying", "completed", "failed", "cancelled"}),
    "retrying": frozenset({"executing", "waiting", "failed", "cancelled"}),
    "completed": frozenset(),
    "failed": frozenset({"executing", "cancelled"}),
    "cancelled": frozenset(),
}

TERMINAL_STATES = frozenset({"completed", "cancelled"})
ACTIVE_STATES = frozenset({"created", "planning", "executing", "waiting", "verifying", "retrying"})


class InvalidWorkflowTransition(ValueError):
    """Raised when a workflow status change is not allowed."""


def can_transition(current: str, target: str) -> bool:
    if current == target:
        return True
    return target in ALLOWED_TRANSITIONS.get(current, frozenset())


def apply_transition(current: str, target: str) -> str:
    if current == target:
        return current
    if not can_transition(current, target):
        raise InvalidWorkflowTransition(f"Cannot transition workflow from {current} to {target}")
    return target
