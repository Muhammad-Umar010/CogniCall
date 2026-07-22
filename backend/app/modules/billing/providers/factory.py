"""Payment provider factory — resolves active provider from configuration."""

import os

from app.core.exceptions.handlers import PaymentProviderError
from app.modules.billing.providers.base import PaymentProviderProtocol
from app.modules.billing.providers.paddle.adapter import PaddleProvider
from app.modules.billing.providers.lemon_squeezy.adapter import LemonSqueezyProvider
from app.modules.billing.providers.paypal.adapter import PayPalProvider
from app.modules.billing.providers.stripe.adapter import StripeProvider


def get_payment_provider(provider_name: str | None = None) -> PaymentProviderProtocol:
    """
    Factory: instantiate the configured payment provider adapter.

    Provider is selected via PAYMENT_PROVIDER env var or explicit override.
    """
    name = provider_name or os.getenv("PAYMENT_PROVIDER", "paddle")

    providers: dict[str, type[PaymentProviderProtocol]] = {
        "paddle": PaddleProvider,
        "lemon_squeezy": LemonSqueezyProvider,
        "paypal": PayPalProvider,
        "stripe": StripeProvider,
    }

    provider_cls = providers.get(name)
    if provider_cls is None:
        raise PaymentProviderError(name, f"Unknown payment provider: {name}")

    # Instantiate with env credentials — each adapter reads its own config
    match name:
        case "paddle":
            return PaddleProvider(
                api_key=os.getenv("PADDLE_API_KEY", ""),
                webhook_secret=os.getenv("PADDLE_WEBHOOK_SECRET", ""),
                vendor_id=os.getenv("PADDLE_VENDOR_ID", ""),
            )
        case "lemon_squeezy":
            return LemonSqueezyProvider(
                api_key=os.getenv("LEMON_SQUEEZY_API_KEY", ""),
                store_id=os.getenv("LEMON_SQUEEZY_STORE_ID", ""),
                webhook_secret=os.getenv("LEMON_SQUEEZY_WEBHOOK_SECRET", ""),
            )
        case "paypal":
            return PayPalProvider(
                client_id=os.getenv("PAYPAL_CLIENT_ID", ""),
                client_secret=os.getenv("PAYPAL_CLIENT_SECRET", ""),
                webhook_id=os.getenv("PAYPAL_WEBHOOK_ID", ""),
            )
        case "stripe":
            return StripeProvider(
                api_key=os.getenv("STRIPE_API_KEY", ""),
                webhook_secret=os.getenv("STRIPE_WEBHOOK_SECRET", ""),
            )
        case _:
            raise PaymentProviderError(name, f"Provider '{name}' not configured")
