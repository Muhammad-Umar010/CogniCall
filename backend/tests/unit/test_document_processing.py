"""Document processing tests with mocked AI client."""

import uuid
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from app.clients.ai_services import AIServicesClient, AIServicesConfigurationError
from app.models import Document
from app.modules.documents.processing import DocumentProcessingService


class MockAIClient(AIServicesClient):
    def __init__(self, fail: bool = False) -> None:
        super().__init__()
        self._fail = fail

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if self._fail:
            raise AIServicesConfigurationError("OPENAI_API_KEY is not configured")
        return [[0.1] * 1536 for _ in texts]


async def _apply_fields(entity, **fields):
    for key, value in fields.items():
        setattr(entity, key, value)
    return entity


@pytest.mark.asyncio
async def test_process_document_success(tmp_path: Path):
    file_path = tmp_path / "doc.txt"
    file_path.write_text("CogniCall provides AI voice agents for enterprise support.", encoding="utf-8")

    doc = Document(
        id=uuid.uuid4(),
        tenant_id=uuid.uuid4(),
        uploaded_by=uuid.uuid4(),
        filename="doc.txt",
        original_filename="doc.txt",
        content_type="text/plain",
        file_size_bytes=file_path.stat().st_size,
        storage_path=str(file_path),
        status="pending",
    )

    doc_repo = AsyncMock()
    doc_repo.get_by_id.return_value = doc
    doc_repo.update_fields = AsyncMock(side_effect=_apply_fields)

    chunk_repo = AsyncMock()

    service = DocumentProcessingService(AsyncMock(), doc.tenant_id, ai_client=MockAIClient())
    service._doc_repo = doc_repo
    service._chunk_repo = chunk_repo

    await service.process_document(doc.id)

    assert doc.status == "ready"
    assert doc.chunk_count > 0
    chunk_repo.create_batch.assert_called_once()


@pytest.mark.asyncio
async def test_process_document_embedding_not_configured(tmp_path: Path):
    file_path = tmp_path / "doc.txt"
    file_path.write_text("Some content", encoding="utf-8")

    doc = Document(
        id=uuid.uuid4(),
        tenant_id=uuid.uuid4(),
        uploaded_by=uuid.uuid4(),
        filename="doc.txt",
        original_filename="doc.txt",
        content_type="text/plain",
        file_size_bytes=12,
        storage_path=str(file_path),
        status="pending",
    )

    doc_repo = AsyncMock()
    doc_repo.get_by_id.return_value = doc
    doc_repo.update_fields = AsyncMock(side_effect=_apply_fields)

    service = DocumentProcessingService(AsyncMock(), doc.tenant_id, ai_client=MockAIClient(fail=True))
    service._doc_repo = doc_repo
    service._chunk_repo = AsyncMock()

    await service.process_document(doc.id)
    assert doc.status == "failed"
    assert "not configured" in (doc.processing_error or "").lower()
