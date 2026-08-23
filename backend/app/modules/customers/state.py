"""Deterministic customer lifecycle transitions."""

from __future__ import annotations

LIFECYCLE_STATES = (
    "new",
    "qualified",
    "interested",
    "converted",
    "active",
    "retention",
    "renewal",
    "re_engagement",
    "inactive",
)

ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "new": frozenset({"qualified", "interested", "inactive"}),
    "qualified": frozenset({"interested", "converted", "inactive", "re_engagement"}),
    "interested": frozenset({"converted", "qualified", "inactive", "re_engagement"}),
    "converted": frozenset({"active", "inactive"}),
    "active": frozenset({"retention", "renewal", "inactive"}),
    "retention": frozenset({"active", "renewal", "inactive", "re_engagement"}),
    "renewal": frozenset({"active", "retention", "inactive"}),
    "re_engagement": frozenset({"interested", "qualified", "active", "inactive"}),
    "inactive": frozenset({"re_engagement", "interested"}),
}

VERIFIED_SOURCES = frozenset({"verified_fact", "system", "human"})
AI_SOURCE = "ai_inference"
MIN_AI_CONFIDENCE = 0.7


class InvalidLifecycleTransition(ValueError):
    """Raised when a lifecycle change is not allowed."""


def can_transition(current: str, target: str) -> bool:
    if current == target:
        return True
    return target in ALLOWED_TRANSITIONS.get(current, frozenset())


def apply_transition(
    current: str,
    target: str,
    *,
    source: str = "system",
    confidence: float | None = None,
    current_source: str | None = None,
) -> str:
    if target not in LIFECYCLE_STATES:
        raise InvalidLifecycleTransition(f"Unknown lifecycle state {target}")
    if current == target:
        return current
    if not can_transition(current, target):
        raise InvalidLifecycleTransition(f"Cannot transition lifecycle from {current} to {target}")
    if source == AI_SOURCE:
        if confidence is None or confidence < MIN_AI_CONFIDENCE:
            raise InvalidLifecycleTransition("AI lifecycle inference is below confidence threshold")
        if current_source in VERIFIED_SOURCES and current != "new":
            raise InvalidLifecycleTransition("AI inference cannot overwrite a verified lifecycle state")
    return target
