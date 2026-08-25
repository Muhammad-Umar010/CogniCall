"""Liveness stays cheap; readiness checks Postgres and Redis without leaking secrets."""

from __future__ import annotations

from sqlalchemy import text

from app.core.database.session import async_session_factory
from app.core.redis.client import ping_redis


async def _postgres_status() -> str:
    try:
        async with async_session_factory() as session:
            await session.execute(text("SELECT 1"))
        return "healthy"
    except Exception:
        return "unhealthy"


async def readiness_payload(service: str) -> tuple[dict, int]:
    try:
        postgres = await _postgres_status()
        redis = "healthy" if await ping_redis() else "unhealthy"
    except Exception:
        postgres, redis = "unhealthy", "unhealthy"
    ready = postgres == "healthy" and redis == "healthy"
    payload = {
        "status": "ready" if ready else "not_ready",
        "service": service,
        "dependencies": {
            "postgres": postgres,
            "redis": redis,
        },
    }
    return payload, 200 if ready else 503
