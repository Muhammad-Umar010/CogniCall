"""Document/knowledge base API routes."""

from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, File, UploadFile, status

from app.api.deps import AdminUser, CurrentUser, DbSession
from app.modules.documents.schemas import DocumentResponse, DocumentUploadResponse
from app.modules.documents.service import DocumentService

router = APIRouter()


@router.get("/", response_model=list[DocumentResponse])
async def list_documents(user: CurrentUser, db: DbSession) -> list[DocumentResponse]:
    return await DocumentService(db, user.tenant_id, user).list_documents()


@router.post("/", response_model=DocumentUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    user: CurrentUser,
    db: DbSession,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
) -> DocumentUploadResponse:
    return await DocumentService(db, user.tenant_id, user).upload_document(file, background_tasks)


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(document_id: UUID, user: CurrentUser, db: DbSession) -> DocumentResponse:
    return await DocumentService(db, user.tenant_id, user).get_document(document_id)


@router.post("/{document_id}/process", response_model=DocumentResponse)
async def reprocess_document(document_id: UUID, user: CurrentUser, db: DbSession) -> DocumentResponse:
    return await DocumentService(db, user.tenant_id, user).process_document(document_id)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(document_id: UUID, user: AdminUser, db: DbSession) -> None:
    await DocumentService(db, user.tenant_id, user).delete_document(document_id)
