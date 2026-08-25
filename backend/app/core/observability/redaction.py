"""Redact secrets and credentials from structured logs and error strings."""

from __future__ import annotations

import re
from typing import Any

REDACTED = "[REDACTED]"

_SENSITIVE_KEY_FRAGMENTS = (
    "password",
    "passwd",
    "secret",
    "token",
    "authorization",
    "api_key",
    "apikey",
    "access_key",
    "private_key",
    "jwt",
    "cookie",
    "credential",
    "twilio_auth",
    "refresh_token",
    "internal_api_key",
)

_BEARER_RE = re.compile(r"(?i)(bearer\s+)[a-z0-9._\-+=/]+")
_POSTGRES_URL_RE = re.compile(r"(postgres(?:ql)?(?:\+\w+)?://[^:]+:)[^@]+(@)", re.IGNORECASE)
_REDIS_URL_RE = re.compile(r"(rediss?://[^:]*:)[^@]+(@)", re.IGNORECASE)
_KEY_ASSIGN_RE = re.compile(
    r"(?i)(api[_-]?key|authorization|jwt|password|secret|token|twilio.auth)([\"']?\s*[:=]\s*[\"']?)([^\s\"']+)"
)


def is_sensitive_key(key: str) -> bool:
    lowered = str(key).lower()
    return any(fragment in lowered for fragment in _SENSITIVE_KEY_FRAGMENTS)


def redact_text(value: str) -> str:
    text = _BEARER_RE.sub(rf"\1{REDACTED}", value)
    text = _POSTGRES_URL_RE.sub(rf"\1{REDACTED}\2", text)
    text = _REDIS_URL_RE.sub(rf"\1{REDACTED}\2", text)
    text = _KEY_ASSIGN_RE.sub(rf"\1\2{REDACTED}", text)
    return text


def redact_value(value: Any, *, key: str | None = None) -> Any:
    if key and is_sensitive_key(key):
        return REDACTED
    if isinstance(value, dict):
        return {str(k): redact_value(v, key=str(k)) for k, v in value.items()}
    if isinstance(value, list):
        return [redact_value(item) for item in value]
    if isinstance(value, str):
        return redact_text(value)
    return value


def structlog_redact_processor(_logger: Any, _method: str, event_dict: dict[str, Any]) -> dict[str, Any]:
    return redact_value(event_dict)


structlog_redact_processor = structlog_redact_processor
