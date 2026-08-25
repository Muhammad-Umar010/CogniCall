"""Background resume of waiting/retrying autonomous workflows."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime

from sqlalchemy import select

from app.core.database.session import async_session_factory
from app.models import AutonomousWorkflow
from app.modules.execution.service import ExecutionService

logger = logging.getLogger(__name__)

_worker_task: asyncio.Task | None = None


async def tick() -> int:
    now = datetime.now(UTC)
    resumed = 0
    async with async_session_factory() as db:
        result = await db.execute(
            select(AutonomousWorkflow)
            .where(
                AutonomousWorkflow.status.in_(("waiting", "retrying")),
                (AutonomousWorkflow.next_run_at.is_(None)) | (AutonomousWorkflow.next_run_at <= now),
            )
            .order_by(AutonomousWorkflow.next_run_at.nullsfirst())
            .limit(25)
            .with_for_update(skip_locked=True)
        )
        rows = list(result.scalars().all())
        for workflow in rows:
            try:
                was_retrying = workflow.status == "retrying"
                await ExecutionService(db, workflow.tenant_id).resume(workflow.id)
                resumed += 1
                try:
                    from app.core.observability.metrics import increment

                    await increment("workflows_recovered" if was_retrying else "workflows_retried")
                except Exception:
                    pass
            except Exception:
                logger.exception("Failed to resume workflow %s", workflow.id)
        await db.commit()
    return resumed


async def resume_for_call(call_id, tenant_id) -> None:
    async with async_session_factory() as db:
        try:
            service = ExecutionService(db, tenant_id)
            for workflow in await service._workflows.list_for_call(call_id):
                await service.resume(workflow.id)
            await db.commit()
        except Exception:
            await db.rollback()
            logger.exception("Post-call workflow resume failed call_id=%s", call_id)


def schedule_resume_for_call(call_id, tenant_id) -> None:
    task = asyncio.create_task(resume_for_call(call_id, tenant_id))
    task.add_done_callback(lambda _t: None)


async def _loop() -> None:
    while True:
        try:
            await tick()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Execution worker error")
        await asyncio.sleep(5)


async def start_execution_worker() -> None:
    global _worker_task
    import sys

    if "pytest" in sys.modules:
        return
    if _worker_task is None or _worker_task.done():
        _worker_task = asyncio.create_task(_loop())
        logger.info("Autonomous execution worker started")


async def stop_execution_worker() -> None:
    global _worker_task
    if _worker_task and not _worker_task.done():
        _worker_task.cancel()
        try:
            await _worker_task
        except asyncio.CancelledError:
            pass
    _worker_task = None
