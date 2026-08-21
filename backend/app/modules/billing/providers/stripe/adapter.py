"""Stripe payment provider adapter.

Checkout, cancel, resume, portal, and webhook verification talk to Stripe only
when credentials are present. Missing credentials never produce a fake success.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlencode

import httpx

from app.core.exceptions.handlers import PaymentProviderError
from app.modules.billing.plans import get_public_plan
from app.modules.billing.providers.base import (
    CheckoutSession,
    PaymentProviderProtocol,
    SubscriptionInfo,
    SubscriptionStatus,
    WebhookEvent,
)

STRIPE_API_BASE = "https://api.stripe.com/v1"
SIGNATURE_TOLERANCE_SECONDS = 300


class StripeSignatureError(PaymentProviderError):
    def __init__(self, message: str) -> None:
        super().__init__("stripe", message)
        self.code = "WEBHOOK_VERIFICATION_FAILED"


def parse_stripe_signature_header(header: str) -> tuple[int, list[str]]:
    timestamp = None
    signatures: list[str] = []
    for item in header.split(","):
        key, _, value = item.partition("=")
        if key.strip() == "t":
            timestamp = int(value.strip())
        elif key.strip() == "v1":
            signatures.append(value.strip())
    if timestamp is None or not signatures:
        raise StripeSignatureError("Malformed Stripe-Signature header")
    return timestamp, signatures


def compute_stripe_signature(payload: bytes, timestamp: int, secret: str) -> str:
    signed = f"{timestamp}.".encode() + payload
    return hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()


def verify_stripe_signature(
    payload: bytes,
    header: str,
    secret: str,
    tolerance_seconds: int = SIGNATURE_TOLERANCE_SECONDS,
    now: int | None = None,
) -> None:
    if not secret.strip():
        raise StripeSignatureError("Stripe webhook secret is not configured")
    timestamp, signatures = parse_stripe_signature_header(header)
    expected = compute_stripe_signature(payload, timestamp, secret)
    if not any(hmac.compare_digest(expected, candidate) for candidate in signatures):
        raise StripeSignatureError("Invalid Stripe webhook signature")
    current = now if now is not None else int(time.time())
    if abs(current - timestamp) > tolerance_seconds:
        raise StripeSignatureError("Stripe webhook timestamp outside tolerance")


def _unix_to_datetime(value: Any) -> datetime | None:
    if value in (None, ""):
        return None
    try:
        return datetime.fromtimestamp(int(value), tz=UTC)
    except (TypeError, ValueError, OSError):
        return None


class StripeProvider(PaymentProviderProtocol):
    """Stripe payment gateway adapter with honest configuration handling."""

    def __init__(self, api_key: str, webhook_secret: str) -> None:
        self._api_key = (api_key or "").strip()
        self._webhook_secret = (webhook_secret or "").strip()

    @property
    def provider_name(self) -> str:
        return "stripe"

    def _require_api_key(self) -> None:
        if not self._api_key:
            raise PaymentProviderError(
                "stripe",
                "Payment provider credentials are not configured",
            )

    async def _stripe_request(
        self, method: str, path: str, data: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        self._require_api_key()
        url = f"{STRIPE_API_BASE}{path}"
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.request(
                    method,
                    url,
                    content=urlencode(data or {}) if data is not None else None,
                    headers={
                        "Authorization": f"Bearer {self._api_key}",
                        "Content-Type": "application/x-www-form-urlencoded",
                    },
                )
        except httpx.HTTPError as exc:
            raise PaymentProviderError("stripe", "Stripe request failed") from exc
        if response.status_code >= 400:
            raise PaymentProviderError("stripe", "Stripe request was rejected")
        try:
            body = response.json()
        except ValueError as exc:
            raise PaymentProviderError("stripe", "Stripe returned an invalid response") from exc
        if not isinstance(body, dict):
            raise PaymentProviderError("stripe", "Stripe returned an invalid response")
        return body

    async def create_checkout_session(
        self,
        plan_id: str,
        customer_email: str,
        success_url: str,
        cancel_url: str,
        metadata: dict[str, Any] | None = None,
    ) -> CheckoutSession:
        plan = get_public_plan(plan_id)
        if plan is None:
            raise PaymentProviderError("stripe", f"Unknown payable plan '{plan_id}'")
        meta = {str(k): str(v) for k, v in (metadata or {}).items() if v is not None}
        meta.setdefault("plan_id", plan.id)
        payload: dict[str, Any] = {
            "mode": "subscription",
            "success_url": success_url,
            "cancel_url": cancel_url,
            "customer_email": customer_email,
            "client_reference_id": meta.get("tenant_id", ""),
            "line_items[0][quantity]": "1",
            "line_items[0][price_data][currency]": plan.currency.lower(),
            "line_items[0][price_data][unit_amount]": str(plan.price_cents),
            "line_items[0][price_data][recurring][interval]": plan.interval,
            "line_items[0][price_data][recurring][interval_count]": str(plan.interval_count),
            "line_items[0][price_data][product_data][name]": plan.name,
            "subscription_data[metadata][plan_id]": plan.id,
        }
        if meta.get("tenant_id"):
            payload["metadata[tenant_id]"] = meta["tenant_id"]
            payload["subscription_data[metadata][tenant_id]"] = meta["tenant_id"]
        payload["metadata[plan_id]"] = plan.id
        session = await self._stripe_request("POST", "/checkout/sessions", payload)
        session_id = str(session.get("id") or "")
        checkout_url = str(session.get("url") or "")
        if not session_id or not checkout_url:
            raise PaymentProviderError("stripe", "Stripe checkout session was incomplete")
        return CheckoutSession(session_id=session_id, checkout_url=checkout_url, provider="stripe")

    def _to_subscription_info(self, data: dict[str, Any], plan_id: str = "") -> SubscriptionInfo:
        status_raw = str(data.get("status") or "configuration_required")
        try:
            status = SubscriptionStatus(status_raw.replace("canceled", "cancelled"))
        except ValueError:
            mapped = {
                "canceled": SubscriptionStatus.CANCELLED,
                "unpaid": SubscriptionStatus.PAYMENT_FAILED,
                "incomplete": SubscriptionStatus.PAYMENT_FAILED,
                "incomplete_expired": SubscriptionStatus.EXPIRED,
            }
            status = mapped.get(status_raw, SubscriptionStatus.CONFIGURATION_REQUIRED)
        meta = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
        return SubscriptionInfo(
            subscription_id=str(data.get("id") or ""),
            customer_id=str(data.get("customer") or ""),
            plan_id=str(meta.get("plan_id") or plan_id),
            status=status,
            current_period_start=(
                _unix_to_datetime(data.get("current_period_start")).isoformat()
                if _unix_to_datetime(data.get("current_period_start"))
                else None
            ),
            current_period_end=(
                _unix_to_datetime(data.get("current_period_end")).isoformat()
                if _unix_to_datetime(data.get("current_period_end"))
                else None
            ),
            cancel_at_period_end=bool(data.get("cancel_at_period_end")),
            metadata=meta,
        )

    async def get_subscription(self, subscription_id: str) -> SubscriptionInfo:
        data = await self._stripe_request("GET", f"/subscriptions/{subscription_id}")
        return self._to_subscription_info(data)

    async def cancel_subscription(self, subscription_id: str) -> SubscriptionInfo:
        data = await self._stripe_request(
            "POST",
            f"/subscriptions/{subscription_id}",
            {"cancel_at_period_end": "true"},
        )
        return self._to_subscription_info(data)

    async def resume_subscription(self, subscription_id: str) -> SubscriptionInfo:
        data = await self._stripe_request(
            "POST",
            f"/subscriptions/{subscription_id}",
            {"cancel_at_period_end": "false"},
        )
        return self._to_subscription_info(data)

    async def verify_webhook(self, payload: bytes, signature: str) -> WebhookEvent:
        verify_stripe_signature(payload, signature, self._webhook_secret)
        try:
            body = json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise StripeSignatureError("Stripe webhook payload is not valid JSON") from exc
        if not isinstance(body, dict):
            raise StripeSignatureError("Stripe webhook payload is not an object")
        obj = body.get("data", {}).get("object", {}) if isinstance(body.get("data"), dict) else {}
        if not isinstance(obj, dict):
            obj = {}
        meta = obj.get("metadata") if isinstance(obj.get("metadata"), dict) else {}
        event_type = str(body.get("type") or "")
        subscription_id = None
        customer_id = obj.get("customer")
        if event_type.startswith("customer.subscription"):
            subscription_id = obj.get("id")
        elif event_type.startswith("checkout.session"):
            subscription_id = obj.get("subscription")
            customer_id = obj.get("customer")
        elif event_type.startswith("invoice."):
            subscription_id = obj.get("subscription")
            customer_id = obj.get("customer")
        payment_status = str(obj.get("payment_status") or obj.get("status") or "")
        payment_verified = payment_status in {"paid", "no_payment_required", "active", "trialing"}
        if event_type == "invoice.payment_succeeded":
            payment_verified = True
        if event_type == "invoice.paid":
            payment_verified = True
        tenant_id = meta.get("tenant_id") or obj.get("client_reference_id")
        return WebhookEvent(
            event_type=event_type,
            provider="stripe",
            payload=body,
            event_id=str(body.get("id") or ""),
            subscription_id=str(subscription_id) if subscription_id else None,
            customer_id=str(customer_id) if customer_id else None,
            status=str(obj.get("status") or "") or None,
            plan_id=str(meta.get("plan_id") or "") or None,
            tenant_id=str(tenant_id) if tenant_id else None,
            current_period_start=_unix_to_datetime(obj.get("current_period_start")),
            current_period_end=_unix_to_datetime(obj.get("current_period_end")),
            cancel_at_period_end=bool(obj.get("cancel_at_period_end")),
            payment_verified=payment_verified,
            metadata={str(k): str(v) for k, v in meta.items()},
        )

    async def create_customer_portal_url(self, customer_id: str, return_url: str) -> str:
        data = await self._stripe_request(
            "POST",
            "/billing_portal/sessions",
            {"customer": customer_id, "return_url": return_url},
        )
        url = str(data.get("url") or "")
        if not url:
            raise PaymentProviderError("stripe", "Stripe billing portal URL was missing")
        return url
