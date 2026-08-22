"""Configurable provider failover wrappers. Fail honestly when no fallback exists."""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from typing import Any

from app.core.exceptions import ProviderError, ProviderNotConfiguredError
from app.providers.protocols import (
    LLMCompletionOptions,
    LLMCompletionResult,
    LLMMessage,
    LLMProvider,
    LiveSTTSession,
    STTProvider,
    StreamChunk,
    SynthesisResult,
    TranscriptionResult,
    TTSProvider,
)
from app.reliability.circuit import provider_circuits
from app.reliability.retry import retry_async

logger = logging.getLogger(__name__)


class FailoverLLM(LLMProvider):
    def __init__(
        self,
        primary: LLMProvider,
        fallback: LLMProvider | None = None,
        reporter: Any | None = None,
    ) -> None:
        self._primary = primary
        self._fallback = fallback
        self._reporter = reporter
        self.last_provider: str | None = None

    @property
    def provider_name(self) -> str:
        return self.last_provider or self._primary.provider_name

    def is_configured(self) -> bool:
        return self._primary.is_configured() or bool(self._fallback and self._fallback.is_configured())

    async def _use(self, provider: LLMProvider, messages, options) -> LLMCompletionResult:
        name = provider.provider_name
        if not provider_circuits.allow(f"llm:{name}"):
            raise ProviderError(name, "circuit_open")
        if not provider.is_configured():
            raise ProviderNotConfiguredError(name, f"{name.upper()}_API_KEY is not configured")

        async def _call() -> LLMCompletionResult:
            return await provider.complete(messages, options)

        try:
            result = await retry_async(
                _call,
                attempts=2,
                skip=(ProviderNotConfiguredError,),
                retry_on=(ProviderError, TimeoutError, Exception),
            )
        except Exception as exc:
            provider_circuits.record_failure(f"llm:{name}", str(exc))
            if self._reporter:
                await self._reporter("voice.provider.failed", name, "llm", False, str(exc))
            raise
        provider_circuits.record_success(f"llm:{name}")
        self.last_provider = name
        return result

    async def complete(
        self,
        messages: list[LLMMessage],
        options: LLMCompletionOptions | None = None,
    ) -> LLMCompletionResult:
        primary_open = not provider_circuits.allow(f"llm:{self._primary.provider_name}")
        try:
            if primary_open:
                raise ProviderError(self._primary.provider_name, "circuit_open")
            return await self._use(self._primary, messages, options)
        except ProviderNotConfiguredError:
            if self._fallback is None or not self._fallback.is_configured():
                raise
        except Exception as primary_exc:
            if self._fallback is None or not self._fallback.is_configured():
                raise
            logger.warning("LLM primary failed, attempting fallback: %s", primary_exc)
            if self._reporter:
                await self._reporter(
                    "voice.provider.switched",
                    self._fallback.provider_name,
                    "llm",
                    True,
                    str(primary_exc),
                )
            result = await self._use(self._fallback, messages, options)
            return result
        result = await self._use(self._fallback, messages, options)
        return result

    async def embed(self, text: str) -> list[float]:
        if self._primary.is_configured():
            return await self._primary.embed(text)
        if self._fallback and self._fallback.is_configured():
            return await self._fallback.embed(text)
        raise ProviderNotConfiguredError(self._primary.provider_name, "LLM embedding is not configured")


