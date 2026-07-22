"""OpenAI LLM provider adapter."""

from typing import Any

from app.core.config import settings
from app.providers.base import AIProvider


class OpenAIProvider(AIProvider):
    def __init__(self) -> None:
        self._api_key = settings.OPENAI_API_KEY
        self._model = settings.OPENAI_MODEL

    @property
    def provider_name(self) -> str:
        return "openai"

    async def chat_completion(
        self, messages: list[dict[str, str]], tools: list[dict] | None = None
    ) -> dict[str, Any]:
        # TODO: Implement OpenAI chat completion
        raise NotImplementedError

    async def create_embedding(self, text: str) -> list[float]:
        # TODO: Implement OpenAI embeddings
        raise NotImplementedError
