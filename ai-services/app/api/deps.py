"""FastAPI dependencies."""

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
    """Require X-Internal-Token when INTERNAL_API_KEY is configured."""
    if not settings.INTERNAL_API_KEY:
        return
    if not x_internal_token or x_internal_token != settings.INTERNAL_API_KEY:
        raise UnauthorizedError("Invalid or missing X-Internal-Token header")
