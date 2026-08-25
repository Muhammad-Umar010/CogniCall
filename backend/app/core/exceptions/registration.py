"""Exception handler registration — import in main.py lifespan or create_app."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.config.settings import settings
from app.core.exceptions.handlers import CogniCallException, cognicall_exception_handler
from app.core.logging.setup import get_logger
from app.core.observability.errors import categorize_exception, current_request_id, safe_error_payload

logger = get_logger("errors")


def register_exception_handlers(app: FastAPI) -> None:
    """Register domain exception handlers on the FastAPI app."""

    @app.exception_handler(CogniCallException)
    async def handle_cognicall_exception(request: Request, exc: CogniCallException) -> JSONResponse:
        http_exc = cognicall_exception_handler(exc)
        detail = http_exc.detail if isinstance(http_exc.detail, dict) else {"code": exc.code, "message": exc.message}
        content = safe_error_payload(
            code=str(detail.get("code", exc.code)),
            message=str(detail.get("message", exc.message)),
            category=categorize_exception(exc),
            request=request,
        )
        return JSONResponse(status_code=http_exc.status_code, content=content)

    @app.exception_handler(Exception)
    async def handle_unhandled_exception(request: Request, exc: Exception) -> JSONResponse:
        category = categorize_exception(exc)
        logger.exception(
            "unhandled_error",
            category=category,
            request_id=current_request_id(request),
            path=request.url.path,
        )
        message = "An unexpected error occurred"
        if settings.APP_ENV not in {"production", "staging"}:
            message = str(exc) or message
        return JSONResponse(
            status_code=500,
            content=safe_error_payload(
                code="INTERNAL_ERROR",
                message=message,
                category=category,
                request=request,
            ),
        )
