"""Handoff context compaction. Reuses conversation summaries; does not copy full transcripts."""

from __future__ import annotations

from typing import Any

from app.providers.protocols import LLMMessage


HANDOFF_SYSTEM_PREFIX = "Handoff context from previous specialist (do not ask the customer to repeat this):"


def compact_messages(messages: list[LLMMessage], *, keep: int = 6) -> str:
    turns = [item for item in messages if item.role in {"user", "assistant"} and item.content]
    snippets = []
    for item in turns[-keep:]:
        snippets.append(f"{item.role}: {item.content[:240]}")
    compacted = [item for item in messages if item.role == "system" and "compacted" in (item.content or "")]
    if compacted:
        snippets.insert(0, compacted[-1].content[:400])
    return " | ".join(snippets)


def build_handoff_prompt(context: dict[str, Any] | None, messages: list[LLMMessage] | None = None) -> str:
    payload = context or {}
    summary = payload.get("summary") or compact_messages(messages or [])
    intent = payload.get("current_intent") or payload.get("intent")
    unresolved = payload.get("unresolved_issue")
    actions = payload.get("previous_actions") or payload.get("completed_actions") or []
    tools = payload.get("tool_results") or []
    customer = payload.get("customer_identifier")
    lines = [HANDOFF_SYSTEM_PREFIX]
    if customer:
        lines.append(f"Customer identifier: {customer}.")
    if intent:
        lines.append(f"Current intent: {intent}.")
    if unresolved:
        lines.append(f"Unresolved issue: {unresolved}.")
    if summary:
        lines.append(f"Summary: {summary}")
    if actions:
        lines.append("Completed actions: " + ", ".join(str(item) for item in actions[:8]))
    if tools:
        ok = [item.get("tool_id") for item in tools if isinstance(item, dict) and item.get("status") in {"ok", "success"}]
        if ok:
            lines.append("Successful tools: " + ", ".join(str(item) for item in ok if item))
    lines.append("Continue the conversation without asking the customer to repeat information already captured.")
    return " ".join(lines)


def should_request_handoff(
    *,
    current_capabilities: list[str] | None,
    required_capabilities: list[str] | None,
) -> bool:
    if not required_capabilities:
        return False
    have = {str(item).lower() for item in (current_capabilities or [])}
    need = {str(item).lower() for item in required_capabilities}
    return bool(need) and not bool(have & need)
