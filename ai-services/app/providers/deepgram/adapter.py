"""Deepgram STT provider adapter."""

from typing import Any, AsyncGenerator

from app.core.config import settings
from app.providers.base import AIProvider


class DeepgramProvider(AIProvider):
    def __init__(self) -> None:
        self._api_key = settings.DEEPGRAM_API_KEY

    @property
    def provider_name(self) -> str:
        return "deepgram"

    async def transcribe(self, audio_data: bytes) -> dict[str, Any]:
        # TODO: Implement Deepgram batch transcription
        raise NotImplementedError

    async def transcribe_stream(
        self, audio_stream: AsyncGenerator[bytes, None]
    ) -> AsyncGenerator[str, None]:
        # TODO: Implement Deepgram real-time streaming STT
        raise NotImplementedError
        yield  # type: ignore[misc]
