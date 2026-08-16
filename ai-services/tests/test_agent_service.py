"""Agent service unit tests."""

from unittest.mock import patch

import pytest

from app.core.exceptions import ValidationError
from app.services.agent_service import AgentService
from tests.conftest import FakeRedis, MockLLMProvider


@pytest.mark.asyncio
async def test_agent_execute_turn(mock_llm: MockLLMProvider):
    fake = FakeRedis()
    with patch("app.services.conversation.get_redis", return_value=fake):
        service = AgentService()
        service._llm = mock_llm
        result = await service.execute_turn(
            user_message="Hello",
            system_prompt="You are helpful.",
            agent_id="a1",
        )
    assert result["content"] == "Hello from mock LLM"
    assert result["conversation_id"]


@pytest.mark.asyncio
async def test_agent_empty_message_raises():
    service = AgentService()
    with pytest.raises(ValidationError):
        await service.execute_turn(user_message="   ")
