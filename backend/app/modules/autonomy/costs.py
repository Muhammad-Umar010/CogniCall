"""Cost intelligence. Distinguishes configured, estimated, and unavailable pricing."""

from __future__ import annotations

from typing import Any

# Documented list-price placeholders used only when pricing is not configured.
# Results are always labeled estimated, never actual, unless configured rates are provided.
LIST_ESTIMATES_USD = {
    "llm_per_1k_tokens": 0.005,
    "stt_per_minute": 0.0043,
    "tts_per_1k_chars": 0.015,
    "telephony_per_minute": 0.014,
    "tool_per_call": 0.0,
}

POSITIVE_OUTCOMES = frozenset(
    {"resolved", "completed", "booked", "qualified", "success", "appointment_booked"}
)


def estimate_call_cost(
    usage: dict[str, Any],
    *,
    configured_rates: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Return a cost record. Missing usage stays unavailable rather than invented."""
    rates = configured_rates or {}
    if rates:
        pricing_mode = "configured"
        source_rates = {**LIST_ESTIMATES_USD, **rates}
    else:
        pricing_mode = "estimated"
        source_rates = LIST_ESTIMATES_USD

    llm_tokens = usage.get("llm_tokens")
    stt_seconds = usage.get("stt_seconds")
    tts_chars = usage.get("tts_chars")
    telephony_seconds = usage.get("telephony_seconds") or usage.get("duration_seconds")
    tool_calls = usage.get("tool_calls")

    parts: dict[str, float] = {}
    unavailable: list[str] = []

    if isinstance(llm_tokens, (int, float)):
        parts["llm"] = (float(llm_tokens) / 1000.0) * float(source_rates["llm_per_1k_tokens"])
    else:
        unavailable.append("llm")
    if isinstance(stt_seconds, (int, float)):
        parts["stt"] = (float(stt_seconds) / 60.0) * float(source_rates["stt_per_minute"])
    else:
        unavailable.append("stt")
    if isinstance(tts_chars, (int, float)):
        parts["tts"] = (float(tts_chars) / 1000.0) * float(source_rates["tts_per_1k_chars"])
    else:
        unavailable.append("tts")
    if isinstance(telephony_seconds, (int, float)):
        parts["telephony"] = (float(telephony_seconds) / 60.0) * float(source_rates["telephony_per_minute"])
    else:
        unavailable.append("telephony")
    if isinstance(tool_calls, (int, float)):
        parts["tools"] = float(tool_calls) * float(source_rates["tool_per_call"])
    else:
        unavailable.append("tools")

    if not parts:
        return {
            "pricing_mode": "unavailable",
            "estimated_cost": None,
            "cost_per_minute": None,
            "parts": {},
            "unavailable": unavailable,
            "rates": source_rates if pricing_mode == "configured" else None,
            "note": "No measurable usage was stored for this call.",
        }

    total = round(sum(parts.values()), 6)
    duration = usage.get("duration_seconds")
    cost_per_minute = None
    if isinstance(duration, (int, float)) and duration > 0:
        cost_per_minute = round(total / (float(duration) / 60.0), 6)

    outcome = str(usage.get("outcome") or usage.get("disposition") or "")
    resolved = outcome.lower() in POSITIVE_OUTCOMES or usage.get("successful_resolution") is True
    return {
        "pricing_mode": pricing_mode,
        "estimated_cost": total,
        "cost_per_minute": cost_per_minute,
        "parts": {key: round(value, 6) for key, value in parts.items()},
        "unavailable": unavailable,
        "successful_resolution": resolved,
        "cost_per_resolution": total if resolved else None,
        "rates_are_list_estimates": pricing_mode == "estimated",
        "note": (
            "Costs use tenant-configured rates."
            if pricing_mode == "configured"
            else "Costs are list-price estimates, not invoiced amounts."
        ),
    }
