"""Customer lifecycle events on the existing Redis channel."""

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
from app.models.enterprise import CustomerInteraction
from app.modules.calls.events import REDIS_CHANNEL

logger = logging.getLogger(__name__)


async def emit_customer_event(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    customer_id: UUID,
    event_type: str,
    channel: str | None = None,
    outcome: str | None = None,
    source: str | None = None,
    call_id: UUID | None = None,
    workflow_id: UUID | None = None,
    journey_id: UUID | None = None,
    followup_id: UUID | None = None,
    payload: dict[str, Any] | None = None,
    dedup_key: str | None = None,
) -> CustomerInteraction | None:
    if dedup_key:
        existing = await db.execute(
            select(CustomerInteraction.id).where(
                CustomerInteraction.tenant_id == tenant_id,
                CustomerInteraction.dedup_key == dedup_key,
            ).limit(1)
        )
        if existing.scalar_one_or_none() is not None:
            return None
    row = CustomerInteraction(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        customer_id=customer_id,
        channel=channel,
        event_type=event_type,
        outcome=outcome,
        source=source,
        call_id=call_id,
        workflow_id=workflow_id,
        journey_id=journey_id,
        followup_id=followup_id,
        payload=payload,
        dedup_key=dedup_key,
    )
    db.add(row)
    await db.flush()
    message = {
        "tenant_id": str(tenant_id),
        "customer_id": str(customer_id),
        "event_type": event_type,
        "channel": channel,
        "outcome": outcome,
        "payload": payload or {},
        "timestamp": datetime.now(UTC).isoformat(),
    }
    try:
        redis = await get_redis()
        await redis.publish(REDIS_CHANNEL, json.dumps(message))
    except Exception:
        logger.exception("Failed to publish customer event %s", event_type)
    return row
