"""Base repository with tenant-scoped queries."""

from typing import Generic, TypeVar
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database.session import Base

ModelT = TypeVar("ModelT", bound=Base)


class BaseRepository(Generic[ModelT]):
    """Generic async repository with tenant isolation."""

    def __init__(self, db: AsyncSession, model: type[ModelT], tenant_id: UUID | None = None) -> None:
        self._db = db
        self._model = model
        self._tenant_id = tenant_id

    def _scoped_query(self):
        query = select(self._model)
        if self._tenant_id is not None and hasattr(self._model, "tenant_id"):
            query = query.where(self._model.tenant_id == self._tenant_id)
        return query

    async def get_by_id(self, entity_id: UUID) -> ModelT | None:
        query = self._scoped_query().where(self._model.id == entity_id)
        result = await self._db.execute(query)
        return result.scalar_one_or_none()

    async def list_all(self, offset: int = 0, limit: int = 20) -> list[ModelT]:
        query = self._scoped_query().offset(offset).limit(limit)
        result = await self._db.execute(query)
        return list(result.scalars().all())

    async def create(self, entity: ModelT) -> ModelT:
        self._db.add(entity)
        await self._db.flush()
        await self._db.refresh(entity)
        return entity

    async def delete(self, entity: ModelT) -> None:
        await self._db.delete(entity)
        await self._db.flush()

    async def count(self) -> int:
        from sqlalchemy import func

        subq = self._scoped_query().subquery()
        query = select(func.count()).select_from(subq)
        result = await self._db.execute(query)
        return int(result.scalar_one())

    async def update_fields(self, entity: ModelT, **fields: object) -> ModelT:
        for key, value in fields.items():
            if value is not None:
                setattr(entity, key, value)
        await self._db.flush()
        await self._db.refresh(entity)
        return entity
