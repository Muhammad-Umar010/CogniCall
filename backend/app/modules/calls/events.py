"""Call event publishing — Postgres persistence + Redis pub/sub + WebSocket."""

from __future__ import annotations

import json
import logging
import uuid
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis.client import get_redis
from app.models import CallEvent

logger = logging.getLogger(__name__)

REDIS_CHANNEL = "cognicall:call_events"


async def persist_call_event(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    call_id: UUID,
    event_type: str,
    payload: dict[str, Any] | None = None,
    dedup_key: str | None = None,
) -> CallEvent | None:
    """Persist event; skip if dedup_key already exists."""
    if dedup_key:
        existing = await db.execute(
            select(CallEvent.id).where(CallEvent.dedup_key == dedup_key).limit(1)
        )
        if existing.scalar_one_or_none() is not None:
            return None

    event = CallEvent(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        call_id=call_id,
        event_type=event_type,
        payload=payload,
        dedup_key=dedup_key,
    )
    db.add(event)
    await db.flush()
    return event


async def publish_call_event(
    *,
    tenant_id: UUID,
    call_id: UUID,
    event_type: str,
    payload: dict[str, Any] | None = None,
) -> None:
    """Publish to Redis for cross-worker WebSocket delivery."""
    message = {
        "tenant_id": str(tenant_id),
        "call_id": str(call_id),
        "event_type": event_type,
        "payload": payload or {},
        "timestamp": datetime.now(UTC).isoformat(),
    }
    try:
        redis = await get_redis()
        await redis.publish(REDIS_CHANNEL, json.dumps(message))
    except Exception:
        logger.exception("Failed to publish call event to Redis call_id=%s", call_id)


async def emit_call_event(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    call_id: UUID,
    event_type: str,
    payload: dict[str, Any] | None = None,
    dedup_key: str | None = None,
    broadcast: bool = True,
) -> None:
    """Persist, publish to Redis, and optionally broadcast locally."""
    await persist_call_event(
        db,
        tenant_id=tenant_id,
        call_id=call_id,
        event_type=event_type,
        payload=payload,
        dedup_key=dedup_key,
    )
    if broadcast:
        await publish_call_event(
            tenant_id=tenant_id,
            call_id=call_id,
            event_type=event_type,
            payload=payload,
        )
