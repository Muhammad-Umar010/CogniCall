"""Document/knowledge base Pydantic schemas."""

from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import TimestampSchema


class DocumentResponse(TimestampSchema):
    id: UUID
    tenant_id: UUID
    uploaded_by: UUID
    filename: str
    original_filename: str
    content_type: str
    file_size_bytes: int
    status: str
    chunk_count: int = 0
    processing_error: str | None = None


class DocumentUploadResponse(DocumentResponse):
    message: str = Field(default="Document uploaded. Processing started.")
