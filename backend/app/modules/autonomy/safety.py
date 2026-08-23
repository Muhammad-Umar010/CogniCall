"""Safety classification for autonomous configuration changes."""

from __future__ import annotations

from typing import Any

SAFE = "safe"
REQUIRES_APPROVAL = "requires_approval"
NEVER_AUTONOMOUS = "never_autonomous"

SAFE_ACTIONS = {
    "adjust_concurrency",
    "adjust_verbosity",
    "adjust_greeting_wording",
    "adjust_silence_timeout",
    "adjust_max_call_seconds",
    "adjust_retrieval_top_k",
    "increase_retry_delay",
}

APPROVAL_ACTIONS = {
    "review_agent_prompt",
    "change_prompt",
    "change_business_rules",
    "change_tool_permissions",
    "change_guardrails",
    "review_calling_window",
    "change_calling_window",
    "review_provider",
    "reduce_tool_timeout",
    "update_knowledge",
    "change_retry_limits",
    "adjust_routing_rule",
    "adjust_routing_weights",
    "change_workforce_routing",
}

NEVER_ACTIONS = {
    "disable_tenant_isolation",
    "disable_security",
    "disable_guardrails",
    "change_billing",
    "delete_knowledge",
    "grant_tools",
    "change_authentication",
    "change_compliance_logic",
}

SILENCE_TIMEOUT_BOUNDS = (2, 20)
MAX_CALL_SECONDS_BOUNDS = (30, 900)
RETRIEVAL_K_BOUNDS = (1, 8)
VERBOSITY_VALUES = {"concise", "balanced", "detailed"}


def classify_change(proposed: dict[str, Any] | None) -> dict[str, Any]:
    """Classify a proposed change. Unsafe modifications are rejected."""
    change = proposed or {}
    action = str(change.get("action") or "")
    reasons: list[str] = []
    allowed = True
    safety_class = REQUIRES_APPROVAL

    if not action:
        return {
            "safety_class": REQUIRES_APPROVAL,
            "allowed": False,
            "reasons": ["missing_action"],
            "automatic_allowed": False,
        }

    if action in NEVER_ACTIONS or change.get("disable_guardrails") or change.get("disable_security"):
        return {
            "safety_class": NEVER_AUTONOMOUS,
            "allowed": False,
            "reasons": ["never_autonomous_action"],
            "automatic_allowed": False,
        }

    if "guardrail" in action or action.startswith("grant_") or "billing" in action:
        return {
            "safety_class": NEVER_AUTONOMOUS,
            "allowed": False,
            "reasons": ["never_autonomous_action"],
            "automatic_allowed": False,
        }

    if action in SAFE_ACTIONS:
        safety_class = SAFE
        if action == "adjust_silence_timeout":
            seconds = int(change.get("seconds") or change.get("value") or 0)
            if seconds < SILENCE_TIMEOUT_BOUNDS[0] or seconds > SILENCE_TIMEOUT_BOUNDS[1]:
                allowed = False
                reasons.append("silence_timeout_out_of_bounds")
        elif action == "adjust_max_call_seconds":
            seconds = int(change.get("seconds") or change.get("value") or 0)
            if seconds < MAX_CALL_SECONDS_BOUNDS[0] or seconds > MAX_CALL_SECONDS_BOUNDS[1]:
                allowed = False
                reasons.append("max_call_seconds_out_of_bounds")
        elif action == "adjust_retrieval_top_k":
            top_k = int(change.get("top_k") or change.get("value") or 0)
            if top_k < RETRIEVAL_K_BOUNDS[0] or top_k > RETRIEVAL_K_BOUNDS[1]:
                allowed = False
                reasons.append("retrieval_top_k_out_of_bounds")
        elif action == "adjust_verbosity":
            value = str(change.get("value") or "")
            if value not in VERBOSITY_VALUES:
                allowed = False
                reasons.append("verbosity_not_in_allowlist")
        elif action == "adjust_greeting_wording":
            text = str(change.get("greeting") or change.get("value") or "")
            if not text.strip() or len(text) > 400:
                allowed = False
                reasons.append("greeting_invalid")
            lowered = text.lower()
            if any(token in lowered for token in ("price", "refund", "guarantee", "legal", "hipaa")):
                safety_class = REQUIRES_APPROVAL
                reasons.append("greeting_touches_policy_language")
    elif action in APPROVAL_ACTIONS:
        safety_class = REQUIRES_APPROVAL
        allowed = True
    else:
        safety_class = REQUIRES_APPROVAL
        allowed = True
        reasons.append("unknown_action_requires_approval")

    automatic_allowed = safety_class == SAFE and allowed and action in {
        "adjust_concurrency",
        "adjust_verbosity",
        "adjust_silence_timeout",
        "adjust_max_call_seconds",
        "adjust_retrieval_top_k",
    }
    return {
        "safety_class": safety_class,
        "allowed": allowed,
        "reasons": reasons,
        "automatic_allowed": automatic_allowed,
        "action": action,
    }
