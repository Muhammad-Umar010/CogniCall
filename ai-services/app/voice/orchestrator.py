"""Conversation orchestrator — RAG, tools, guardrails, memory, quality, and loop control."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

from app.reliability.facts import extract_facts
from app.reliability.loops import detect_loop, strategy_instruction
from app.reliability.quality import FALLBACK_RESPONSE, validate_response
from app.services.agent_service import AgentService
from app.services.conversation import ConversationStore


class ConversationOrchestrator:
    """Central turn loop for live voice. Reuses AgentService / ToolExecutor / RAG."""

    def __init__(
        self,
        *,
        agent_service: AgentService | None = None,
        conversation_store: ConversationStore | None = None,
    ) -> None:
        self._conversations = conversation_store or ConversationStore()
        self._agent = agent_service or AgentService(conversation_store=self._conversations)

    async def run_turn_stream(
        self,
        *,
        user_message: str,
        conversation_id: str,
        agent_id: str | None,
        call_id: str | None,
        tenant_id: str | None,
        enable_tools: bool,
        voice_id: str | None = None,
        authorized_tools: list[str] | None = None,
        knowledge_document_ids: list[str] | None = None,
        campaign_id: str | None = None,
        fallback_enabled: bool = False,
        max_tool_rounds: int = 5,
    ) -> AsyncGenerator[dict[str, Any], None]:
        await self._conversations.maybe_compact(conversation_id)
        messages = await self._conversations.get_messages(conversation_id)
        meta = await self._conversations.get_metadata(conversation_id)
        facts = extract_facts(messages, meta.facts)
        if facts != (meta.facts or {}):
            await self._conversations.update_facts(conversation_id, facts)
        loop = detect_loop(messages)
        extra = strategy_instruction(loop, facts)
        turn_message = user_message
        if extra:
            turn_message = f"{user_message}\n\n[Internal reliability note: {extra}]"
            yield {"type": "loop_detected", "kind": loop.kind, "strategy": loop.strategy}

        last_ai = next((item.content for item in reversed(messages) if item.role == "assistant"), None)
        collected = ""
        events: list[dict[str, Any]] = []
        async for event in self._agent.execute_turn_stream(
            user_message=turn_message,
            conversation_id=conversation_id,
            agent_id=agent_id,
            call_id=call_id,
            tenant_id=tenant_id,
            enable_tools=enable_tools,
            voice_id=voice_id,
            authorized_tools=authorized_tools,
            knowledge_document_ids=knowledge_document_ids,
            campaign_id=campaign_id,
            fallback_enabled=fallback_enabled,
            max_tool_rounds=max_tool_rounds,
        ):
            events.append(event)
            if event.get("type") == "text_delta":
                collected += event.get("delta") or ""
            if event.get("type") == "complete":
                collected = event.get("content") or collected
            yield event

        quality = validate_response(collected, user_message=user_message, last_ai_response=last_ai)
        if quality.valid:
            return
        yield {"type": "response_rejected", "reason": quality.reason}
        retry_prompt = (
            f"{user_message}\n\n[Internal quality note: previous draft was rejected "
            f"({quality.reason}). Answer the customer's request without repeating yourself.]"
        )
        retry_text = ""
        async for event in self._agent.execute_turn_stream(
            user_message=retry_prompt,
            conversation_id=conversation_id,
            agent_id=agent_id,
            call_id=call_id,
            tenant_id=tenant_id,
            enable_tools=False,
            voice_id=voice_id,
            authorized_tools=authorized_tools,
            knowledge_document_ids=knowledge_document_ids,
            campaign_id=campaign_id,
            fallback_enabled=fallback_enabled,
            max_tool_rounds=1,
        ):
            if event.get("type") == "text_delta":
                retry_text += event.get("delta") or ""
            if event.get("type") == "complete":
                retry_text = event.get("content") or retry_text
        retry_quality = validate_response(retry_text, user_message=user_message, last_ai_response=last_ai)
        safe = retry_text if retry_quality.valid else (quality.fallback or FALLBACK_RESPONSE)
        yield {"type": "complete", "content": safe, "quality_fallback": not retry_quality.valid}
