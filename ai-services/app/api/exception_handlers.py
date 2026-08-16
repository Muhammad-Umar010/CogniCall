"""Map domain exceptions to HTTP responses."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError as PydanticValidationError

from app.core.exceptions import (
    AIServiceError,
    ConversationNotFoundError,
    ProviderError,
    ProviderNotConfiguredError,
    UnauthorizedError,
    ValidationError,
)
from app.schemas.requests import ErrorResponse


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(ProviderNotConfiguredError)
    async def provider_not_configured(_request: Request, exc: ProviderNotConfiguredError) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content=ErrorResponse(
                code=exc.code,
                message=exc.message,
                provider=exc.provider,
            ).model_dump(),
        )

    @app.exception_handler(ProviderError)
    async def provider_error(_request: Request, exc: ProviderError) -> JSONResponse:
        return JSONResponse(
            status_code=502,
            content=ErrorResponse(
                code=exc.code,
                message=exc.message,
                provider=exc.provider,
            ).model_dump(),
        )

    @app.exception_handler(ValidationError)
    async def validation_error(_request: Request, exc: ValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=ErrorResponse(code=exc.code, message=exc.message).model_dump(),
        )

    @app.exception_handler(ConversationNotFoundError)
    async def conversation_not_found(_request: Request, exc: ConversationNotFoundError) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content=ErrorResponse(code=exc.code, message=exc.message).model_dump(),
        )

    @app.exception_handler(UnauthorizedError)
    async def unauthorized(_request: Request, exc: UnauthorizedError) -> JSONResponse:
        return JSONResponse(
            status_code=401,
            content=ErrorResponse(code=exc.code, message=exc.message).model_dump(),
        )

    @app.exception_handler(PydanticValidationError)
    async def pydantic_validation(_request: Request, exc: PydanticValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=ErrorResponse(
                code="VALIDATION_ERROR",
                message="Request validation failed",
            ).model_dump(),
        )

    @app.exception_handler(AIServiceError)
    async def ai_service_error(_request: Request, exc: AIServiceError) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content=ErrorResponse(code=exc.code, message=exc.message).model_dump(),
        )
