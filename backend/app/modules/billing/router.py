"""Billing API routes."""

from fastapi import APIRouter, Request, status

from app.api.deps import CurrentUser, DbSession
from app.modules.billing.schemas import (
    CheckoutRequest,
    CheckoutResponse,
    CustomerPortalResponse,
    SubscriptionPlanResponse,
    SubscriptionResponse,
)
from app.modules.billing.service import BillingService

router = APIRouter()


@router.get("/plans", response_model=list[SubscriptionPlanResponse])
async def list_plans(user: CurrentUser, db: DbSession) -> list[SubscriptionPlanResponse]:
    return await BillingService(db, user.tenant_id, user.email).list_plans()


@router.post("/checkout", response_model=CheckoutResponse)
async def create_checkout(
    data: CheckoutRequest, user: CurrentUser, db: DbSession
) -> CheckoutResponse:
    return await BillingService(db, user.tenant_id, user.email).create_checkout(data)


@router.get("/subscription", response_model=SubscriptionResponse)
async def get_subscription(user: CurrentUser, db: DbSession) -> SubscriptionResponse:
    return await BillingService(db, user.tenant_id, user.email).get_subscription()


@router.post("/subscription/cancel", response_model=SubscriptionResponse)
async def cancel_subscription(user: CurrentUser, db: DbSession) -> SubscriptionResponse:
    return await BillingService(db, user.tenant_id, user.email).cancel_subscription()


@router.get("/portal", response_model=CustomerPortalResponse)
async def customer_portal(user: CurrentUser, db: DbSession) -> CustomerPortalResponse:
    return await BillingService(db, user.tenant_id, user.email).customer_portal()


@router.post("/webhooks/{provider}")
async def payment_webhook(provider: str, request: Request) -> dict:
    """Payment webhooks require configured provider credentials and signature verification."""
    return {
        "message": f"Webhook handler for {provider} requires payment provider configuration",
        "provider": provider,
        "status": "not_configured",
    }
