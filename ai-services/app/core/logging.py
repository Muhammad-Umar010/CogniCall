"""Structured logging setup."""

import logging
import re
from typing import Any

import structlog

_REDACTED = "[REDACTED]"
_BEARER_RE = re.compile(r"(?i)(bearer\s+)[a-z0-9._\-+=/]+")


def _redact_log_event(_logger: Any, _method: str, event_dict: dict[str, Any]) -> dict[str, Any]:
    redacted: dict[str, Any] = {}
    for key, value in event_dict.items():
        lowered = str(key).lower()
        if any(token in lowered for token in ("password", "secret", "token", "authorization", "api_key", "jwt")):
            redacted[key] = _REDACTED
        elif isinstance(value, str):
            redacted[key] = _BEARER_RE.sub(rf"\1{_REDACTED}", value)
        else:
            redacted[key] = value
    return redacted


def setup_logging(level: str = "INFO") -> None:
    """Configure structlog for JSON/console output."""
    logging.basicConfig(level=getattr(logging, level.upper(), logging.INFO))
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            _redact_log_event,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, level.upper(), logging.INFO)
        ),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    return structlog.get_logger(name)
