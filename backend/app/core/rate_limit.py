"""Redis-backed rate limiting for abuse-sensitive endpoints."""

from __future__ import annotations

from uuid import UUID

from app.core.redis.client import get_redis

REPROCESS_MAX_REQUESTS = 3
REPROCESS_WINDOW_SECONDS = 300


async def check_intelligence_reprocess_limit(
    *, tenant_id: UUID, call_id: UUID, user_id: UUID
) -> tuple[bool, int | None]:
    """Return (allowed, retry_after_seconds). Internal processing is not rate-limited."""
    redis = await get_redis()
    key = f"intel:reprocess:{tenant_id}:{call_id}:{user_id}"
    count = await redis.incr(key)
    if count == 1:
        await redis.expire(key, REPROCESS_WINDOW_SECONDS)
    if count > REPROCESS_MAX_REQUESTS:
        ttl = await redis.ttl(key)
        return False, max(int(ttl), 1)
    return True, None
