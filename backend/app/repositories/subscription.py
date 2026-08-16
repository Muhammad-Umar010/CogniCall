"""Subscription repository."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Subscription
from app.repositories.base import BaseRepository


class SubscriptionRepository(BaseRepository[Subscription]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, Subscription, tenant_id)

    async def get_active(self) -> Subscription | None:
        query = (
            self._scoped_query()
            .where(Subscription.status.in_(["active", "trialing"]))
            .order_by(Subscription.created_at.desc())
            .limit(1)
        )
        result = await self._db.execute(query)
        return result.scalar_one_or_none()
