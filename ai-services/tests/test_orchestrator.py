"""Conversation orchestrator and rolling memory tests."""

from __future__ import annotations

import asyncio
from unittest.mock import patch

from app.providers.protocols import LLMMessage
from app.services.conversation import ConversationStore
from app.voice.orchestrator import ConversationOrchestrator


def test_maybe_compact_summarizes_older_turns(fake_redis, monkeypatch):
    monkeypatch.setattr("app.core.config.settings.MAX_CONVERSATION_MESSAGES", 6)
    monkeypatch.setattr("app.core.config.settings.CONVERSATION_SUMMARY_KEEP_MESSAGES", 2)
    store = ConversationStore()

    async def _run():
        with patch("app.services.conversation.get_redis", return_value=fake_redis):
            meta = await store.create(tenant_id="tenant-a", system_prompt="You are an agent.")
            for i in range(8):
                await store.append_message(
                    meta.conversation_id, LLMMessage(role="user", content=f"u{i}")
                )
                await store.append_message(
                    meta.conversation_id, LLMMessage(role="assistant", content=f"a{i}")
                )
            await store.maybe_compact(meta.conversation_id)
            messages = await store.get_messages(meta.conversation_id)
            contents = [item.content for item in messages]
            assert any("compacted" in text for text in contents)
            assert len(messages) < 18

    asyncio.run(_run())


def test_orchestrator_reuses_agent_turn_stream(fake_redis):
    class FakeAgent:
        async def execute_turn_stream(self, **kwargs):
            yield {"type": "text_delta", "delta": "ok "}
            yield {"type": "complete", "content": "ok"}

    orchestrator = ConversationOrchestrator(
        agent_service=FakeAgent(),  # type: ignore[arg-type]
        conversation_store=ConversationStore(),
    )

    async def _run():
        with patch("app.services.conversation.get_redis", return_value=fake_redis):
            meta = await orchestrator._conversations.create(tenant_id="t", system_prompt="sys")
            events = []
            async for event in orchestrator.run_turn_stream(
                user_message="hello",
                conversation_id=meta.conversation_id,
                agent_id="agent-1",
                call_id=None,
                tenant_id="t",
                enable_tools=False,
            ):
                events.append(event)
            assert events[-1]["type"] == "complete"

    asyncio.run(_run())
