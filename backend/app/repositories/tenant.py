"""Tenant repository."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Tenant
from app.repositories.base import BaseRepository


class TenantRepository(BaseRepository[Tenant]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, Tenant)

    async def get_by_slug(self, slug: str) -> Tenant | None:
        query = select(Tenant).where(Tenant.slug == slug)
        result = await self._db.execute(query)
        return result.scalar_one_or_none()

    async def get_by_id_unscoped(self, tenant_id: UUID) -> Tenant | None:
        query = select(Tenant).where(Tenant.id == tenant_id)
        result = await self._db.execute(query)
        return result.scalar_one_or_none()
