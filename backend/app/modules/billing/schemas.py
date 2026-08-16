"""Billing Pydantic schemas."""

from pydantic import BaseModel, EmailStr


class SubscriptionPlanResponse(BaseModel):
    id: str
    name: str
    price: float
    currency: str
    interval: str
    features: list[str]


class CheckoutRequest(BaseModel):
    plan_id: str
    success_url: str
    cancel_url: str


class CheckoutResponse(BaseModel):
    session_id: str
    checkout_url: str
    provider: str


class SubscriptionResponse(BaseModel):
    subscription_id: str
    plan_id: str
    status: str
    provider: str
    current_period_end: str | None


class CustomerPortalResponse(BaseModel):
    portal_url: str
