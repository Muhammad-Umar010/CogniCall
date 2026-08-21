"""Subscription repository."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Subscription, SubscriptionEvent
from app.repositories.base import BaseRepository


class SubscriptionRepository(BaseRepository[Subscription]):
    def __init__(self, db: AsyncSession, tenant_id: UUID | None) -> None:
        super().__init__(db, Subscription, tenant_id)

    async def get_current(self) -> Subscription | None:
        query = self._scoped_query().order_by(Subscription.created_at.desc()).limit(1)
        result = await self._db.execute(query)
        return result.scalar_one_or_none()

    async def get_active(self) -> Subscription | None:
        query = (
            self._scoped_query()
            .where(Subscription.status.in_(["active", "trialing", "past_due", "payment_failed"]))
            .order_by(Subscription.created_at.desc())
            .limit(1)
        )
        result = await self._db.execute(query)
        return result.scalar_one_or_none()

    async def list_for_tenant(self) -> list[Subscription]:
        query = self._scoped_query().order_by(Subscription.created_at.desc())
        result = await self._db.execute(query)
        return list(result.scalars().all())

    async def has_trial_history(self) -> bool:
        query = (
            self._scoped_query()
            .where(Subscription.trial_start.is_not(None))
            .limit(1)
        )
        result = await self._db.execute(query)
        return result.scalar_one_or_none() is not None

    async def get_by_provider_subscription_unscoped(
        self, provider: str, provider_subscription_id: str
    ) -> Subscription | None:
        query = (
            select(Subscription)
            .where(Subscription.provider == provider)
            .where(Subscription.provider_subscription_id == provider_subscription_id)
            .limit(1)
        )
        result = await self._db.execute(query)
        return result.scalar_one_or_none()

    async def get_by_provider_customer_unscoped(
        self, provider: str, provider_customer_id: str
    ) -> Subscription | None:
        query = (
            select(Subscription)
            .where(Subscription.provider == provider)
            .where(Subscription.provider_customer_id == provider_customer_id)
            .order_by(Subscription.created_at.desc())
            .limit(1)
        )
        result = await self._db.execute(query)
        return result.scalar_one_or_none()

    async def get_by_tenant_unscoped(self, tenant_id: UUID) -> Subscription | None:
        query = (
            select(Subscription)
            .where(Subscription.tenant_id == tenant_id)
            .order_by(Subscription.created_at.desc())
            .limit(1)
        )
        result = await self._db.execute(query)
        return result.scalar_one_or_none()


class SubscriptionEventRepository(BaseRepository[SubscriptionEvent]):
    def __init__(self, db: AsyncSession, tenant_id: UUID | None = None) -> None:
        super().__init__(db, SubscriptionEvent, tenant_id)

    async def get_by_provider_event(
        self, provider: str, provider_event_id: str
    ) -> SubscriptionEvent | None:
        query = (
            select(SubscriptionEvent)
            .where(SubscriptionEvent.provider == provider)
            .where(SubscriptionEvent.provider_event_id == provider_event_id)
            .limit(1)
        )
        result = await self._db.execute(query)
        return result.scalar_one_or_none()
