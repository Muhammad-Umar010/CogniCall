"""CRM data access."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CrmContactLink, CrmIntegration, CrmSyncJob
from app.repositories.base import BaseRepository


class CrmIntegrationRepository(BaseRepository[CrmIntegration]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, CrmIntegration, tenant_id)

    async def get_by_provider(self, provider: str) -> CrmIntegration | None:
        query = self._scoped_query().where(CrmIntegration.provider == provider)
        result = await self._db.execute(query)
        return result.scalar_one_or_none()

    async def list_connected(self) -> list[CrmIntegration]:
        query = self._scoped_query().where(CrmIntegration.status == "connected")
        result = await self._db.execute(query)
        return list(result.scalars().all())

    async def list_all(self) -> list[CrmIntegration]:
        result = await self._db.execute(self._scoped_query())
        return list(result.scalars().all())


class CrmContactLinkRepository(BaseRepository[CrmContactLink]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, CrmContactLink, tenant_id)

    async def get_by_phone(
        self, crm_integration_id: UUID, phone_number: str
    ) -> CrmContactLink | None:
        query = (
            self._scoped_query()
            .where(CrmContactLink.crm_integration_id == crm_integration_id)
            .where(CrmContactLink.phone_number == phone_number)
            .limit(1)
        )
        result = await self._db.execute(query)
        return result.scalar_one_or_none()

    async def get_for_call(
        self, call_id: UUID, crm_integration_id: UUID | None = None
    ) -> list[CrmContactLink]:
        query = self._scoped_query().where(CrmContactLink.call_id == call_id)
        if crm_integration_id is not None:
            query = query.where(CrmContactLink.crm_integration_id == crm_integration_id)
        result = await self._db.execute(query)
        return list(result.scalars().all())


class CrmSyncJobRepository(BaseRepository[CrmSyncJob]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, CrmSyncJob, tenant_id)

    async def get_for_call_integration(
        self, call_id: UUID, crm_integration_id: UUID
    ) -> CrmSyncJob | None:
        query = (
            self._scoped_query()
            .where(CrmSyncJob.call_id == call_id)
            .where(CrmSyncJob.crm_integration_id == crm_integration_id)
            .limit(1)
        )
        result = await self._db.execute(query)
        return result.scalar_one_or_none()

    async def list_for_call(self, call_id: UUID) -> list[CrmSyncJob]:
        query = (
            self._scoped_query()
            .where(CrmSyncJob.call_id == call_id)
            .order_by(CrmSyncJob.created_at.desc())
        )
        result = await self._db.execute(query)
        return list(result.scalars().all())
