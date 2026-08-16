"""Conversation store tests."""

from unittest.mock import patch

import pytest

from app.core.exceptions import ConversationNotFoundError
from app.providers.protocols import LLMMessage
from app.services.conversation import ConversationStore
from tests.conftest import FakeRedis


@pytest.mark.asyncio
async def test_conversation_create_and_messages():
    store = ConversationStore()
    fake = FakeRedis()
    with patch("app.services.conversation.get_redis", return_value=fake):
        meta = await store.create(system_prompt="You are helpful.", agent_id="agent-1")
        messages = await store.get_messages(meta.conversation_id)
        assert len(messages) == 1
        assert messages[0].role == "system"
        assert messages[0].content == "You are helpful."

        await store.append_message(meta.conversation_id, LLMMessage(role="user", content="Hi"))
        messages = await store.get_messages(meta.conversation_id)
        assert len(messages) == 2
        assert messages[-1].content == "Hi"


@pytest.mark.asyncio
async def test_conversation_not_found():
    store = ConversationStore()
    fake = FakeRedis()
    with patch("app.services.conversation.get_redis", return_value=fake):
        with pytest.raises(ConversationNotFoundError):
            await store.get_metadata("missing-id")
