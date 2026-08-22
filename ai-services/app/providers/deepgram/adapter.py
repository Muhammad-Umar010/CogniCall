"""Deepgram STT provider adapter."""

from collections.abc import AsyncGenerator

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import settings
from app.core.exceptions import ProviderError, ProviderNotConfiguredError
from app.providers.deepgram.live import DeepgramLiveTranscriber
from app.providers.protocols import LiveSTTSession, STTProvider, StreamChunk, TranscriptionResult

DEEPGRAM_API_URL = "https://api.deepgram.com/v1/listen"


class DeepgramProvider(STTProvider):
    def __init__(self, api_key: str | None = None) -> None:
        self._api_key = api_key if api_key is not None else settings.DEEPGRAM_API_KEY
        self._model = settings.DEEPGRAM_MODEL

    @property
    def provider_name(self) -> str:
        return "deepgram"

    def is_configured(self) -> bool:
        return bool(self._api_key.strip())

    def _require_configured(self) -> None:
        if not self.is_configured():
            raise ProviderNotConfiguredError("deepgram", "DEEPGRAM_API_KEY is not configured")

    @retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=1, min=1, max=8))
    async def transcribe(
        self,
        audio_data: bytes,
        *,
        language: str = "en",
        content_type: str = "audio/wav",
    ) -> TranscriptionResult:
        self._require_configured()
        if not audio_data:
            raise ProviderError("deepgram", "Audio data is empty")

        params = {"model": self._model, "language": language, "punctuate": "true"}
        headers = {
            "Authorization": f"Token {self._api_key}",
            "Content-Type": content_type,
        }

        try:
            async with httpx.AsyncClient(timeout=settings.DEEPGRAM_TIMEOUT_SECONDS) as client:
                response = await client.post(
                    DEEPGRAM_API_URL,
                    params=params,
                    headers=headers,
                    content=audio_data,
                )
                response.raise_for_status()
                payload = response.json()
        except httpx.HTTPStatusError as exc:
            raise ProviderError("deepgram", f"HTTP {exc.response.status_code}") from exc
        except Exception as exc:
            raise ProviderError("deepgram", str(exc)) from exc

        channel = payload.get("results", {}).get("channels", [{}])[0]
        alternative = channel.get("alternatives", [{}])[0]
        text = alternative.get("transcript", "")
        confidence = alternative.get("confidence")
        words = alternative.get("words", [])
        segments = [
            {"word": w.get("word"), "start": w.get("start"), "end": w.get("end")}
            for w in words
        ] or None

        return TranscriptionResult(
            text=text,
            confidence=confidence,
            segments=segments,
            language=language,
        )

    async def transcribe_stream(
        self,
        audio_stream: AsyncGenerator[bytes, None],
        *,
        language: str = "en",
    ) -> AsyncGenerator[StreamChunk, None]:
        """Batch collected stream chunks — live WebSocket streaming deferred to voice engine phase."""
        chunks: list[bytes] = []
        async for chunk in audio_stream:
            chunks.append(chunk)
        result = await self.transcribe(b"".join(chunks), language=language)
        yield StreamChunk(content=result.text, is_final=True, chunk_type="transcript")

    async def start_live(
        self,
        *,
        language: str = "en",
        content_type: str = "audio/wav",
    ) -> LiveSTTSession | None:
        self._require_configured()
        session = DeepgramLiveTranscriber(language=language, content_type=content_type)
        await session.start()
        return session
