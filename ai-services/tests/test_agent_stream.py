"""AgentService streaming tests."""

import pytest
from unittest.mock import patch

from app.providers.factory import reset_providers, set_providers
from app.services.agent_service import AgentService
from tests.conftest import MockLLMProvider


@pytest.fixture
def agent_service(fake_redis, mock_llm):
    reset_providers()
    set_providers(llm=mock_llm)
    with patch("app.services.conversation.get_redis", return_value=fake_redis):
        yield AgentService()
    reset_providers()


@pytest.mark.asyncio
async def test_execute_turn_stream(agent_service):
    events = []
    async for event in agent_service.execute_turn_stream(
        user_message="Hello",
        tenant_id="tenant-a",
        agent_id="agent-1",
    ):
        events.append(event)

    assert any(e["type"] == "text_delta" for e in events)
    assert events[-1]["type"] == "complete"
    assert events[-1]["content"]


@pytest.mark.asyncio
async def test_execute_turn_stream_persists_messages(agent_service, fake_redis):
    conv_id = None
    async for event in agent_service.execute_turn_stream(
        user_message="Persist me",
        tenant_id="tenant-a",
        agent_id="agent-1",
    ):
        if event["type"] == "complete":
            conv_id = event["conversation_id"]

    assert conv_id
    messages = await agent_service._conversations.get_messages(conv_id)
    roles = [m.role for m in messages]
    assert "user" in roles
    assert "assistant" in roles
