"""Stripe payment provider adapter (future integration)."""

from typing import Any

from app.modules.billing.providers.base import (
    CheckoutSession,
    PaymentProviderProtocol,
    SubscriptionInfo,
    WebhookEvent,
)


class StripeProvider(PaymentProviderProtocol):
    """
    Stripe payment gateway adapter.

    Prepared for future integration — not active by default.
    Switch PAYMENT_PROVIDER=stripe when ready to enable.
    """

    def __init__(self, api_key: str, webhook_secret: str) -> None:
        self._api_key = api_key
        self._webhook_secret = webhook_secret

    @property
    def provider_name(self) -> str:
        return "stripe"

    async def create_checkout_session(
        self,
        plan_id: str,
        customer_email: str,
        success_url: str,
        cancel_url: str,
        metadata: dict[str, Any] | None = None,
    ) -> CheckoutSession:
        raise NotImplementedError("Stripe checkout — not yet implemented")

    async def get_subscription(self, subscription_id: str) -> SubscriptionInfo:
        raise NotImplementedError("Stripe get_subscription — not yet implemented")

    async def cancel_subscription(self, subscription_id: str) -> SubscriptionInfo:
        raise NotImplementedError("Stripe cancel_subscription — not yet implemented")

    async def verify_webhook(self, payload: bytes, signature: str) -> WebhookEvent:
        raise NotImplementedError("Stripe webhook — not yet implemented")

    async def create_customer_portal_url(self, customer_id: str, return_url: str) -> str:
        raise NotImplementedError("Stripe portal — not yet implemented")
