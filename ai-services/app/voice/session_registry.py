"""Redis-backed voice session ownership registry."""

import json
from dataclasses import asdict, dataclass, fields

from app.core.exceptions import UnauthorizedError
from app.core.redis_client import get_redis


@dataclass
class VoiceSessionRecord:
    session_id: str
    tenant_id: str
    user_id: str
    agent_id: str
    call_id: str | None = None
    campaign_id: str | None = None
    conversation_id: str | None = None
    conversation_state: str = "connected"
    turn_index: int = 0
    interruption_count: int = 0
    error_state: str | None = None
    provider: str | None = None
    provider_stream_sid: str | None = None
    recovery_status: str | None = None
    facts: dict | None = None
    retry_state: dict | None = None
    active_providers: dict | None = None


class VoiceSessionRegistry:
    def _key(self, session_id: str) -> str:
        return f"voice_session:{session_id}"

    async def register(self, record: VoiceSessionRecord, ttl_seconds: int = 3600) -> None:
        redis = await get_redis()
        await redis.set(self._key(record.session_id), json.dumps(asdict(record)), ex=ttl_seconds)

    async def get(self, session_id: str) -> VoiceSessionRecord | None:
        redis = await get_redis()
        raw = await redis.get(self._key(session_id))
        if not raw:
            return None
        data = json.loads(raw)
        allowed = {item.name for item in fields(VoiceSessionRecord)}
        return VoiceSessionRecord(**{key: value for key, value in data.items() if key in allowed})

    async def verify_owner(self, session_id: str, tenant_id: str) -> VoiceSessionRecord:
        record = await self.get(session_id)
        if record is None:
            raise UnauthorizedError("Voice session not found")
        if record.tenant_id != tenant_id:
            raise UnauthorizedError("Voice session belongs to another tenant")
        return record

    async def delete(self, session_id: str) -> None:
        redis = await get_redis()
        await redis.delete(self._key(session_id))
