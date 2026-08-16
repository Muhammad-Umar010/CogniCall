"""Call event repository."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CallEvent


class CallEventRepository:
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        self._db = db
        self._tenant_id = tenant_id

    async def list_by_call(self, call_id: UUID, limit: int = 200) -> list[CallEvent]:
        query = (
            select(CallEvent)
            .where(
                CallEvent.tenant_id == self._tenant_id,
                CallEvent.call_id == call_id,
            )
            .order_by(CallEvent.created_at)
            .limit(limit)
        )
        result = await self._db.execute(query)
        return list(result.scalars().all())
