"""Lemon Squeezy payment provider adapter."""

from typing import Any

from app.modules.billing.providers.base import (
    CheckoutSession,
    PaymentProviderProtocol,
    SubscriptionInfo,
    WebhookEvent,
)


class LemonSqueezyProvider(PaymentProviderProtocol):
    """Lemon Squeezy payment gateway adapter (primary alternative)."""

    def __init__(self, api_key: str, store_id: str, webhook_secret: str) -> None:
        self._api_key = api_key
        self._store_id = store_id
        self._webhook_secret = webhook_secret

    @property
    def provider_name(self) -> str:
        return "lemon_squeezy"

    async def create_checkout_session(
        self,
        plan_id: str,
        customer_email: str,
        success_url: str,
        cancel_url: str,
        metadata: dict[str, Any] | None = None,
    ) -> CheckoutSession:
        raise NotImplementedError("Lemon Squeezy checkout — not yet implemented")

    async def get_subscription(self, subscription_id: str) -> SubscriptionInfo:
        raise NotImplementedError("Lemon Squeezy get_subscription — not yet implemented")

    async def cancel_subscription(self, subscription_id: str) -> SubscriptionInfo:
        raise NotImplementedError("Lemon Squeezy cancel_subscription — not yet implemented")

    async def resume_subscription(self, subscription_id: str) -> SubscriptionInfo:
        raise NotImplementedError("Lemon Squeezy resume_subscription — not yet implemented")

    async def verify_webhook(self, payload: bytes, signature: str) -> WebhookEvent:
        raise NotImplementedError("Lemon Squeezy webhook — not yet implemented")

    async def create_customer_portal_url(self, customer_id: str, return_url: str) -> str:
        raise NotImplementedError("Lemon Squeezy portal — not yet implemented")
