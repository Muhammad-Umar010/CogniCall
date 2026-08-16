"""STT pipeline."""

import httpx

from app.core.exceptions import ValidationError
from app.providers.factory import get_stt_provider


class STTPipeline:
    def __init__(self) -> None:
        self._stt = get_stt_provider()

    async def transcribe_bytes(
        self,
        audio_data: bytes,
        *,
        language: str = "en",
        content_type: str = "audio/wav",
    ) -> dict:
        if not audio_data:
            raise ValidationError("Audio data is required")
        result = await self._stt.transcribe(audio_data, language=language, content_type=content_type)
        return {
            "text": result.text,
            "confidence": result.confidence,
            "segments": result.segments,
            "language": result.language,
        }

    async def transcribe_url(self, audio_url: str, *, language: str = "en") -> dict:
        if not audio_url:
            raise ValidationError("audio_url is required")
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.get(audio_url)
            response.raise_for_status()
            content_type = response.headers.get("content-type", "audio/wav")
            return await self.transcribe_bytes(response.content, language=language, content_type=content_type)
