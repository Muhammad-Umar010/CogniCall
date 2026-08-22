"""Campaign disposition catalog and mapping from intelligence / telephony."""

from __future__ import annotations

DEFAULT_DISPOSITIONS = (
    "SALE_COMPLETED",
    "APPOINTMENT_BOOKED",
    "BILLING_RESOLVED",
    "INFORMATION_PROVIDED",
    "CALLBACK_REQUESTED",
    "NOT_INTERESTED",
    "NO_ANSWER",
    "VOICEMAIL",
    "WRONG_NUMBER",
    "COMPLAINT",
    "FAILED",
    "BUSY",
    "OPTED_OUT",
    "TEMPORARY_FAILURE",
)

DEFAULT_RETRYABLE = ("NO_ANSWER", "BUSY", "TEMPORARY_FAILURE", "VOICEMAIL")
DEFAULT_NON_RETRYABLE = (
    "OPTED_OUT",
    "WRONG_NUMBER",
    "SALE_COMPLETED",
    "APPOINTMENT_BOOKED",
    "BILLING_RESOLVED",
    "INFORMATION_PROVIDED",
    "NOT_INTERESTED",
    "COMPLAINT",
    "COMPLETED",
)

SUCCESS_DISPOSITIONS = frozenset(
    {
        "SALE_COMPLETED",
        "APPOINTMENT_BOOKED",
        "BILLING_RESOLVED",
        "INFORMATION_PROVIDED",
    }
)

INTELLIGENCE_TO_DISPOSITION = {
    "resolved": "INFORMATION_PROVIDED",
    "appointment_booked": "APPOINTMENT_BOOKED",
    "information_provided": "INFORMATION_PROVIDED",
    "voicemail": "VOICEMAIL",
    "follow_up_required": "CALLBACK_REQUESTED",
    "transferred": "CALLBACK_REQUESTED",
    "cancelled": "NOT_INTERESTED",
    "unresolved": "FAILED",
    "unknown": "FAILED",
}

RESOLUTION_TO_DISPOSITION = {
    "autonomously_resolved": "INFORMATION_PROVIDED",
    "unresolved": "FAILED",
    "exceptional_fallback": "CALLBACK_REQUESTED",
    "customer_abandoned": "FAILED",
    "technical_failure": "TEMPORARY_FAILURE",
    "provider_failure": "TEMPORARY_FAILURE",
}

FAILURE_REASON_TO_DISPOSITION = {
    "no-answer": "NO_ANSWER",
    "no_answer": "NO_ANSWER",
    "busy": "BUSY",
    "failed": "TEMPORARY_FAILURE",
    "canceled": "FAILED",
    "cancelled": "FAILED",
}


def normalize_disposition(value: str | None) -> str:
    if not value:
        return "FAILED"
    return str(value).strip().upper().replace(" ", "_")


def allowed_dispositions(config: dict | None) -> set[str]:
    raw = (config or {}).get("dispositions") if isinstance(config, dict) else None
    if isinstance(raw, list) and raw:
        return {normalize_disposition(item) for item in raw}
    return set(DEFAULT_DISPOSITIONS)


def map_disposition(
    *,
    call_status: str | None,
    failure_reason: str | None,
    resolution_outcome: str | None,
    intelligence_outcome: str | None,
    configured: dict | None = None,
) -> str:
    allowed = allowed_dispositions(configured)
    candidates: list[str] = []
    if intelligence_outcome:
        mapped = INTELLIGENCE_TO_DISPOSITION.get(str(intelligence_outcome).lower())
        if mapped:
            candidates.append(mapped)
        candidates.append(normalize_disposition(intelligence_outcome))
    if resolution_outcome:
        mapped = RESOLUTION_TO_DISPOSITION.get(str(resolution_outcome).lower())
        if mapped:
            candidates.append(mapped)
    if failure_reason:
        key = str(failure_reason).lower().replace(" ", "_")
        mapped = FAILURE_REASON_TO_DISPOSITION.get(key)
        if mapped:
            candidates.append(mapped)
        if "no answer" in key or "no-answer" in key or key == "no-answer":
            candidates.insert(0, "NO_ANSWER")
        if "busy" in key:
            candidates.insert(0, "BUSY")
        if "voicemail" in key:
            candidates.insert(0, "VOICEMAIL")
    if call_status in {"failed", "busy"}:
        candidates.append("TEMPORARY_FAILURE")
    if call_status in {"no-answer", "no_answer"}:
        candidates.append("NO_ANSWER")
    if call_status == "voicemail":
        candidates.insert(0, "VOICEMAIL")
    if call_status == "disconnected":
        candidates.append("FAILED")

    for item in candidates:
        code = normalize_disposition(item)
        if code in allowed:
            return code
    fallback = "FAILED" if "FAILED" in allowed else next(iter(allowed), "FAILED")
    return fallback
