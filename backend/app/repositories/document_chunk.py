"""Document chunk repository with vector search."""

import uuid
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config.settings import settings
from app.models import Document, DocumentChunk


class DocumentChunkRepository:
    """Tenant-scoped chunk storage and similarity search."""

    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        self._db = db
        self._tenant_id = tenant_id

    async def delete_for_document(self, document_id: UUID) -> None:
        await self._db.execute(
            delete(DocumentChunk).where(
                DocumentChunk.tenant_id == self._tenant_id,
                DocumentChunk.document_id == document_id,
            )
        )
        await self._db.flush()

    async def create_batch(
        self,
        document_id: UUID,
        chunks: list[tuple[int, str, list[float]]],
    ) -> None:
        for chunk_index, content, embedding in chunks:
            self._db.add(
                DocumentChunk(
                    id=uuid.uuid4(),
                    tenant_id=self._tenant_id,
                    document_id=document_id,
                    chunk_index=chunk_index,
                    content=content,
                    embedding=embedding,
                )
            )
        await self._db.flush()

    async def similarity_search(
        self,
        query_embedding: list[float],
        *,
        top_k: int | None = None,
        document_ids: list[UUID] | None = None,
    ) -> list[dict]:
        """Cosine similarity search scoped to tenant and ready documents."""
        limit = top_k or settings.KNOWLEDGE_TOP_K
        distance = DocumentChunk.embedding.cosine_distance(query_embedding).label("distance")

        query = (
            select(
                DocumentChunk.id,
                DocumentChunk.document_id,
                DocumentChunk.chunk_index,
                DocumentChunk.content,
                Document.original_filename,
                distance,
            )
            .join(Document, Document.id == DocumentChunk.document_id)
            .where(
                DocumentChunk.tenant_id == self._tenant_id,
                Document.status == "ready",
            )
            .order_by(distance)
            .limit(limit)
        )

        if document_ids:
            query = query.where(DocumentChunk.document_id.in_(document_ids))

        result = await self._db.execute(query)
        rows = result.all()

        threshold = settings.KNOWLEDGE_SIMILARITY_THRESHOLD
        hits: list[dict] = []
        for row in rows:
            # cosine_distance: 0 = identical, 2 = opposite; similarity ≈ 1 - distance
            similarity = 1.0 - float(row.distance)
            if similarity < threshold:
                continue
            hits.append(
                {
                    "chunk_id": str(row.id),
                    "document_id": str(row.document_id),
                    "document_name": row.original_filename,
                    "chunk_index": row.chunk_index,
                    "content": row.content,
                    "similarity": round(similarity, 4),
                }
            )
        return hits
