"""Shared test fixtures and mocks."""

from __future__ import annotations

import json
import os
from collections import defaultdict
from typing import Any
from unittest.mock import patch

os.environ.setdefault("INTERNAL_API_KEY", "test-internal-key")
os.environ.setdefault("AUTH_RATE_LIMIT_DISABLED", "true")

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.deps import reset_ai_service
from app.main import app
from app.providers.factory import reset_providers, set_providers
from app.providers.protocols import (
    LLMCompletionOptions,
    LLMCompletionResult,
    LLMMessage,
    LLMProvider,
    STTProvider,
    SynthesisResult,
    TranscriptionResult,
    TTSProvider,
)


class FakeRedis:
    """Minimal in-memory Redis for conversation tests."""

    def __init__(self) -> None:
        self._strings: dict[str, str] = {}
        self._lists: dict[str, list[str]] = defaultdict(list)
        self._expiries: dict[str, int] = {}

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        self._strings[key] = value
        if ex is not None:
            self._expiries[key] = ex

    async def get(self, key: str) -> str | None:
        return self._strings.get(key)

    async def exists(self, key: str) -> int:
        return 1 if key in self._strings or key in self._lists else 0

    async def lrange(self, key: str, start: int, end: int) -> list[str]:
        items = self._lists.get(key, [])
        if end == -1:
            end = len(items) - 1
        return items[start : end + 1]

    async def rpush(self, key: str, value: str) -> None:
        self._lists[key].append(value)

    async def expire(self, key: str, seconds: int) -> None:
        self._expiries[key] = seconds

    async def llen(self, key: str) -> int:
        return len(self._lists.get(key, []))

    async def ltrim(self, key: str, start: int, end: int) -> None:
        items = self._lists.get(key, [])
        self._lists[key] = items[start : end + 1]

    async def delete(self, *keys: str) -> None:
        for key in keys:
            self._strings.pop(key, None)
            self._lists.pop(key, None)
            self._expiries.pop(key, None)

    async def ping(self) -> bool:
        return True

    async def incrby(self, key: str, amount: int = 1) -> int:
        current = int(self._strings.get(key, 0) or 0) + int(amount)
        self._strings[key] = str(current)
        return current


class MockLLMProvider(LLMProvider):
    def __init__(self, *, configured: bool = True, response: str = "Hello from mock LLM") -> None:
        self._configured = configured
        self._response = response
        self.last_messages: list[LLMMessage] | None = None
        self.last_options: LLMCompletionOptions | None = None

    @property
    def provider_name(self) -> str:
        return "mock-llm"

    def is_configured(self) -> bool:
        return self._configured

    async def complete(
        self,
        messages: list[LLMMessage],
        options: LLMCompletionOptions | None = None,
    ) -> LLMCompletionResult:
        if not self._configured:
            from app.core.exceptions import ProviderNotConfiguredError

            raise ProviderNotConfiguredError("mock-llm", "MOCK_LLM_API_KEY is not configured")
        self.last_messages = messages
        self.last_options = options
        return LLMCompletionResult(content=self._response, model="mock-model", finish_reason="stop")

    async def embed(self, text: str) -> list[float]:
        if not self._configured:
            from app.core.exceptions import ProviderNotConfiguredError

            raise ProviderNotConfiguredError("mock-llm", "MOCK_LLM_API_KEY is not configured")
        return [0.1, 0.2, 0.3]

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        return [await self.embed(text) for text in texts]

    async def complete_stream(
        self,
        messages: list[LLMMessage],
        options: LLMCompletionOptions | None = None,
    ):
        from app.providers.protocols import StreamChunk

        if not self._configured:
            from app.core.exceptions import ProviderNotConfiguredError

            raise ProviderNotConfiguredError("mock-llm", "MOCK_LLM_API_KEY is not configured")
        self.last_messages = messages
        self.last_options = options
        for word in self._response.split():
            yield StreamChunk(content=word + " ", is_final=False, chunk_type="text")
        yield StreamChunk(content="", is_final=True, chunk_type="text")


class MockSTTProvider(STTProvider):
    def __init__(self, *, configured: bool = True, text: str = "hello world") -> None:
        self._configured = configured
        self._text = text

    @property
    def provider_name(self) -> str:
        return "mock-stt"

    def is_configured(self) -> bool:
        return self._configured

    async def transcribe(
        self,
        audio_data: bytes,
        *,
        language: str = "en",
        content_type: str = "audio/wav",
    ) -> TranscriptionResult:
        if not self._configured:
            from app.core.exceptions import ProviderNotConfiguredError

            raise ProviderNotConfiguredError("mock-stt", "MOCK_STT_API_KEY is not configured")
        return TranscriptionResult(text=self._text, confidence=0.95, language=language)


