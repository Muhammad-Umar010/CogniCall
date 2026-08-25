"""Application entry point."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse

from app.api.v1.router import api_v1_router
from app.core.config.settings import get_settings, settings
from app.core.database.session import close_db, init_db
from app.core.exceptions.registration import register_exception_handlers
from app.core.logging.setup import get_logger, setup_logging
from app.core.redis.client import close_redis
from app.core.security.secrets import validate_runtime_secrets
from app.middleware.audit_log import AuditLogMiddleware
from app.middleware.request_id import RequestIDMiddleware
from app.middleware.tenant_context import TenantContextMiddleware

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan: startup and shutdown hooks."""
    setup_logging()
    runtime = get_settings()
    validate_runtime_secrets(
        app_env=runtime.APP_ENV,
        jwt_secret=runtime.JWT_SECRET_KEY,
        internal_api_key=runtime.INTERNAL_API_KEY,
        cors_origins=runtime.CORS_ORIGINS,
        database_url=str(runtime.DATABASE_URL),
        redis_url=str(runtime.REDIS_URL),
        app_debug=runtime.APP_DEBUG,
    )
    logger.info("Starting CogniCall API", env=runtime.APP_ENV)
    Path(settings.DOCUMENTS_UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    await init_db()
    from app.modules.websocket.service import start_redis_subscriber

    await start_redis_subscriber()
    from app.modules.campaigns.worker import start_campaign_worker

    await start_campaign_worker()
    from app.modules.execution.worker import start_execution_worker

    await start_execution_worker()
    from app.modules.customers.worker import start_customer_worker

    await start_customer_worker()
    yield
    from app.modules.websocket.service import stop_redis_subscriber
    from app.modules.campaigns.worker import stop_campaign_worker
    from app.modules.execution.worker import stop_execution_worker
    from app.modules.customers.worker import stop_customer_worker

    await stop_customer_worker()
    await stop_execution_worker()
    await stop_campaign_worker()

    await stop_redis_subscriber()
    await close_redis()
    await close_db()
    logger.info("Shutting down CogniCall API")


def create_app() -> FastAPI:
    """Application factory."""
    app = FastAPI(
        title="CogniCall API",
        description="Enterprise AI Voice Workforce Platform",
        version="0.1.0",
        docs_url="/docs" if settings.APP_DEBUG else None,
        redoc_url="/redoc" if settings.APP_DEBUG else None,
        lifespan=lifespan,
    )

    register_exception_handlers(app)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID", "X-Internal-Token"],
    )
    app.add_middleware(AuditLogMiddleware)
    app.add_middleware(TenantContextMiddleware)
    app.add_middleware(RequestIDMiddleware)

    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'"
        if settings.APP_ENV in {"production", "staging"}:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response

    app.include_router(api_v1_router, prefix="/api/v1")

    @app.get("/health")
    async def health_check() -> dict[str, str]:
        return {"status": "healthy", "service": "cognicall-api"}

    @app.get("/ready")
    async def ready_check():
        from app.core.observability.readiness import readiness_payload

        payload, status_code = await readiness_payload("cognicall-api")
        return JSONResponse(payload, status_code=status_code)

    @app.get("/metrics")
    async def metrics_check():
        from app.core.observability.metrics import prometheus_text, snapshot

        return PlainTextResponse(prometheus_text(await snapshot()), media_type="text/plain; version=0.0.4")

    return app


app = create_app()
