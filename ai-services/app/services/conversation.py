"""Conversation context management backed by Redis."""

import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime

from app.core.config import settings
from app.core.exceptions import ConversationNotFoundError
from app.core.redis_client import get_redis
from app.providers.protocols import LLMMessage


@dataclass
class ConversationMetadata:
    conversation_id: str
    agent_id: str | None = None
    call_id: str | None = None
    tenant_id: str | None = None
    system_prompt: str = ""
    voice_id: str | None = None
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    campaign_id: str | None = None
    authorized_tools: list[str] | None = None
    knowledge_document_ids: list[str] | None = None
    fallback_enabled: bool = False
    is_practice: bool = False
    practice_session_id: str | None = None


class ConversationStore:
    """Redis-backed conversation history and metadata."""

    def _messages_key(self, conversation_id: str) -> str:
        return f"conversation:{conversation_id}:messages"

    def _meta_key(self, conversation_id: str) -> str:
        return f"conversation:{conversation_id}:meta"

    async def create(
        self,
        *,
        agent_id: str | None = None,
        call_id: str | None = None,
        tenant_id: str | None = None,
        system_prompt: str = "",
        voice_id: str | None = None,
        campaign_id: str | None = None,
        authorized_tools: list[str] | None = None,
        knowledge_document_ids: list[str] | None = None,
        fallback_enabled: bool = False,
        is_practice: bool = False,
        practice_session_id: str | None = None,
    ) -> ConversationMetadata:
        conversation_id = str(uuid.uuid4())
        meta = ConversationMetadata(
            conversation_id=conversation_id,
            agent_id=agent_id,
            call_id=call_id,
            tenant_id=tenant_id,
            system_prompt=system_prompt,
            voice_id=voice_id,
            campaign_id=campaign_id,
            authorized_tools=authorized_tools,
            knowledge_document_ids=knowledge_document_ids,
            fallback_enabled=fallback_enabled,
            is_practice=is_practice,
            practice_session_id=practice_session_id,
        )
        redis = await get_redis()
        await redis.set(
            self._meta_key(conversation_id),
            json.dumps(asdict(meta)),
            ex=settings.CONVERSATION_TTL_SECONDS,
        )
        if system_prompt:
            await self.append_message(
                conversation_id,
                LLMMessage(role="system", content=system_prompt),
            )
        return meta

    async def get_metadata(self, conversation_id: str) -> ConversationMetadata:
        redis = await get_redis()
        raw = await redis.get(self._meta_key(conversation_id))
        if not raw:
            raise ConversationNotFoundError(conversation_id)
        data = json.loads(raw)
        from dataclasses import fields as dc_fields

        names = {item.name for item in dc_fields(ConversationMetadata)}
        return ConversationMetadata(**{key: value for key, value in data.items() if key in names})

    async def get_messages(self, conversation_id: str) -> list[LLMMessage]:
        redis = await get_redis()
        if not await redis.exists(self._meta_key(conversation_id)):
            raise ConversationNotFoundError(conversation_id)
        raw_messages = await redis.lrange(self._messages_key(conversation_id), 0, -1)
        messages: list[LLMMessage] = []
        for item in raw_messages:
            data = json.loads(item)
            messages.append(
                LLMMessage(
                    role=data["role"],
                    content=data["content"],
                    name=data.get("name"),
                    tool_call_id=data.get("tool_call_id"),
                )
            )
        return messages

    async def append_message(self, conversation_id: str, message: LLMMessage) -> None:
        redis = await get_redis()
        key = self._messages_key(conversation_id)
        payload: dict[str, str] = {"role": message.role, "content": message.content}
        if message.tool_call_id:
            payload["tool_call_id"] = message.tool_call_id
        if message.name:
            payload["name"] = message.name
        await redis.rpush(key, json.dumps(payload))
        await redis.expire(key, settings.CONVERSATION_TTL_SECONDS)
        await self._trim(conversation_id)

    async def _trim(self, conversation_id: str) -> None:
        redis = await get_redis()
        key = self._messages_key(conversation_id)
        length = await redis.llen(key)
        max_msgs = settings.MAX_CONVERSATION_MESSAGES
        if length > max_msgs:
            # Keep system message (index 0) and most recent messages
            await redis.ltrim(key, length - max_msgs, -1)

    async def delete(self, conversation_id: str) -> None:
        redis = await get_redis()
        await redis.delete(self._meta_key(conversation_id), self._messages_key(conversation_id))
