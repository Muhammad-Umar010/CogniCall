"""Durable outbound campaign queue. Postgres is source of truth; Redis tracks inflight locks."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis.client import get_redis
from app.models import Call, Campaign, CampaignContact
from app.modules.calls.state_machine import TERMINAL_STATUSES
from app.modules.campaigns.events import emit_campaign_event
from app.modules.campaigns.retry import next_retry_at, should_retry
from app.modules.campaigns.schedule import is_within_calling_window
from app.modules.campaigns.state import OPERATIONAL_STATUSES, QUEUEABLE_CONTACT_STATUSES
from app.modules.campaigns.statistics import record_call_attempt
from app.modules.crm.phone import normalize_phone

logger = logging.getLogger(__name__)

INFLIGHT_KEY = "campaign:{campaign_id}:inflight"
LOCK_KEY = "campaign:{campaign_id}:queue_lock"
STALE_CALLING_SECONDS = 900


def _inflight_key(campaign_id: UUID) -> str:
    return INFLIGHT_KEY.format(campaign_id=campaign_id)


async def inflight_count(campaign_id: UUID, db: AsyncSession | None = None) -> int:
    try:
        redis = await get_redis()
        return int(await redis.scard(_inflight_key(campaign_id)))
    except Exception:
        logger.exception("Failed to read inflight count for campaign %s", campaign_id)
        if db is None:
            return 0
        result = await db.execute(
            select(func.count(CampaignContact.id)).where(
                CampaignContact.campaign_id == campaign_id,
                CampaignContact.status == "calling",
            )
        )
        return int(result.scalar_one() or 0)


async def mark_inflight(campaign_id: UUID, call_id: UUID) -> None:
    try:
        redis = await get_redis()
        await redis.sadd(_inflight_key(campaign_id), str(call_id))
        await redis.expire(_inflight_key(campaign_id), STALE_CALLING_SECONDS * 2)
    except Exception:
        logger.exception("Failed to mark inflight call %s", call_id)


async def clear_inflight(campaign_id: UUID, call_id: UUID) -> None:
    try:
        redis = await get_redis()
        await redis.srem(_inflight_key(campaign_id), str(call_id))
    except Exception:
        logger.exception("Failed to clear inflight call %s", call_id)


async def acquire_campaign_lock(campaign_id: UUID, ttl_seconds: int = 20) -> bool:
    try:
        redis = await get_redis()
        return bool(
            await redis.set(LOCK_KEY.format(campaign_id=campaign_id), "1", ex=ttl_seconds, nx=True)
        )
    except Exception:
        logger.exception("Failed to acquire queue lock for campaign %s", campaign_id)
        return False


async def release_campaign_lock(campaign_id: UUID) -> None:
    try:
        redis = await get_redis()
        await redis.delete(LOCK_KEY.format(campaign_id=campaign_id))
    except Exception:
        logger.exception("Failed to release queue lock for campaign %s", campaign_id)


async def recover_stale_contacts(db: AsyncSession, *, now: datetime | None = None) -> int:
    """Reset contacts stuck in calling after a backend restart or dropped call."""
    current = now or datetime.now(UTC)
    cutoff = current - timedelta(seconds=STALE_CALLING_SECONDS)
    result = await db.execute(
        select(CampaignContact).where(
            CampaignContact.status == "calling",
            or_(CampaignContact.last_called_at.is_(None), CampaignContact.last_called_at < cutoff),
        )
    )
    recovered = 0
    for contact in result.scalars().all():
        if contact.last_call_id is not None:
            call = await db.get(Call, contact.last_call_id)
            if call is not None and call.status not in TERMINAL_STATUSES:
                continue
        contact.status = "retry_pending"
        contact.next_retry_at = current
        recovered += 1
        if contact.last_call_id:
            await clear_inflight(contact.campaign_id, contact.last_call_id)
    if recovered:
        await db.flush()
    return recovered


async def claim_contacts(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    campaign: Campaign,
    limit: int,
    now: datetime | None = None,
) -> list[CampaignContact]:
    if limit <= 0:
        return []
    current = now or datetime.now(UTC)
    query = (
        select(CampaignContact)
        .where(
            CampaignContact.tenant_id == tenant_id,
            CampaignContact.campaign_id == campaign.id,
            CampaignContact.status.in_(tuple(QUEUEABLE_CONTACT_STATUSES)),
            or_(CampaignContact.next_retry_at.is_(None), CampaignContact.next_retry_at <= current),
        )
        .order_by(CampaignContact.next_retry_at.nullsfirst(), CampaignContact.created_at)
        .limit(limit)
        .with_for_update(skip_locked=True)
    )
    result = await db.execute(query)
    contacts = list(result.scalars().all())
    claimed: list[CampaignContact] = []
    for contact in contacts:
        duplicate = await db.execute(
            select(Call.id).where(
                Call.tenant_id == tenant_id,
                Call.campaign_id == campaign.id,
                Call.contact_id == contact.id,
                Call.status.notin_(tuple(TERMINAL_STATUSES)),
            )
        )
        if duplicate.scalar_one_or_none() is not None:
            continue
        contact.status = "calling"
        contact.last_called_at = current
        contact.attempt_count = int(contact.attempt_count or 0) + 1
        claimed.append(contact)
    if claimed:
        await db.flush()
    return claimed


async def queue_pending_contacts(db: AsyncSession, campaign_id: UUID) -> int:
    result = await db.execute(
        update(CampaignContact)
        .where(
            CampaignContact.campaign_id == campaign_id,
            CampaignContact.status == "pending",
        )
        .values(status="queued")
    )
    await db.flush()
    return int(result.rowcount or 0)


async def remaining_queue_count(db: AsyncSession, campaign_id: UUID) -> int:
    result = await db.execute(
        select(func.count(CampaignContact.id)).where(
            CampaignContact.campaign_id == campaign_id,
            CampaignContact.status.in_(tuple(QUEUEABLE_CONTACT_STATUSES | {"calling"})),
        )
    )
    return int(result.scalar_one() or 0)


async def apply_contact_result(
    db: AsyncSession,
    *,
    contact: CampaignContact,
    campaign: Campaign,
    call: Call,
    disposition: str,
) -> str:
    retry = should_retry(
        disposition=disposition,
        attempt_count=int(contact.attempt_count or 0),
        config=campaign.retry_config,
    )
    contact.last_outcome = call.resolution_outcome
    contact.last_disposition = disposition
    contact.last_call_id = call.id
    contact.last_called_at = datetime.now(UTC)
    if retry:
        contact.status = "retry_pending"
        contact.next_retry_at = next_retry_at(config=campaign.retry_config)
        event = "campaign.contact.retry_scheduled"
    elif disposition == "OPTED_OUT":
        contact.status = "opted_out"
        contact.next_retry_at = None
        event = "campaign.contact.completed"
    elif disposition in {"WRONG_NUMBER", "UNREACHABLE"}:
        contact.status = "unreachable"
        contact.next_retry_at = None
        event = "campaign.contact.completed"
    elif call.status == "completed" and not retry:
        contact.status = "completed"
        contact.next_retry_at = None
        event = "campaign.contact.completed"
    else:
        contact.status = "failed"
        contact.next_retry_at = None
        event = "campaign.contact.completed"
    await db.flush()
    if call.id:
        await clear_inflight(campaign.id, call.id)
    await emit_campaign_event(
        db,
        tenant_id=campaign.tenant_id,
        campaign_id=campaign.id,
        event_type=event,
        payload={
            "contact_id": str(contact.id),
            "call_id": str(call.id),
            "disposition": disposition,
            "status": contact.status,
            "next_retry_at": contact.next_retry_at.isoformat() if contact.next_retry_at else None,
        },
        dedup_key=f"contact-result:{call.id}",
    )
    return contact.status


def campaign_allows_outbound(campaign: Campaign) -> bool:
    campaign_type = (campaign.campaign_type or campaign.mode or "blended").lower()
    return campaign_type in {"outbound", "blended", "both"}


def campaign_in_window(campaign: Campaign, now: datetime | None = None) -> bool:
    return is_within_calling_window(
        timezone=campaign.timezone,
        schedule_config=campaign.schedule_config,
        operating_hours=campaign.operating_hours,
        now=now,
    )


async def list_operational_campaigns(db: AsyncSession) -> list[Campaign]:
    result = await db.execute(select(Campaign).where(Campaign.status.in_(tuple(OPERATIONAL_STATUSES))))
    return list(result.scalars().all())


def normalize_contact_phone(phone: str) -> str:
    return normalize_phone(phone)
