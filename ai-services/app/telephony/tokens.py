"""Telephony media token validation (shared secret with backend)."""

from typing import Any

from jose import JWTError, jwt

from app.core.config import settings
from app.core.exceptions import UnauthorizedError


def decode_media_token(token: str) -> dict[str, Any]:
    if not settings.JWT_SECRET_KEY:
        raise UnauthorizedError("JWT_SECRET_KEY is not configured for telephony media")
    try:
        payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except JWTError as exc:
        raise UnauthorizedError("Invalid telephony media token") from exc
    if payload.get("type") != "telephony_media":
        raise UnauthorizedError("Token is not a telephony media token")
    for key in ("call_id", "tenant_id", "agent_id", "direction"):
        if not payload.get(key):
            raise UnauthorizedError(f"Token missing claim: {key}")
    return payload
