"""Signed tokens for telephony media stream authentication."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from jose import JWTError, jwt

from app.core.config.settings import settings
from app.core.exceptions.handlers import CogniCallException


def create_media_token(
    *,
    call_id: UUID,
    tenant_id: UUID,
    agent_id: UUID,
    direction: str,
    ttl_seconds: int = 3600,
) -> str:
    secret = settings.JWT_SECRET_KEY
    if not secret:
        raise CogniCallException("JWT_SECRET_KEY is not configured for telephony media tokens", "SERVICE_UNAVAILABLE")
    payload = {
        "type": "telephony_media",
        "call_id": str(call_id),
        "tenant_id": str(tenant_id),
        "agent_id": str(agent_id),
        "direction": direction,
        "exp": datetime.now(UTC) + timedelta(seconds=ttl_seconds),
    }
    return jwt.encode(payload, secret, algorithm=settings.JWT_ALGORITHM)


def decode_media_token(token: str) -> dict[str, Any]:
    if not settings.JWT_SECRET_KEY:
        raise CogniCallException("JWT_SECRET_KEY is not configured", "SERVICE_UNAVAILABLE")
    try:
        payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except JWTError as exc:
        raise CogniCallException("Invalid telephony media token", "UNAUTHORIZED") from exc
    if payload.get("type") != "telephony_media":
        raise CogniCallException("Token is not a telephony media token", "UNAUTHORIZED")
    for key in ("call_id", "tenant_id", "agent_id", "direction"):
        if not payload.get(key):
            raise CogniCallException(f"Token missing required claim: {key}", "UNAUTHORIZED")
    return payload
