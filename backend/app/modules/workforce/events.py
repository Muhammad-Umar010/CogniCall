"""Tenant-scoped workforce events over the existing Redis/WebSocket pipeline."""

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
from app.models import WorkforceEvent
from app.modules.calls.events import REDIS_CHANNEL, emit_call_event

logger = logging.getLogger(__name__)


async def emit_workforce_event(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    event_type: str,
    workforce_id: UUID | None = None,
    call_id: UUID | None = None,
    payload: dict[str, Any] | None = None,
    dedup_key: str | None = None,
) -> WorkforceEvent | None:
    if dedup_key:
        existing = await db.execute(
            select(WorkforceEvent.id).where(WorkforceEvent.dedup_key == dedup_key).limit(1)
        )
        if existing.scalar_one_or_none() is not None:
            return None

    event = WorkforceEvent(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        workforce_id=workforce_id,
        call_id=call_id,
        event_type=event_type,
        payload=payload,
        dedup_key=dedup_key,
    )
    db.add(event)
    await db.flush()

    message = {
        "tenant_id": str(tenant_id),
        "workforce_id": str(workforce_id) if workforce_id else None,
        "call_id": str(call_id) if call_id else None,
        "event_type": event_type,
        "payload": payload or {},
        "timestamp": datetime.now(UTC).isoformat(),
    }
    try:
        redis = await get_redis()
        await redis.publish(REDIS_CHANNEL, json.dumps(message))
    except Exception:
        logger.exception("Failed to publish workforce event %s", event_type)

    if call_id is not None:
        await emit_call_event(
            db,
            tenant_id=tenant_id,
            call_id=call_id,
            event_type=event_type,
            payload=payload,
            dedup_key=f"call:{dedup_key}" if dedup_key else None,
        )
    return event
