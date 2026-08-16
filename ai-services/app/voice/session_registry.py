"""Redis-backed voice session ownership registry."""

import json
from dataclasses import asdict, dataclass

from app.core.exceptions import UnauthorizedError
from app.core.redis_client import get_redis


@dataclass
class VoiceSessionRecord:
    session_id: str
    tenant_id: str
    user_id: str
    agent_id: str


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
        return VoiceSessionRecord(**data)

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
