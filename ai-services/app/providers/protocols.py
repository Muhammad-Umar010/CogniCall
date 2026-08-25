"""Provider protocol definitions for LLM, STT, and TTS."""

from abc import ABC, abstractmethod
from collections.abc import AsyncGenerator
from dataclasses import dataclass, field
from typing import Any


@dataclass
class LLMMessage:
    role: str
    content: str
    name: str | None = None
    tool_call_id: str | None = None
    tool_calls: list["ToolCall"] | None = None


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class LLMCompletionResult:
    content: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    model: str = ""
    finish_reason: str | None = None


@dataclass
class LLMCompletionOptions:
    model: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None
    tools: list[dict[str, Any]] | None = None
    timeout_seconds: float | None = None
    response_format: str | None = None  # e.g. "json_object"


@dataclass
class TranscriptionResult:
    text: str
    confidence: float | None = None
    segments: list[dict[str, Any]] | None = None
    language: str | None = None


@dataclass
class SynthesisResult:
    audio: bytes
    content_type: str = "audio/mpeg"
    voice_id: str | None = None


@dataclass
class StreamChunk:
    """Generic streaming chunk for LLM/STT/TTS streams."""

    content: str | bytes
    is_final: bool = False
    chunk_type: str = "text"


class LiveSTTSession(ABC):
    """Streaming speech-to-text session bound to a single voice turn/call."""

    @abstractmethod
    async def send_audio(self, chunk: bytes) -> None: ...

    async def flush(self) -> None:
        return None

    @abstractmethod
    def events(self) -> AsyncGenerator[tuple[str, bool], None]: ...

    @abstractmethod
    async def close(self) -> None: ...


class LLMProvider(ABC):
    @property
    @abstractmethod
    def provider_name(self) -> str: ...

    @abstractmethod
    def is_configured(self) -> bool: ...

    @abstractmethod
    async def complete(
        self,
        messages: list[LLMMessage],
        options: LLMCompletionOptions | None = None,
    ) -> LLMCompletionResult: ...

    async def complete_stream(
        self,
        messages: list[LLMMessage],
        options: LLMCompletionOptions | None = None,
    ) -> AsyncGenerator[StreamChunk, None]:
        """Optional streaming — default falls back to non-streaming."""
        result = await self.complete(messages, options)
        yield StreamChunk(content=result.content, is_final=True, chunk_type="text")
        if False:
            yield  # pragma: no cover

    @abstractmethod
    async def embed(self, text: str) -> list[float]: ...

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Embed multiple texts — default sequential implementation."""
        return [await self.embed(text) for text in texts]


class STTProvider(ABC):
    @property
    @abstractmethod
    def provider_name(self) -> str: ...

    @abstractmethod
    def is_configured(self) -> bool: ...

    @abstractmethod
    async def transcribe(
        self,
        audio_data: bytes,
        *,
        language: str = "en",
        content_type: str = "audio/wav",
    ) -> TranscriptionResult: ...

    async def transcribe_stream(
        self,
        audio_stream: AsyncGenerator[bytes, None],
        *,
        language: str = "en",
    ) -> AsyncGenerator[StreamChunk, None]:
        """Optional streaming STT — providers override when supported."""
        chunks: list[bytes] = []
        async for chunk in audio_stream:
            chunks.append(chunk)
        result = await self.transcribe(b"".join(chunks), language=language)
        yield StreamChunk(content=result.text, is_final=True, chunk_type="transcript")
        if False:
            yield  # pragma: no cover

    async def start_live(
        self,
        *,
        language: str = "en",
        content_type: str = "audio/wav",
    ) -> "LiveSTTSession | None":
        """Optional live STT session. None when the provider has no streaming endpoint."""
        return None


class TTSProvider(ABC):
    @property
    @abstractmethod
    def provider_name(self) -> str: ...

    @abstractmethod
    def is_configured(self) -> bool: ...

    @abstractmethod
    async def synthesize(
        self,
        text: str,
        *,
        voice_id: str | None = None,
        language: str = "en",
    ) -> SynthesisResult: ...

    async def synthesize_stream(
        self,
        text: str,
        *,
        voice_id: str | None = None,
        language: str = "en",
        output_format: str | None = None,
        cancel_event: Any | None = None,
    ) -> AsyncGenerator[StreamChunk, None]:
        """Optional streaming TTS. Implementations should stop when cancel_event is set."""
        result = await self.synthesize(text, voice_id=voice_id, language=language)
        yield StreamChunk(content=result.audio, is_final=True, chunk_type="audio")
        if False:
            yield  # pragma: no cover
