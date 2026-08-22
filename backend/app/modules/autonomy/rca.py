"""Root-cause hypotheses from recurring problems. Never claims certainty."""

from __future__ import annotations

from typing import Any


def hypothesize_root_cause(problem: dict[str, Any], context: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return an evidence-backed hypothesis. Confidence is capped below certainty."""
    context = context or {}
    problem_type = str(problem.get("problem_type") or "")
    evidence = {
        "problem": problem,
        "affected_calls": context.get("affected_calls") or problem.get("count"),
        "affected_campaigns": context.get("affected_campaigns") or [],
        "affected_agents": context.get("affected_agents") or [],
    }
    hypothesis = "Insufficient evidence for a specific root cause."
    confidence = 0.35

    if problem_type == "repeated_unanswered_questions":
        hypothesis = (
            "Incomplete or missing knowledge for a repeated customer question. "
            "This is a hypothesis based on unanswered retrievals, not a verified policy gap."
        )
        confidence = min(0.82, 0.45 + (float(problem.get("count") or 0) / 80))
        evidence["question_pattern"] = problem.get("pattern") or context.get("top_unanswered_query")
    elif problem_type == "knowledge_failures":
        hypothesis = "Knowledge retrieval is frequently empty or low-confidence for this tenant's traffic."
        confidence = 0.7
    elif problem_type == "tool_failures":
        hypothesis = "A business tool or integration is failing repeatedly and blocking resolution."
        confidence = 0.68
    elif problem_type == "provider_failures":
        hypothesis = "An STT, TTS, LLM, or telephony provider is degrading call completion."
        confidence = 0.72
        evidence["provider"] = problem.get("component")
    elif problem_type == "high_voicemail_rate":
        hypothesis = "Calling windows may not align with live-answer hours."
        confidence = 0.6
    elif problem_type == "high_no_answer_rate":
        hypothesis = "Retry timing or contact quality may be reducing live connections."
        confidence = 0.55
    elif problem_type == "high_call_failure_rate":
        hypothesis = "Technical failures (provider, concurrency, or telephony) are reducing completed calls."
        confidence = 0.62
    elif problem_type == "high_hallucination_rate":
        hypothesis = "Agent responses are asserting facts not supported by tools or knowledge."
        confidence = 0.66
    elif problem_type == "high_guardrail_violations":
        hypothesis = "Prompt or tool configuration is producing unsafe or policy-violating turns."
        confidence = 0.7
    elif problem_type == "high_negative_sentiment":
        hypothesis = "Conversation strategy or unresolved requests are frustrating customers."
        confidence = 0.5
    elif problem_type == "long_low_value_calls":
        hypothesis = "Responses may be too verbose or the agent is looping without closing."
        confidence = 0.58

    return {
        "hypothesis": hypothesis,
        "confidence": round(min(confidence, 0.85), 3),
        "certainty_claimed": False,
        "evidence": evidence,
    }
