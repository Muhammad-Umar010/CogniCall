"""Conversation orchestrator — RAG, tools, guardrails, and rolling memory."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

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
        async for event in self._agent.execute_turn_stream(
            user_message=user_message,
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
            yield event
