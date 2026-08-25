"""Billing service — tenant subscription lifecycle and payment orchestration."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config.settings import settings
from app.core.exceptions.handlers import ConflictError, NotFoundError, PaymentProviderError
from app.models import Subscription
from app.modules.billing.config import get_payment_provider_name, is_payment_provider_configured
from app.modules.billing.lifecycle import (
    SubscriptionStatus,
    evaluate_status,
    trial_window,
    utcnow,
)
from app.modules.billing.plans import (
    PUBLIC_PLANS,
    TRIAL_PLAN,
    format_usd_cents,
    get_plan,
    get_public_plan,
)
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
    """Provider-agnostic billing with honest external-dependency handling."""

    def __init__(self, db: AsyncSession, tenant_id: UUID, user_email: str) -> None:
        self._db = db
        self._tenant_id = tenant_id
        self._user_email = user_email
        self._subscription_repo = SubscriptionRepository(db, tenant_id)
        self._tenant_repo = TenantRepository(db)
        self._provider_name = get_payment_provider_name()

    async def list_plans(self) -> list[SubscriptionPlanResponse]:
        return [SubscriptionPlanResponse(**plan.as_dict()) for plan in PUBLIC_PLANS]

    async def get_subscription(self) -> SubscriptionResponse:
        sub = await self._refresh_current()
        if sub is None:
            return self._empty_response()
        return self._to_response(sub)

    async def ensure_trial(self) -> Subscription:
        """Start a 1-month trial for a new organization. Never extends an existing trial."""
        existing = await self._subscription_repo.get_current()
        if existing is not None:
            return existing
        start, end = trial_window()
        subscription = Subscription(
            tenant_id=self._tenant_id,
            provider=self._provider_name,
            provider_subscription_id=None,
            provider_customer_id=None,
            plan_id=TRIAL_PLAN.id,
            status=SubscriptionStatus.TRIALING.value,
            billing_interval=TRIAL_PLAN.interval,
            interval_count=TRIAL_PLAN.interval_count,
            amount_cents=TRIAL_PLAN.price_cents,
            currency=TRIAL_PLAN.currency,
            trial_start=start,
            trial_end=end,
            current_period_start=start,
            current_period_end=end,
            cancel_at_period_end=False,
            usage_limits=None,
        )
        await self._subscription_repo.create(subscription)
        tenant = await self._tenant_repo.get_by_id_unscoped(self._tenant_id)
        if tenant is not None:
            tenant.plan = TRIAL_PLAN.id
        await self._db.flush()
        return subscription

    async def start_trial(self) -> SubscriptionResponse:
        existing = await self._subscription_repo.get_current()
        if await self._subscription_repo.has_trial_history() or existing:
            raise ConflictError("A trial has already been used for this organization")
        subscription = await self.ensure_trial()
        return self._to_response(subscription)

    async def create_checkout(self, data: CheckoutRequest) -> CheckoutResponse:
        plan = get_public_plan(data.plan_id)
        if plan is None:
            raise NotFoundError("Plan", data.plan_id)
        if not is_payment_provider_configured(self._provider_name):
            return CheckoutResponse(
                status="configuration_required",
                provider=self._provider_name,
                message="Payment provider credentials are not configured",
            )
        provider = get_payment_provider(self._provider_name)
        session = await provider.create_checkout_session(
            plan_id=plan.id,
            customer_email=self._user_email,
            success_url=data.success_url,
            cancel_url=data.cancel_url,
            metadata={"tenant_id": str(self._tenant_id), "plan_id": plan.id},
        )
        return CheckoutResponse(
            status="ready",
            provider=session.provider,
            session_id=session.session_id,
            checkout_url=session.checkout_url,
        )

    async def cancel_subscription(self) -> SubscriptionResponse:
        sub = await self._refresh_current()
        if sub is None:
            raise NotFoundError("Subscription", str(self._tenant_id))
        if sub.status in {SubscriptionStatus.CANCELLED.value, SubscriptionStatus.EXPIRED.value}:
            return self._to_response(sub)

        now = utcnow()
        if sub.status == SubscriptionStatus.TRIALING.value:
            sub.status = SubscriptionStatus.CANCELLED.value
            sub.cancel_at_period_end = False
            sub.cancelled_at = now
            sub.ended_at = now
            await self._sync_tenant_plan(sub)
            await self._db.flush()
            return self._to_response(sub)

        if sub.provider_subscription_id and is_payment_provider_configured(sub.provider):
            provider = get_payment_provider(sub.provider)
            info = await provider.cancel_subscription(sub.provider_subscription_id)
            sub.cancel_at_period_end = True
            if hasattr(info.status, "value"):
                mapped = info.status.value
            else:
                mapped = str(info.status)
            if mapped == SubscriptionStatus.CANCELLED.value:
                sub.status = SubscriptionStatus.CANCELLED.value
                sub.cancelled_at = now
            else:
                sub.cancel_at_period_end = True
                sub.cancelled_at = now
        else:
            sub.cancel_at_period_end = True
            sub.cancelled_at = now
            if sub.current_period_end is None or sub.current_period_end <= now:
                sub.status = SubscriptionStatus.CANCELLED.value
                sub.ended_at = now
        await self._sync_tenant_plan(sub)
        await self._db.flush()
        return self._to_response(sub)

    async def resume_subscription(self) -> SubscriptionResponse:
        sub = await self._refresh_current()
        if sub is None:
            raise NotFoundError("Subscription", str(self._tenant_id))
        if sub.status == SubscriptionStatus.EXPIRED.value:
            raise ConflictError("Expired subscriptions cannot be resumed")
        if sub.plan_id == TRIAL_PLAN.id or not sub.cancel_at_period_end:
            raise ConflictError("Cancelled subscriptions cannot be resumed")

        if not sub.provider_subscription_id or not is_payment_provider_configured(sub.provider):
            raise ConflictError(
                "Paid subscriptions cannot be resumed without a configured payment provider"
            )
        provider = get_payment_provider(sub.provider)
        await provider.resume_subscription(sub.provider_subscription_id)

        if sub.status == SubscriptionStatus.CANCELLED.value:
            sub.status = SubscriptionStatus.ACTIVE.value
        sub.cancel_at_period_end = False
        sub.cancelled_at = None
        sub.ended_at = None
        await self._sync_tenant_plan(sub)
        await self._db.flush()
        return self._to_response(sub)

    async def customer_portal(self) -> CustomerPortalResponse:
        sub = await self._refresh_current()
        if not is_payment_provider_configured(self._provider_name):
            return CustomerPortalResponse(
                status="configuration_required",
                provider=self._provider_name,
                message="Payment provider credentials are not configured",
            )
        if sub is None or not sub.provider_customer_id:
            raise PaymentProviderError(
                self._provider_name,
                "Billing portal requires a payment-provider customer on the subscription",
            )
        provider = get_payment_provider(sub.provider or self._provider_name)
        url = await provider.create_customer_portal_url(
            customer_id=sub.provider_customer_id,
            return_url=settings.APP_URL,
        )
        return CustomerPortalResponse(
            status="ready",
            portal_url=url,
            provider=provider.provider_name,
        )

    async def _refresh_current(self) -> Subscription | None:
        sub = await self._subscription_repo.get_current()
        if sub is None:
            return None
        now = utcnow()
        next_status = evaluate_status(
            status=sub.status,
            now=now,
            trial_end=sub.trial_end,
            current_period_end=sub.current_period_end,
            cancel_at_period_end=sub.cancel_at_period_end,
            grace_period_end=sub.grace_period_end,
        )
        if next_status != sub.status:
            sub.status = next_status
            if next_status in {
                SubscriptionStatus.EXPIRED.value,
                SubscriptionStatus.CANCELLED.value,
            }:
                sub.ended_at = sub.ended_at or now
            await self._sync_tenant_plan(sub)
            await self._db.flush()
        return sub

    async def _sync_tenant_plan(self, sub: Subscription) -> None:
        tenant = await self._tenant_repo.get_by_id_unscoped(self._tenant_id)
        if tenant is None:
            return
        tenant.plan = sub.plan_id

    def _empty_response(self) -> SubscriptionResponse:
        configured = is_payment_provider_configured(self._provider_name)
        return SubscriptionResponse(
            plan_id="",
            plan_name="",
            status=SubscriptionStatus.EXPIRED.value,
            provider=self._provider_name,
            amount_cents=0,
            display_price=format_usd_cents(0),
            payment_provider_configured=configured,
            configuration_required=not configured,
            usage_unlimited=True,
            usage_limits=None,
        )

    def _to_response(self, sub: Subscription) -> SubscriptionResponse:
        plan = get_plan(sub.plan_id)
        configured = is_payment_provider_configured(sub.provider or self._provider_name)
        if plan is not None and sub.amount_cents is None:
            amount = plan.price_cents
        else:
            amount = sub.amount_cents or 0
        return SubscriptionResponse(
            id=sub.id,
            subscription_id=sub.provider_subscription_id or str(sub.id),
            plan_id=sub.plan_id,
            plan_name=plan.name if plan else sub.plan_id,
            status=sub.status,
            provider=sub.provider,
            amount_cents=amount,
            display_price=format_usd_cents(amount),
            currency=sub.currency or "USD",
            billing_interval=sub.billing_interval,
            interval_count=sub.interval_count,
            interval_label=plan.interval_label if plan else None,
            usage_unlimited=sub.usage_limits is None,
            usage_limits=sub.usage_limits,
            trial_start=sub.trial_start,
            trial_end=sub.trial_end,
            current_period_start=sub.current_period_start,
            current_period_end=sub.current_period_end,
            cancel_at_period_end=sub.cancel_at_period_end,
            cancelled_at=sub.cancelled_at,
            grace_period_end=sub.grace_period_end,
            payment_provider_configured=configured,
            configuration_required=not configured,
        )
