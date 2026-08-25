"""Production error categories and safe JSON payloads."""

from __future__ import annotations

from typing import Any

import structlog
from starlette.requests import Request

from app.core.exceptions.handlers import CogniCallException
from app.core.observability.redaction import redact_text

AUTHENTICATION_ERROR = "AUTHENTICATION_ERROR"
AUTHORIZATION_ERROR = "AUTHORIZATION_ERROR"
DATABASE_ERROR = "DATABASE_ERROR"
REDIS_ERROR = "REDIS_ERROR"
TELEPHONY_ERROR = "TELEPHONY_ERROR"
STT_ERROR = "STT_ERROR"
LLM_ERROR = "LLM_ERROR"
TTS_ERROR = "TTS_ERROR"
TOOL_ERROR = "TOOL_ERROR"
WORKFLOW_ERROR = "WORKFLOW_ERROR"
WEBHOOK_ERROR = "WEBHOOK_ERROR"
CONFIGURATION_ERROR = "CONFIGURATION_ERROR"
INTERNAL_ERROR = "INTERNAL_ERROR"

_CODE_CATEGORIES = {
    "UNAUTHORIZED": AUTHENTICATION_ERROR,
    "FORBIDDEN": AUTHORIZATION_ERROR,
    "TENANT_ISOLATION": AUTHORIZATION_ERROR,
    "TELEPHONY_ERROR": TELEPHONY_ERROR,
    "PROVIDER_NOT_CONFIGURED": CONFIGURATION_ERROR,
    "CONFIGURATION_REQUIRED": CONFIGURATION_ERROR,
    "WEBHOOK_VERIFICATION_FAILED": WEBHOOK_ERROR,
    "CRM_ERROR": TOOL_ERROR,
    "SERVICE_UNAVAILABLE": CONFIGURATION_ERROR,
    "PAYMENT_ERROR": CONFIGURATION_ERROR,
}


def current_request_id(request: Request | None = None) -> str | None:
    if request is not None:
        rid = getattr(request.state, "request_id", None) or request.headers.get("X-Request-ID")
        if rid:
            return str(rid)
    return structlog.contextvars.get_contextvars().get("request_id")


def categorize_exception(exc: BaseException) -> str:
    if isinstance(exc, CogniCallException):
        return _CODE_CATEGORIES.get(exc.code, INTERNAL_ERROR)
    name = type(exc).__module__ + "." + type(exc).__name__
    lowered = name.lower()
    if "sqlalchemy" in lowered or "asyncpg" in lowered or "psycopg" in lowered:
        return DATABASE_ERROR
    if "redis" in lowered:
        return REDIS_ERROR
    return INTERNAL_ERROR


def safe_error_payload(
    *,
    code: str,
    message: str,
    category: str,
    request: Request | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "code": code,
        "message": redact_text(message),
        "category": category,
        "request_id": current_request_id(request),
    }
    if extra:
        payload.update(extra)
    return payload
