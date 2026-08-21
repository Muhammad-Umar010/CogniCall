"""Campaign, assignment, knowledge, contact, tool, and practice repositories."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    AgentActionLog,
    AgentEvaluation,
    AgentPracticeSession,
    AgentTool,
    Campaign,
    CampaignAgentAssignment,
    CampaignCallSettings,
    CampaignContact,
    CampaignKnowledgeLink,
)
from app.repositories.base import BaseRepository


class CampaignRepository(BaseRepository[Campaign]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, Campaign, tenant_id)

    async def get_by_name(self, name: str) -> Campaign | None:
        query = self._scoped_query().where(Campaign.name == name)
        result = await self._db.execute(query)
        return result.scalar_one_or_none()

    async def list_by_status(self, status: str) -> list[Campaign]:
        query = self._scoped_query().where(Campaign.status == status)
        result = await self._db.execute(query)
        return list(result.scalars().all())


class CampaignAssignmentRepository(BaseRepository[CampaignAgentAssignment]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, CampaignAgentAssignment, tenant_id)

    async def list_for_campaign(self, campaign_id: UUID) -> list[CampaignAgentAssignment]:
        query = self._scoped_query().where(CampaignAgentAssignment.campaign_id == campaign_id)
        result = await self._db.execute(query)
        return list(result.scalars().all())

    async def list_for_agent(self, agent_id: UUID) -> list[CampaignAgentAssignment]:
        query = self._scoped_query().where(CampaignAgentAssignment.agent_id == agent_id)
        result = await self._db.execute(query)
        return list(result.scalars().all())

    async def get_assignment(
        self, campaign_id: UUID, agent_id: UUID
    ) -> CampaignAgentAssignment | None:
        query = self._scoped_query().where(
            CampaignAgentAssignment.campaign_id == campaign_id,
            CampaignAgentAssignment.agent_id == agent_id,
        )
        result = await self._db.execute(query)
        return result.scalar_one_or_none()


class CampaignKnowledgeRepository(BaseRepository[CampaignKnowledgeLink]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, CampaignKnowledgeLink, tenant_id)

    async def list_for_campaign(self, campaign_id: UUID) -> list[CampaignKnowledgeLink]:
        query = self._scoped_query().where(CampaignKnowledgeLink.campaign_id == campaign_id)
        result = await self._db.execute(query)
        return list(result.scalars().all())

    async def get_link(self, campaign_id: UUID, document_id: UUID) -> CampaignKnowledgeLink | None:
        query = self._scoped_query().where(
            CampaignKnowledgeLink.campaign_id == campaign_id,
            CampaignKnowledgeLink.document_id == document_id,
        )
        result = await self._db.execute(query)
        return result.scalar_one_or_none()

    async def document_ids_for_campaign(self, campaign_id: UUID) -> list[UUID]:
        links = await self.list_for_campaign(campaign_id)
        return [link.document_id for link in links]


class CampaignCallSettingsRepository(BaseRepository[CampaignCallSettings]):
    def __init__(self, db: AsyncSession, tenant_id: UUID | None = None) -> None:
        super().__init__(db, CampaignCallSettings, tenant_id)

    async def get_for_campaign(self, campaign_id: UUID) -> CampaignCallSettings | None:
        query = self._scoped_query().where(CampaignCallSettings.campaign_id == campaign_id)
        result = await self._db.execute(query)
        return result.scalar_one_or_none()

    async def find_by_phone(self, phone_number: str) -> CampaignCallSettings | None:
        query = select(CampaignCallSettings).where(CampaignCallSettings.phone_number == phone_number)
        result = await self._db.execute(query)
        return result.scalar_one_or_none()


class CampaignContactRepository(BaseRepository[CampaignContact]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, CampaignContact, tenant_id)

    async def list_for_campaign(
        self, campaign_id: UUID, offset: int = 0, limit: int = 50
    ) -> list[CampaignContact]:
        query = (
            self._scoped_query()
            .where(CampaignContact.campaign_id == campaign_id)
            .offset(offset)
            .limit(limit)
        )
        result = await self._db.execute(query)
        return list(result.scalars().all())

    async def count_for_campaign(self, campaign_id: UUID) -> int:
        from sqlalchemy import func

        query = select(func.count()).select_from(CampaignContact).where(
            CampaignContact.tenant_id == self._tenant_id,
            CampaignContact.campaign_id == campaign_id,
        )
        result = await self._db.execute(query)
        return int(result.scalar_one())


class AgentToolRepository(BaseRepository[AgentTool]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, AgentTool, tenant_id)

    async def list_for_agent(self, agent_id: UUID) -> list[AgentTool]:
        query = self._scoped_query().where(AgentTool.agent_id == agent_id)
        result = await self._db.execute(query)
        return list(result.scalars().all())

    async def get_for_agent_tool(self, agent_id: UUID, tool_id: str) -> AgentTool | None:
        query = self._scoped_query().where(
            AgentTool.agent_id == agent_id,
            AgentTool.tool_id == tool_id,
        )
        result = await self._db.execute(query)
        return result.scalar_one_or_none()

    async def enabled_tool_ids(self, agent_id: UUID) -> list[str]:
        rows = await self.list_for_agent(agent_id)
        return [row.tool_id for row in rows if row.enabled]


class AgentActionLogRepository(BaseRepository[AgentActionLog]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, AgentActionLog, tenant_id)

    async def list_for_call(self, call_id: UUID, limit: int = 100) -> list[AgentActionLog]:
        query = (
            self._scoped_query()
            .where(AgentActionLog.call_id == call_id)
            .order_by(AgentActionLog.created_at.desc())
            .limit(limit)
        )
        result = await self._db.execute(query)
        return list(result.scalars().all())


class PracticeSessionRepository(BaseRepository[AgentPracticeSession]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, AgentPracticeSession, tenant_id)

    async def list_recent(self, limit: int = 50) -> list[AgentPracticeSession]:
        query = self._scoped_query().order_by(AgentPracticeSession.created_at.desc()).limit(limit)
        result = await self._db.execute(query)
        return list(result.scalars().all())


class AgentEvaluationRepository(BaseRepository[AgentEvaluation]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, AgentEvaluation, tenant_id)

    async def list_for_session(self, session_id: UUID) -> list[AgentEvaluation]:
        query = (
            self._scoped_query()
            .where(AgentEvaluation.practice_session_id == session_id)
            .order_by(AgentEvaluation.created_at.desc())
        )
        result = await self._db.execute(query)
        return list(result.scalars().all())
