"""Tenant-scoped campaign events over the existing Redis/WebSocket pipeline."""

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
from app.models import CampaignEvent
from app.modules.calls.events import REDIS_CHANNEL

logger = logging.getLogger(__name__)


async def emit_campaign_event(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    campaign_id: UUID,
    event_type: str,
    payload: dict[str, Any] | None = None,
    dedup_key: str | None = None,
) -> CampaignEvent | None:
    if dedup_key:
        existing = await db.execute(
            select(CampaignEvent.id).where(CampaignEvent.dedup_key == dedup_key).limit(1)
        )
        if existing.scalar_one_or_none() is not None:
            return None

    event = CampaignEvent(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        campaign_id=campaign_id,
        event_type=event_type,
        payload=payload,
        dedup_key=dedup_key,
    )
    db.add(event)
    await db.flush()

    message = {
        "tenant_id": str(tenant_id),
        "campaign_id": str(campaign_id),
        "call_id": (payload or {}).get("call_id"),
        "event_type": event_type,
        "payload": payload or {},
        "timestamp": datetime.now(UTC).isoformat(),
    }
    try:
        redis = await get_redis()
        await redis.publish(REDIS_CHANNEL, json.dumps(message))
    except Exception:
        logger.exception("Failed to publish campaign event %s", event_type)
    return event
