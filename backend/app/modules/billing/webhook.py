"""Verified payment-provider webhook handling.

Webhooks never trust client-provided subscription status. Signatures are
verified by the provider adapter, event IDs are stored for idempotency, and
subscription rows are updated only from the verified payload.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions.handlers import CogniCallException
from app.models import Subscription, SubscriptionEvent
from app.modules.billing.config import is_webhook_configured
from app.modules.billing.lifecycle import (
    SubscriptionStatus,
    grace_deadline,
    map_provider_status,
    utcnow,
)
from app.modules.billing.plans import get_plan
from app.modules.billing.providers.base import WebhookEvent
from app.modules.billing.providers.factory import get_payment_provider
from app.modules.billing.schemas import WebhookAckResponse
from app.repositories.subscription import SubscriptionEventRepository, SubscriptionRepository
from app.repositories.tenant import TenantRepository


class WebhookService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._subscription_repo = SubscriptionRepository(db, tenant_id=None)
        self._event_repo = SubscriptionEventRepository(db, tenant_id=None)
        self._tenant_repo = TenantRepository(db)

    async def handle(
        self, provider_name: str, payload: bytes, signature: str
    ) -> WebhookAckResponse:
        if not is_webhook_configured(provider_name):
            return WebhookAckResponse(
                status="configuration_required",
                provider=provider_name,
                message="Payment provider webhook credentials are not configured",
            )
        provider = get_payment_provider(provider_name)
        event = await provider.verify_webhook(payload, signature)
        if not event.event_id:
            raise CogniCallException(
                "Webhook event is missing an id",
                code="WEBHOOK_VERIFICATION_FAILED",
            )

        existing = await self._event_repo.get_by_provider_event(provider_name, event.event_id)
        if existing is not None:
            return WebhookAckResponse(
                status="duplicate",
                provider=provider_name,
                message="Event already processed",
                duplicate=True,
            )

        record = SubscriptionEvent(
            tenant_id=_parse_uuid(event.tenant_id),
            provider=provider_name,
            provider_event_id=event.event_id,
            event_type=event.event_type,
            payload=_safe_payload(event.payload),
        )
        try:
            await self._event_repo.create(record)
            await self._db.flush()
        except IntegrityError:
            await self._db.rollback()
            return WebhookAckResponse(
                status="duplicate",
                provider=provider_name,
                message="Event already processed",
                duplicate=True,
            )

        subscription = await self._apply_event(event)
        record.subscription_id = subscription.id if subscription else None
        if subscription is not None:
            record.tenant_id = subscription.tenant_id
        record.processed_at = utcnow()
        await self._db.flush()
        return WebhookAckResponse(status="processed", provider=provider_name)

    async def _apply_event(self, event: WebhookEvent) -> Subscription | None:
        subscription = await self._resolve_subscription(event)
        if subscription is None:
            return None

        event_type = event.event_type
        now = utcnow()

        if event.customer_id:
            subscription.provider_customer_id = event.customer_id
        if event.subscription_id:
            subscription.provider_subscription_id = event.subscription_id
        if event.plan_id and get_plan(event.plan_id):
            self._apply_plan(subscription, event.plan_id)
        if event.current_period_start:
            subscription.current_period_start = event.current_period_start
        if event.current_period_end:
            subscription.current_period_end = event.current_period_end
        subscription.cancel_at_period_end = event.cancel_at_period_end

        if event_type in {"invoice.payment_failed", "invoice.payment_action_required"}:
            subscription.status = SubscriptionStatus.PAYMENT_FAILED.value
            subscription.grace_period_end = grace_deadline(now)
        elif event_type in {"invoice.payment_succeeded", "invoice.paid"}:
            if not event.payment_verified:
                return subscription
            subscription.status = SubscriptionStatus.ACTIVE.value
            subscription.grace_period_end = None
            subscription.cancel_at_period_end = False
        elif event_type in {"customer.subscription.deleted"}:
            subscription.status = SubscriptionStatus.CANCELLED.value
            subscription.cancelled_at = subscription.cancelled_at or now
            subscription.ended_at = now
        elif (
            event_type.startswith("customer.subscription")
            or event_type == "checkout.session.completed"
        ):
            if event_type == "checkout.session.completed" and not event.payment_verified:
                return subscription
            mapped = map_provider_status(event.status or "")
            if mapped == SubscriptionStatus.CONFIGURATION_REQUIRED.value and event.payment_verified:
                mapped = SubscriptionStatus.ACTIVE.value
            if mapped == SubscriptionStatus.CANCELLED.value:
                subscription.cancelled_at = subscription.cancelled_at or now
            if mapped == SubscriptionStatus.ACTIVE.value:
                subscription.grace_period_end = None
            subscription.status = mapped

        tenant = await self._tenant_repo.get_by_id_unscoped(subscription.tenant_id)
        if tenant is not None:
            tenant.plan = subscription.plan_id
        await self._db.flush()
        return subscription

    async def _resolve_subscription(self, event: WebhookEvent) -> Subscription | None:
        tenant_uuid = _parse_uuid(event.tenant_id)
        if tenant_uuid is not None:
            found = await self._subscription_repo.get_by_tenant_unscoped(tenant_uuid)
            if found:
                return found
        if event.subscription_id:
            found = await self._subscription_repo.get_by_provider_subscription_unscoped(
                event.provider, event.subscription_id
            )
            if found and (tenant_uuid is None or found.tenant_id == tenant_uuid):
                return found
        if event.customer_id:
            found = await self._subscription_repo.get_by_provider_customer_unscoped(
                event.provider, event.customer_id
            )
            if found and (tenant_uuid is None or found.tenant_id == tenant_uuid):
                return found
        return None

    def _apply_plan(self, subscription: Subscription, plan_id: str) -> None:
        plan = get_plan(plan_id)
        if plan is None:
            return
        subscription.plan_id = plan.id
        subscription.amount_cents = plan.price_cents
        subscription.currency = plan.currency
        subscription.billing_interval = plan.interval
        subscription.interval_count = plan.interval_count


def _safe_payload(payload: dict) -> dict:
    """Persist the verified event without copying secret material."""
    if not isinstance(payload, dict):
        return {}
    return {
        "id": payload.get("id"),
        "type": payload.get("type"),
        "created": payload.get("created"),
        "livemode": payload.get("livemode"),
        "data": payload.get("data"),
    }


def _parse_uuid(value: str | None) -> UUID | None:
    if not value:
        return None
    try:
        return UUID(str(value))
    except ValueError:
        return None
