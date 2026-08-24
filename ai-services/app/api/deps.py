"""FastAPI dependencies."""

import hmac
from typing import Annotated

from fastapi import Depends, Header

from app.core.config import settings
from app.core.exceptions import UnauthorizedError
from app.services.ai_service import AIService

_ai_service: AIService | None = None


def get_ai_service() -> AIService:
    global _ai_service
    if _ai_service is None:
        _ai_service = AIService()
    return _ai_service


def reset_ai_service() -> None:
    global _ai_service
    _ai_service = None


async def verify_internal_token(
    x_internal_token: Annotated[str | None, Header()] = None,
) -> None:
    """Require a configured INTERNAL_API_KEY on every AI-services request."""
    expected = (settings.INTERNAL_API_KEY or "").strip()
    if not expected:
        raise UnauthorizedError("Internal API key is not configured")
    provided = (x_internal_token or "").strip()
    if not provided or not hmac.compare_digest(provided, expected):
        raise UnauthorizedError("Invalid or missing X-Internal-Token header")
