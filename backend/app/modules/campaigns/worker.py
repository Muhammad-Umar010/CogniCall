"""Background campaign queue worker — reuses the FastAPI lifespan asyncio loop."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime

from app.core.config.settings import settings
from app.core.database.session import async_session_factory
from app.models import Campaign
from app.modules.campaigns.events import emit_campaign_event
from app.modules.campaigns.queue import (
    acquire_campaign_lock,
    campaign_allows_outbound,
    campaign_in_window,
    claim_contacts,
    inflight_count,
    list_operational_campaigns,
    mark_inflight,
    recover_stale_contacts,
    release_campaign_lock,
    remaining_queue_count,
)
from app.modules.campaigns.state import is_operational, validate_transition
from app.modules.campaigns.statistics import record_call_attempt
from app.modules.calls.schemas import OutboundCallRequest
from app.modules.calls.service import CallService

logger = logging.getLogger(__name__)

_worker_task: asyncio.Task | None = None


async def _increment(name: str, amount: int = 1) -> None:
    try:
        from app.core.observability.metrics import increment

        await increment(name, amount)
    except Exception:
        return


async def _promote_scheduled(db) -> None:
    from sqlalchemy import select

    now = datetime.now(UTC)
    result = await db.execute(select(Campaign).where(Campaign.status == "scheduled"))
    for campaign in result.scalars().all():
        start = campaign.scheduled_start
        if start is not None and start.tzinfo is None:
            start = start.replace(tzinfo=UTC)
        if start and now < start:
            continue
        if not campaign_in_window(campaign, now):
            continue
        try:
            validate_transition(campaign.status, "running")
        except Exception:
            continue
        campaign.status = "running"
        campaign.started_at = campaign.started_at or now
        await emit_campaign_event(
            db,
            tenant_id=campaign.tenant_id,
            campaign_id=campaign.id,
            event_type="campaign.started",
            payload={"reason": "scheduled"},
            dedup_key=f"campaign-started:{campaign.id}:{int(now.timestamp())}",
        )


async def _complete_if_exhausted(db, campaign: Campaign) -> None:
    if not campaign_allows_outbound(campaign):
        return
    remaining = await remaining_queue_count(db, campaign.id)
    if remaining > 0:
        return
    from app.repositories.campaign import CampaignContactRepository

    total = await CampaignContactRepository(db, campaign.tenant_id).count_for_campaign(campaign.id)
    if total == 0:
        return
    try:
        validate_transition(campaign.status, "completed")
    except Exception:
        return
    campaign.status = "completed"
    campaign.completed_at = datetime.now(UTC)
    await emit_campaign_event(
        db,
        tenant_id=campaign.tenant_id,
        campaign_id=campaign.id,
        event_type="campaign.completed",
        payload={"reason": "queue_exhausted"},
        dedup_key=f"campaign-completed:{campaign.id}",
    )


async def _dial_campaign(db, campaign: Campaign) -> int:
    if not is_operational(campaign.status) or not campaign_allows_outbound(campaign):
        return 0
    if not campaign_in_window(campaign):
        return 0
    agent_id = campaign.agent_id
    if agent_id is None:
        return 0
    max_concurrent = max(1, int(campaign.max_concurrent_calls or 1))
    current = await inflight_count(campaign.id, db)
    capacity = max_concurrent - current
    if capacity <= 0:
        return 0
    contacts = await claim_contacts(
        db, tenant_id=campaign.tenant_id, campaign=campaign, limit=capacity
    )
    placed = 0
    for contact in contacts:
        try:
            from app.modules.customers.service import CustomerService

            check = await CustomerService(db, campaign.tenant_id).check_outbound(
                phone_number=contact.phone_number,
                channel="voice",
            )
            if not check.get("allowed", True):
                reason = check.get("reason") or "communication blocked"
                contact.last_outcome = reason
                if reason in {"opted_out", "do_not_contact", "voice_opt_out"}:
                    contact.status = "opted_out"
                else:
                    contact.status = "retry_pending"
                await db.flush()
                continue
            call = await CallService(db, campaign.tenant_id).initiate_outbound(
                OutboundCallRequest(
                    agent_id=agent_id,
                    phone_number=contact.phone_number,
                    campaign_id=campaign.id,
                    contact_id=contact.id,
                    metadata={"campaign_id": str(campaign.id), "contact_id": str(contact.id)},
                )
            )
            stored_id = call.id
            from app.repositories.call import CallRepository

            stored = await CallRepository(db, campaign.tenant_id).get_by_id(stored_id)
            if stored is not None:
                stored.campaign_id = campaign.id
                stored.contact_id = contact.id
                from app.modules.reliability.service import ReliabilityService

                await ReliabilityService(db, campaign.tenant_id).assign_call_experiment(stored, campaign)
                contact.last_call_id = stored.id
                await db.flush()
                from app.modules.calls.state_machine import TERMINAL_STATUSES
                from app.modules.campaigns.dispositions import map_disposition
                from app.modules.campaigns.queue import apply_contact_result
                from app.modules.campaigns.statistics import record_call_finished

                if stored.status in TERMINAL_STATUSES:
                    disposition = map_disposition(
                        call_status=stored.status,
                        failure_reason=stored.failure_reason,
                        resolution_outcome=stored.resolution_outcome,
                        intelligence_outcome=None,
                        configured=campaign.disposition_config,
                    )
                    stored.disposition = disposition
                    await apply_contact_result(
                        db,
                        contact=contact,
                        campaign=campaign,
                        call=stored,
                        disposition=disposition,
                    )
                    await record_call_attempt(db, tenant_id=campaign.tenant_id, campaign_id=campaign.id)
                    await record_call_finished(
                        db,
                        tenant_id=campaign.tenant_id,
                        campaign_id=campaign.id,
                        status=stored.status,
                        disposition=disposition,
                        duration_seconds=stored.duration_seconds,
                        answered=False,
                    )
                    await emit_campaign_event(
                        db,
                        tenant_id=campaign.tenant_id,
                        campaign_id=campaign.id,
                        event_type="campaign.call.failed",
                        payload={
                            "call_id": str(stored.id),
                            "contact_id": str(contact.id),
                            "reason": stored.failure_reason,
                        },
                        dedup_key=f"campaign-call-failed:{stored.id}",
                    )
                    continue
                await mark_inflight(campaign.id, stored.id)
                await record_call_attempt(db, tenant_id=campaign.tenant_id, campaign_id=campaign.id)
                await emit_campaign_event(
                    db,
                    tenant_id=campaign.tenant_id,
                    campaign_id=campaign.id,
                    event_type="campaign.call.queued",
                    payload={"call_id": str(stored.id), "contact_id": str(contact.id)},
                    dedup_key=f"campaign-call-queued:{stored.id}",
                )
                await emit_campaign_event(
                    db,
                    tenant_id=campaign.tenant_id,
                    campaign_id=campaign.id,
                    event_type="campaign.call.started",
                    payload={"call_id": str(stored.id), "contact_id": str(contact.id)},
                    dedup_key=f"campaign-call-started:{stored.id}",
                )
                placed += 1
                await _increment("campaign_calls_queued")
                await _increment("campaign_calls_started")
            else:
                contact.status = "retry_pending"
                contact.next_retry_at = datetime.now(UTC)
        except Exception:
            logger.exception(
                "Failed to place campaign call campaign=%s contact=%s", campaign.id, contact.id
            )
            contact.status = "retry_pending"
            contact.next_retry_at = datetime.now(UTC)
            await emit_campaign_event(
                db,
                tenant_id=campaign.tenant_id,
                campaign_id=campaign.id,
                event_type="campaign.call.failed",
                payload={"contact_id": str(contact.id), "reason": "placement_failed"},
            )
            await _increment("campaign_calls_failed")
    return placed


async def tick() -> None:
    async with async_session_factory() as db:
        try:
            recovered = await recover_stale_contacts(db)
            if recovered:
                await _increment("campaign_retries", recovered)
            await _promote_scheduled(db)
            campaigns = await list_operational_campaigns(db)
            for campaign in campaigns:
                if not await acquire_campaign_lock(campaign.id):
                    continue
                try:
                    await _dial_campaign(db, campaign)
                    await _complete_if_exhausted(db, campaign)
                finally:
                    await release_campaign_lock(campaign.id)
            await db.commit()
        except Exception:
            await db.rollback()
            logger.exception("Campaign queue tick failed")


async def _loop() -> None:
    interval = max(1, int(getattr(settings, "CAMPAIGN_QUEUE_INTERVAL_SECONDS", 5)))
    while True:
        try:
            await tick()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Campaign queue worker error")
        await asyncio.sleep(interval)


async def start_campaign_worker() -> None:
    global _worker_task
    import sys

    if "pytest" in sys.modules:
        return
    if not getattr(settings, "CAMPAIGN_QUEUE_ENABLED", True):
        return
    if _worker_task is None or _worker_task.done():
        _worker_task = asyncio.create_task(_loop())
        logger.info("Campaign queue worker started")


async def stop_campaign_worker() -> None:
    global _worker_task
    if _worker_task and not _worker_task.done():
        _worker_task.cancel()
        try:
            await _worker_task
        except asyncio.CancelledError:
            pass
    _worker_task = None
