"""Telephony provider factory."""

from app.core.config.settings import settings
from app.modules.telephony.protocol import TelephonyProvider
from app.modules.telephony.twilio.provider import TwilioTelephonyProvider
from app.modules.telephony.vonage.provider import VonageTelephonyProvider

_provider: TelephonyProvider | None = None


def get_telephony_provider(name: str | None = None) -> TelephonyProvider:
    global _provider
    selected = (name or settings.TELEPHONY_PROVIDER or "twilio").lower()
    if _provider is not None and _provider.provider_name == selected:
        return _provider
    if selected == "twilio":
        _provider = TwilioTelephonyProvider()
    elif selected == "vonage":
        _provider = VonageTelephonyProvider()
    else:
        raise ValueError(f"Unknown telephony provider: {selected}")
    return _provider


def reset_telephony_provider() -> None:
    global _provider
    _provider = None


def set_telephony_provider(provider: TelephonyProvider) -> None:
    global _provider
    _provider = provider
