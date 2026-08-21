"""Payment provider factory — resolves active provider from configuration."""

from app.core.exceptions.handlers import PaymentProviderError
from app.modules.billing.config import credential, get_payment_provider_name
from app.modules.billing.providers.base import PaymentProviderProtocol
from app.modules.billing.providers.lemon_squeezy.adapter import LemonSqueezyProvider
from app.modules.billing.providers.paddle.adapter import PaddleProvider
from app.modules.billing.providers.paypal.adapter import PayPalProvider
from app.modules.billing.providers.stripe.adapter import StripeProvider


def get_payment_provider(provider_name: str | None = None) -> PaymentProviderProtocol:
    """
    Factory: instantiate the configured payment provider adapter.

    Provider is selected via PAYMENT_PROVIDER env var or explicit override.
    """
    name = (provider_name or get_payment_provider_name()).strip().lower()

    providers: dict[str, type[PaymentProviderProtocol]] = {
        "paddle": PaddleProvider,
        "lemon_squeezy": LemonSqueezyProvider,
        "paypal": PayPalProvider,
        "stripe": StripeProvider,
    }

    if name not in providers:
        raise PaymentProviderError(name, f"Unknown payment provider: {name}")

    match name:
        case "paddle":
            return PaddleProvider(
                api_key=credential("PADDLE_API_KEY"),
                webhook_secret=credential("PADDLE_WEBHOOK_SECRET"),
                vendor_id=credential("PADDLE_VENDOR_ID"),
            )
        case "lemon_squeezy":
            return LemonSqueezyProvider(
                api_key=credential("LEMON_SQUEEZY_API_KEY"),
                store_id=credential("LEMON_SQUEEZY_STORE_ID"),
                webhook_secret=credential("LEMON_SQUEEZY_WEBHOOK_SECRET"),
            )
        case "paypal":
            return PayPalProvider(
                client_id=credential("PAYPAL_CLIENT_ID"),
                client_secret=credential("PAYPAL_CLIENT_SECRET"),
                webhook_id=credential("PAYPAL_WEBHOOK_ID"),
            )
        case "stripe":
            return StripeProvider(
                api_key=credential("STRIPE_API_KEY"),
                webhook_secret=credential("STRIPE_WEBHOOK_SECRET"),
            )
        case _:
            raise PaymentProviderError(name, f"Provider '{name}' not configured")
