"""Document/knowledge base service layer."""

import uuid
from pathlib import Path
from uuid import UUID

from fastapi import BackgroundTasks, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config.settings import settings
from app.core.database.session import async_session_factory
from app.core.exceptions.handlers import ForbiddenError, NotFoundError
from app.models import Document, User
from app.modules.documents.processing import DocumentProcessingService
from app.modules.documents.schemas import DocumentResponse, DocumentUploadResponse
from app.repositories.document import DocumentRepository


async def _run_document_processing(document_id: UUID, tenant_id: UUID) -> None:
    async with async_session_factory() as db:
        try:
            await DocumentProcessingService(db, tenant_id).process_document(document_id)
            await db.commit()
        except Exception:
            await db.rollback()
            raise


class DocumentService:
    """Document metadata, storage, and RAG processing."""

    def __init__(self, db: AsyncSession, tenant_id: UUID, user: User) -> None:
        self._db = db
        self._tenant_id = tenant_id
        self._user = user
        self._repo = DocumentRepository(db, tenant_id)
        self._upload_dir = Path(settings.DOCUMENTS_UPLOAD_DIR)

    def _to_response(self, doc: Document) -> DocumentResponse:
        return DocumentResponse.model_validate(doc)

    async def list_documents(self) -> list[DocumentResponse]:
        docs = await self._repo.list_all(limit=100)
        return [self._to_response(d) for d in docs]

    async def get_document(self, document_id: UUID) -> DocumentResponse:
        doc = await self._repo.get_by_id(document_id)
        if doc is None:
            raise NotFoundError("Document", str(document_id))
        return self._to_response(doc)

    async def upload_document(
        self,
        file: UploadFile,
        background_tasks: BackgroundTasks,
    ) -> DocumentUploadResponse:
        if file.content_type not in settings.ALLOWED_DOCUMENT_TYPES:
            raise ForbiddenError(
                f"File type '{file.content_type}' not allowed. "
                f"Allowed: {', '.join(settings.ALLOWED_DOCUMENT_TYPES)}"
            )
        content = await file.read()
        max_bytes = settings.MAX_DOCUMENT_SIZE_MB * 1024 * 1024
        if len(content) > max_bytes:
            raise ForbiddenError(f"File exceeds maximum size of {settings.MAX_DOCUMENT_SIZE_MB}MB")

        self._upload_dir.mkdir(parents=True, exist_ok=True)
        stored_name = f"{uuid.uuid4()}_{file.filename}"
        storage_path = self._upload_dir / stored_name
        storage_path.write_bytes(content)

        doc = Document(
            tenant_id=self._tenant_id,
            uploaded_by=self._user.id,
            filename=stored_name,
            original_filename=file.filename or stored_name,
            content_type=file.content_type or "application/octet-stream",
            file_size_bytes=len(content),
            storage_path=str(storage_path),
            status="pending",
        )
        created = await self._repo.create(doc)
        background_tasks.add_task(_run_document_processing, created.id, self._tenant_id)
        base = self._to_response(created)
        return DocumentUploadResponse(
            **base.model_dump(),
            message="Document uploaded. Processing started.",
        )

    async def process_document(self, document_id: UUID) -> DocumentResponse:
        doc = await self._repo.get_by_id(document_id)
        if doc is None:
            raise NotFoundError("Document", str(document_id))
        await DocumentProcessingService(self._db, self._tenant_id).process_document(document_id)
        refreshed = await self._repo.get_by_id(document_id)
        assert refreshed is not None
        return self._to_response(refreshed)

    async def delete_document(self, document_id: UUID) -> None:
        doc = await self._repo.get_by_id(document_id)
        if doc is None:
            raise NotFoundError("Document", str(document_id))
        path = Path(doc.storage_path)
        if path.exists():
            path.unlink()
        await self._repo.delete(doc)
