"""Test OpenAI provider adapter."""

from app.providers.openai.adapter import OpenAIProvider


def test_openai_provider_name():
    provider = OpenAIProvider()
    assert provider.provider_name == "openai"
