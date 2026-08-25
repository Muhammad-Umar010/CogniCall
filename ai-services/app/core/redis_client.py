"""Redis client for conversation and session state."""

from redis.asyncio import Redis, from_url

from app.core.config import settings

_redis: Redis | None = None


async def get_redis() -> Redis:
    global _redis
    if _redis is None:
        _redis = from_url(str(settings.REDIS_URL), encoding="utf-8", decode_responses=True)
    return _redis


async def close_redis() -> None:
    global _redis
    client = _redis
    _redis = None
    if client is not None:
        try:
            await client.close()
        except Exception:
            pass


async def ping_redis() -> bool:
    try:
        redis = await get_redis()
        await redis.ping()
        return True
    except Exception:
        await close_redis()
        try:
            redis = await get_redis()
            await redis.ping()
            return True
        except Exception:
            await close_redis()
            return False
