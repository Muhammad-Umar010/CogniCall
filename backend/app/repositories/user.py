"""User repository."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, User, tenant_id)

    async def get_by_email(self, email: str) -> User | None:
        query = select(User).where(User.email == email)
        result = await self._db.execute(query)
        return result.scalar_one_or_none()

    async def get_by_id_unscoped(self, user_id: UUID) -> User | None:
        query = select(User).where(User.id == user_id)
        result = await self._db.execute(query)
        return result.scalar_one_or_none()

    async def list_by_tenant(self) -> list[User]:
        return await self.list_all(limit=100)
