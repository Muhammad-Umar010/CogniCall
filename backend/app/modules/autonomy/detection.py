"""Recurring failure detection with configurable thresholds."""

from __future__ import annotations

from typing import Any

DEFAULT_THRESHOLDS: dict[str, float] = {
    "min_sample": 8,
    "unanswered_same_query": 5,
    "knowledge_fail_rate": 0.35,
    "tool_fail_rate": 0.40,
    "provider_fail_rate": 0.25,
    "negative_sentiment_rate": 0.40,
    "voicemail_rate": 0.40,
    "no_answer_rate": 0.35,
    "call_fail_rate": 0.25,
    "hallucination_rate": 0.15,
    "guardrail_rate": 0.05,
    "long_call_seconds": 480,
    "long_call_rate": 0.30,
    "degradation_score_delta": 12,
    "rollback_min_samples": 10,
}


def detect_failure_patterns(
    stats: dict[str, Any],
    *,
    thresholds: dict[str, float] | None = None,
) -> list[dict[str, Any]]:
    """Return recurring problems only. Isolated events below thresholds are ignored."""
    cfg = {**DEFAULT_THRESHOLDS, **(thresholds or {})}
    total = int(stats.get("total_calls") or 0)
    problems: list[dict[str, Any]] = []
    if total < int(cfg["min_sample"]):
        return problems

    def rate(key: str) -> float:
        return float(stats.get(key) or 0) / total

    checks = (
        ("high_voicemail_rate", "voicemail_calls", "voicemail_rate", "campaign"),
        ("high_no_answer_rate", "no_answer_calls", "no_answer_rate", "campaign"),
        ("high_call_failure_rate", "failed_calls", "call_fail_rate", "reliability"),
        ("high_negative_sentiment", "negative_sentiment_calls", "negative_sentiment_rate", "quality"),
        ("high_hallucination_rate", "hallucination_calls", "hallucination_rate", "quality"),
        ("high_guardrail_violations", "guardrail_calls", "guardrail_rate", "compliance"),
        ("long_low_value_calls", "long_calls", "long_call_rate", "efficiency"),
    )
    for problem_type, count_key, threshold_key, component in checks:
        observed = rate(count_key)
        if observed >= float(cfg[threshold_key]):
            problems.append(
                {
                    "problem_type": problem_type,
                    "component": component,
                    "observed": round(observed, 4),
                    "threshold": cfg[threshold_key],
                    "sample": total,
                    "count": int(stats.get(count_key) or 0),
                }
            )

    tool_attempts = int(stats.get("tool_attempts") or 0)
    if tool_attempts >= int(cfg["min_sample"]):
        tool_fail = 1.0 - (float(stats.get("tool_successes") or 0) / tool_attempts)
        if tool_fail >= float(cfg["tool_fail_rate"]):
            problems.append(
                {
                    "problem_type": "tool_failures",
                    "component": "tools",
                    "observed": round(tool_fail, 4),
                    "threshold": cfg["tool_fail_rate"],
                    "sample": tool_attempts,
                    "count": tool_attempts - int(stats.get("tool_successes") or 0),
                }
            )

    knowledge_attempts = int(stats.get("knowledge_attempts") or 0)
    if knowledge_attempts >= int(cfg["min_sample"]):
        k_fail = 1.0 - (float(stats.get("knowledge_hits") or 0) / knowledge_attempts)
        if k_fail >= float(cfg["knowledge_fail_rate"]):
            problems.append(
                {
                    "problem_type": "knowledge_failures",
                    "component": "knowledge",
                    "observed": round(k_fail, 4),
                    "threshold": cfg["knowledge_fail_rate"],
                    "sample": knowledge_attempts,
                    "count": knowledge_attempts - int(stats.get("knowledge_hits") or 0),
                }
            )

    unanswered = int(stats.get("unanswered_same_query_max") or 0)
    if unanswered >= int(cfg["unanswered_same_query"]):
        problems.append(
            {
                "problem_type": "repeated_unanswered_questions",
                "component": "knowledge",
                "observed": unanswered,
                "threshold": cfg["unanswered_same_query"],
                "sample": total,
                "count": unanswered,
                "pattern": stats.get("top_unanswered_query"),
            }
        )

    provider_fail = float(stats.get("provider_failure_rate") or 0)
    if provider_fail >= float(cfg["provider_fail_rate"]) and total >= int(cfg["min_sample"]):
        problems.append(
            {
                "problem_type": "provider_failures",
                "component": str(stats.get("failing_provider") or "provider"),
                "observed": round(provider_fail, 4),
                "threshold": cfg["provider_fail_rate"],
                "sample": total,
                "count": int(stats.get("provider_failures") or 0),
            }
        )
    return problems
