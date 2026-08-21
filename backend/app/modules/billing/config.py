"""Billing configuration — payment provider credentials and runtime flags."""

from __future__ import annotations

import os

from app.core.config.settings import settings

PROVIDER_ENV_KEYS: dict[str, tuple[str, ...]] = {
    "paddle": ("PADDLE_API_KEY", "PADDLE_VENDOR_ID"),
    "lemon_squeezy": ("LEMON_SQUEEZY_API_KEY", "LEMON_SQUEEZY_STORE_ID"),
    "paypal": ("PAYPAL_CLIENT_ID", "PAYPAL_CLIENT_SECRET"),
    "stripe": ("STRIPE_API_KEY",),
}

PROVIDER_WEBHOOK_KEYS: dict[str, str] = {
    "paddle": "PADDLE_WEBHOOK_SECRET",
    "lemon_squeezy": "LEMON_SQUEEZY_WEBHOOK_SECRET",
    "paypal": "PAYPAL_WEBHOOK_ID",
    "stripe": "STRIPE_WEBHOOK_SECRET",
}


def _env(name: str) -> str:
    if name in os.environ:
        return os.environ[name].strip()
    settings_value = getattr(settings, name, None)
    if isinstance(settings_value, str):
        return settings_value.strip()
    return ""


def credential(name: str) -> str:
    return _env(name)


def get_payment_provider_name() -> str:
    if "PAYMENT_PROVIDER" in os.environ and os.environ["PAYMENT_PROVIDER"].strip():
        return os.environ["PAYMENT_PROVIDER"].strip().lower()
    return (settings.PAYMENT_PROVIDER or "stripe").strip().lower()


def is_payment_provider_configured(provider_name: str | None = None) -> bool:
    name = (provider_name or get_payment_provider_name()).strip().lower()
    required = PROVIDER_ENV_KEYS.get(name, ())
    return bool(required) and all(_env(key) for key in required)


def is_webhook_configured(provider_name: str | None = None) -> bool:
    name = (provider_name or get_payment_provider_name()).strip().lower()
    key = PROVIDER_WEBHOOK_KEYS.get(name)
    if key is None:
        return False
    return bool(_env(key)) and is_payment_provider_configured(name)


def provider_credential_names(provider_name: str | None = None) -> tuple[str, ...]:
    name = (provider_name or get_payment_provider_name()).strip().lower()
    return PROVIDER_ENV_KEYS.get(name, ())
