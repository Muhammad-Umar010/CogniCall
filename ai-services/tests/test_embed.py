"""Embedding endpoint tests."""

import pytest


@pytest.mark.asyncio
async def test_embed_endpoint(client):
    response = await client.post(
        "/api/v1/embed",
        json={"texts": ["hello", "world"]},
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data["embeddings"]) == 2
    assert data["dimensions"] == 3


@pytest.mark.asyncio
async def test_embed_missing_credentials(fake_redis, unconfigured_llm):
    from httpx import ASGITransport, AsyncClient
    from unittest.mock import patch

    from app.api.deps import reset_ai_service
    from app.main import app
    from app.providers.factory import reset_providers, set_providers
    from tests.conftest import MockSTTProvider, MockTTSProvider

    reset_providers()
    reset_ai_service()
    set_providers(llm=unconfigured_llm, stt=MockSTTProvider(), tts=MockTTSProvider())

    with patch("app.services.conversation.get_redis", return_value=fake_redis):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            response = await ac.post(
                "/api/v1/embed",
                json={"texts": ["hello"]},
                headers={"X-Internal-Token": "test-internal-key"},
            )

    assert response.status_code == 503
    reset_providers()
    reset_ai_service()
