"""
Payment Provider Abstraction Layer

All payment gateways implement the PaymentProviderProtocol interface.
The billing service resolves the active provider from configuration
and delegates subscription/checkout/webhook operations accordingly.

Supported providers:
  - Stripe (implemented; configuration-required when credentials are missing)
  - Paddle
  - Lemon Squeezy
  - PayPal
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any


class SubscriptionStatus(StrEnum):
    ACTIVE = "active"
    CANCELLED = "cancelled"
    PAST_DUE = "past_due"
    TRIALING = "trialing"
    PAUSED = "paused"
    EXPIRED = "expired"
    PAYMENT_FAILED = "payment_failed"
    CONFIGURATION_REQUIRED = "configuration_required"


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
    current_period_start: str | None = None
    current_period_end: str | None = None
    cancel_at_period_end: bool = False
    metadata: dict[str, Any] | None = None


@dataclass
class WebhookEvent:
    """Normalized webhook event from any payment provider."""

    event_type: str
    provider: str
    payload: dict[str, Any]
    event_id: str | None = None
    subscription_id: str | None = None
    customer_id: str | None = None
    status: str | None = None
    plan_id: str | None = None
    tenant_id: str | None = None
    current_period_start: datetime | None = None
    current_period_end: datetime | None = None
    cancel_at_period_end: bool = False
    payment_verified: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)


class PaymentProviderProtocol(ABC):
    """
    Abstract interface for payment gateway adapters.

    Each provider implements this protocol so the billing module remains
    provider-agnostic.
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
    async def resume_subscription(self, subscription_id: str) -> SubscriptionInfo:
        """Resume a subscription scheduled for cancellation."""
        ...

    @abstractmethod
    async def verify_webhook(self, payload: bytes, signature: str) -> WebhookEvent:
        """Verify and parse an incoming webhook payload."""
        ...

    @abstractmethod
    async def create_customer_portal_url(self, customer_id: str, return_url: str) -> str:
        """Generate a customer billing portal URL."""
        ...
