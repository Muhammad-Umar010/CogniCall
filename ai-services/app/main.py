"""AI Services application entry point."""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.exception_handlers import register_exception_handlers
from app.api.v1.router import router
from app.intelligence.router import router as intelligence_router
from app.core.config import settings, validate_ai_runtime_secrets
from app.core.logging import setup_logging
from app.core.redis_client import close_redis
from app.voice.ws_router import router as voice_ws_router
from app.telephony.ws_router import router as telephony_ws_router


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    setup_logging(settings.LOG_LEVEL)
    validate_ai_runtime_secrets(settings)
    yield
    await close_redis()


def create_app() -> FastAPI:
    app = FastAPI(
        title="CogniCall AI Services",
        description="Voice AI processing microservice",
        version="0.1.0",
        lifespan=lifespan,
    )
    production = (settings.APP_ENV or "").lower() in {"production", "staging"}
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[] if production else ["*"],
        allow_methods=["*"],
        allow_headers=["Authorization", "Content-Type", "X-Internal-Token", "X-Request-ID"],
    )
    register_exception_handlers(app)
    app.include_router(router, prefix="/api/v1")
    app.include_router(intelligence_router, prefix="/api/v1")
    app.include_router(voice_ws_router, prefix="/api/v1")
    app.include_router(telephony_ws_router, prefix="/api/v1")

    @app.middleware("http")
    async def request_id_middleware(request, call_next):
        import uuid

        import structlog

        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        structlog.contextvars.bind_contextvars(request_id=request_id)
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "healthy", "service": "cognicall-ai-services"}

    @app.get("/ready")
    async def ready():
        from fastapi.responses import JSONResponse

        from app.core.redis_client import ping_redis

        redis_ok = await ping_redis()
        payload = {
            "status": "ready" if redis_ok else "not_ready",
            "service": "cognicall-ai-services",
            "dependencies": {"redis": "healthy" if redis_ok else "unhealthy"},
        }
        return JSONResponse(payload, status_code=200 if redis_ok else 503)

    return app


app = create_app()
