"""PayPal payment provider adapter."""

from typing import Any

from app.modules.billing.providers.base import (
    CheckoutSession,
    PaymentProviderProtocol,
    SubscriptionInfo,
    WebhookEvent,
)


class PayPalProvider(PaymentProviderProtocol):
    """PayPal payment gateway adapter."""

    def __init__(self, client_id: str, client_secret: str, webhook_id: str) -> None:
        self._client_id = client_id
        self._client_secret = client_secret
        self._webhook_id = webhook_id

    @property
    def provider_name(self) -> str:
        return "paypal"

    async def create_checkout_session(
        self,
        plan_id: str,
        customer_email: str,
        success_url: str,
        cancel_url: str,
        metadata: dict[str, Any] | None = None,
    ) -> CheckoutSession:
        raise NotImplementedError("PayPal checkout — not yet implemented")

    async def get_subscription(self, subscription_id: str) -> SubscriptionInfo:
        raise NotImplementedError("PayPal get_subscription — not yet implemented")

    async def cancel_subscription(self, subscription_id: str) -> SubscriptionInfo:
        raise NotImplementedError("PayPal cancel_subscription — not yet implemented")

    async def resume_subscription(self, subscription_id: str) -> SubscriptionInfo:
        raise NotImplementedError("PayPal resume_subscription — not yet implemented")

    async def verify_webhook(self, payload: bytes, signature: str) -> WebhookEvent:
        raise NotImplementedError("PayPal webhook — not yet implemented")

    async def create_customer_portal_url(self, customer_id: str, return_url: str) -> str:
        raise NotImplementedError("PayPal portal — not yet implemented")
