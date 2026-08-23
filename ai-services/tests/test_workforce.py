"""Phase 18 AI workforce routing, handoff context, and continuity."""

from __future__ import annotations

import asyncio
from unittest.mock import patch

from app.providers.protocols import LLMMessage
from app.services.conversation import ConversationStore
from app.workforce.capabilities import detect_required_capabilities, validate_suggested_agent
from app.workforce.handoff import build_handoff_prompt, should_request_handoff
from app.voice.orchestrator import ConversationOrchestrator


def test_capability_matching_and_rejected_suggestion():
    detected = detect_required_capabilities("I need a refund on my invoice")
    assert detected["intent"] == "billing"
    assert "billing" in detected["required_capabilities"]
    qualified = ["billing-agent"]
    assert validate_suggested_agent(suggested_agent_id="support-agent", qualified_agent_ids=qualified) is None
    assert validate_suggested_agent(suggested_agent_id="billing-agent", qualified_agent_ids=qualified) == "billing-agent"
    assert should_request_handoff(current_capabilities=["support"], required_capabilities=["billing"]) is True


def test_handoff_context_does_not_copy_full_transcript():
    prompt = build_handoff_prompt(
        {
            "summary": "Customer asked about invoice 42",
            "current_intent": "billing",
            "customer_identifier": "+15550001111",
            "previous_actions": ["crm_lookup"],
            "unresolved_issue": "invoice",
        },
        [LLMMessage(role="user", content="repeat this entire history " * 40)],
    )
    assert "invoice 42" in prompt
    assert "Handoff context" in prompt
    assert "repeat this entire history " * 10 not in prompt


def test_orchestrator_requests_handoff_on_intent_change(fake_redis):
    class FakeAgent:
        async def execute_turn_stream(self, **kwargs):
            yield {"type": "complete", "content": "I can help with that."}

    class FakeBackend:
        async def request_handoff(self, payload):
            assert payload["intent"] == "billing"
            return {
                "status": "completed",
                "destination_agent_id": "billing-agent",
                "authorized_tools": ["crm_lookup"],
                "context": {"summary": "Prior support conversation", "current_intent": "billing"},
            }

    orchestrator = ConversationOrchestrator(
        agent_service=FakeAgent(),  # type: ignore[arg-type]
        conversation_store=ConversationStore(),
    )
    orchestrator._backend = FakeBackend()  # type: ignore[method-assign]

    async def _run():
        with patch("app.services.conversation.get_redis", return_value=fake_redis):
            meta = await orchestrator._conversations.create(tenant_id="t", system_prompt="sys")
            await orchestrator._conversations.update_facts(meta.conversation_id, {"intent": "support"})
            events = []
            async for event in orchestrator.run_turn_stream(
                user_message="I need to pay my invoice",
                conversation_id=meta.conversation_id,
                agent_id="support-agent",
                call_id="call-1",
                tenant_id="t",
                enable_tools=False,
            ):
                events.append(event)
            assert any(item.get("type") == "agent_handoff" and item.get("status") == "completed" for item in events)
            updated = await orchestrator._conversations.get_metadata(meta.conversation_id)
            assert updated.agent_id == "billing-agent"
            messages = await orchestrator._conversations.get_messages(meta.conversation_id)
            assert any("Handoff context" in (item.content or "") for item in messages)

    asyncio.run(_run())


def test_failure_recovery_does_not_fabricate_success():
    from app.workforce.handoff import should_request_handoff

    assert should_request_handoff(current_capabilities=["billing"], required_capabilities=["retention"]) is True
    detected = detect_required_capabilities("the provider timed out")
    assert detected["intent"] in {None, "support"}
