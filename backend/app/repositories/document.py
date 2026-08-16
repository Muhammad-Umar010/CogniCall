"""Document repository."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Document
from app.repositories.base import BaseRepository


class DocumentRepository(BaseRepository[Document]):
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(db, Document, tenant_id)
