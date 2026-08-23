"""Structured, machine-readable AI agent capabilities."""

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

CAPABILITY_KNOWLEDGE_DOMAINS = {
    "sales": ("sales", "products", "pricing"),
    "support": ("support", "troubleshooting"),
    "billing": ("billing", "invoices", "payments", "subscriptions"),
    "appointment_booking": ("appointments", "scheduling"),
    "claims": ("claims", "insurance_claims", "insurance"),
    "retention": ("retention", "cancellations"),
    "lead_qualification": ("leads", "qualification"),
    "technical_support": ("technical", "troubleshooting"),
    "account_management": ("accounts", "account_management"),
}

CAPABILITY_TOOL_HINTS = {
    "sales": ("crm_lookup", "crm_create_contact", "appointment_book"),
    "support": ("crm_lookup", "create_support_request", "knowledge_search"),
    "billing": ("crm_lookup", "knowledge_search", "http_business_action"),
    "appointment_booking": ("appointment_lookup", "appointment_book"),
    "claims": ("knowledge_search", "create_support_request"),
    "retention": ("crm_lookup", "knowledge_search"),
    "lead_qualification": ("crm_lookup", "crm_create_contact"),
    "technical_support": ("knowledge_search", "create_support_request"),
    "account_management": ("crm_lookup", "crm_add_note"),
}

_INTENT_PATTERNS: tuple[tuple[tuple[str, ...], str, str, str], ...] = (
    (("invoice", "payment", "billing", "charge", "refund", "subscription"), "billing", "billing", "billing"),
    (("cancel", "cancellation", "churn", "retain", "retention"), "retention", "retention", "retention"),
    (("appointment", "schedule", "booking", "reschedule"), "appointment", "appointment_booking", "appointments"),
    (("claim", "insurance", "policy number"), "claims", "claims", "insurance_claims"),
    (("buy", "purchase", "pricing", "quote", "sales"), "sales", "sales", "sales"),
    (("qualify", "lead", "demo"), "lead_qualification", "lead_qualification", "leads"),
    (("technical", "outage", "error code", "not working"), "technical_support", "technical_support", "technical"),
    (("account", "password", "profile", "login"), "account_management", "account_management", "accounts"),
    (("help", "support", "issue", "problem", "ticket"), "support", "support", "support"),
)

_LANGUAGE_MARKERS = {
    "es": ("el ", "la ", "que ", "por favor", "gracias", "hola"),
    "fr": ("je ", "vous ", "s'il", "merci", "bonjour"),
    "de": ("ich ", "nicht", "bitte", "danke", "hallo"),
    "en": ("the ", "please", "thank", "hello", "i need"),
}

PRIORITY_PRESETS = {
    "emergency_support": 100,
    "existing_customer": 80,
    "sales_lead": 60,
    "general_inquiry": 40,
}


def normalize_capabilities(raw: Any) -> list[str]:
    values: list[str] = []
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, (list, tuple, set)):
        return []
    for item in raw:
        key = str(item or "").strip().lower().replace(" ", "_").replace("-", "_")
        if key in KNOWN_CAPABILITIES and key not in values:
            values.append(key)
    return values


def normalize_languages(raw: Any, fallback: str | None = None) -> list[str]:
    values: list[str] = []
    source = raw
    if isinstance(raw, str):
        source = [raw]
    if isinstance(source, (list, tuple, set)):
        for item in source:
            code = str(item or "").strip().lower().split("-")[0]
            if code and code not in values:
                values.append(code)
    if not values and fallback:
        values.append(str(fallback).strip().lower().split("-")[0])
    return values


def normalize_domains(raw: Any) -> list[str]:
    values: list[str] = []
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, (list, tuple, set)):
        return []
    for item in raw:
        key = str(item or "").strip().lower().replace(" ", "_")
        if key and key not in values:
            values.append(key)
    return values


def detect_language(text: str | None) -> str | None:
    """Heuristic language detection. Returns None when evidence is insufficient."""
    sample = f" {str(text or '').lower()} "
    if not sample.strip():
        return None
    scores: dict[str, int] = {}
    for code, markers in _LANGUAGE_MARKERS.items():
        scores[code] = sum(1 for marker in markers if marker in sample)
    best = max(scores, key=lambda key: scores[key])
    if scores[best] == 0:
        return None
    ranked = sorted(scores.values(), reverse=True)
    if len(ranked) > 1 and ranked[0] == ranked[1]:
        return None
    return best


def detect_intent(text: str | None, *, required_capabilities: list[str] | None = None) -> dict[str, Any]:
    """Map utterance to intent/capabilities/knowledge without chain-of-thought."""
    utterance = str(text or "").lower()
    capabilities = list(required_capabilities or [])
    intent = None
    domain = None
    for keywords, detected_intent, capability, knowledge in _INTENT_PATTERNS:
        if any(token in utterance for token in keywords):
            intent = detected_intent
            domain = knowledge
            if capability not in capabilities:
                capabilities.append(capability)
            break
    if not capabilities and utterance.strip():
        capabilities = ["support"]
        intent = intent or "support"
        domain = domain or "support"
    tools: list[str] = []
    for cap in capabilities:
        for tool_id in CAPABILITY_TOOL_HINTS.get(cap, ()):
            if tool_id not in tools:
                tools.append(tool_id)
    return {
        "intent": intent,
        "required_capabilities": normalize_capabilities(capabilities),
        "knowledge_domains": [domain] if domain else [],
        "required_tools": tools,
        "language": detect_language(text),
    }


def capability_profile(agent: Any) -> dict[str, Any]:
    capabilities = normalize_capabilities(getattr(agent, "capabilities", None))
    languages = normalize_languages(
        getattr(agent, "supported_languages", None),
        fallback=getattr(agent, "language", None),
    )
    domains = normalize_domains(getattr(agent, "knowledge_domains", None))
    if not domains:
        for cap in capabilities:
            domains.extend(item for item in CAPABILITY_KNOWLEDGE_DOMAINS.get(cap, ()) if item not in domains)
    return {
        "capabilities": capabilities,
        "languages": languages or ["en"],
        "knowledge_domains": domains,
        "max_concurrency": int(getattr(agent, "max_concurrency", 1) or 1),
        "availability": str(getattr(agent, "availability", "available") or "available"),
        "priority": int(getattr(agent, "routing_priority", 50) or 50),
        "is_active": bool(getattr(agent, "is_active", False)),
        "status": str(getattr(agent, "status", "") or ""),
    }
