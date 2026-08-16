"""Webhook idempotency for telephony events."""

import json

from app.core.redis import get_redis


class WebhookDedupStore:
    def _key(self, provider: str, event_id: str) -> str:
        return f"telephony:webhook:{provider}:{event_id}"

    async def seen(self, provider: str, event_id: str, ttl_seconds: int = 86400) -> bool:
        redis = await get_redis()
        key = self._key(provider, event_id)
        created = await redis.set(key, json.dumps({"seen": True}), ex=ttl_seconds, nx=True)
        return created is None
