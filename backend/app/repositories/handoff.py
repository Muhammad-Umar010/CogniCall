"""Handoff queue repository."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import HandoffQueueItem
from app.repositories.base import BaseRepository


class HandoffRepository(BaseRepository[HandoffQueueItem]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, HandoffQueueItem, tenant_id)

    async def get_by_call_id(self, call_id: UUID) -> HandoffQueueItem | None:
        query = self._scoped_query().where(HandoffQueueItem.call_id == call_id)
        result = await self._db.execute(query)
        return result.scalar_one_or_none()

    async def list_pending(self) -> list[HandoffQueueItem]:
        query = (
            self._scoped_query()
            .where(HandoffQueueItem.status == "pending")
            .order_by(HandoffQueueItem.created_at.asc())
        )
        result = await self._db.execute(query)
        return list(result.scalars().all())
