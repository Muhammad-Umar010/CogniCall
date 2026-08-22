"""Explainable agent performance scoring from stored call metrics. Not CSAT."""

from __future__ import annotations

from typing import Any


def compute_performance_score(metrics: dict[str, Any]) -> dict[str, Any]:
    """Return a 0-100 operational score plus the weights/evidence used.

    This is not customer satisfaction. It only uses measured call/tool outcomes.
    """
    total = max(int(metrics.get("total_calls") or 0), 0)
    if total == 0:
        return {
            "score": 0.0,
            "label": "insufficient_data",
            "csat_claimed": False,
            "weights": {},
            "components": {},
            "metrics": metrics,
        }

    completion = float(metrics.get("completed_calls") or 0) / total
    resolved = float(metrics.get("resolved_calls") or 0) / total
    failed = float(metrics.get("failed_calls") or 0) / total
    tool_attempts = max(int(metrics.get("tool_attempts") or 0), 0)
    tool_success = (
        float(metrics.get("tool_successes") or 0) / tool_attempts if tool_attempts else 1.0
    )
    repetition = min(float(metrics.get("repetition_rate") or 0), 1.0)
    unsupported = min(float(metrics.get("unsupported_answer_rate") or 0), 1.0)
    latency_ms = float(metrics.get("avg_response_latency_ms") or 0)
    latency_score = 1.0 if latency_ms <= 0 else max(0.0, 1.0 - min(latency_ms / 8000.0, 1.0))

    weights = {
        "completion": 0.25,
        "resolution": 0.20,
        "tool_success": 0.15,
        "failed_calls": 0.15,
        "latency": 0.10,
        "repetition": 0.10,
        "unsupported": 0.05,
    }
    components = {
        "completion": round(completion, 4),
        "resolution": round(resolved, 4),
        "tool_success": round(tool_success, 4),
        "failed_calls": round(1.0 - failed, 4),
        "latency": round(latency_score, 4),
        "repetition": round(1.0 - repetition, 4),
        "unsupported": round(1.0 - unsupported, 4),
    }
    score = 100.0 * sum(components[key] * weights[key] for key in weights)
    return {
        "score": round(score, 2),
        "label": "operational_performance",
        "csat_claimed": False,
        "weights": weights,
        "components": components,
        "metrics": metrics,
    }
