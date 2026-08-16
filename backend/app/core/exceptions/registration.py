"""Exception handler registration — import in main.py lifespan or create_app."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.exceptions.handlers import CogniCallException, cognicall_exception_handler


def register_exception_handlers(app: FastAPI) -> None:
    """Register domain exception handlers on the FastAPI app."""

    @app.exception_handler(CogniCallException)
    async def handle_cognicall_exception(request: Request, exc: CogniCallException) -> JSONResponse:
        http_exc = cognicall_exception_handler(exc)
        return JSONResponse(
            status_code=http_exc.status_code,
            content=http_exc.detail,
        )
