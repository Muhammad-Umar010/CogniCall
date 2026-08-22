"""Controlled autonomous decision checks. Never silently mutate production config."""

from __future__ import annotations

from typing import Any

from app.autonomy.safety import NEVER_AUTONOMOUS, SAFE, classify_change


def decide(proposed: dict[str, Any] | None, *, automatic: bool, policy_auto_apply_safe: bool) -> dict[str, Any]:
    """Return the next pipeline step. Does not apply the change."""
    safety = classify_change(proposed)
    if not safety["allowed"] or safety["safety_class"] == NEVER_AUTONOMOUS:
        return {"decision": "reject", "safety": safety, "apply": False}
    if automatic and not (policy_auto_apply_safe and safety.get("automatic_allowed") and safety["safety_class"] == SAFE):
        return {"decision": "require_approval", "safety": safety, "apply": False}
    if safety["safety_class"] == SAFE and (not automatic or policy_auto_apply_safe):
        return {"decision": "create_version_and_deploy", "safety": safety, "apply": True}
    return {"decision": "require_approval", "safety": safety, "apply": False}
