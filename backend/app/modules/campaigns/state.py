"""Campaign state machine, contact statuses, types, and defaults."""

from __future__ import annotations

from app.core.exceptions.handlers import ConflictError

CAMPAIGN_STATUSES = (
    "draft",
    "ready",
    "scheduled",
    "running",
    "paused",
    "completed",
    "archived",
)

# Legacy Phase 13 value treated as running.
LEGACY_RUNNING_STATUS = "active"
OPERATIONAL_STATUSES = frozenset({"running", LEGACY_RUNNING_STATUS})
STARTABLE_STATUSES = frozenset({"ready", "scheduled", "paused", "draft"})
PAUSABLE_STATUSES = OPERATIONAL_STATUSES

CAMPAIGN_TYPES = ("inbound", "outbound", "blended")
CAMPAIGN_MODES = ("inbound", "outbound", "both", "blended")

CONTACT_STATUSES = (
    "pending",
    "queued",
    "calling",
    "completed",
    "retry_pending",
    "failed",
    "unreachable",
    "opted_out",
)

QUEUEABLE_CONTACT_STATUSES = frozenset({"pending", "queued", "retry_pending"})
TERMINAL_CONTACT_STATUSES = frozenset({"completed", "failed", "unreachable", "opted_out"})

AGENT_LIFECYCLE_STATUSES = (
    "draft",
    "testing",
    "published",
    "deployed",
    "paused",
    "archived",
    "active",
    "pending_telephony",
)

CALLABLE_AGENT_STATUSES = frozenset(
    {"deployed", "active", "published", "pending_telephony", "testing"}
)

ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "draft": frozenset({"ready", "scheduled", "running", "archived"}),
    "ready": frozenset({"draft", "scheduled", "running", "archived"}),
    "scheduled": frozenset({"ready", "running", "paused", "archived"}),
    "running": frozenset({"paused", "completed", "archived"}),
    "active": frozenset({"paused", "completed", "archived", "running"}),
    "paused": frozenset({"running", "completed", "archived", "ready"}),
    "completed": frozenset({"archived", "ready"}),
    "archived": frozenset(),
}


def normalize_campaign_type(value: str | None, mode: str | None = None) -> str:
    raw = (value or mode or "blended").strip().lower()
    if raw == "both":
        return "blended"
    if raw not in CAMPAIGN_TYPES:
        raise ConflictError(f"campaign_type must be one of: {', '.join(CAMPAIGN_TYPES)}")
    return raw


def mode_for_type(campaign_type: str) -> str:
    if campaign_type == "blended":
        return "both"
    return campaign_type


def is_operational(status: str) -> bool:
    return status in OPERATIONAL_STATUSES


def validate_transition(current: str, target: str) -> str:
    if current == target:
        return target
    allowed = ALLOWED_TRANSITIONS.get(current)
    if allowed is None:
        raise ConflictError(f"Unknown campaign status: {current}")
    if target not in allowed:
        raise ConflictError(f"Cannot transition campaign from {current} to {target}")
    return target
