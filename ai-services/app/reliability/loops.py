"""Conversation loop / repetition detection. Never auto-escalates to a human."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.providers.protocols import LLMMessage


@dataclass
class LoopResult:
    detected: bool
    kind: str | None = None
    strategy: str | None = None


def _normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", " ", text.lower())
    # keep spaces


def detect_loop(messages: list[LLMMessage], *, last_tool_names: list[str] | None = None) -> LoopResult:
    users = [item.content for item in messages if item.role == "user" and item.content]
    agents = [item.content for item in messages if item.role == "assistant" and item.content]
    if len(agents) >= 3:
        recent = [_normalize(text)[:180] for text in agents[-3:]]
        if len(set(recent)) == 1:
            return LoopResult(True, "repeated_agent_response", "use_facts_or_conclude")
    if len(users) >= 3:
        recent_u = [_normalize(text)[:180] for text in users[-3:]]
        if len(set(recent_u)) == 1:
            return LoopResult(True, "repeated_intent", "change_question")
        if any("already" in text and "gave" in text for text in recent_u[-2:]):
            if agents and "provide" in _normalize(agents[-1]) and "number" in _normalize(agents[-1]):
                return LoopResult(True, "repeated_question", "use_available_context")
    tools = last_tool_names or []
    if len(tools) >= 3 and len(set(tools[-3:])) == 1:
        return LoopResult(True, "repeated_tool", "alternate_route")
    return LoopResult(False)


def strategy_instruction(result: LoopResult, facts: dict[str, str] | None = None) -> str:
    if not result.detected:
        return ""
    fact_line = ""
    if facts:
        known = ", ".join(f"{key}={value}" for key, value in facts.items() if value)
        if known:
            fact_line = f" Known facts from this call: {known}."
    if result.kind == "use_available_context" or result.strategy == "use_available_context":
        return (
            "The customer already provided requested details. Do not ask for the same information again."
            + fact_line
            + " Use the stored facts or try a different lookup. If you still cannot progress, safely conclude."
        )
    if result.kind == "repeated_tool":
        return "The same tool failed repeatedly. Try a different authorized tool or knowledge search, then conclude if blocked."
    return (
        "A conversation loop was detected. Change strategy: use stored facts, ask a different clarification, "
        "or safely conclude. Do not escalate to a human automatically."
        + fact_line
    )
