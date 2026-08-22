"""Deterministic optimization proposals from measured conversation evidence."""

from __future__ import annotations

from typing import Any

from app.autonomy.safety import classify_change


def generate_proposals(evidence: dict[str, Any]) -> list[dict[str, Any]]:
    """Generate recommendations from stats. Does not invent missing metrics."""
    proposals: list[dict[str, Any]] = []
    turns = int(evidence.get("turns") or 0)
    repeated = int(evidence.get("repeated_agent_turns") or 0)
    duration = evidence.get("duration_seconds")
    unanswered = int(evidence.get("unanswered_questions") or 0)
    if turns >= 6 and repeated >= 2:
        proposals.append(
            {
                "action": "adjust_verbosity",
                "value": "concise",
                "reason": "Repeated agent phrasing with a long conversation.",
                "evidence": {"turns": turns, "repeated_agent_turns": repeated},
            }
        )
    if isinstance(duration, (int, float)) and duration > 480:
        proposals.append(
            {
                "action": "adjust_max_call_seconds",
                "seconds": 420,
                "reason": "Call duration exceeded efficiency threshold.",
                "evidence": {"duration_seconds": duration},
            }
        )
    if unanswered >= 2:
        proposals.append(
            {
                "action": "update_knowledge",
                "reason": "Customer asked questions that were not answered from knowledge.",
                "evidence": {"unanswered_questions": unanswered},
            }
        )
    annotated = []
    for item in proposals:
        safety = classify_change(item)
        annotated.append({**item, "safety": safety})
    return annotated
