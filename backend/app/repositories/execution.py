"""Tenant-scoped autonomous workflow persistence."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    AutonomousWorkflow,
    AutonomousWorkflowAction,
    AutonomousWorkflowEvent,
    AutonomousWorkflowStep,
)
from app.modules.execution.state import ACTIVE_STATES
from app.repositories.base import BaseRepository


class AutonomousWorkflowRepository(BaseRepository[AutonomousWorkflow]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, AutonomousWorkflow, tenant_id)

    async def get_by_idempotency(self, key: str) -> AutonomousWorkflow | None:
        result = await self._db.execute(
            self._scoped_query().where(AutonomousWorkflow.idempotency_key == key)
        )
        return result.scalar_one_or_none()

    async def list_page(
        self,
        *,
        page: int,
        page_size: int,
        status: str | None = None,
    ) -> tuple[list[AutonomousWorkflow], int]:
        query = self._scoped_query()
        if status:
            query = query.where(AutonomousWorkflow.status == status)
        count = await self._count(query)
        result = await self._db.execute(
            query.order_by(AutonomousWorkflow.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(result.scalars().all()), count

    async def list_due(self, limit: int = 20) -> list[AutonomousWorkflow]:
        now = datetime.now(UTC)
        result = await self._db.execute(
            select(AutonomousWorkflow)
            .where(
                AutonomousWorkflow.tenant_id == self._tenant_id,
                AutonomousWorkflow.status.in_(("waiting", "retrying")),
                (AutonomousWorkflow.next_run_at.is_(None)) | (AutonomousWorkflow.next_run_at <= now),
            )
            .order_by(AutonomousWorkflow.priority.desc(), AutonomousWorkflow.created_at.asc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_for_call(self, call_id: UUID) -> list[AutonomousWorkflow]:
        result = await self._db.execute(
            self._scoped_query().where(
                AutonomousWorkflow.call_id == call_id,
                AutonomousWorkflow.status.in_(tuple(ACTIVE_STATES) + ("waiting",)),
            )
        )
        return list(result.scalars().all())

    async def _count(self, query) -> int:
        from sqlalchemy import func

        result = await self._db.execute(select(func.count()).select_from(query.subquery()))
        return int(result.scalar_one() or 0)


class AutonomousWorkflowStepRepository(BaseRepository[AutonomousWorkflowStep]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, AutonomousWorkflowStep, tenant_id)

    async def list_for_workflow(self, workflow_id: UUID) -> list[AutonomousWorkflowStep]:
        result = await self._db.execute(
            self._scoped_query()
            .where(AutonomousWorkflowStep.workflow_id == workflow_id)
            .order_by(AutonomousWorkflowStep.sequence.asc())
        )
        return list(result.scalars().all())

    async def get_step(self, workflow_id: UUID, step_id: UUID) -> AutonomousWorkflowStep | None:
        result = await self._db.execute(
            self._scoped_query().where(
                AutonomousWorkflowStep.workflow_id == workflow_id,
                AutonomousWorkflowStep.id == step_id,
            )
        )
        return result.scalar_one_or_none()


class AutonomousWorkflowEventRepository(BaseRepository[AutonomousWorkflowEvent]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, AutonomousWorkflowEvent, tenant_id)

    async def list_for_workflow(self, workflow_id: UUID, limit: int = 200) -> list[AutonomousWorkflowEvent]:
        result = await self._db.execute(
            self._scoped_query()
            .where(AutonomousWorkflowEvent.workflow_id == workflow_id)
            .order_by(AutonomousWorkflowEvent.created_at.asc())
            .limit(limit)
        )
        return list(result.scalars().all())


class AutonomousWorkflowActionRepository(BaseRepository[AutonomousWorkflowAction]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, AutonomousWorkflowAction, tenant_id)

    async def get_by_idempotency(self, key: str) -> AutonomousWorkflowAction | None:
        result = await self._db.execute(
            self._scoped_query().where(AutonomousWorkflowAction.idempotency_key == key)
        )
        return result.scalar_one_or_none()
