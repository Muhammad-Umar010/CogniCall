"""Agent repository."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Agent
from app.repositories.base import BaseRepository


class AgentRepository(BaseRepository[Agent]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, Agent, tenant_id)

    async def list_active(self) -> list[Agent]:
        query = self._scoped_query().where(Agent.is_active.is_(True))
        result = await self._db.execute(query)
        return list(result.scalars().all())

    async def count_by_tenant(self) -> int:
        query = select(Agent).where(Agent.tenant_id == self._tenant_id)
        result = await self._db.execute(query)
        return len(list(result.scalars().all()))
