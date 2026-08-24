"""Security-event logging. Never log secrets, tokens, or raw credentials."""

from __future__ import annotations

from typing import Any

from app.core.logging.setup import get_logger

logger = get_logger("security")

_REDACT = {
    "password",
    "token",
    "access_token",
    "refresh_token",
    "authorization",
    "api_key",
    "secret",
    "jwt",
    "x-internal-token",
    "internal_api_key",
    "cookie",
}


def _safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: "***" if str(key).lower() in _REDACT or "secret" in str(key).lower() else _safe(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_safe(item) for item in value]
    return value


def log_security_event(event: str, **fields: Any) -> None:
    logger.warning("security_event", security_event=event, **_safe(fields))
