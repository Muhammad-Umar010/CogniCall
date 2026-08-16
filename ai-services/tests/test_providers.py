"""Provider factory and configuration tests."""

import pytest

from app.providers.factory import get_llm_provider, get_stt_provider, get_tts_provider, reset_providers, set_providers
from app.providers.openai.adapter import OpenAIProvider
from tests.conftest import MockLLMProvider


def test_openai_provider_not_configured_raises():
    provider = OpenAIProvider(api_key="")
    assert not provider.is_configured()


@pytest.mark.asyncio
async def test_openai_provider_missing_key_raises_on_complete():
    provider = OpenAIProvider(api_key="")
    from app.core.exceptions import ProviderNotConfiguredError
    from app.providers.protocols import LLMMessage

    with pytest.raises(ProviderNotConfiguredError) as exc_info:
        await provider.complete([LLMMessage(role="user", content="hi")])
    assert exc_info.value.code == "PROVIDER_NOT_CONFIGURED"


def test_factory_provider_selection():
    reset_providers()
    mock = MockLLMProvider()
    set_providers(llm=mock)
    assert get_llm_provider() is mock
    reset_providers()


@pytest.mark.asyncio
async def test_provider_status_endpoint(client):
    response = await client.get("/api/v1/providers/status")
    assert response.status_code == 200
    data = response.json()
    assert data["llm"]["provider"] == "mock-llm"
    assert data["llm"]["configured"] is True
    assert data["stt"]["provider"] == "mock-stt"
    assert data["tts"]["provider"] == "mock-tts"
