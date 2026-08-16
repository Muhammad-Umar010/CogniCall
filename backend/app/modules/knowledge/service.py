"""Knowledge retrieval service."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.ai_services import AIServicesClient, AIServicesConfigurationError
from app.core.config.settings import settings
from app.repositories.document_chunk import DocumentChunkRepository


class KnowledgeService:
    """Tenant-scoped semantic search over document chunks."""

    def __init__(
        self,
        db: AsyncSession,
        tenant_id: UUID,
        ai_client: AIServicesClient | None = None,
    ) -> None:
        self._db = db
        self._tenant_id = tenant_id
        self._chunks = DocumentChunkRepository(db, tenant_id)
        self._ai = ai_client or AIServicesClient()

    async def search(
        self,
        query: str,
        *,
        top_k: int | None = None,
        document_ids: list[UUID] | None = None,
    ) -> dict:
        if not query.strip():
            return {"query": query, "results": [], "message": "Query is empty"}

        try:
            embedding = await self._ai.embed_query(query.strip())
        except AIServicesConfigurationError as exc:
            return {
                "query": query,
                "results": [],
                "message": f"Embedding service not configured: {exc.message}",
            }

        results = await self._chunks.similarity_search(
            embedding,
            top_k=top_k or settings.KNOWLEDGE_TOP_K,
            document_ids=document_ids,
        )

        if not results:
            return {
                "query": query,
                "results": [],
                "message": "No relevant knowledge found for this query.",
            }

        return {"query": query, "results": results, "message": None}
