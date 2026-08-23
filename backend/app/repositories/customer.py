"""Tenant-scoped customer lifecycle persistence."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enterprise import (
    Customer,
    CustomerFollowup,
    CustomerInteraction,
    CustomerJourney,
    CustomerJourneyStep,
    CustomerLifecycle,
    CustomerLifecycleEvent,
    CustomerMemory,
    CustomerPreference,
)
from app.repositories.base import BaseRepository


class CustomerRepository(BaseRepository[Customer]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, Customer, tenant_id)

    async def get_by_phone(self, phone_number: str) -> Customer | None:
        result = await self._db.execute(self._scoped_query().where(Customer.phone_number == phone_number))
        return result.scalar_one_or_none()

    async def list_page(self, *, page: int, page_size: int) -> tuple[list[Customer], int]:
        query = self._scoped_query()
        count = await self._count(query)
        result = await self._db.execute(
            query.order_by(Customer.updated_at.desc()).offset((page - 1) * page_size).limit(page_size)
        )
        return list(result.scalars().all()), count

    async def _count(self, query) -> int:
        result = await self._db.execute(select(func.count()).select_from(query.subquery()))
        return int(result.scalar_one() or 0)


class CustomerLifecycleRepository(BaseRepository[CustomerLifecycle]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, CustomerLifecycle, tenant_id)

    async def get_for_customer(self, customer_id: UUID) -> CustomerLifecycle | None:
        result = await self._db.execute(
            self._scoped_query().where(CustomerLifecycle.customer_id == customer_id)
        )
        return result.scalar_one_or_none()


class CustomerLifecycleEventRepository(BaseRepository[CustomerLifecycleEvent]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, CustomerLifecycleEvent, tenant_id)

    async def list_for_customer(self, customer_id: UUID, limit: int = 50) -> list[CustomerLifecycleEvent]:
        result = await self._db.execute(
            self._scoped_query()
            .where(CustomerLifecycleEvent.customer_id == customer_id)
            .order_by(CustomerLifecycleEvent.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_by_dedup(self, dedup_key: str) -> CustomerLifecycleEvent | None:
        result = await self._db.execute(
            self._scoped_query().where(CustomerLifecycleEvent.dedup_key == dedup_key)
        )
        return result.scalar_one_or_none()


class CustomerMemoryRepository(BaseRepository[CustomerMemory]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, CustomerMemory, tenant_id)

    async def list_for_customer(self, customer_id: UUID) -> list[CustomerMemory]:
        result = await self._db.execute(
            self._scoped_query()
            .where(CustomerMemory.customer_id == customer_id)
            .order_by(CustomerMemory.updated_at.desc())
        )
        return list(result.scalars().all())

    async def get_by_key(self, customer_id: UUID, key: str) -> CustomerMemory | None:
        result = await self._db.execute(
            self._scoped_query().where(CustomerMemory.customer_id == customer_id, CustomerMemory.key == key)
        )
        return result.scalar_one_or_none()

    async def count_for_customer(self, customer_id: UUID) -> int:
        result = await self._db.execute(
            select(func.count()).select_from(CustomerMemory).where(
                CustomerMemory.tenant_id == self._tenant_id,
                CustomerMemory.customer_id == customer_id,
            )
        )
        return int(result.scalar_one() or 0)


class CustomerPreferenceRepository(BaseRepository[CustomerPreference]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, CustomerPreference, tenant_id)

    async def get_for_customer(self, customer_id: UUID) -> CustomerPreference | None:
        result = await self._db.execute(
            self._scoped_query().where(CustomerPreference.customer_id == customer_id)
        )
        return result.scalar_one_or_none()


class CustomerJourneyRepository(BaseRepository[CustomerJourney]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, CustomerJourney, tenant_id)

    async def get_by_idempotency(self, key: str) -> CustomerJourney | None:
        result = await self._db.execute(
            self._scoped_query().where(CustomerJourney.idempotency_key == key)
        )
        return result.scalar_one_or_none()

    async def list_for_customer(self, customer_id: UUID) -> list[CustomerJourney]:
        result = await self._db.execute(
            self._scoped_query()
            .where(CustomerJourney.customer_id == customer_id)
            .order_by(CustomerJourney.created_at.desc())
        )
        return list(result.scalars().all())

    async def list_active(self, limit: int = 50) -> list[CustomerJourney]:
        result = await self._db.execute(
            self._scoped_query()
            .where(CustomerJourney.status.in_(("active", "waiting", "paused")))
            .order_by(CustomerJourney.updated_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_due(self, limit: int = 25) -> list[CustomerJourney]:
        now = datetime.now(UTC)
        result = await self._db.execute(
            select(CustomerJourney).where(
                CustomerJourney.tenant_id == self._tenant_id,
                CustomerJourney.status.in_(("active", "waiting")),
                (CustomerJourney.scheduled_at.is_(None)) | (CustomerJourney.scheduled_at <= now),
            ).limit(limit)
        )
        return list(result.scalars().all())


class CustomerJourneyStepRepository(BaseRepository[CustomerJourneyStep]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, CustomerJourneyStep, tenant_id)

    async def list_for_journey(self, journey_id: UUID) -> list[CustomerJourneyStep]:
        result = await self._db.execute(
            self._scoped_query()
            .where(CustomerJourneyStep.journey_id == journey_id)
            .order_by(CustomerJourneyStep.sequence.asc())
        )
        return list(result.scalars().all())


class CustomerFollowupRepository(BaseRepository[CustomerFollowup]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, CustomerFollowup, tenant_id)

    async def get_by_idempotency(self, key: str) -> CustomerFollowup | None:
        result = await self._db.execute(
            self._scoped_query().where(CustomerFollowup.idempotency_key == key)
        )
        return result.scalar_one_or_none()

    async def list_for_customer(self, customer_id: UUID) -> list[CustomerFollowup]:
        result = await self._db.execute(
            self._scoped_query()
            .where(CustomerFollowup.customer_id == customer_id)
            .order_by(CustomerFollowup.scheduled_at.asc())
        )
        return list(result.scalars().all())

    async def list_due(self, limit: int = 25) -> list[CustomerFollowup]:
        now = datetime.now(UTC)
        result = await self._db.execute(
            select(CustomerFollowup).where(
                CustomerFollowup.tenant_id == self._tenant_id,
                CustomerFollowup.status == "scheduled",
                CustomerFollowup.scheduled_at <= now,
            ).limit(limit)
        )
        return list(result.scalars().all())

    async def list_upcoming(self, limit: int = 50) -> list[CustomerFollowup]:
        result = await self._db.execute(
            self._scoped_query()
            .where(CustomerFollowup.status.in_(("scheduled", "blocked")))
            .order_by(CustomerFollowup.scheduled_at.asc())
            .limit(limit)
        )
        return list(result.scalars().all())


class CustomerInteractionRepository(BaseRepository[CustomerInteraction]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, CustomerInteraction, tenant_id)

    async def list_for_customer(self, customer_id: UUID, limit: int = 100) -> list[CustomerInteraction]:
        result = await self._db.execute(
            self._scoped_query()
            .where(CustomerInteraction.customer_id == customer_id)
            .order_by(CustomerInteraction.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def recent_outbound_count(self, customer_id: UUID, hours: int = 24) -> int:
        cutoff = datetime.now(UTC) - timedelta(hours=hours)
        result = await self._db.execute(
            select(func.count()).select_from(CustomerInteraction).where(
                CustomerInteraction.tenant_id == self._tenant_id,
                CustomerInteraction.customer_id == customer_id,
                CustomerInteraction.event_type.in_(("customer.notified", "customer.called", "customer.emailed")),
                CustomerInteraction.created_at >= cutoff,
            )
        )
        return int(result.scalar_one() or 0)
