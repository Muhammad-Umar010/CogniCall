"""Configurable, versioned call-quality scoring. Never fabricates missing evidence."""

from __future__ import annotations

from typing import Any

ANALYSIS_VERSION = "quality-v1"

# Weights are centralized so historical rows keep analysis_version, not scattered constants.
QUALITY_WEIGHTS: dict[str, float] = {
    "resolution": 0.22,
    "accuracy": 0.18,
    "compliance": 0.16,
    "efficiency": 0.12,
    "sentiment": 0.12,
    "tool_correctness": 0.10,
    "knowledge_correctness": 0.10,
}

POSITIVE_OUTCOMES = frozenset(
    {"resolved", "completed", "booked", "qualified", "success", "appointment_booked"}
)
NEGATIVE_SENTIMENT = frozenset({"negative", "frustrated", "angry"})
POSITIVE_SENTIMENT = frozenset({"positive", "satisfied"})


def _clip(value: float | None) -> float | None:
    if value is None:
        return None
    return round(max(0.0, min(1.0, value)), 4)


def score_call_quality(evidence: dict[str, Any]) -> dict[str, Any]:
    """Deterministic quality record from measured evidence only.

    Missing signals are omitted from the weighted average rather than filled with
    fake success. quality_score is None when nothing measurable exists.
    """
    components: dict[str, float] = {}
    unavailable: list[str] = []

    status = str(evidence.get("call_status") or "")
    disposition = str(evidence.get("disposition") or "")
    outcome = str(evidence.get("intelligence_outcome") or evidence.get("resolution_outcome") or "")
    duration = evidence.get("duration_seconds")
    turns = int(evidence.get("conversation_turns") or 0)
    repeated = int(evidence.get("repeated_agent_turns") or 0)
    tool_attempts = int(evidence.get("tool_attempts") or 0)
    tool_successes = int(evidence.get("tool_successes") or 0)
    knowledge_attempts = int(evidence.get("knowledge_attempts") or 0)
    knowledge_hits = int(evidence.get("knowledge_hits") or 0)
    guardrail_violation = bool(evidence.get("guardrail_violation"))
    hallucination = bool(evidence.get("hallucination_detected"))
    customer_sentiment = evidence.get("customer_sentiment")
    agent_sentiment = evidence.get("agent_sentiment")
    sentiment_numeric = evidence.get("sentiment_score")

    if status or disposition or outcome:
        resolved = 0.0
        if outcome.lower() in POSITIVE_OUTCOMES or disposition.upper() in {
            "COMPLETED",
            "RESOLVED",
            "BOOKED",
            "QUALIFIED",
        }:
            resolved = 1.0
        elif status == "completed":
            resolved = 0.7
        elif status in {"voicemail", "no_answer"}:
            resolved = 0.15
        elif status == "failed":
            resolved = 0.0
        else:
            resolved = 0.3
        components["resolution"] = resolved
    else:
        unavailable.append("resolution")

    accuracy = 1.0
    if hallucination:
        accuracy -= 0.6
    if evidence.get("unsupported_answer"):
        accuracy -= 0.3
    if evidence.get("quality_rejected"):
        accuracy -= 0.2
    if "hallucination_detected" in evidence or "unsupported_answer" in evidence or outcome:
        components["accuracy"] = max(0.0, accuracy)
    else:
        unavailable.append("accuracy")

    compliance = 1.0 if not guardrail_violation else 0.0
    if "guardrail_violation" in evidence or evidence.get("events_available"):
        components["compliance"] = compliance
    else:
        unavailable.append("compliance")

    if duration is not None or turns:
        efficiency = 1.0
        if isinstance(duration, (int, float)) and duration > 480:
            efficiency -= min(0.5, (float(duration) - 480) / 1200)
        if turns >= 4 and repeated:
            efficiency -= min(0.4, repeated / max(turns, 1))
        components["efficiency"] = max(0.0, efficiency)
    else:
        unavailable.append("efficiency")

    if customer_sentiment or isinstance(sentiment_numeric, (int, float)):
        if isinstance(sentiment_numeric, (int, float)):
            # intelligence sentiment_score is typically -1..1
            mapped = (float(sentiment_numeric) + 1.0) / 2.0
        elif str(customer_sentiment).lower() in POSITIVE_SENTIMENT:
            mapped = 0.85
        elif str(customer_sentiment).lower() in NEGATIVE_SENTIMENT:
            mapped = 0.25
        else:
            mapped = 0.5
        components["sentiment"] = mapped
    else:
        unavailable.append("sentiment")

    if tool_attempts > 0:
        components["tool_correctness"] = tool_successes / tool_attempts
    else:
        unavailable.append("tool_correctness")

    if knowledge_attempts > 0:
        components["knowledge_correctness"] = knowledge_hits / knowledge_attempts
    else:
        unavailable.append("knowledge_correctness")

    usable_weight = sum(QUALITY_WEIGHTS[key] for key in components)
    quality_score = None
    if usable_weight > 0:
        raw = sum(components[key] * QUALITY_WEIGHTS[key] for key in components) / usable_weight
        quality_score = round(100.0 * raw, 2)

    failure_category = None
    if status == "failed":
        failure_category = evidence.get("failure_reason") or "failed"
    elif status == "voicemail":
        failure_category = "voicemail"
    elif status == "no_answer":
        failure_category = "no_answer"
    elif hallucination:
        failure_category = "hallucination"
    elif guardrail_violation:
        failure_category = "guardrail_violation"
    elif evidence.get("unsupported_answer"):
        failure_category = "unsupported_answer"

    return {
        "analysis_version": ANALYSIS_VERSION,
        "weights": QUALITY_WEIGHTS,
        "quality_score": quality_score,
        "resolution_score": _clip(components.get("resolution")),
        "accuracy_score": _clip(components.get("accuracy")),
        "compliance_score": _clip(components.get("compliance")),
        "efficiency_score": _clip(components.get("efficiency")),
        "sentiment_score": _clip(components.get("sentiment")),
        "tool_accuracy": _clip(components.get("tool_correctness")),
        "knowledge_accuracy": _clip(components.get("knowledge_correctness")),
        "customer_sentiment": customer_sentiment,
        "agent_sentiment": agent_sentiment,
        "hallucination_detected": hallucination,
        "guardrail_violation": guardrail_violation,
        "failure_category": failure_category,
        "components": {key: round(value, 4) for key, value in components.items()},
        "unavailable": unavailable,
        "csat_claimed": False,
    }
