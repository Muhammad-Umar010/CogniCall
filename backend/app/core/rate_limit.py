"""Redis-backed rate limiting for abuse-sensitive endpoints."""

from __future__ import annotations

import os
from uuid import UUID

from fastapi import HTTPException, status

from app.core.redis.client import get_redis
from app.core.security.audit import log_security_event

REPROCESS_MAX_REQUESTS = 3
REPROCESS_WINDOW_SECONDS = 300


def _rate_limit_disabled() -> bool:
    return os.getenv("AUTH_RATE_LIMIT_DISABLED", "").lower() in {"1", "true", "yes"}


async def enforce_rate_limit(key: str, *, limit: int, window_seconds: int) -> None:
    """Increment a Redis window and reject with 429 when the limit is exceeded."""
    if _rate_limit_disabled():
        return
    try:
        redis = await get_redis()
        count = await redis.incr(key)
        if count == 1:
            await redis.expire(key, window_seconds)
        if count > limit:
            ttl = await redis.ttl(key)
            retry_after = max(int(ttl), 1)
            log_security_event("rate_limit_exceeded", key=key.split(":")[0])
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail={"code": "RATE_LIMIT_EXCEEDED", "retry_after": retry_after},
                headers={"Retry-After": str(retry_after)},
            )
    except HTTPException:
        raise
    except Exception:
        log_security_event("rate_limit_backend_unavailable")
        return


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
