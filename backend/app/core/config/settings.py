"""Application settings loaded from environment variables."""

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, PostgresDsn, RedisDsn, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized application configuration."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "CogniCall"
    APP_ENV: Literal["development", "staging", "production"] = "development"
    APP_DEBUG: bool = False
    APP_URL: str = "http://localhost:3000"
    API_URL: str = "http://localhost:8000"
    AI_SERVICES_URL: str = "http://localhost:8001"

    # Database
    DATABASE_URL: PostgresDsn = Field(
        default="postgresql+asyncpg://cognicall:cognicall_dev@localhost:5432/cognicall"
    )

    # Redis
    REDIS_URL: RedisDsn = Field(default="redis://localhost:6379/0")

    # JWT
    JWT_SECRET_KEY: str = "change-me"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # OAuth
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = ""
    MICROSOFT_CLIENT_ID: str = ""
    MICROSOFT_CLIENT_SECRET: str = ""
    MICROSOFT_REDIRECT_URI: str = ""

    # Supabase
    SUPABASE_URL: str = ""
    SUPABASE_ANON_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    SUPABASE_STORAGE_BUCKET: str = "cognicall-assets"

    # Payment
    PAYMENT_PROVIDER: Literal["paddle", "lemon_squeezy", "paypal", "stripe"] = "stripe"
    STRIPE_API_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = ""
    STRIPE_PUBLISHABLE_KEY: str = ""
    PADDLE_API_KEY: str = ""
    PADDLE_WEBHOOK_SECRET: str = ""
    PADDLE_VENDOR_ID: str = ""
    LEMON_SQUEEZY_API_KEY: str = ""
    LEMON_SQUEEZY_STORE_ID: str = ""
    LEMON_SQUEEZY_WEBHOOK_SECRET: str = ""
    PAYPAL_CLIENT_ID: str = ""
    PAYPAL_CLIENT_SECRET: str = ""
    PAYPAL_WEBHOOK_ID: str = ""

    # CORS — comma-separated origins in .env (e.g. http://localhost:3000,http://localhost:8000)
    CORS_ORIGINS: Annotated[list[str], NoDecode] = Field(
        default=["http://localhost:3000"]
    )

    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: Literal["json", "console"] = "json"

    # Multi-tenancy
    DEFAULT_TENANT_PLAN: str = "free_trial"
    MAX_AGENTS_PER_TENANT: int = 10

    # Document uploads
    DOCUMENTS_UPLOAD_DIR: str = "/app/uploads/documents"
    MAX_DOCUMENT_SIZE_MB: int = 25
    ALLOWED_DOCUMENT_TYPES: Annotated[list[str], NoDecode] = Field(
        default=[
            "application/pdf",
            "text/plain",
            "text/markdown",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ]
    )

    # RAG / knowledge
    INTERNAL_API_KEY: str = ""
    CHUNK_SIZE: int = 1000
    CHUNK_OVERLAP: int = 200
    EMBEDDING_DIMENSIONS: int = 1536
    KNOWLEDGE_TOP_K: int = 5
    KNOWLEDGE_SIMILARITY_THRESHOLD: float = 0.3

    # Telephony
    TELEPHONY_PROVIDER: str = "twilio"
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_PHONE_NUMBER: str = ""
    TELEPHONY_WEBHOOK_BASE_URL: str = "http://localhost:8000"
    AI_SERVICES_WS_URL: str = "ws://localhost:8001"
    TELEPHONY_RECORDING_ENABLED: bool = False
    TELEPHONY_MEDIA_TOKEN_TTL_SECONDS: int = 3600
    TELEPHONY_AMD_ENABLED: bool = False

    # CRM
    CRM_ENCRYPTION_KEY: str = ""
    HUBSPOT_CLIENT_ID: str = ""
    HUBSPOT_CLIENT_SECRET: str = ""
    HUBSPOT_REDIRECT_URI: str = ""
    SALESFORCE_CLIENT_ID: str = ""
    SALESFORCE_CLIENT_SECRET: str = ""
    SALESFORCE_REDIRECT_URI: str = ""
    CAMPAIGN_QUEUE_ENABLED: bool = True
    CAMPAIGN_QUEUE_INTERVAL_SECONDS: int = 5

    # Cost intelligence (optional). Empty values keep estimates labeled, never "actual".
    COST_LLM_PER_1K_TOKENS_USD: float | None = None
    COST_STT_PER_MINUTE_USD: float | None = None
    COST_TTS_PER_1K_CHARS_USD: float | None = None
    COST_TELEPHONY_PER_MINUTE_USD: float | None = None

    @field_validator("ALLOWED_DOCUMENT_TYPES", mode="before")
    @classmethod
    def parse_allowed_document_types(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            return [item.strip() for item in v.split(",")]
        return v

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
