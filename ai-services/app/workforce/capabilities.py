"""AI-side capability matching used before backend validation."""

from __future__ import annotations

from typing import Any

KNOWN_CAPABILITIES = frozenset(
    {
        "sales",
        "support",
        "billing",
        "appointment_booking",
        "claims",
        "retention",
        "lead_qualification",
        "technical_support",
        "account_management",
    }
)

_INTENT_PATTERNS: tuple[tuple[tuple[str, ...], str, str], ...] = (
    (("invoice", "payment", "billing", "charge", "refund", "subscription"), "billing", "billing"),
    (("cancel", "cancellation", "churn", "retention"), "retention", "retention"),
    (("appointment", "schedule", "booking", "reschedule"), "appointment", "appointment_booking"),
    (("claim", "insurance"), "claims", "claims"),
    (("buy", "purchase", "pricing", "quote", "sales"), "sales", "sales"),
    (("qualify", "lead", "demo"), "lead_qualification", "lead_qualification"),
    (("technical", "outage", "error code", "not working"), "technical_support", "technical_support"),
    (("account", "password", "profile"), "account_management", "account_management"),
    (("help", "support", "issue", "problem"), "support", "support"),
)

_LANGUAGE_MARKERS = {
    "es": ("el ", "la ", "que ", "por favor", "gracias", "hola"),
    "fr": ("je ", "vous ", "merci", "bonjour"),
    "de": ("ich ", "nicht", "bitte", "danke", "hallo"),
    "en": ("the ", "please", "thank", "hello", "i need"),
}


def detect_language(text: str | None) -> str | None:
    sample = f" {str(text or '').lower()} "
    if not sample.strip():
        return None
    scores = {code: sum(1 for marker in markers if marker in sample) for code, markers in _LANGUAGE_MARKERS.items()}
    best = max(scores, key=lambda key: scores[key])
    ranked = sorted(scores.values(), reverse=True)
    if scores[best] == 0 or (len(ranked) > 1 and ranked[0] == ranked[1]):
        return None
    return best


def detect_required_capabilities(text: str | None) -> dict[str, Any]:
    utterance = str(text or "").lower()
    for keywords, intent, capability in _INTENT_PATTERNS:
        if any(token in utterance for token in keywords):
            return {
                "intent": intent,
                "required_capabilities": [capability],
                "language": detect_language(text),
            }
    return {"intent": None, "required_capabilities": [], "language": detect_language(text)}


def capabilities_match(agent_capabilities: list[str] | None, required: list[str] | None) -> bool:
    have = {str(item).lower() for item in (agent_capabilities or [])}
    need = {str(item).lower() for item in (required or [])}
    if not need:
        return True
    return bool(have & need)


def validate_suggested_agent(
    *,
    suggested_agent_id: str | None,
    qualified_agent_ids: list[str],
) -> str | None:
    """Never accept an LLM suggestion unless the agent is actually qualified."""
    if not suggested_agent_id:
        return None
    if suggested_agent_id in qualified_agent_ids:
        return suggested_agent_id
    return None
