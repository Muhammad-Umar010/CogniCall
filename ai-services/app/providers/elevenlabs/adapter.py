"""ElevenLabs TTS provider adapter."""

from typing import Any

from app.core.config import settings
from app.providers.base import AIProvider


class ElevenLabsProvider(AIProvider):
    def __init__(self) -> None:
        self._api_key = settings.ELEVENLABS_API_KEY
        self._voice_id = settings.ELEVENLABS_VOICE_ID

    @property
    def provider_name(self) -> str:
        return "elevenlabs"

    async def text_to_speech(self, text: str, voice_id: str | None = None) -> bytes:
        # TODO: Implement ElevenLabs TTS
        raise NotImplementedError

    async def list_voices(self) -> list[dict[str, Any]]:
        # TODO: Implement voice listing
        raise NotImplementedError
