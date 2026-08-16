"""WebSocket event broadcasting service with Redis pub/sub."""

from __future__ import annotations

import asyncio
import json
import logging
from uuid import UUID

from app.core.redis.client import get_redis
from app.modules.websocket.router import manager
from app.modules.websocket.schemas import CallEventPayload, DashboardMetricsPayload, WebSocketEvent

logger = logging.getLogger(__name__)

REDIS_CHANNEL = "cognicall:call_events"
_subscriber_task: asyncio.Task | None = None


class WebSocketService:
    """Publishes real-time events to connected WebSocket clients."""

    async def broadcast_call_event(self, tenant_id: UUID, payload: CallEventPayload) -> None:
        await manager.broadcast_to_tenant(
            str(tenant_id),
            {
                "type": "call.updated",
                "tenant_id": str(tenant_id),
                "payload": payload.model_dump(mode="json"),
            },
        )

    async def broadcast_dashboard_metrics(self, tenant_id: UUID, payload: DashboardMetricsPayload) -> None:
        await manager.broadcast_to_tenant(
            str(tenant_id),
            {
                "type": "dashboard.metrics",
                "tenant_id": str(tenant_id),
                "payload": payload.model_dump(mode="json"),
            },
        )

    async def publish_event(self, event: WebSocketEvent) -> None:
        await manager.broadcast_to_tenant(
            str(event.tenant_id),
            {
                "type": event.event_type,
                "tenant_id": str(event.tenant_id),
                "payload": event.payload,
                "timestamp": event.timestamp,
            },
        )


async def _redis_subscriber_loop() -> None:
    """Subscribe to Redis and forward events to in-process WebSocket connections."""
    redis = await get_redis()
    pubsub = redis.pubsub()
    await pubsub.subscribe(REDIS_CHANNEL)
    logger.info("Redis call event subscriber started on channel=%s", REDIS_CHANNEL)
    try:
        async for message in pubsub.listen():
            if message["type"] != "message":
                continue
            try:
                data = json.loads(message["data"])
            except (json.JSONDecodeError, TypeError):
                continue
            tenant_id = data.get("tenant_id")
            if not tenant_id:
                continue
            await manager.broadcast_to_tenant(
                tenant_id,
                {
                    "type": data.get("event_type", "call.event"),
                    "tenant_id": tenant_id,
                    "call_id": data.get("call_id"),
                    "payload": data.get("payload", {}),
                    "timestamp": data.get("timestamp"),
                },
            )
    except asyncio.CancelledError:
        raise
    except Exception:
        logger.exception("Redis subscriber loop failed")
    finally:
        await pubsub.unsubscribe(REDIS_CHANNEL)
        await pubsub.close()


async def start_redis_subscriber() -> None:
    global _subscriber_task
    if _subscriber_task is None or _subscriber_task.done():
        _subscriber_task = asyncio.create_task(_redis_subscriber_loop())


async def stop_redis_subscriber() -> None:
    global _subscriber_task
    if _subscriber_task and not _subscriber_task.done():
        _subscriber_task.cancel()
        try:
            await _subscriber_task
        except asyncio.CancelledError:
            pass
    _subscriber_task = None
