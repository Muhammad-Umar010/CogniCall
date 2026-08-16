"""Billing service — orchestrates payment provider operations."""

import os
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config.settings import settings
from app.core.exceptions.handlers import NotFoundError, PaymentProviderError
from app.modules.billing.catalog import PLAN_CATALOG, get_plan, is_payment_provider_configured
from app.modules.billing.providers.factory import get_payment_provider
from app.modules.billing.schemas import (
    CheckoutRequest,
    CheckoutResponse,
    CustomerPortalResponse,
    SubscriptionPlanResponse,
    SubscriptionResponse,
)
from app.repositories.subscription import SubscriptionRepository
from app.repositories.tenant import TenantRepository


class BillingService:
    """Provider-agnostic billing orchestration with honest external dependency handling."""

    def __init__(self, db: AsyncSession, tenant_id: UUID, user_email: str) -> None:
        self._db = db
        self._tenant_id = tenant_id
        self._user_email = user_email
        self._subscription_repo = SubscriptionRepository(db, tenant_id)
        self._tenant_repo = TenantRepository(db)
        self._provider_name = settings.PAYMENT_PROVIDER

    async def list_plans(self) -> list[SubscriptionPlanResponse]:
        return [SubscriptionPlanResponse(**plan) for plan in PLAN_CATALOG]

    async def get_subscription(self) -> SubscriptionResponse:
        sub = await self._subscription_repo.get_active()
        if sub:
            return SubscriptionResponse(
                subscription_id=sub.provider_subscription_id,
                plan_id=sub.plan_id,
                status=sub.status,
                provider=sub.provider,
                current_period_end=sub.current_period_end.isoformat() if sub.current_period_end else None,
            )
        tenant = await self._tenant_repo.get_by_id_unscoped(self._tenant_id)
        plan_id = tenant.plan if tenant else settings.DEFAULT_TENANT_PLAN
        return SubscriptionResponse(
            subscription_id="",
            plan_id=plan_id,
            status="active",
            provider=self._provider_name,
            current_period_end=None,
        )

    async def create_checkout(self, data: CheckoutRequest) -> CheckoutResponse:
        if get_plan(data.plan_id) is None:
            raise NotFoundError("Plan", data.plan_id)
        if not is_payment_provider_configured(self._provider_name):
            raise PaymentProviderError(
                self._provider_name,
                "Payment provider credentials are not configured",
            )
        provider = get_payment_provider(self._provider_name)
        session = await provider.create_checkout_session(
            plan_id=data.plan_id,
            customer_email=self._user_email,
            success_url=data.success_url,
            cancel_url=data.cancel_url,
        )
        return CheckoutResponse(
            session_id=session.session_id,
            checkout_url=session.checkout_url,
            provider=session.provider,
        )

    async def cancel_subscription(self) -> SubscriptionResponse:
        sub = await self._subscription_repo.get_active()
        if sub is None:
            tenant = await self._tenant_repo.get_by_id_unscoped(self._tenant_id)
            return SubscriptionResponse(
                subscription_id="",
                plan_id=tenant.plan if tenant else settings.DEFAULT_TENANT_PLAN,
                status="active",
                provider=self._provider_name,
                current_period_end=None,
            )
        if is_payment_provider_configured(sub.provider):
            provider = get_payment_provider(sub.provider)
            info = await provider.cancel_subscription(sub.provider_subscription_id)
            sub.status = info.status.value if hasattr(info.status, "value") else str(info.status)
        else:
            sub.status = "cancelled"
        tenant = await self._tenant_repo.get_by_id_unscoped(self._tenant_id)
        if tenant:
            tenant.plan = settings.DEFAULT_TENANT_PLAN
        await self._db.flush()
        return SubscriptionResponse(
            subscription_id=sub.provider_subscription_id,
            plan_id=sub.plan_id,
            status=sub.status,
            provider=sub.provider,
            current_period_end=sub.current_period_end.isoformat() if sub.current_period_end else None,
        )

    async def customer_portal(self) -> CustomerPortalResponse:
        sub = await self._subscription_repo.get_active()
        if sub is None or not is_payment_provider_configured(sub.provider):
            raise PaymentProviderError(
                self._provider_name,
                "Billing portal requires an active paid subscription and configured payment provider",
            )
        provider = get_payment_provider(sub.provider)
        url = await provider.create_customer_portal_url(
            customer_id=sub.provider_subscription_id,
            return_url=os.getenv("APP_URL", settings.APP_URL),
        )
        return CustomerPortalResponse(portal_url=url)
