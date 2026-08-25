"""Background resume of due customer journeys and follow-ups."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime

from sqlalchemy import select

from app.core.database.session import async_session_factory
from app.models.enterprise import CustomerFollowup, CustomerJourney
from app.modules.customers.service import CustomerService

logger = logging.getLogger(__name__)

_worker_task: asyncio.Task | None = None


async def tick() -> int:
    now = datetime.now(UTC)
    handled = 0
    async with async_session_factory() as db:
        journeys = list(
            (
                await db.execute(
                    select(CustomerJourney)
                    .where(
                        CustomerJourney.status.in_(("active", "waiting")),
                        (CustomerJourney.scheduled_at.is_(None)) | (CustomerJourney.scheduled_at <= now),
                    )
                    .order_by(CustomerJourney.scheduled_at.nullsfirst())
                    .limit(25)
                    .with_for_update(skip_locked=True)
                )
            ).scalars().all()
        )
        followups = list(
            (
                await db.execute(
                    select(CustomerFollowup)
                    .where(
                        CustomerFollowup.status == "scheduled",
                        CustomerFollowup.scheduled_at <= now,
                    )
                    .order_by(CustomerFollowup.scheduled_at)
                    .limit(25)
                    .with_for_update(skip_locked=True)
                )
            ).scalars().all()
        )
        for journey in journeys:
            try:
                await CustomerService(db, journey.tenant_id).advance_journey(journey.id)
                handled += 1
            except Exception:
                logger.exception("Failed to advance journey %s", journey.id)
        for followup in followups:
            try:
                await CustomerService(db, followup.tenant_id).process_due_followup(followup)
                handled += 1
            except Exception:
                logger.exception("Failed to process followup %s", followup.id)
        await db.commit()
    return handled


async def _loop() -> None:
    while True:
        try:
            await tick()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Customer worker error")
        await asyncio.sleep(5)


async def start_customer_worker() -> None:
    global _worker_task
    import sys

    if "pytest" in sys.modules:
        return
    if _worker_task is None or _worker_task.done():
        _worker_task = asyncio.create_task(_loop())
        logger.info("Customer lifecycle worker started")


async def stop_customer_worker() -> None:
    global _worker_task
    if _worker_task and not _worker_task.done():
        _worker_task.cancel()
        try:
            await _worker_task
        except asyncio.CancelledError:
            pass
    _worker_task = None
