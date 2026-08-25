"""Conversation orchestrator — RAG, tools, guardrails, memory, quality, and loop control."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

from app.clients.backend import BackendClient
from app.reliability.facts import extract_facts
from app.reliability.loops import detect_loop, strategy_instruction
from app.reliability.quality import FALLBACK_RESPONSE, validate_response
from app.services.agent_service import AgentService
from app.services.conversation import ConversationStore
from app.workforce.capabilities import detect_required_capabilities
from app.workforce.handoff import build_handoff_prompt
from app.execution.planner import compact_workflow_context, customer_safe_progress, should_create_workflow
from app.customers.planner import compact_customer_context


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
        self._backend = BackendClient()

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
        restricted_topics: list[str] | None = None,
        guardrails: dict | None = None,
    ) -> AsyncGenerator[dict[str, Any], None]:
        await self._conversations.maybe_compact(conversation_id)
        messages = await self._conversations.get_messages(conversation_id)
        meta = await self._conversations.get_metadata(conversation_id)
        detected = detect_required_capabilities(user_message)
        current_intent = meta.current_intent or (meta.facts or {}).get("intent")
        intent_changed = bool(
            current_intent and detected.get("intent") and detected["intent"] != current_intent
        )
        if intent_changed and tenant_id and call_id:
            try:
                handoff = await self._backend.request_handoff(
                    {
                        "tenant_id": tenant_id,
                        "call_id": call_id,
                        "utterance": user_message,
                        "intent": detected.get("intent"),
                        "required_capabilities": detected.get("required_capabilities"),
                    }
                )
                if handoff.get("status") == "completed" and handoff.get("destination_agent_id"):
                    prompt = build_handoff_prompt(handoff.get("context"), messages)
                    await self._conversations.apply_handoff(
                        conversation_id,
                        agent_id=str(handoff["destination_agent_id"]),
                        authorized_tools=handoff.get("authorized_tools"),
                        prompt=prompt,
                        intent=detected.get("intent"),
                    )
                    agent_id = str(handoff["destination_agent_id"])
                    authorized_tools = handoff.get("authorized_tools") or authorized_tools
                    yield {
                        "type": "agent_handoff",
                        "destination_agent_id": agent_id,
                        "intent": detected.get("intent"),
                        "status": "completed",
                    }
                    messages = await self._conversations.get_messages(conversation_id)
                    meta = await self._conversations.get_metadata(conversation_id)
            except Exception:
                yield {"type": "agent_handoff", "status": "failed", "reason": "handoff_request_failed"}
        if tenant_id and call_id and hasattr(self._backend, "get_customer_context") and not (meta.facts or {}).get("customer_id"):
            try:
                context = await self._backend.get_customer_context(tenant_id=tenant_id, call_id=call_id)
                facts = {**(meta.facts or {})}
                customer = (context or {}).get("customer") or {}
                if customer.get("id"):
                    facts["customer_id"] = str(customer["id"])
                await self._conversations.update_facts(conversation_id, facts)
                prompt = compact_customer_context(context or {})
                if prompt:
                    await self._conversations.apply_handoff(
                        conversation_id,
                        agent_id=agent_id or meta.agent_id,
                        authorized_tools=authorized_tools,
                        prompt=prompt,
                        intent=detected.get("intent"),
                    )
                    messages = await self._conversations.get_messages(conversation_id)
                    meta = await self._conversations.get_metadata(conversation_id)
                yield {"type": "customer_context", "customer_id": facts.get("customer_id")}
            except Exception:
                yield {"type": "customer_context", "status": "unavailable"}
        if should_create_workflow(user_message) and tenant_id and not (meta.facts or {}).get("workflow_id"):
            try:
                workflow = await self._backend.create_workflow(
                    {
                        "tenant_id": tenant_id,
                        "call_id": call_id,
                        "agent_id": agent_id,
                        "campaign_id": campaign_id,
                        "customer_request": user_message,
                        "channel": "voice",
                        "authorized_tools": authorized_tools,
                        "execute": True,
                        "continue_after_call": True,
                    }
                )
                facts = {**(meta.facts or {})}
                if workflow.get("id"):
                    facts["workflow_id"] = str(workflow["id"])
                if detected.get("intent"):
                    facts["intent"] = str(detected["intent"])
                await self._conversations.update_facts(conversation_id, facts)
                prompt = compact_workflow_context(workflow)
                await self._conversations.apply_handoff(
                    conversation_id,
                    agent_id=agent_id or meta.agent_id,
                    authorized_tools=authorized_tools,
                    prompt=prompt,
                    intent=detected.get("intent"),
                )
                messages = await self._conversations.get_messages(conversation_id)
                for message in customer_safe_progress(workflow):
                    yield {"type": "workflow_progress", "message": message, "status": workflow.get("status")}
                yield {
                    "type": "workflow",
                    "workflow_id": workflow.get("id"),
                    "status": workflow.get("status"),
                    "verified_only": True,
                }
            except Exception:
                yield {"type": "workflow", "status": "failed", "reason": "workflow_request_failed"}
        facts = extract_facts(messages, meta.facts)
        if detected.get("intent"):
            facts = dict(facts or {})
            facts["intent"] = str(detected["intent"])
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
            restricted_topics=restricted_topics,
            guardrails=guardrails,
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
            restricted_topics=restricted_topics,
            guardrails=guardrails,
        ):
            if event.get("type") == "text_delta":
                retry_text += event.get("delta") or ""
            if event.get("type") == "complete":
                retry_text = event.get("content") or retry_text
        retry_quality = validate_response(retry_text, user_message=user_message, last_ai_response=last_ai)
        safe = retry_text if retry_quality.valid else (quality.fallback or FALLBACK_RESPONSE)
        yield {"type": "complete", "content": safe, "quality_fallback": not retry_quality.valid}
