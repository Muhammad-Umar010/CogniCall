"""
Payment Provider Abstraction Layer

All payment gateways implement the PaymentProviderProtocol interface.
The billing service resolves the active provider from configuration
and delegates subscription/checkout/webhook operations accordingly.

Supported providers:
  - Paddle (primary)
  - Lemon Squeezy (primary alternative)
  - PayPal
  - Stripe (future)
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Any


class SubscriptionStatus(str, Enum):
    ACTIVE = "active"
    CANCELLED = "cancelled"
    PAST_DUE = "past_due"
    TRIALING = "trialing"
    PAUSED = "paused"


@dataclass
class CheckoutSession:
    """Result of creating a checkout session."""

    session_id: str
    checkout_url: str
    provider: str


@dataclass
class SubscriptionInfo:
    """Normalized subscription data across providers."""

    subscription_id: str
    customer_id: str
    plan_id: str
    status: SubscriptionStatus
    current_period_end: str | None = None
    metadata: dict[str, Any] | None = None


@dataclass
class WebhookEvent:
    """Normalized webhook event from any payment provider."""

    event_type: str
    provider: str
    payload: dict[str, Any]
    subscription_id: str | None = None
    customer_id: str | None = None


class PaymentProviderProtocol(ABC):
    """
    Abstract interface for payment gateway adapters.

    Each provider (Paddle, Lemon Squeezy, PayPal, Stripe) implements
    this protocol to ensure the billing module remains provider-agnostic.
    """

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Unique identifier for this payment provider."""
        ...

    @abstractmethod
    async def create_checkout_session(
        self,
        plan_id: str,
        customer_email: str,
        success_url: str,
        cancel_url: str,
        metadata: dict[str, Any] | None = None,
    ) -> CheckoutSession:
        """Create a hosted checkout session."""
        ...

    @abstractmethod
    async def get_subscription(self, subscription_id: str) -> SubscriptionInfo:
        """Retrieve subscription details."""
        ...

    @abstractmethod
    async def cancel_subscription(self, subscription_id: str) -> SubscriptionInfo:
        """Cancel an active subscription."""
        ...

    @abstractmethod
    async def verify_webhook(self, payload: bytes, signature: str) -> WebhookEvent:
        """Verify and parse an incoming webhook payload."""
        ...

    @abstractmethod
    async def create_customer_portal_url(self, customer_id: str, return_url: str) -> str:
        """Generate a customer billing portal URL."""
        ...
