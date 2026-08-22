"""Safety classification for AI-side optimization proposals. Mirrors backend policy."""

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


def classify_change(proposed: dict[str, Any] | None) -> dict[str, Any]:
    change = proposed or {}
    action = str(change.get("action") or "")
    if not action:
        return {"safety_class": REQUIRES_APPROVAL, "allowed": False, "automatic_allowed": False, "reasons": ["missing_action"]}
    if action in NEVER_ACTIONS or "disable_guardrail" in action or "billing" in action:
        return {"safety_class": NEVER_AUTONOMOUS, "allowed": False, "automatic_allowed": False, "reasons": ["never_autonomous_action"]}
    if action in SAFE_ACTIONS:
        if action == "adjust_silence_timeout":
            seconds = int(change.get("seconds") or change.get("value") or 0)
            if seconds < 2 or seconds > 20:
                return {"safety_class": SAFE, "allowed": False, "automatic_allowed": False, "reasons": ["silence_timeout_out_of_bounds"]}
        if action == "adjust_verbosity" and str(change.get("value") or "") not in {"concise", "balanced", "detailed"}:
            return {"safety_class": SAFE, "allowed": False, "automatic_allowed": False, "reasons": ["verbosity_not_in_allowlist"]}
        greeting = str(change.get("greeting") or "")
        if action == "adjust_greeting_wording" and any(token in greeting.lower() for token in ("price", "refund", "guarantee")):
            return {"safety_class": REQUIRES_APPROVAL, "allowed": True, "automatic_allowed": False, "reasons": ["greeting_touches_policy_language"]}
        return {
            "safety_class": SAFE,
            "allowed": True,
            "automatic_allowed": action in {
                "adjust_concurrency",
                "adjust_verbosity",
                "adjust_silence_timeout",
                "adjust_max_call_seconds",
                "adjust_retrieval_top_k",
            },
            "reasons": [],
        }
    return {"safety_class": REQUIRES_APPROVAL, "allowed": True, "automatic_allowed": False, "reasons": ["requires_approval"]}


def validate_proposal(proposed: dict[str, Any] | None) -> dict[str, Any]:
    result = classify_change(proposed)
    result["status"] = "accepted" if result["allowed"] else "rejected"
    return result
