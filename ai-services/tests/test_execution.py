"""Phase 19 AI execution planning, verification messaging, and conversation hook."""

from unittest.mock import patch

from app.execution.planner import compact_workflow_context, customer_safe_progress, should_create_workflow, validate_suggested_tools
from app.voice.orchestrator import ConversationOrchestrator
from app.services.conversation import ConversationStore


def test_plan_preview_rejects_unknown_tools():
    assert should_create_workflow("Change my appointment to Wednesday and update my account.")
    validated = validate_suggested_tools(
        [
            {"tool_id": "invented_refund_rail", "step_type": "tool"},
            {"tool_id": "appointment_book", "step_type": "tool"},
        ]
    )
    assert [item["tool_id"] for item in validated] == ["appointment_book"]


def test_context_does_not_claim_unverified_success():
    workflow = {
        "status": "failed",
        "workflow_type": "appointment_reschedule",
        "steps": [
            {"tool_id": "appointment_book", "status": "failed", "error_information": "configuration_required"},
        ],
    }
    prompt = compact_workflow_context(workflow)
    assert "do not claim success" in prompt
    messages = customer_safe_progress(workflow)
    assert any("cannot complete" in item.lower() for item in messages)
    assert not any("successfully moved" in item.lower() for item in messages)


def test_verified_outcomes_are_spoken():
    messages = customer_safe_progress(
        {
            "status": "completed",
            "steps": [
                {"tool_id": "appointment_book", "status": "verified", "verification_status": "verified"},
                {"tool_id": "crm_add_note", "status": "verified", "verification_status": "verified"},
            ],
        }
    )
    assert "Your appointment has been successfully moved." in messages
    assert "I've also updated your account." in messages


def test_orchestrator_starts_workflow_on_business_request(fake_redis):
    class FakeAgent:
        async def execute_turn_stream(self, **kwargs):
            yield {"type": "complete", "content": "Let me check that for you."}

    class FakeBackend:
        async def create_workflow(self, payload):
            assert "appointment" in payload["customer_request"].lower()
            return {
                "id": "wf-1",
                "status": "waiting",
                "workflow_type": "appointment_reschedule",
                "steps": [
                    {"tool_id": "appointment_lookup", "status": "failed", "error_information": "configuration_required"}
                ],
            }

        async def request_handoff(self, payload):
            return {"status": "ignored"}

    orchestrator = ConversationOrchestrator(
        agent_service=FakeAgent(),  # type: ignore[arg-type]
        conversation_store=ConversationStore(),
    )
    orchestrator._backend = FakeBackend()  # type: ignore[method-assign]

    async def _run():
        with patch("app.services.conversation.get_redis", return_value=fake_redis):
            meta = await orchestrator._conversations.create(tenant_id="t", system_prompt="sys")
            events = []
            async for event in orchestrator.run_turn_stream(
                user_message="Move my appointment to Wednesday and send me confirmation.",
                conversation_id=meta.conversation_id,
                agent_id="agent-1",
                call_id="call-1",
                tenant_id="t",
                enable_tools=False,
            ):
                events.append(event)
            assert any(item.get("type") == "workflow" for item in events)
            assert any(item.get("type") == "workflow_progress" for item in events)
            assert not any("successfully moved" in str(item) for item in events)

    import asyncio

    asyncio.run(_run())
