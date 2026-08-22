"""Provider factory — resolves LLM, STT, and TTS providers from configuration."""

from app.core.config import settings
from app.providers.deepgram.adapter import DeepgramProvider
from app.providers.elevenlabs.adapter import ElevenLabsProvider
from app.providers.openai.adapter import OpenAIProvider
from app.providers.protocols import LLMProvider, STTProvider, TTSProvider
from app.reliability.failover import FailoverLLM, FailoverSTT, FailoverTTS

_llm: LLMProvider | None = None
_stt: STTProvider | None = None
_tts: TTSProvider | None = None


def _llm_from_name(name: str, api_key: str | None = None) -> LLMProvider | None:
    key = (name or "").strip().lower()
    if not key:
        return None
    if key == "openai":
        return OpenAIProvider(api_key=api_key) if api_key is not None else OpenAIProvider()
    return None


def _stt_from_name(name: str, api_key: str | None = None) -> STTProvider | None:
    key = (name or "").strip().lower()
    if not key:
        return None
    if key == "deepgram":
        return DeepgramProvider(api_key=api_key) if api_key is not None else DeepgramProvider()
    return None


def _tts_from_name(name: str, api_key: str | None = None) -> TTSProvider | None:
    key = (name or "").strip().lower()
    if not key:
        return None
    if key == "elevenlabs":
        return ElevenLabsProvider(api_key=api_key) if api_key is not None else ElevenLabsProvider()
    return None


def get_llm_provider() -> LLMProvider:
    global _llm
    if _llm is None:
        primary = OpenAIProvider()
        fallback = _llm_from_name(settings.LLM_FALLBACK_PROVIDER, settings.LLM_FALLBACK_API_KEY or None)
        _llm = FailoverLLM(primary, fallback)
    return _llm


def get_stt_provider() -> STTProvider:
    global _stt
    if _stt is None:
        primary = DeepgramProvider()
        fallback = _stt_from_name(settings.STT_FALLBACK_PROVIDER, settings.STT_FALLBACK_API_KEY or None)
        _stt = FailoverSTT(primary, fallback)
    return _stt


def get_tts_provider() -> TTSProvider:
    global _tts
    if _tts is None:
        primary = ElevenLabsProvider()
        fallback = _tts_from_name(settings.TTS_FALLBACK_PROVIDER, settings.TTS_FALLBACK_API_KEY or None)
        _tts = FailoverTTS(primary, fallback)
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
