"""Provider factory — resolves LLM, STT, and TTS providers from configuration."""

from app.providers.deepgram.adapter import DeepgramProvider
from app.providers.elevenlabs.adapter import ElevenLabsProvider
from app.providers.openai.adapter import OpenAIProvider
from app.providers.protocols import LLMProvider, STTProvider, TTSProvider

_llm: LLMProvider | None = None
_stt: STTProvider | None = None
_tts: TTSProvider | None = None


def get_llm_provider() -> LLMProvider:
    global _llm
    if _llm is None:
        _llm = OpenAIProvider()
    return _llm


def get_stt_provider() -> STTProvider:
    global _stt
    if _stt is None:
        _stt = DeepgramProvider()
    return _stt


def get_tts_provider() -> TTSProvider:
    global _tts
    if _tts is None:
        _tts = ElevenLabsProvider()
    return _tts


def set_providers(
    llm: LLMProvider | None = None,
    stt: STTProvider | None = None,
    tts: TTSProvider | None = None,
) -> None:
    """Override providers (used in tests)."""
    global _llm, _stt, _tts
    if llm is not None:
        _llm = llm
    if stt is not None:
        _stt = stt
    if tts is not None:
        _tts = tts


def reset_providers() -> None:
    global _llm, _stt, _tts
    _llm = None
    _stt = None
    _tts = None
