"""Controlled optimization recommendations from real campaign/agent metrics."""

from __future__ import annotations

from typing import Any


SAFE_AUTO_ACTIONS = {"adjust_concurrency"}


def build_recommendations(
    *,
    campaign_id: str | None,
    agent_id: str | None,
    stats: dict[str, Any],
    current_concurrency: int | None = None,
    max_concurrency_cap: int = 50,
) -> list[dict[str, Any]]:
    """Return recommendation dicts. Never mutates production state."""
    recommendations: list[dict[str, Any]] = []
    total = int(stats.get("total_calls") or 0)
    if total < 5:
        return recommendations

    voicemail = int(stats.get("voicemail_calls") or 0)
    no_answer = int(stats.get("no_answer_calls") or stats.get("no_answer") or 0)
    failed = int(stats.get("failed_calls") or 0)
    completed = int(stats.get("completed_calls") or 0)
    tool_attempts = int(stats.get("tool_attempts") or 0)
    tool_successes = int(stats.get("tool_successes") or 0)
    avg_duration = float(stats.get("avg_duration_seconds") or 0)
    dispositions = stats.get("dispositions") if isinstance(stats.get("dispositions"), dict) else {}

    voicemail_count = voicemail or int(dispositions.get("VOICEMAIL") or 0)
    voicemail_rate = voicemail_count / total
    no_answer_rate = no_answer / total
    fail_rate = failed / total
    completion_rate = completed / total
    tool_fail_rate = (
        1.0 - (tool_successes / tool_attempts) if tool_attempts >= 5 else 0.0
    )

    if voicemail_rate >= 0.4:
        recommendations.append(
            {
                "category": "campaign_calling_window",
                "recommendation": "High voicemail rate. Adjust calling windows toward hours with more live answers.",
                "evidence": {"voicemail_rate": round(voicemail_rate, 4), "total_calls": total},
                "proposed_change": {"action": "review_calling_window"},
                "expected_impact": "Fewer voicemail dispositions if windows match live-answer hours.",
                "confidence": min(0.9, 0.5 + voicemail_rate / 2),
                "campaign_id": campaign_id,
                "agent_id": agent_id,
                "safe_auto": False,
            }
        )
    if no_answer_rate >= 0.35:
        recommendations.append(
            {
                "category": "campaign_retry_timing",
                "recommendation": "High no-answer rate. Increase retry spacing within campaign safety limits.",
                "evidence": {"no_answer_rate": round(no_answer_rate, 4), "total_calls": total},
                "proposed_change": {"action": "increase_retry_delay", "factor": 1.5},
                "expected_impact": "More contacts reached on later attempts.",
                "confidence": 0.55,
                "campaign_id": campaign_id,
                "agent_id": agent_id,
                "safe_auto": False,
            }
        )
    if fail_rate >= 0.25:
        recommendations.append(
            {
                "category": "provider_reliability",
                "recommendation": "Elevated failed-call rate. Review provider health and retry policy.",
                "evidence": {"fail_rate": round(fail_rate, 4), "failed_calls": failed},
                "proposed_change": {"action": "review_provider"},
                "expected_impact": "Fewer technical failures if a healthier provider is selected.",
                "confidence": 0.6,
                "campaign_id": campaign_id,
                "agent_id": agent_id,
                "safe_auto": False,
            }
        )
    if tool_fail_rate >= 0.4:
        recommendations.append(
            {
                "category": "tool_reliability",
                "recommendation": "Tool failure rate is high. Reduce timeout or disable a repeatedly failing tool.",
                "evidence": {
                    "tool_fail_rate": round(tool_fail_rate, 4),
                    "tool_attempts": tool_attempts,
                    "tool_successes": tool_successes,
                },
                "proposed_change": {"action": "reduce_tool_timeout"},
                "expected_impact": "Faster failure detection and fewer hung turns.",
                "confidence": 0.7,
                "campaign_id": campaign_id,
                "agent_id": agent_id,
                "safe_auto": False,
            }
        )
    if completion_rate < 0.4 and total >= 10:
        recommendations.append(
            {
                "category": "agent_configuration",
                "recommendation": "Low completion rate. Review prompt instructions and knowledge coverage.",
                "evidence": {"completion_rate": round(completion_rate, 4), "total_calls": total},
                "proposed_change": {"action": "review_agent_prompt"},
                "expected_impact": "Higher autonomous completion if missing knowledge/prompts are fixed.",
                "confidence": 0.5,
                "campaign_id": campaign_id,
                "agent_id": agent_id,
                "safe_auto": False,
            }
        )
    if avg_duration > 480:
        recommendations.append(
            {
                "category": "call_duration",
                "recommendation": "Average call duration is unusually long. Tighten closing behavior and max duration.",
                "evidence": {"avg_duration_seconds": avg_duration},
                "proposed_change": {"action": "reduce_max_call_seconds"},
                "expected_impact": "Shorter calls with earlier safe wrap-up.",
                "confidence": 0.45,
                "campaign_id": campaign_id,
                "agent_id": agent_id,
                "safe_auto": False,
            }
        )
    if (
        current_concurrency is not None
        and fail_rate >= 0.3
        and current_concurrency > 1
        and current_concurrency <= max_concurrency_cap
    ):
        recommendations.append(
            {
                "category": "campaign_concurrency",
                "recommendation": "Failure rate is high at current concurrency. Reduce concurrency by 1.",
                "evidence": {
                    "fail_rate": round(fail_rate, 4),
                    "max_concurrent_calls": current_concurrency,
                },
                "proposed_change": {
                    "action": "adjust_concurrency",
                    "delta": -1,
                    "min": 1,
                    "max": max_concurrency_cap,
                },
                "expected_impact": "Lower simultaneous load on providers and tools.",
                "confidence": 0.65,
                "campaign_id": campaign_id,
                "agent_id": agent_id,
                "safe_auto": True,
            }
        )
    return recommendations


def apply_safe_change(campaign_concurrency: int, proposed: dict[str, Any], cap: int) -> int | None:
    """Apply a bounded concurrency change. Returns new value or None if not safe."""
    if proposed.get("action") not in SAFE_AUTO_ACTIONS:
        return None
    delta = int(proposed.get("delta") or 0)
    minimum = int(proposed.get("min") or 1)
    maximum = min(int(proposed.get("max") or cap), cap)
    next_value = max(minimum, min(maximum, campaign_concurrency + delta))
    if next_value == campaign_concurrency:
        return None
    return next_value
