"""Integration repository."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Integration
from app.repositories.base import BaseRepository


class IntegrationRepository(BaseRepository[Integration]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, Integration, tenant_id)

    async def get_by_provider(self, provider: str) -> Integration | None:
        query = self._scoped_query().where(Integration.provider == provider)
        result = await self._db.execute(query)
        return result.scalar_one_or_none()

    async def list_all_unpaginated(self) -> list[Integration]:
        result = await self._db.execute(self._scoped_query())
        return list(result.scalars().all())
