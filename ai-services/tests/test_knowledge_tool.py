"""Knowledge search tool tests."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.tools.knowledge import KnowledgeSearchTool


@pytest.mark.asyncio
async def test_knowledge_search_requires_tenant():
    tool = KnowledgeSearchTool()
    with pytest.raises(RuntimeError, match="tenant"):
        await tool.execute({"query": "billing policy"})


@pytest.mark.asyncio
async def test_knowledge_search_returns_results():
    tool = KnowledgeSearchTool()
    mock_response = MagicMock()
    mock_response.raise_for_status = MagicMock()
    mock_response.json.return_value = {
        "query": "refund policy",
        "results": [
            {
                "chunk_id": "1",
                "document_id": "d1",
                "document_name": "policy.pdf",
                "chunk_index": 0,
                "content": "Refunds are available within 30 days.",
                "similarity": 0.91,
            }
        ],
        "message": None,
    }

    with patch("httpx.AsyncClient") as mock_client:
        instance = mock_client.return_value.__aenter__.return_value
        instance.post = AsyncMock(return_value=mock_response)

        result = await tool.execute(
            {"query": "refund policy"},
            context={"tenant_id": "tenant-123"},
        )

    assert "Refunds are available" in result
    assert "policy.pdf" in result
