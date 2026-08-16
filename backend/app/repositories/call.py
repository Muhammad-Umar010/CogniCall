"""Call repository."""

from uuid import UUID

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Call
from app.modules.calls.schemas import CallListFilters
from app.repositories.base import BaseRepository


class CallRepository(BaseRepository[Call]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, Call, tenant_id)

    def _apply_filters(self, query, filters: CallListFilters):
        if filters.agent_id:
            query = query.where(Call.agent_id == filters.agent_id)
        if filters.direction:
            query = query.where(Call.direction == filters.direction)
        if filters.status:
            query = query.where(Call.status == filters.status)
        return query

    async def list_filtered(self, filters: CallListFilters) -> tuple[list[Call], int]:
        base = self._apply_filters(self._scoped_query(), filters)
        count_query = select(func.count()).select_from(base.subquery())
        total = int((await self._db.execute(count_query)).scalar_one())
        offset = (filters.page - 1) * filters.page_size
        query = (
            self._apply_filters(self._scoped_query(), filters)
            .order_by(desc(Call.created_at))
            .offset(offset)
            .limit(filters.page_size)
        )
        result = await self._db.execute(query)
        return list(result.scalars().all()), total

    async def list_by_agent(self, agent_id: UUID, limit: int = 20) -> list[Call]:
        query = (
            self._scoped_query()
            .where(Call.agent_id == agent_id)
            .order_by(Call.created_at.desc())
            .limit(limit)
        )
        result = await self._db.execute(query)
        return list(result.scalars().all())

    async def list_by_status(self, status: str) -> list[Call]:
        query = self._scoped_query().where(Call.status == status)
        result = await self._db.execute(query)
        return list(result.scalars().all())
