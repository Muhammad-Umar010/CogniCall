"""Billing Pydantic schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class SubscriptionPlanResponse(BaseModel):
    id: str
    name: str
    price_cents: int
    display_price: str
    currency: str
    interval: str
    interval_count: int
    interval_label: str
    features: list[str]
    is_trial: bool = False
    usage_unlimited: bool = True


class CheckoutRequest(BaseModel):
    plan_id: str
    success_url: str
    cancel_url: str


class CheckoutResponse(BaseModel):
    status: str
    provider: str
    session_id: str | None = None
    checkout_url: str | None = None
    message: str | None = None


class SubscriptionResponse(BaseModel):
    id: UUID | None = None
    subscription_id: str = ""
    plan_id: str
    plan_name: str
    status: str
    provider: str
    amount_cents: int = 0
    display_price: str = "0.00"
    currency: str = "USD"
    billing_interval: str | None = None
    interval_count: int | None = None
    interval_label: str | None = None
    usage_unlimited: bool = True
    usage_limits: dict | None = None
    trial_start: datetime | None = None
    trial_end: datetime | None = None
    current_period_start: datetime | None = None
    current_period_end: datetime | None = None
    cancel_at_period_end: bool = False
    cancelled_at: datetime | None = None
    grace_period_end: datetime | None = None
    payment_provider_configured: bool = False
    configuration_required: bool = False


class CustomerPortalResponse(BaseModel):
    status: str
    portal_url: str | None = None
    provider: str
    message: str | None = None


class WebhookAckResponse(BaseModel):
    status: str
    provider: str
    message: str | None = None
    duplicate: bool = False
