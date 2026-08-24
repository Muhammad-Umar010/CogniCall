"""Billing API routes."""

from fastapi import APIRouter, Request, status

from app.api.deps import AdminUser, CurrentUser, DbSession
from app.modules.billing.schemas import (
    CheckoutRequest,
    CheckoutResponse,
    CustomerPortalResponse,
    SubscriptionPlanResponse,
    SubscriptionResponse,
    WebhookAckResponse,
)
from app.modules.billing.service import BillingService
from app.modules.billing.webhook import WebhookService

router = APIRouter()


@router.get("/plans", response_model=list[SubscriptionPlanResponse])
async def list_plans(user: CurrentUser, db: DbSession) -> list[SubscriptionPlanResponse]:
    return await BillingService(db, user.tenant_id, user.email).list_plans()


@router.post("/checkout", response_model=CheckoutResponse)
async def create_checkout(
    data: CheckoutRequest, user: AdminUser, db: DbSession
) -> CheckoutResponse:
    return await BillingService(db, user.tenant_id, user.email).create_checkout(data)


@router.get("/subscription", response_model=SubscriptionResponse)
async def get_subscription(user: CurrentUser, db: DbSession) -> SubscriptionResponse:
    return await BillingService(db, user.tenant_id, user.email).get_subscription()


@router.post(
    "/subscription/trial",
    response_model=SubscriptionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def start_trial(user: CurrentUser, db: DbSession) -> SubscriptionResponse:
    return await BillingService(db, user.tenant_id, user.email).start_trial()


@router.post("/subscription/cancel", response_model=SubscriptionResponse)
async def cancel_subscription(user: CurrentUser, db: DbSession) -> SubscriptionResponse:
    return await BillingService(db, user.tenant_id, user.email).cancel_subscription()


@router.post("/subscription/resume", response_model=SubscriptionResponse)
async def resume_subscription(user: CurrentUser, db: DbSession) -> SubscriptionResponse:
    return await BillingService(db, user.tenant_id, user.email).resume_subscription()


@router.get("/portal", response_model=CustomerPortalResponse)
async def customer_portal(user: CurrentUser, db: DbSession) -> CustomerPortalResponse:
    return await BillingService(db, user.tenant_id, user.email).customer_portal()


@router.post("/webhooks/{provider}", response_model=WebhookAckResponse)
async def payment_webhook(provider: str, request: Request, db: DbSession) -> WebhookAckResponse:
    payload = await request.body()
    signature = (
        request.headers.get("stripe-signature")
        or request.headers.get("Paddle-Signature")
        or request.headers.get("X-Signature")
        or ""
    )
    return await WebhookService(db).handle(provider, payload, signature)