class MockTTSProvider(TTSProvider):
    def __init__(self, *, configured: bool = True) -> None:
        self._configured = configured

    @property
    def provider_name(self) -> str:
        return "mock-tts"

    def is_configured(self) -> bool:
        return self._configured

    async def synthesize(
        self,
        text: str,
        *,
        voice_id: str | None = None,
        language: str = "en",
    ) -> SynthesisResult:
        if not self._configured:
            from app.core.exceptions import ProviderNotConfiguredError

            raise ProviderNotConfiguredError("mock-tts", "MOCK_TTS_API_KEY is not configured")
        return SynthesisResult(audio=b"fake-audio-bytes", content_type="audio/mpeg", voice_id=voice_id)

    async def synthesize_stream(
        self,
        text: str,
        *,
        voice_id: str | None = None,
        language: str = "en",
        output_format: str | None = None,
    ):
        from app.providers.protocols import StreamChunk

        if not self._configured:
            from app.core.exceptions import ProviderNotConfiguredError

            raise ProviderNotConfiguredError("mock-tts", "MOCK_TTS_API_KEY is not configured")
        yield StreamChunk(content=b"chunk1", is_final=False, chunk_type="audio")
        yield StreamChunk(content=b"", is_final=True, chunk_type="audio")


@pytest.fixture
def fake_redis() -> FakeRedis:
    return FakeRedis()


@pytest.fixture
def mock_llm() -> MockLLMProvider:
    return MockLLMProvider()


@pytest.fixture
def mock_stt() -> MockSTTProvider:
    return MockSTTProvider()


@pytest.fixture
def mock_tts() -> MockTTSProvider:
    return MockTTSProvider()


@pytest.fixture
async def client(fake_redis: FakeRedis, mock_llm: MockLLMProvider, mock_stt: MockSTTProvider, mock_tts: MockTTSProvider):
    reset_providers()
    reset_ai_service()
    set_providers(llm=mock_llm, stt=mock_stt, tts=mock_tts)
    with patch("app.services.conversation.get_redis", return_value=fake_redis):
        transport = ASGITransport(app=app)
        async with AsyncClient(
            transport=transport,
            base_url="http://test",
            headers={"X-Internal-Token": "test-internal-key"},
        ) as ac:
            yield ac
    reset_providers()
    reset_ai_service()


@pytest.fixture
def unconfigured_llm() -> MockLLMProvider:
    return MockLLMProvider(configured=False)


@pytest.fixture
def voice_jwt_secret(monkeypatch) -> str:
    secret = "voice-test-secret"
    monkeypatch.setattr("app.core.config.settings.JWT_SECRET_KEY", secret)
    return secret


def make_voice_token(
    *,
    tenant_id: str = "tenant-a",
    user_id: str = "user-1",
    secret: str = "voice-test-secret",
) -> str:
    from jose import jwt

    return jwt.encode(
        {"sub": user_id, "tenant_id": tenant_id, "type": "access"},
        secret,
        algorithm="HS256",
    )


@pytest.fixture
def voice_client(fake_redis, mock_llm, mock_stt, mock_tts, voice_jwt_secret):
    from unittest.mock import AsyncMock, patch

    from fastapi.testclient import TestClient

    from app.main import app

    reset_providers()
    reset_ai_service()
    set_providers(llm=mock_llm, stt=mock_stt, tts=mock_tts)
    mock_verify = AsyncMock(
        return_value={
            "agent_id": "agent-1",
            "tenant_id": "tenant-a",
            "voice_id": "voice-1",
            "system_prompt": "You are a test agent.",
        }
    )
    with patch("app.services.conversation.get_redis", return_value=fake_redis), patch(
        "app.voice.session_registry.get_redis", return_value=fake_redis
    ), patch("app.voice.engine.BackendClient.verify_agent", mock_verify), patch(
        "app.clients.backend.BackendClient.verify_agent", mock_verify
    ), patch(
        "app.voice.engine.CallLifecycleClient.get_voice_session",
        AsyncMock(return_value=None),
    ):
        yield TestClient(app)
    reset_providers()
    reset_ai_service()
