"""Fail-closed secret validation for production and staging."""

from __future__ import annotations

INSECURE_JWT_SECRETS = frozenset(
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

MIN_PRODUCTION_JWT_LENGTH = 32
MIN_PRODUCTION_INTERNAL_KEY_LENGTH = 16


def jwt_secret_is_insecure(secret: str | None) -> bool:
    value = (secret or "").strip()
    if not value:
        return True
    if value.lower() in INSECURE_JWT_SECRETS:
        return True
    return False


def validate_runtime_secrets(
    *,
    app_env: str,
    jwt_secret: str,
    internal_api_key: str,
    cors_origins: list[str] | None = None,
    database_url: str | None = None,
    redis_url: str | None = None,
    app_debug: bool | None = None,
) -> None:
    """Raise RuntimeError when production/staging secrets are missing or weak.

    Optional providers (Twilio, Deepgram, OpenAI, ElevenLabs, CRM, billing) are
    not required here. Missing optional credentials must fail at the provider
    boundary, not at process startup.
    """
    env = (app_env or "development").lower()
    if env not in {"production", "staging"}:
        return
    if jwt_secret_is_insecure(jwt_secret) or len(jwt_secret.strip()) < MIN_PRODUCTION_JWT_LENGTH:
        raise RuntimeError(
            "JWT_SECRET_KEY is missing, too short, or uses an insecure default. "
            "Production and staging must set a unique secret of at least "
            f"{MIN_PRODUCTION_JWT_LENGTH} characters."
        )
    key = (internal_api_key or "").strip()
    if not key or len(key) < MIN_PRODUCTION_INTERNAL_KEY_LENGTH:
        raise RuntimeError(
            "INTERNAL_API_KEY is required in production and staging and must be at least "
            f"{MIN_PRODUCTION_INTERNAL_KEY_LENGTH} characters."
        )
    origins = cors_origins or []
    if "*" in origins:
        raise RuntimeError("CORS_ORIGINS cannot include '*' for authenticated production APIs.")
    if database_url is not None and "cognicall_dev" in str(database_url):
        raise RuntimeError("DATABASE_URL still uses the development password.")
    if redis_url is not None and not str(redis_url).strip():
        raise RuntimeError("REDIS_URL is required in production and staging.")
    if app_debug:
        raise RuntimeError("APP_DEBUG must be false in production and staging.")
