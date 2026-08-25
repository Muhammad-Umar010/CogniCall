"""Redis client for caching, pub/sub, and session storage."""

from redis.asyncio import Redis, from_url

from app.core.config.settings import settings

_redis_client: Redis | None = None


async def get_redis() -> Redis:
    """Get or create Redis client singleton."""
    global _redis_client
    if _redis_client is None:
        _redis_client = from_url(
            str(settings.REDIS_URL),
            encoding="utf-8",
            decode_responses=True,
        )
    return _redis_client


async def close_redis() -> None:
    """Close Redis connection."""
    global _redis_client
    client = _redis_client
    _redis_client = None
    if client is not None:
        try:
            await client.close()
        except Exception:
            pass


def reset_redis_client() -> None:
    """Drop the cached client after a closed event loop (tests or reconnect)."""
    global _redis_client
    _redis_client = None


async def ping_redis() -> bool:
    """Ping Redis, recreating the client once after a stale connection."""
    try:
        redis = await get_redis()
        await redis.ping()
        return True
    except Exception:
        reset_redis_client()
        try:
            redis = await get_redis()
            await redis.ping()
            return True
        except Exception:
            reset_redis_client()
            return False
