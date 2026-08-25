"""API integration tests with mocked providers."""

import io
from unittest.mock import patch

import pytest

from app.api.deps import reset_ai_service
from app.providers.factory import reset_providers, set_providers
from tests.conftest import FakeRedis, MockLLMProvider, MockSTTProvider, MockTTSProvider


@pytest.mark.asyncio
async def test_chat_valid_request(client, mock_llm: MockLLMProvider):
    response = await client.post(
        "/api/v1/chat",
        json={"messages": [{"role": "user", "content": "Hello"}]},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["content"] == "Hello from mock LLM"
    assert data["model"] == "mock-model"
    assert mock_llm.last_messages is not None
    assert mock_llm.last_messages[-1].content == "Hello"


@pytest.mark.asyncio
async def test_chat_invalid_request(client):
    response = await client.post("/api/v1/chat", json={"messages": []})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_agent_execute_integration(client, mock_llm: MockLLMProvider):
    response = await client.post(
        "/api/v1/agent/execute",
        json={
            "user_message": "What is CogniCall?",
            "system_prompt": "You are a helpful assistant.",
            "agent_id": "agent-123",
            "tenant_id": "tenant-456",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "conversation_id" in data
    assert data["content"] == "Hello from mock LLM"
    assert mock_llm.last_messages is not None
    roles = [m.role for m in mock_llm.last_messages]
    assert "system" in roles
    assert "user" in roles


@pytest.mark.asyncio
async def test_transcribe_with_file(client):
    audio = b"RIFF....WAV..."
    response = await client.post(
        "/api/v1/transcribe",
        files={"file": ("test.wav", io.BytesIO(audio), "audio/wav")},
        data={"language": "en"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["text"] == "hello world"
    assert data["confidence"] == 0.95


@pytest.mark.asyncio
async def test_transcribe_missing_audio(client):
    response = await client.post("/api/v1/transcribe", data={"language": "en"})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_synthesize_valid_request(client):
    response = await client.post(
        "/api/v1/synthesize",
        json={"text": "Hello there", "voice_id": "voice-1"},
    )
    assert response.status_code == 200
    assert response.content == b"fake-audio-bytes"
    assert response.headers["content-type"].startswith("audio/mpeg")


@pytest.mark.asyncio
async def test_voice_session_start(client):
    response = await client.post(
        "/api/v1/voice-agent/session",
        json={
            "agent_id": "agent-1",
            "call_id": "call-1",
            "system_prompt": "You are a voice agent.",
            "voice_id": "voice-1",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ready"
    assert data["session_id"]


@pytest.mark.asyncio
async def test_missing_llm_credentials_returns_503(fake_redis: FakeRedis):
    reset_providers()
    reset_ai_service()
    unconfigured = MockLLMProvider(configured=False)
    set_providers(llm=unconfigured, stt=MockSTTProvider(), tts=MockTTSProvider())
    from httpx import ASGITransport, AsyncClient
    from app.main import app

    with patch("app.services.conversation.get_redis", return_value=fake_redis):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            response = await ac.post(
                "/api/v1/chat",
                json={"messages": [{"role": "user", "content": "Hi"}]},
                headers={"X-Internal-Token": "test-internal-key"},
            )
    assert response.status_code == 503
    assert response.json()["code"] == "PROVIDER_NOT_CONFIGURED"
    reset_providers()
    reset_ai_service()


@pytest.mark.asyncio
async def test_internal_auth_when_configured(client):
    from app.core.config import settings

    original = settings.INTERNAL_API_KEY
    settings.INTERNAL_API_KEY = "test-secret-key"
    try:
        response = await client.post(
            "/api/v1/chat",
            json={"messages": [{"role": "user", "content": "Hi"}]},
        )
        assert response.status_code == 401

        response = await client.post(
            "/api/v1/chat",
            json={"messages": [{"role": "user", "content": "Hi"}]},
            headers={"X-Internal-Token": "test-secret-key"},
        )
        assert response.status_code == 200
    finally:
        settings.INTERNAL_API_KEY = original


def test_production_secrets_fail_closed():
    from types import SimpleNamespace

    from app.core.config import validate_ai_runtime_secrets

    validate_ai_runtime_secrets(SimpleNamespace(APP_ENV="development", INTERNAL_API_KEY="", JWT_SECRET_KEY=""))
    with pytest.raises(RuntimeError, match="INTERNAL_API_KEY"):
        validate_ai_runtime_secrets(
            SimpleNamespace(APP_ENV="production", INTERNAL_API_KEY="", JWT_SECRET_KEY="a" * 32)
        )
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        validate_ai_runtime_secrets(
            SimpleNamespace(
                APP_ENV="production",
                INTERNAL_API_KEY="long-enough-internal",
                JWT_SECRET_KEY="change-me",
            )
        )
    with pytest.raises(RuntimeError, match="REDIS_URL"):
        validate_ai_runtime_secrets(
            SimpleNamespace(
                APP_ENV="production",
                INTERNAL_API_KEY="long-enough-internal",
                JWT_SECRET_KEY="a" * 32,
                REDIS_URL="",
            )
        )
    validate_ai_runtime_secrets(
        SimpleNamespace(
            APP_ENV="production",
            INTERNAL_API_KEY="long-enough-internal",
            JWT_SECRET_KEY="a" * 32,
            REDIS_URL="redis://localhost:6379/1",
        )
    )
