"""Post-call CRM synchronization — independent of call/intelligence status."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.exc import IntegrityError

from app.core.database.session import async_session_factory
from app.models import Agent, CrmSyncJob
from app.modules.calls.events import emit_call_event
from app.modules.crm.phone import caller_phone
from app.modules.crm.providers.factory import get_crm_provider
from app.modules.crm.service import CrmService
from app.repositories.call import CallRepository
from app.repositories.crm import CrmIntegrationRepository, CrmSyncJobRepository
from app.repositories.intelligence import IntelligenceRepository

logger = logging.getLogger(__name__)
_active_tasks: set[asyncio.Task] = set()


def schedule_crm_sync(call_id: UUID, tenant_id: UUID, *, force: bool = False) -> None:
    task = asyncio.create_task(_run_crm_sync(call_id, tenant_id, force=force))
    _active_tasks.add(task)
    task.add_done_callback(_active_tasks.discard)


async def _run_crm_sync(
    call_id: UUID, tenant_id: UUID, *, force: bool = False, provider: str | None = None
) -> None:
    async with async_session_factory() as db:
        try:
            await CrmSyncService(db, tenant_id).sync_call(
                call_id, force=force, provider=provider
            )
            await db.commit()
        except Exception:
            await db.rollback()
            logger.exception("CRM sync failed call_id=%s", call_id)


class CrmSyncService:
    def __init__(self, db, tenant_id: UUID) -> None:
        self._db = db
        self._tenant_id = tenant_id
        self._calls = CallRepository(db, tenant_id)
        self._integrations = CrmIntegrationRepository(db, tenant_id)
        self._jobs = CrmSyncJobRepository(db, tenant_id)
        self._intelligence = IntelligenceRepository(db, tenant_id)
        self._crm = CrmService(db, tenant_id)

    async def sync_call(
        self,
        call_id: UUID,
        *,
        force: bool = False,
        provider: str | None = None,
    ) -> list[CrmSyncJob]:
        call = await self._calls.get_by_id(call_id)
        if call is None:
            return []
        integrations = await self._integrations.list_connected()
        if provider:
            integrations = [item for item in integrations if item.provider == provider]
        jobs: list[CrmSyncJob] = []
        for integration in integrations:
            job = await self._sync_one(call, integration, force=force)
            if job is not None:
                jobs.append(job)
        return jobs

    async def _sync_one(self, call, integration, *, force: bool) -> CrmSyncJob | None:
        job = await self._jobs.get_for_call_integration(call.id, integration.id)
        if job is None:
            job = CrmSyncJob(
                tenant_id=self._tenant_id,
                call_id=call.id,
                crm_integration_id=integration.id,
                status="pending",
            )
            try:
                async with self._db.begin_nested():
                    await self._jobs.create(job)
                    await self._db.flush()
            except IntegrityError:
                job = await self._jobs.get_for_call_integration(call.id, integration.id)
                if job is None:
                    return None
        if job.status == "completed" and not force:
            return job

        job.status = "processing"
        job.attempts = (job.attempts or 0) + 1
        job.started_at = datetime.now(UTC)
        job.error_message = None
        await self._db.flush()
        await emit_call_event(
            self._db,
            tenant_id=self._tenant_id,
            call_id=call.id,
            event_type="crm.sync.started",
            payload={"provider": integration.provider, "job_id": str(job.id)},
        )

        try:
            phone = caller_phone(
                direction=call.direction,
                phone_number=call.phone_number,
                from_number=call.from_number,
                to_number=call.to_number,
            )
            match = await self._crm.match_or_create_contact(
                integration, phone, call_id=call.id
            )
            if match is None:
                raise RuntimeError("No CRM contact could be matched or created")
            event_type = "crm.contact.created" if match.created else "crm.contact.matched"
            await emit_call_event(
                self._db,
                tenant_id=self._tenant_id,
                call_id=call.id,
                event_type=event_type,
                payload={
                    "provider": integration.provider,
                    "external_contact_id": match.external_id,
                    "external_contact_type": match.contact_type,
                    "display_name": match.display_name,
                },
            )
            intelligence = await self._intelligence.get_by_call_id(call.id)
            agent = await self._db.get(Agent, call.agent_id)
            activity = self._crm.activity_payload(
                call, agent.name if agent else None, intelligence
            )
            adapter = get_crm_provider(integration.provider)
            access, extra = await self._crm.ensure_access_token(integration)
            object_id = await adapter.log_call_activity(access, match, activity, extra)
            await adapter.add_intelligence_note(access, match, activity, extra)
            job.status = "completed"
            job.provider_object_id = object_id or job.provider_object_id
            job.completed_at = datetime.now(UTC)
            job.error_message = None
            await self._db.flush()
            await emit_call_event(
                self._db,
                tenant_id=self._tenant_id,
                call_id=call.id,
                event_type="crm.sync.completed",
                payload={
                    "provider": integration.provider,
                    "job_id": str(job.id),
                    "provider_object_id": job.provider_object_id,
                },
            )
        except Exception as exc:
            job.status = "failed"
            job.error_message = "CRM provider synchronization failed"
            await self._db.flush()
            await emit_call_event(
                self._db,
                tenant_id=self._tenant_id,
                call_id=call.id,
                event_type="crm.sync.failed",
                payload={"provider": integration.provider, "job_id": str(job.id)},
            )
            logger.warning(
                "CRM sync failed provider=%s call_id=%s error_type=%s",
                integration.provider,
                call.id,
                type(exc).__name__,
            )
        return job
