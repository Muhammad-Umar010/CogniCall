"""Persist and publish autonomous workflow events on the existing Redis channel."""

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
from app.models import AutonomousWorkflowEvent
from app.modules.calls.events import REDIS_CHANNEL, emit_call_event

logger = logging.getLogger(__name__)


async def emit_execution_event(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    workflow_id: UUID,
    event_type: str,
    call_id: UUID | None = None,
    step_id: UUID | None = None,
    payload: dict[str, Any] | None = None,
    dedup_key: str | None = None,
) -> AutonomousWorkflowEvent | None:
    if dedup_key:
        existing = await db.execute(
            select(AutonomousWorkflowEvent.id).where(AutonomousWorkflowEvent.dedup_key == dedup_key).limit(1)
        )
        if existing.scalar_one_or_none() is not None:
            return None
    event = AutonomousWorkflowEvent(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        workflow_id=workflow_id,
        step_id=step_id,
        event_type=event_type,
        payload=payload,
        dedup_key=dedup_key,
    )
    db.add(event)
    await db.flush()
    message = {
        "tenant_id": str(tenant_id),
        "workflow_id": str(workflow_id),
        "call_id": str(call_id) if call_id else None,
        "event_type": event_type,
        "payload": payload or {},
        "timestamp": datetime.now(UTC).isoformat(),
    }
    try:
        redis = await get_redis()
        await redis.publish(REDIS_CHANNEL, json.dumps(message))
    except Exception:
        logger.exception("Failed to publish workflow event %s", event_type)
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
