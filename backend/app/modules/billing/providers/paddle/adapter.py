"""Paddle payment provider adapter."""

from typing import Any

from app.modules.billing.providers.base import (
    CheckoutSession,
    PaymentProviderProtocol,
    SubscriptionInfo,
    WebhookEvent,
)


class PaddleProvider(PaymentProviderProtocol):
    """Paddle payment gateway adapter (primary provider)."""

    def __init__(self, api_key: str, webhook_secret: str, vendor_id: str) -> None:
        self._api_key = api_key
        self._webhook_secret = webhook_secret
        self._vendor_id = vendor_id

    @property
    def provider_name(self) -> str:
        return "paddle"

    async def create_checkout_session(
        self,
        plan_id: str,
        customer_email: str,
        success_url: str,
        cancel_url: str,
        metadata: dict[str, Any] | None = None,
    ) -> CheckoutSession:
        # TODO: Implement Paddle checkout session creation
        raise NotImplementedError("Paddle checkout — not yet implemented")

    async def get_subscription(self, subscription_id: str) -> SubscriptionInfo:
        # TODO: Implement Paddle subscription retrieval
        raise NotImplementedError("Paddle get_subscription — not yet implemented")

    async def cancel_subscription(self, subscription_id: str) -> SubscriptionInfo:
        # TODO: Implement Paddle subscription cancellation
        raise NotImplementedError("Paddle cancel_subscription — not yet implemented")

    async def resume_subscription(self, subscription_id: str) -> SubscriptionInfo:
        raise NotImplementedError("Paddle resume_subscription — not yet implemented")

    async def verify_webhook(self, payload: bytes, signature: str) -> WebhookEvent:
        # TODO: Implement Paddle webhook verification
        raise NotImplementedError("Paddle webhook — not yet implemented")

    async def create_customer_portal_url(self, customer_id: str, return_url: str) -> str:
        # TODO: Implement Paddle customer portal
        raise NotImplementedError("Paddle portal — not yet implemented")
