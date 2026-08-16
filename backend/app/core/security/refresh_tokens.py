"""Refresh token persistence and revocation via Redis."""

import uuid
from typing import Any

from app.core.config.settings import settings
from app.core.redis.client import get_redis
from app.core.security.jwt import create_refresh_token, decode_token

REFRESH_KEY_PREFIX = "refresh_token:"
REFRESH_TTL_SECONDS = settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60


def _refresh_key(jti: str) -> str:
    return f"{REFRESH_KEY_PREFIX}{jti}"


async def issue_refresh_token(user_id: str, tenant_id: str) -> str:
    """Create a refresh JWT and store its JTI in Redis."""
    jti = str(uuid.uuid4())
    token = create_refresh_token({"sub": user_id, "tenant_id": tenant_id, "jti": jti})
    redis = await get_redis()
    await redis.set(_refresh_key(jti), user_id, ex=REFRESH_TTL_SECONDS)
    return token


async def validate_refresh_token(token: str) -> dict[str, Any] | None:
    """Validate refresh JWT and ensure it has not been revoked."""
    payload = decode_token(token)
    if payload is None or payload.get("type") != "refresh":
        return None
    jti = payload.get("jti")
    user_id = payload.get("sub")
    if not jti or not user_id:
        return None
    redis = await get_redis()
    stored = await redis.get(_refresh_key(jti))
    if stored != user_id:
        return None
    return payload


async def revoke_refresh_token(token: str) -> None:
    """Revoke a refresh token by removing its JTI from Redis."""
    payload = decode_token(token)
    if payload is None:
        return
    jti = payload.get("jti")
    if not jti:
        return
    redis = await get_redis()
    await redis.delete(_refresh_key(jti))


async def revoke_all_user_refresh_tokens(user_id: str) -> None:
    """Revoke all refresh tokens for a user (scan by prefix — acceptable at this scale)."""
    redis = await get_redis()
    cursor = 0
    while True:
        cursor, keys = await redis.scan(cursor, match=f"{REFRESH_KEY_PREFIX}*", count=100)
        for key in keys:
            stored = await redis.get(key)
            if stored == user_id:
                await redis.delete(key)
        if cursor == 0:
            break
