"""Document processing pipeline — extract, chunk, embed, store."""

from pathlib import Path
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.ai_services import AIServicesClient, AIServicesConfigurationError
from app.core.config.settings import settings
from app.core.logging.setup import get_logger
from app.modules.documents.chunking import chunk_text
from app.modules.documents.extraction import TextExtractionError, extract_text_from_file
from app.repositories.document import DocumentRepository
from app.repositories.document_chunk import DocumentChunkRepository

logger = get_logger(__name__)


class DocumentProcessingService:
    """Processes uploaded documents into searchable vector chunks."""

    def __init__(
        self,
        db: AsyncSession,
        tenant_id: UUID,
        ai_client: AIServicesClient | None = None,
    ) -> None:
        self._db = db
        self._tenant_id = tenant_id
        self._doc_repo = DocumentRepository(db, tenant_id)
        self._chunk_repo = DocumentChunkRepository(db, tenant_id)
        self._ai = ai_client or AIServicesClient()

    async def process_document(self, document_id: UUID) -> None:
        doc = await self._doc_repo.get_by_id(document_id)
        if doc is None:
            logger.warning("Document not found for processing", document_id=str(document_id))
            return

        await self._doc_repo.update_fields(
            doc,
            status="processing",
            processing_error=None,
        )

        try:
            text = extract_text_from_file(Path(doc.storage_path), doc.content_type)
            chunks = chunk_text(text)
            if not chunks:
                raise TextExtractionError("Document produced no text chunks after extraction")

            embeddings = await self._ai.embed_texts(chunks)
            if len(embeddings) != len(chunks):
                raise RuntimeError("Embedding count mismatch")

            for vector in embeddings:
                if len(vector) != settings.EMBEDDING_DIMENSIONS:
                    raise RuntimeError(
                        f"Expected embedding dimension {settings.EMBEDDING_DIMENSIONS}, got {len(vector)}"
                    )

            await self._chunk_repo.delete_for_document(document_id)
            batch = [(index, content, vector) for index, (content, vector) in enumerate(zip(chunks, embeddings))]
            await self._chunk_repo.create_batch(document_id, batch)

            await self._doc_repo.update_fields(
                doc,
                status="ready",
                chunk_count=len(chunks),
                processing_error=None,
            )
            logger.info(
                "Document processed",
                document_id=str(document_id),
                tenant_id=str(self._tenant_id),
                chunk_count=len(chunks),
            )
        except AIServicesConfigurationError as exc:
            await self._mark_failed(doc, f"Embedding service not configured: {exc.message}")
        except TextExtractionError as exc:
            await self._mark_failed(doc, str(exc))
        except Exception as exc:
            logger.exception("Document processing failed", document_id=str(document_id))
            await self._mark_failed(doc, "Document processing failed. Check file format and try again.")

    async def _mark_failed(self, doc, message: str) -> None:
        await self._doc_repo.update_fields(
            doc,
            status="failed",
            processing_error=message[:2000],
        )
