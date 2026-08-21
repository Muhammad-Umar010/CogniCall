"""CRM runtime configuration."""

from __future__ import annotations

import os

from app.core.config.settings import settings

CRM_PROVIDERS = ("hubspot", "salesforce")
OAUTH_STATE_TTL_SECONDS = 600


def _env(name: str) -> str:
    if name in os.environ:
        return os.environ[name].strip()
    value = getattr(settings, name, None)
    if isinstance(value, str):
        return value.strip()
    return ""


def is_encryption_configured() -> bool:
    return bool(_env("CRM_ENCRYPTION_KEY") or _env("JWT_SECRET_KEY"))


def encryption_secret() -> str:
    return _env("CRM_ENCRYPTION_KEY") or _env("JWT_SECRET_KEY")


def is_provider_configured(provider: str) -> bool:
    name = provider.strip().lower()
    if name == "hubspot":
        return bool(_env("HUBSPOT_CLIENT_ID") and _env("HUBSPOT_CLIENT_SECRET"))
    if name == "salesforce":
        return bool(_env("SALESFORCE_CLIENT_ID") and _env("SALESFORCE_CLIENT_SECRET"))
    return False


def hubspot_client_id() -> str:
    return _env("HUBSPOT_CLIENT_ID")


def hubspot_client_secret() -> str:
    return _env("HUBSPOT_CLIENT_SECRET")


def hubspot_redirect_uri() -> str:
    return _env("HUBSPOT_REDIRECT_URI") or f"{settings.API_URL}/api/v1/crm/hubspot/callback"


def salesforce_client_id() -> str:
    return _env("SALESFORCE_CLIENT_ID")


def salesforce_client_secret() -> str:
    return _env("SALESFORCE_CLIENT_SECRET")


def salesforce_redirect_uri() -> str:
    return _env("SALESFORCE_REDIRECT_URI") or (
        f"{settings.API_URL}/api/v1/crm/salesforce/callback"
    )


def salesforce_login_url() -> str:
    return _env("SALESFORCE_LOGIN_URL") or "https://login.salesforce.com"
