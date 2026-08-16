"""Knowledge retrieval integration tests — requires pgvector database."""

import uuid
from pathlib import Path

import pytest

from app.clients.ai_services import AIServicesClient
from app.core.database.session import async_session_factory
from app.models import Document, Tenant, User
from app.modules.documents.processing import DocumentProcessingService
from app.modules.knowledge.service import KnowledgeService


class FixedEmbeddingClient(AIServicesClient):
    """Returns deterministic embeddings for testing similarity."""

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            base = [0.0] * 1536
            for index, char in enumerate(text[:20]):
                base[index % 1536] = ord(char) / 255.0
            vectors.append(base)
        return vectors

    async def embed_query(self, text: str) -> list[float]:
        vectors = await self.embed_texts([text])
        return vectors[0]


async def _create_tenant_user(session, slug: str) -> tuple[Tenant, User]:
    tenant = Tenant(id=uuid.uuid4(), name=f"Org {slug}", slug=slug, plan="free", is_active=True)
    user = User(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        email=f"{slug}@example.com",
        hashed_password="x",
        full_name="Test User",
        role="owner",
        is_active=True,
    )
    session.add(tenant)
    session.add(user)
    await session.flush()
    return tenant, user


@pytest.mark.asyncio
async def test_vector_search_tenant_isolation(tmp_path: Path):
    async with async_session_factory() as session:
        tenant_a, user_a = await _create_tenant_user(session, f"t-a-{uuid.uuid4().hex[:6]}")
        tenant_b, user_b = await _create_tenant_user(session, f"t-b-{uuid.uuid4().hex[:6]}")

        file_a = tmp_path / "a.txt"
        file_a.write_text("Tenant A secret phrase about billing refunds", encoding="utf-8")
        file_b = tmp_path / "b.txt"
        file_b.write_text("Tenant B secret phrase about shipping logistics", encoding="utf-8")

        doc_a = Document(
            tenant_id=tenant_a.id,
            uploaded_by=user_a.id,
            filename="a.txt",
            original_filename="a.txt",
            content_type="text/plain",
            file_size_bytes=file_a.stat().st_size,
            storage_path=str(file_a),
            status="pending",
        )
        doc_b = Document(
            tenant_id=tenant_b.id,
            uploaded_by=user_b.id,
            filename="b.txt",
            original_filename="b.txt",
            content_type="text/plain",
            file_size_bytes=file_b.stat().st_size,
            storage_path=str(file_b),
            status="pending",
        )
        session.add(doc_a)
        session.add(doc_b)
        await session.flush()

        client = FixedEmbeddingClient()
        await DocumentProcessingService(session, tenant_a.id, ai_client=client).process_document(doc_a.id)
        await DocumentProcessingService(session, tenant_b.id, ai_client=client).process_document(doc_b.id)
        await session.commit()

        service_a = KnowledgeService(session, tenant_a.id, ai_client=client)
        hits_a = await service_a.search("billing refunds")
        assert hits_a["results"], hits_a
        assert all(hit["document_id"] == str(doc_a.id) for hit in hits_a["results"])

        service_b = KnowledgeService(session, tenant_b.id, ai_client=client)
        hits_b = await service_b.search("billing refunds")
        assert all(hit["document_id"] != str(doc_a.id) for hit in hits_b["results"])