class FailoverSTT(STTProvider):
    def __init__(self, primary: STTProvider, fallback: STTProvider | None = None) -> None:
        self._primary = primary
        self._fallback = fallback
        self.last_provider: str | None = None

    @property
    def provider_name(self) -> str:
        return self.last_provider or self._primary.provider_name

    def is_configured(self) -> bool:
        return self._primary.is_configured() or bool(self._fallback and self._fallback.is_configured())

    async def transcribe(self, audio_data: bytes, *, language: str = "en", content_type: str = "audio/wav") -> TranscriptionResult:
        providers = [self._primary]
        if self._fallback and self._fallback is not self._primary:
            providers.append(self._fallback)
        last_error: Exception | None = None
        for index, provider in enumerate(providers):
            name = provider.provider_name
            if not provider.is_configured():
                last_error = ProviderNotConfiguredError(name, f"{name} is not configured")
                continue
            if not provider_circuits.allow(f"stt:{name}"):
                last_error = ProviderError(name, "circuit_open")
                continue
            try:
                result = await retry_async(
                    lambda p=provider: p.transcribe(audio_data, language=language, content_type=content_type),
                    attempts=2,
                    skip=(ProviderNotConfiguredError,),
                )
                provider_circuits.record_success(f"stt:{name}")
                self.last_provider = name
                return result
            except Exception as exc:
                provider_circuits.record_failure(f"stt:{name}", str(exc))
                last_error = exc
                if index == 0 and self._fallback:
                    continue
                raise
        if last_error:
            raise last_error
        raise ProviderNotConfiguredError("stt", "No STT provider is configured")

    async def start_live(self, *, language: str = "en", content_type: str = "audio/wav") -> LiveSTTSession | None:
        if self._primary.is_configured():
            session = await self._primary.start_live(language=language, content_type=content_type)
            if session is not None:
                self.last_provider = self._primary.provider_name
                return session
        if self._fallback and self._fallback.is_configured():
            session = await self._fallback.start_live(language=language, content_type=content_type)
            if session is not None:
                self.last_provider = self._fallback.provider_name
            return session
        return None


class FailoverTTS(TTSProvider):
    def __init__(self, primary: TTSProvider, fallback: TTSProvider | None = None) -> None:
        self._primary = primary
        self._fallback = fallback
        self.last_provider: str | None = None

    @property
    def provider_name(self) -> str:
        return self.last_provider or self._primary.provider_name

    def is_configured(self) -> bool:
        return self._primary.is_configured() or bool(self._fallback and self._fallback.is_configured())

    async def synthesize(self, text: str, *, voice_id: str | None = None, language: str = "en") -> SynthesisResult:
        providers = [self._primary]
        if self._fallback:
            providers.append(self._fallback)
        last_error: Exception | None = None
        for index, provider in enumerate(providers):
            name = provider.provider_name
            if not provider.is_configured():
                last_error = ProviderNotConfiguredError(name, f"{name} is not configured")
                continue
            if not provider_circuits.allow(f"tts:{name}"):
                last_error = ProviderError(name, "circuit_open")
                continue
            try:
                result = await retry_async(
                    lambda p=provider: p.synthesize(text, voice_id=voice_id, language=language),
                    attempts=2,
                    skip=(ProviderNotConfiguredError,),
                )
                provider_circuits.record_success(f"tts:{name}")
                self.last_provider = name
                return result
            except Exception as exc:
                provider_circuits.record_failure(f"tts:{name}", str(exc))
                last_error = exc
                if index == 0 and self._fallback:
                    continue
                raise
        if last_error:
            raise last_error
        raise ProviderNotConfiguredError("tts", "No TTS provider is configured")

    async def synthesize_stream(
        self,
        text: str,
        *,
        voice_id: str | None = None,
        language: str = "en",
        output_format: str | None = None,
        cancel_event: Any | None = None,
    ) -> AsyncGenerator[StreamChunk, None]:
        provider = self._primary if self._primary.is_configured() else self._fallback
        if provider is None or not provider.is_configured():
            raise ProviderNotConfiguredError("tts", "No TTS provider is configured")
        try:
            async for chunk in provider.synthesize_stream(
                text,
                voice_id=voice_id,
                language=language,
                output_format=output_format,
                cancel_event=cancel_event,
            ):
                yield chunk
            provider_circuits.record_success(f"tts:{provider.provider_name}")
            self.last_provider = provider.provider_name
        except Exception as exc:
            provider_circuits.record_failure(f"tts:{provider.provider_name}", str(exc))
            if self._fallback and provider is self._primary and self._fallback.is_configured():
                async for chunk in self._fallback.synthesize_stream(
                    text,
                    voice_id=voice_id,
                    language=language,
                    output_format=output_format,
                    cancel_event=cancel_event,
                ):
                    yield chunk
                self.last_provider = self._fallback.provider_name
                return
            raise
