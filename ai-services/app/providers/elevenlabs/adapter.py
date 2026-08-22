"""ElevenLabs TTS provider adapter."""

from collections.abc import AsyncGenerator
from typing import Any

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import settings
from app.core.exceptions import ProviderError, ProviderNotConfiguredError
from app.providers.protocols import StreamChunk, SynthesisResult, TTSProvider

ELEVENLABS_API_URL = "https://api.elevenlabs.io/v1"


class ElevenLabsProvider(TTSProvider):
    def __init__(self, api_key: str | None = None, default_voice_id: str | None = None) -> None:
        self._api_key = api_key if api_key is not None else settings.ELEVENLABS_API_KEY
        self._default_voice_id = default_voice_id or settings.ELEVENLABS_VOICE_ID
        self._model = settings.ELEVENLABS_MODEL

    @property
    def provider_name(self) -> str:
        return "elevenlabs"

    def is_configured(self) -> bool:
        return bool(self._api_key.strip())

    def _require_configured(self) -> None:
        if not self.is_configured():
            raise ProviderNotConfiguredError("elevenlabs", "ELEVENLABS_API_KEY is not configured")

    @retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=1, min=1, max=8))
    async def synthesize(
        self,
        text: str,
        *,
        voice_id: str | None = None,
        language: str = "en",
    ) -> SynthesisResult:
        self._require_configured()
        voice = voice_id or self._default_voice_id
        if not voice:
            raise ProviderError("elevenlabs", "No voice_id configured")

        url = f"{ELEVENLABS_API_URL}/text-to-speech/{voice}"
        headers = {
            "xi-api-key": self._api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        }
        body = {
            "text": text,
            "model_id": self._model,
        }

        try:
            async with httpx.AsyncClient(timeout=settings.ELEVENLABS_TIMEOUT_SECONDS) as client:
                response = await client.post(url, headers=headers, json=body)
                response.raise_for_status()
                audio = response.content
        except httpx.HTTPStatusError as exc:
            raise ProviderError("elevenlabs", f"HTTP {exc.response.status_code}") from exc
        except Exception as exc:
            raise ProviderError("elevenlabs", str(exc)) from exc

        return SynthesisResult(audio=audio, content_type="audio/mpeg", voice_id=voice)

    async def list_voices(self) -> list[dict]:
        self._require_configured()
        url = f"{ELEVENLABS_API_URL}/voices"
        headers = {"xi-api-key": self._api_key}
        async with httpx.AsyncClient(timeout=settings.ELEVENLABS_TIMEOUT_SECONDS) as client:
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            return response.json().get("voices", [])

    async def synthesize_stream(
        self,
        text: str,
        *,
        voice_id: str | None = None,
        language: str = "en",
        output_format: str | None = None,
        cancel_event: Any | None = None,
    ) -> AsyncGenerator[StreamChunk, None]:
        """Stream TTS via ElevenLabs streaming endpoint."""
        self._require_configured()
        voice = voice_id or self._default_voice_id
        if not voice:
            raise ProviderError("elevenlabs", "No voice_id configured")

        fmt = output_format or "mp3_44100_128"
        accept = "audio/basic" if fmt.startswith("ulaw") else "audio/mpeg"
        url = f"{ELEVENLABS_API_URL}/text-to-speech/{voice}/stream?output_format={fmt}"
        headers = {
            "xi-api-key": self._api_key,
            "Content-Type": "application/json",
            "Accept": accept,
        }
        body = {"text": text, "model_id": self._model}

        try:
            async with httpx.AsyncClient(timeout=settings.ELEVENLABS_TIMEOUT_SECONDS) as client:
                async with client.stream("POST", url, headers=headers, json=body) as response:
                    response.raise_for_status()
                    async for chunk in response.aiter_bytes():
                        if cancel_event is not None and getattr(cancel_event, "is_set", lambda: False)():
                            break
                        if chunk:
                            yield StreamChunk(content=chunk, is_final=False, chunk_type="audio")
            yield StreamChunk(content=b"", is_final=True, chunk_type="audio")
        except httpx.HTTPStatusError as exc:
            raise ProviderError("elevenlabs", f"HTTP {exc.response.status_code}") from exc
        except Exception as exc:
            raise ProviderError("elevenlabs", str(exc)) from exc
