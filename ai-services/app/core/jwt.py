"""JWT validation for voice WebSocket sessions (shared secret with backend)."""

from typing import Any

from jose import JWTError, jwt

from app.core.config import settings
from app.core.exceptions import UnauthorizedError


def decode_access_token(token: str) -> dict[str, Any]:
    if not settings.JWT_SECRET_KEY:
        raise UnauthorizedError("JWT_SECRET_KEY is not configured for voice sessions")
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
    except JWTError as exc:
        raise UnauthorizedError("Invalid access token") from exc
    if payload.get("type") != "access":
        raise UnauthorizedError("Token is not an access token")
    if not payload.get("sub") or not payload.get("tenant_id"):
        raise UnauthorizedError("Token missing required claims")
    return payload
