"""Tenant-scoped workforce persistence."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    AgentCapability,
    AgentHandoff,
    ConversationContext,
    RoutingDecision,
    RoutingRule,
    Workforce,
    WorkforceAgent,
    WorkforceEvent,
    WorkforceExperiment,
    WorkforceStatistics,
    WorkforceWorkflow,
    WorkflowExecution,
    WorkflowVersion,
)
from app.repositories.base import BaseRepository


class WorkforceRepository(BaseRepository[Workforce]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, Workforce, tenant_id)

    async def get_by_name(self, name: str) -> Workforce | None:
        result = await self._db.execute(self._scoped_query().where(Workforce.name == name))
        return result.scalar_one_or_none()

    async def list_by_status(self, statuses: tuple[str, ...]) -> list[Workforce]:
        result = await self._db.execute(self._scoped_query().where(Workforce.status.in_(statuses)))
        return list(result.scalars().all())


class WorkforceAgentRepository(BaseRepository[WorkforceAgent]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, WorkforceAgent, tenant_id)

    async def list_for_workforce(self, workforce_id: UUID) -> list[WorkforceAgent]:
        result = await self._db.execute(
            self._scoped_query().where(WorkforceAgent.workforce_id == workforce_id)
        )
        return list(result.scalars().all())

    async def get_membership(self, workforce_id: UUID, agent_id: UUID) -> WorkforceAgent | None:
        result = await self._db.execute(
            self._scoped_query().where(
                WorkforceAgent.workforce_id == workforce_id,
                WorkforceAgent.agent_id == agent_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_for_agent(self, agent_id: UUID) -> list[WorkforceAgent]:
        result = await self._db.execute(self._scoped_query().where(WorkforceAgent.agent_id == agent_id))
        return list(result.scalars().all())


class AgentCapabilityRepository(BaseRepository[AgentCapability]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, AgentCapability, tenant_id)

    async def list_for_agent(self, agent_id: UUID) -> list[AgentCapability]:
        result = await self._db.execute(
            self._scoped_query().where(AgentCapability.agent_id == agent_id)
        )
        return list(result.scalars().all())

    async def replace_for_agent(self, agent_id: UUID, capabilities: list[str]) -> None:
        existing = await self.list_for_agent(agent_id)
        for row in existing:
            await self._db.delete(row)
        await self._db.flush()
        for capability in capabilities:
            self._db.add(
                AgentCapability(tenant_id=self._tenant_id, agent_id=agent_id, capability=capability)
            )
        await self._db.flush()


class RoutingRuleRepository(BaseRepository[RoutingRule]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, RoutingRule, tenant_id)

    async def list_for_workforce(self, workforce_id: UUID) -> list[RoutingRule]:
        result = await self._db.execute(
            self._scoped_query()
            .where(RoutingRule.workforce_id == workforce_id)
            .order_by(RoutingRule.priority.desc())
        )
        return list(result.scalars().all())


class RoutingDecisionRepository(BaseRepository[RoutingDecision]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, RoutingDecision, tenant_id)

    async def list_for_workforce(self, workforce_id: UUID, limit: int = 100) -> list[RoutingDecision]:
        result = await self._db.execute(
            self._scoped_query()
            .where(RoutingDecision.workforce_id == workforce_id)
            .order_by(RoutingDecision.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_for_call(self, call_id: UUID) -> list[RoutingDecision]:
        result = await self._db.execute(
            self._scoped_query()
            .where(RoutingDecision.call_id == call_id)
            .order_by(RoutingDecision.created_at.asc())
        )
        return list(result.scalars().all())


class AgentHandoffRepository(BaseRepository[AgentHandoff]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, AgentHandoff, tenant_id)

    async def get_by_idempotency(self, key: str) -> AgentHandoff | None:
        result = await self._db.execute(
            self._scoped_query().where(AgentHandoff.idempotency_key == key)
        )
        return result.scalar_one_or_none()

    async def list_for_call(self, call_id: UUID) -> list[AgentHandoff]:
        result = await self._db.execute(
            self._scoped_query()
            .where(AgentHandoff.call_id == call_id)
            .order_by(AgentHandoff.created_at.asc())
        )
        return list(result.scalars().all())

    async def get_open_for_call(self, call_id: UUID) -> AgentHandoff | None:
        result = await self._db.execute(
            self._scoped_query()
            .where(
                AgentHandoff.call_id == call_id,
                AgentHandoff.status.in_(
                    ("requested", "validated", "accepted", "transferring")
                ),
            )
            .order_by(AgentHandoff.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()


class ConversationContextRepository(BaseRepository[ConversationContext]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, ConversationContext, tenant_id)

    async def latest_for_call(self, call_id: UUID) -> ConversationContext | None:
        result = await self._db.execute(
            self._scoped_query()
            .where(ConversationContext.call_id == call_id)
            .order_by(ConversationContext.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()


class WorkforceWorkflowRepository(BaseRepository[WorkforceWorkflow]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, WorkforceWorkflow, tenant_id)

    async def list_for_workforce(self, workforce_id: UUID) -> list[WorkforceWorkflow]:
        result = await self._db.execute(
            self._scoped_query().where(WorkforceWorkflow.workforce_id == workforce_id)
        )
        return list(result.scalars().all())


class WorkflowVersionRepository(BaseRepository[WorkflowVersion]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, WorkflowVersion, tenant_id)

    async def list_for_workflow(self, workflow_id: UUID) -> list[WorkflowVersion]:
        result = await self._db.execute(
            self._scoped_query()
            .where(WorkflowVersion.workflow_id == workflow_id)
            .order_by(WorkflowVersion.version.desc())
        )
        return list(result.scalars().all())

    async def get_published(self, workflow_id: UUID) -> WorkflowVersion | None:
        result = await self._db.execute(
            self._scoped_query()
            .where(WorkflowVersion.workflow_id == workflow_id, WorkflowVersion.status == "published")
            .order_by(WorkflowVersion.version.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()


class WorkflowExecutionRepository(BaseRepository[WorkflowExecution]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, WorkflowExecution, tenant_id)

    async def list_for_workflow(self, workflow_id: UUID, limit: int = 50) -> list[WorkflowExecution]:
        result = await self._db.execute(
            self._scoped_query()
            .where(WorkflowExecution.workflow_id == workflow_id)
            .order_by(WorkflowExecution.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())


class WorkforceEventRepository(BaseRepository[WorkforceEvent]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, WorkforceEvent, tenant_id)

    async def list_recent(self, workforce_id: UUID | None = None, limit: int = 50) -> list[WorkforceEvent]:
        query = self._scoped_query().order_by(WorkforceEvent.created_at.desc()).limit(limit)
        if workforce_id is not None:
            query = (
                self._scoped_query()
                .where(WorkforceEvent.workforce_id == workforce_id)
                .order_by(WorkforceEvent.created_at.desc())
                .limit(limit)
            )
        result = await self._db.execute(query)
        return list(result.scalars().all())


class WorkforceStatisticsRepository(BaseRepository[WorkforceStatistics]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, WorkforceStatistics, tenant_id)

    async def get_for_workforce(self, workforce_id: UUID) -> WorkforceStatistics | None:
        result = await self._db.execute(
            self._scoped_query().where(WorkforceStatistics.workforce_id == workforce_id)
        )
        return result.scalar_one_or_none()


class WorkforceExperimentRepository(BaseRepository[WorkforceExperiment]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, WorkforceExperiment, tenant_id)

    async def list_for_workforce(self, workforce_id: UUID) -> list[WorkforceExperiment]:
        result = await self._db.execute(
            self._scoped_query().where(WorkforceExperiment.workforce_id == workforce_id)
        )
        return list(result.scalars().all())

    async def get_running(self, workforce_id: UUID) -> WorkforceExperiment | None:
        result = await self._db.execute(
            self._scoped_query()
            .where(
                WorkforceExperiment.workforce_id == workforce_id,
                WorkforceExperiment.status == "running",
            )
            .limit(1)
        )
        return result.scalar_one_or_none()
