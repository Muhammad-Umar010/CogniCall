"""TTS pipeline."""

from app.core.exceptions import ValidationError
from app.providers.factory import get_tts_provider


class TTSPipeline:
    def __init__(self) -> None:
        self._tts = get_tts_provider()

    async def synthesize(self, text: str, *, voice_id: str | None = None) -> dict:
        if not text.strip():
            raise ValidationError("text is required")
        result = await self._tts.synthesize(text, voice_id=voice_id)
        return {
            "audio": result.audio,
            "content_type": result.content_type,
            "voice_id": result.voice_id,
        }
