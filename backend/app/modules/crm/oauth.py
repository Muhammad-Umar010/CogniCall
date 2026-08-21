"""Redis-backed OAuth state — tenant-bound, single-use, short TTL."""

from __future__ import annotations

import json
import secrets
from uuid import UUID

from app.core.exceptions.handlers import CogniCallException, ForbiddenError
from app.core.redis.client import get_redis
from app.modules.crm.config import OAUTH_STATE_TTL_SECONDS

_KEY_PREFIX = "crm:oauth:state:"


class OAuthStateError(CogniCallException):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="OAUTH_STATE_INVALID")


async def create_oauth_state(*, tenant_id: UUID, provider: str, user_id: UUID) -> str:
    state = secrets.token_urlsafe(32)
    redis = await get_redis()
    payload = json.dumps(
        {
            "tenant_id": str(tenant_id),
            "provider": provider,
            "user_id": str(user_id),
        }
    )
    created = await redis.set(
        f"{_KEY_PREFIX}{state}",
        payload,
        ex=OAUTH_STATE_TTL_SECONDS,
        nx=True,
    )
    if not created:
        raise OAuthStateError("Unable to persist OAuth state")
    return state


async def consume_oauth_state(state: str, expected_provider: str) -> dict:
    if not state:
        raise OAuthStateError("OAuth state is required")
    redis = await get_redis()
    key = f"{_KEY_PREFIX}{state}"
    raw = await redis.getdel(key)
    if raw is None:
        raise OAuthStateError("OAuth state is invalid, expired, or already used")
    data = json.loads(raw)
    if data.get("provider") != expected_provider:
        raise ForbiddenError("OAuth provider mismatch")
    return data
