"""AI Services configuration."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_ENV: str = "development"
    APP_DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    REDIS_URL: str = "redis://localhost:6379/1"
    PROMPTS_DIR: str = ""

    # Internal service auth (backend → ai-services)
    INTERNAL_API_KEY: str = ""

    # JWT (voice WebSocket — shared with backend)
    JWT_SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"

    # Backend API (ai-services → backend for knowledge retrieval)
    BACKEND_URL: str = "http://localhost:8000"

    # Voice engine
    VOICE_SESSION_TTL_SECONDS: int = 3600
    VOICE_TURN_TIMEOUT_SECONDS: float = 120.0
    VOICE_SILENCE_TIMEOUT_SECONDS: float = 1.2
    VOICE_DEFAULT_MAX_CALL_SECONDS: int = 600
    CONVERSATION_SUMMARY_KEEP_MESSAGES: int = 16

    # Provider credentials
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"
    OPENAI_TIMEOUT_SECONDS: float = 60.0
    OPENAI_MAX_RETRIES: int = 2

    ELEVENLABS_API_KEY: str = ""
    ELEVENLABS_VOICE_ID: str = "21m00Tcm4TlvDq8ikWAM"
    ELEVENLABS_MODEL: str = "eleven_multilingual_v2"
    ELEVENLABS_TIMEOUT_SECONDS: float = 60.0

    DEEPGRAM_API_KEY: str = ""
    DEEPGRAM_MODEL: str = "nova-2"
    DEEPGRAM_TIMEOUT_SECONDS: float = 60.0

    # Conversation limits
    MAX_CONVERSATION_MESSAGES: int = 50
    CONVERSATION_TTL_SECONDS: int = 3600

    LLM_FALLBACK_PROVIDER: str = ""
    LLM_FALLBACK_API_KEY: str = ""
    STT_FALLBACK_PROVIDER: str = ""
    STT_FALLBACK_API_KEY: str = ""
    TTS_FALLBACK_PROVIDER: str = ""
    TTS_FALLBACK_API_KEY: str = ""
    RESPONSE_QUALITY_EVALUATOR_ENABLED: bool = False
    PROVIDER_RETRY_ATTEMPTS: int = 2

    @property
    def prompts_path(self) -> Path:
        if self.PROMPTS_DIR:
            return Path(self.PROMPTS_DIR)
        return Path(__file__).resolve().parent.parent.parent.parent / "prompts"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

_INSECURE_JWT_SECRETS = frozenset(
    {
        "",
        "change-me",
        "secret",
        "change-me-to-a-secure-random-string",
        "jwt-secret",
        "changeme",
        "dev-secret",
        "development",
    }
)


def validate_ai_runtime_secrets(runtime: Settings | None = None) -> None:
    """Fail closed in production/staging when internal auth secrets are weak."""
    cfg = runtime or settings
    env = (cfg.APP_ENV or "development").lower()
    if env not in {"production", "staging"}:
        return
    key = (cfg.INTERNAL_API_KEY or "").strip()
    if not key or len(key) < 16:
        raise RuntimeError(
            "INTERNAL_API_KEY is required in production and staging and must be at least 16 characters."
        )
    secret = (cfg.JWT_SECRET_KEY or "").strip()
    if not secret or secret.lower() in _INSECURE_JWT_SECRETS or len(secret) < 32:
        raise RuntimeError(
            "JWT_SECRET_KEY is missing, too short, or uses an insecure default in production/staging."
        )
    redis_url = str(getattr(cfg, "REDIS_URL", "") or "").strip()
    if not redis_url:
        raise RuntimeError("REDIS_URL is required in production and staging.")
