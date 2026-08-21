"""Campaign conversation guardrails — no unauthorized tools, no fabricated company facts."""

from __future__ import annotations


def restricted_topic_hit(text: str, topics: list[str] | None) -> str | None:
    if not text or not topics:
        return None
    lowered = text.lower()
    for topic in topics:
        token = str(topic).strip().lower()
        if token and token in lowered:
            return str(topic)
    return None


def safe_fallback_message(reason: str) -> str:
    return (
        "I cannot help with that request. It is outside this agent's authorized scope. "
        f"Reason: {reason}. I will not guess, invent company information, or take an unauthorized action."
    )
