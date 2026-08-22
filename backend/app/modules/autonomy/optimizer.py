"""Agent-level optimization proposals from quality and failure evidence."""

from __future__ import annotations

from typing import Any

from app.modules.autonomy.safety import classify_change
from app.modules.reliability.optimizer import build_recommendations as build_campaign_recommendations


def build_agent_recommendations(
    *,
    agent_id: str | None,
    campaign_id: str | None,
    stats: dict[str, Any],
    current_config: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Recommend bounded agent/campaign changes. Does not mutate live config."""
    recs: list[dict[str, Any]] = []
    recs.extend(
        build_campaign_recommendations(
            campaign_id=campaign_id,
            agent_id=agent_id,
            stats=stats,
            current_concurrency=stats.get("max_concurrent_calls"),
        )
    )
    total = int(stats.get("total_calls") or 0)
    if total < 8:
        return [_annotate(item, current_config) for item in recs]

    avg_duration = float(stats.get("avg_duration_seconds") or 0)
    repetition = float(stats.get("repetition_rate") or 0)
    quality = stats.get("avg_quality")
    negative = float(stats.get("negative_sentiment_calls") or 0) / total
    cost = float(stats.get("avg_cost") or 0)
    comparable_duration = float(stats.get("comparable_avg_duration") or 0)

    operating = current_config or {}
    if avg_duration > 420 and repetition >= 0.15:
        recs.append(
            {
                "category": "response_verbosity",
                "recommendation": "Calls are long with repeated agent phrasing. Reduce response verbosity.",
                "evidence": {"avg_duration_seconds": avg_duration, "repetition_rate": repetition, "total_calls": total},
                "proposed_change": {"action": "adjust_verbosity", "value": "concise"},
                "expected_impact": "Shorter turns and lower TTS/LLM cost without changing policy.",
                "confidence": 0.62,
                "campaign_id": campaign_id,
                "agent_id": agent_id,
                "current_configuration": {"response_behavior": operating.get("response_behavior")},
            }
        )
    if comparable_duration and avg_duration > comparable_duration * 1.25 and (
        quality is None or float(quality) >= 60
    ):
        reduction = round((avg_duration - comparable_duration) / avg_duration, 3)
        recs.append(
            {
                "category": "cost_efficiency",
                "recommendation": "Duration is higher than comparable campaigns while quality is not improving.",
                "evidence": {
                    "avg_duration_seconds": avg_duration,
                    "comparable_avg_duration": comparable_duration,
                    "avg_quality": quality,
                },
                "proposed_change": {"action": "adjust_verbosity", "value": "concise"},
                "expected_impact": f"Estimated duration reduction near {int(reduction * 100)}% if verbosity is the driver.",
                "confidence": 0.5,
                "campaign_id": campaign_id,
                "agent_id": agent_id,
                "current_configuration": {"response_behavior": operating.get("response_behavior")},
            }
        )
    silence = operating.get("silence_timeout_seconds")
    if negative >= 0.35 and (silence is None or int(silence) > 6):
        recs.append(
            {
                "category": "silence_timeout",
                "recommendation": "Negative sentiment with long silence timeout. Tighten listening pause within safe bounds.",
                "evidence": {"negative_sentiment_rate": round(negative, 4), "silence_timeout_seconds": silence},
                "proposed_change": {"action": "adjust_silence_timeout", "seconds": 5},
                "expected_impact": "Faster turn-taking when customers pause briefly.",
                "confidence": 0.48,
                "campaign_id": campaign_id,
                "agent_id": agent_id,
                "current_configuration": {"silence_timeout_seconds": silence},
            }
        )
    if cost and avg_duration > 360:
        recs.append(
            {
                "category": "cost_optimization",
                "recommendation": "Estimated cost is elevated because calls run long. Consider concise style before changing providers.",
                "evidence": {"avg_cost": cost, "avg_duration_seconds": avg_duration, "avg_quality": quality},
                "proposed_change": {"action": "adjust_verbosity", "value": "concise"},
                "expected_impact": "Lower estimated LLM/TTS spend if quality remains stable.",
                "confidence": 0.46,
                "campaign_id": campaign_id,
                "agent_id": agent_id,
            }
        )
    return [_annotate(item, current_config) for item in recs]


def _annotate(item: dict[str, Any], current_config: dict[str, Any] | None) -> dict[str, Any]:
    safety = classify_change(item.get("proposed_change"))
    item["safety_class"] = safety["safety_class"]
    item["safety_result"] = safety
    item["safe_auto"] = bool(safety.get("automatic_allowed"))
    if current_config and "current_configuration" not in item:
        item["current_configuration"] = {
            key: current_config.get(key)
            for key in ("response_behavior", "silence_timeout_seconds", "max_call_duration_seconds", "greeting")
            if key in (current_config or {})
        }
    return item
