"""Billing plans, lifecycle, Stripe signature, and subscription API tests."""

from __future__ import annotations

import json
import time
import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.modules.billing.lifecycle import evaluate_status, map_provider_status, trial_window
from app.modules.billing.plans import (
    PRO_PLAN,
    PRO_PLUS_PLAN,
    STANDARD_PLAN,
    TRIAL_PLAN,
    ULTIMATE_PLAN,
    format_usd_cents,
    get_plan,
    get_public_plan,
)
from app.modules.billing.providers.factory import get_payment_provider
from app.modules.billing.providers.stripe.adapter import (
    StripeSignatureError,
    compute_stripe_signature,
    verify_stripe_signature,
)
from tests.conftest import API, register_test_user

WEBHOOK_SECRET = "whsec_test_cognicall"


def _auth_headers_and_tenant(client) -> tuple[dict[str, str], str]:
    headers, _email = register_test_user(client)
    me = client.get(f"{API}/users/me", headers=headers)
    assert me.status_code == 200
    return headers, me.json()["tenant_id"]


def _signed_stripe_event(
    payload: dict,
    secret: str = WEBHOOK_SECRET,
    timestamp: int | None = None,
) -> tuple[bytes, str]:
    body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    ts = timestamp if timestamp is not None else int(time.time())
    signature = compute_stripe_signature(body, ts, secret)
    return body, f"t={ts},v1={signature}"


def _configure_stripe(
    monkeypatch: pytest.MonkeyPatch,
    *,
    api_key: str = "sk_test_dummy",
    webhook: str = WEBHOOK_SECRET,
) -> None:
    monkeypatch.setenv("PAYMENT_PROVIDER", "stripe")
    monkeypatch.setenv("STRIPE_API_KEY", api_key)
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", webhook)


class TestPlanDefinitions:
    def test_canonical_prices_are_integer_cents(self):
        assert STANDARD_PLAN.price_cents == 9999
        assert PRO_PLAN.price_cents == 19999
        assert PRO_PLUS_PLAN.price_cents == 49999
        assert ULTIMATE_PLAN.price_cents == 109999
        assert TRIAL_PLAN.price_cents == 0
        for plan in (TRIAL_PLAN, STANDARD_PLAN, PRO_PLAN, PRO_PLUS_PLAN, ULTIMATE_PLAN):
            assert isinstance(plan.price_cents, int)
            assert type(plan.price_cents) is int

    def test_billing_intervals(self):
        assert STANDARD_PLAN.interval_count == 1
        assert STANDARD_PLAN.interval == "month"
        assert PRO_PLAN.interval_count == 3
        assert PRO_PLUS_PLAN.interval_count == 6
        assert ULTIMATE_PLAN.interval == "year"
        assert ULTIMATE_PLAN.interval_count == 1
        assert ULTIMATE_PLAN.billing_interval_months == 12

    def test_display_prices_use_integer_math(self):
        assert format_usd_cents(9999) == "99.99"
        assert format_usd_cents(19999) == "199.99"
        assert format_usd_cents(49999) == "499.99"
        assert format_usd_cents(109999) == "1,099.99"
        assert format_usd_cents(0) == "0.00"
        dollars, remainder = divmod(109999, 100)
        assert dollars == 1099
        assert remainder == 99

    def test_trial_is_not_public_and_paid_plans_are(self):
        assert get_public_plan("free_trial") is None
        assert get_plan("free_trial") is TRIAL_PLAN
        assert get_public_plan("standard") is STANDARD_PLAN

    def test_unlimited_usage_flag(self):
        assert STANDARD_PLAN.usage_unlimited is True
        assert "Unlimited voice usage" in STANDARD_PLAN.features


class TestLifecycle:
    def test_trial_window_is_one_month(self):
        start = datetime(2026, 1, 15, 12, 0, tzinfo=UTC)
        trial_start, trial_end = trial_window(start)
        assert trial_start == start
        assert trial_end == datetime(2026, 2, 15, 12, 0, tzinfo=UTC)

    def test_trial_expiration(self):
        now = datetime(2026, 3, 1, tzinfo=UTC)
        assert (
            evaluate_status(status="trialing", now=now, trial_end=datetime(2026, 2, 1, tzinfo=UTC))
            == "expired"
        )
        assert (
            evaluate_status(status="trialing", now=now, trial_end=datetime(2026, 4, 1, tzinfo=UTC))
            == "trialing"
        )

    def test_payment_failure_grace_then_expired(self):
        now = datetime(2026, 3, 10, tzinfo=UTC)
        assert (
            evaluate_status(
                status="payment_failed",
                now=now,
                grace_period_end=datetime(2026, 3, 15, tzinfo=UTC),
            )
            == "payment_failed"
        )
        assert (
            evaluate_status(
                status="payment_failed",
                now=now,
                grace_period_end=datetime(2026, 3, 1, tzinfo=UTC),
            )
            == "expired"
        )

    def test_cancel_at_period_end_becomes_cancelled(self):
        now = datetime(2026, 3, 10, tzinfo=UTC)
        assert (
            evaluate_status(
                status="active",
                now=now,
                current_period_end=datetime(2026, 3, 1, tzinfo=UTC),
                cancel_at_period_end=True,
            )
            == "cancelled"
        )

    def test_map_provider_status(self):
        assert map_provider_status("canceled") == "cancelled"
        assert map_provider_status("past_due") == "past_due"
        assert map_provider_status("unpaid") == "payment_failed"
        assert map_provider_status("active") == "active"


class TestStripeSignature:
    def test_valid_signature(self):
        payload = b'{"id":"evt_1"}'
        ts = int(time.time())
        header = f"t={ts},v1={compute_stripe_signature(payload, ts, WEBHOOK_SECRET)}"
        verify_stripe_signature(payload, header, WEBHOOK_SECRET)

    def test_invalid_signature_rejected(self):
        payload = b'{"id":"evt_1"}'
        ts = int(time.time())
        header = f"t={ts},v1=deadbeef"
        with pytest.raises(StripeSignatureError):
            verify_stripe_signature(payload, header, WEBHOOK_SECRET)

    def test_missing_secret_rejected(self):
        with pytest.raises(StripeSignatureError):
            verify_stripe_signature(b"{}", "t=1,v1=abc", "")


class TestBillingFactory:
    def test_stripe_provider(self):
        provider = get_payment_provider("stripe")
        assert provider.provider_name == "stripe"


class TestBillingAPI:
    def test_plans_endpoint(self, client):
        headers, _ = register_test_user(client)
        response = client.get(f"{API}/billing/plans", headers=headers)
        assert response.status_code == 200
        plans = response.json()
        ids = [plan["id"] for plan in plans]
        assert ids == ["standard", "pro", "pro_plus", "ultimate"]
        by_id = {plan["id"]: plan for plan in plans}
        assert by_id["standard"]["price_cents"] == 9999
        assert by_id["standard"]["interval_label"] == "1 Month"
        assert by_id["pro"]["price_cents"] == 19999
        assert by_id["pro"]["interval_label"] == "3 Months"
        assert by_id["pro_plus"]["price_cents"] == 49999
        assert by_id["ultimate"]["price_cents"] == 109999
        assert by_id["ultimate"]["display_price"] == "1,099.99"
        for plan in plans:
            assert plan["usage_unlimited"] is True
            assert "Unlimited voice usage" in plan["features"]
            assert isinstance(plan["price_cents"], int)

    def test_new_organization_receives_trial(self, client):
        headers, _ = register_test_user(client)
        response = client.get(f"{API}/billing/subscription", headers=headers)
        assert response.status_code == 200
        body = response.json()
        assert body["plan_id"] == "free_trial"
        assert body["status"] == "trialing"
        assert body["amount_cents"] == 0
        assert body["usage_unlimited"] is True
        assert body["trial_start"]
        assert body["trial_end"]
        trial_start = datetime.fromisoformat(body["trial_start"].replace("Z", "+00:00"))
        trial_end = datetime.fromisoformat(body["trial_end"].replace("Z", "+00:00"))
        assert trial_end > trial_start

    def test_trial_cannot_be_started_twice(self, client):
        headers, _ = register_test_user(client)
        response = client.post(f"{API}/billing/subscription/trial", headers=headers)
        assert response.status_code == 409

    def test_checkout_configuration_required(self, client, monkeypatch):
        _configure_stripe(monkeypatch, api_key="", webhook="")
        headers, _ = register_test_user(client)
        response = client.post(
            f"{API}/billing/checkout",
            headers=headers,
            json={
                "plan_id": "standard",
                "success_url": "http://localhost:3000/billing?ok=1",
                "cancel_url": "http://localhost:3000/billing?ok=0",
            },
        )
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "configuration_required"
        assert body["checkout_url"] is None
        assert body["session_id"] is None

    def test_checkout_unknown_plan(self, client):
        headers, _ = register_test_user(client)
        response = client.post(
            f"{API}/billing/checkout",
            headers=headers,
            json={
                "plan_id": "free_trial",
                "success_url": "http://localhost:3000/ok",
                "cancel_url": "http://localhost:3000/cancel",
            },
        )
        assert response.status_code == 404

    def test_cancel_trial(self, client):
        headers, _ = register_test_user(client)
        response = client.post(f"{API}/billing/subscription/cancel", headers=headers)
        assert response.status_code == 200
        assert response.json()["status"] == "cancelled"

    def test_cancelled_trial_cannot_be_resumed_to_active(self, client):
        headers, _ = register_test_user(client)
        cancelled = client.post(f"{API}/billing/subscription/cancel", headers=headers)
        assert cancelled.status_code == 200
        resumed = client.post(f"{API}/billing/subscription/resume", headers=headers)
        assert resumed.status_code == 409
        current = client.get(f"{API}/billing/subscription", headers=headers).json()
        assert current["status"] == "cancelled"
        assert current["plan_id"] == "free_trial"

    def test_tenant_isolation(self, client):
        headers_a, _ = register_test_user(client)
        client.post(f"{API}/billing/subscription/cancel", headers=headers_a)
        headers_b, _ = register_test_user(client)
        sub_a = client.get(f"{API}/billing/subscription", headers=headers_a).json()
        sub_b = client.get(f"{API}/billing/subscription", headers=headers_b).json()
        assert sub_a["status"] == "cancelled"
        assert sub_b["status"] == "trialing"
        assert sub_a["id"] != sub_b["id"]

    def test_webhook_configuration_required(self, client, monkeypatch):
        _configure_stripe(monkeypatch, api_key="", webhook="")
        response = client.post(f"{API}/billing/webhooks/stripe", content=b"{}")
        assert response.status_code == 200
        assert response.json()["status"] == "configuration_required"

    def test_webhook_invalid_signature(self, client, monkeypatch):
        _configure_stripe(monkeypatch)
        response = client.post(
            f"{API}/billing/webhooks/stripe",
            content=b'{"id":"evt_bad"}',
            headers={"Stripe-Signature": "t=1,v1=invalid"},
        )
        assert response.status_code == 403

    def test_webhook_activates_paid_plan_and_is_idempotent(self, client, monkeypatch):
        _configure_stripe(monkeypatch)
        headers, tenant_id = _auth_headers_and_tenant(client)
        period_end = int((datetime.now(UTC) + timedelta(days=30)).timestamp())
        provider_sub_id = f"sub_{uuid.uuid4().hex}"
        event = {
            "id": f"evt_{uuid.uuid4().hex}",
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "id": f"cs_{uuid.uuid4().hex}",
                    "customer": f"cus_{uuid.uuid4().hex}",
                    "subscription": provider_sub_id,
                    "payment_status": "paid",
                    "client_reference_id": tenant_id,
                    "metadata": {"tenant_id": tenant_id, "plan_id": "standard"},
                    "current_period_end": period_end,
                }
            },
        }
        body, signature = _signed_stripe_event(event)
        first = client.post(
            f"{API}/billing/webhooks/stripe",
            content=body,
            headers={"Stripe-Signature": signature},
        )
        assert first.status_code == 200
        assert first.json()["status"] == "processed"
        assert first.json()["duplicate"] is False

        second = client.post(
            f"{API}/billing/webhooks/stripe",
            content=body,
            headers={"Stripe-Signature": signature},
        )
        assert second.status_code == 200
        assert second.json()["status"] == "duplicate"
        assert second.json()["duplicate"] is True

        sub = client.get(f"{API}/billing/subscription", headers=headers).json()
        assert sub["status"] == "active"
        assert sub["plan_id"] == "standard"
        assert sub["amount_cents"] == 9999
        assert sub["subscription_id"] == provider_sub_id

    def test_webhook_payment_failure(self, client, monkeypatch):
        _configure_stripe(monkeypatch)
        headers, tenant_id = _auth_headers_and_tenant(client)
        event = {
            "id": f"evt_{uuid.uuid4().hex}",
            "type": "invoice.payment_failed",
            "data": {
                "object": {
                    "id": f"in_{uuid.uuid4().hex}",
                    "customer": f"cus_{uuid.uuid4().hex}",
                    "subscription": f"sub_{uuid.uuid4().hex}",
                    "status": "open",
                    "metadata": {"tenant_id": tenant_id, "plan_id": "standard"},
                }
            },
        }
        body, signature = _signed_stripe_event(event)
        response = client.post(
            f"{API}/billing/webhooks/stripe",
            content=body,
            headers={"Stripe-Signature": signature},
        )
        assert response.status_code == 200
        sub = client.get(f"{API}/billing/subscription", headers=headers).json()
        assert sub["status"] == "payment_failed"
        assert sub["grace_period_end"]

    def test_cancel_and_resume_paid_period(self, client, monkeypatch):
        _configure_stripe(monkeypatch)
        headers, tenant_id = _auth_headers_and_tenant(client)
        period_end = int((datetime.now(UTC) + timedelta(days=20)).timestamp())
        event = {
            "id": f"evt_{uuid.uuid4().hex}",
            "type": "customer.subscription.updated",
            "data": {
                "object": {
                    "id": f"sub_{uuid.uuid4().hex}",
                    "customer": f"cus_{uuid.uuid4().hex}",
                    "status": "active",
                    "cancel_at_period_end": False,
                    "current_period_end": period_end,
                    "metadata": {"tenant_id": tenant_id, "plan_id": "pro"},
                }
            },
        }
        body, signature = _signed_stripe_event(event)
        assert client.post(
            f"{API}/billing/webhooks/stripe",
            content=body,
            headers={"Stripe-Signature": signature},
        ).json()["status"] == "processed"

        # Provider is "configured" via dummy key; mock cancel/resume so we do not call Stripe.
        from app.modules.billing.providers.base import SubscriptionInfo, SubscriptionStatus
        from app.modules.billing.providers.stripe.adapter import StripeProvider

        async def fake_cancel(self, subscription_id: str) -> SubscriptionInfo:
            return SubscriptionInfo(
                subscription_id=subscription_id,
                customer_id="cus_resume",
                plan_id="pro",
                status=SubscriptionStatus.ACTIVE,
                cancel_at_period_end=True,
            )

        async def fake_resume(self, subscription_id: str) -> SubscriptionInfo:
            return SubscriptionInfo(
                subscription_id=subscription_id,
                customer_id="cus_resume",
                plan_id="pro",
                status=SubscriptionStatus.ACTIVE,
                cancel_at_period_end=False,
            )

        monkeypatch.setattr(StripeProvider, "cancel_subscription", fake_cancel)
        monkeypatch.setattr(StripeProvider, "resume_subscription", fake_resume)

        cancelled = client.post(f"{API}/billing/subscription/cancel", headers=headers)
        assert cancelled.status_code == 200
        assert cancelled.json()["cancel_at_period_end"] is True

        resumed = client.post(f"{API}/billing/subscription/resume", headers=headers)
        assert resumed.status_code == 200
        assert resumed.json()["cancel_at_period_end"] is False
        assert resumed.json()["status"] == "active"
        assert resumed.json()["plan_id"] == "pro"
        assert resumed.json()["amount_cents"] == 19999

    def test_paid_resume_requires_configured_provider(self, client, monkeypatch):
        _configure_stripe(monkeypatch)
        headers, tenant_id = _auth_headers_and_tenant(client)
        period_end = int((datetime.now(UTC) + timedelta(days=20)).timestamp())
        event = {
            "id": f"evt_{uuid.uuid4().hex}",
            "type": "customer.subscription.updated",
            "data": {
                "object": {
                    "id": f"sub_{uuid.uuid4().hex}",
                    "customer": f"cus_{uuid.uuid4().hex}",
                    "status": "active",
                    "cancel_at_period_end": False,
                    "current_period_end": period_end,
                    "metadata": {"tenant_id": tenant_id, "plan_id": "pro"},
                }
            },
        }
        body, signature = _signed_stripe_event(event)
        assert client.post(
            f"{API}/billing/webhooks/stripe",
            content=body,
            headers={"Stripe-Signature": signature},
        ).json()["status"] == "processed"

        from app.modules.billing.providers.base import SubscriptionInfo, SubscriptionStatus
        from app.modules.billing.providers.stripe.adapter import StripeProvider

        async def fake_cancel(self, subscription_id: str) -> SubscriptionInfo:
            return SubscriptionInfo(
                subscription_id=subscription_id,
                customer_id="cus_resume_unconfigured",
                plan_id="pro",
                status=SubscriptionStatus.ACTIVE,
                cancel_at_period_end=True,
            )

        monkeypatch.setattr(StripeProvider, "cancel_subscription", fake_cancel)
        cancelled = client.post(f"{API}/billing/subscription/cancel", headers=headers)
        assert cancelled.status_code == 200
        monkeypatch.setenv("STRIPE_API_KEY", "")
        resumed = client.post(f"{API}/billing/subscription/resume", headers=headers)
        assert resumed.status_code == 409
        current = client.get(f"{API}/billing/subscription", headers=headers).json()
        assert current["plan_id"] == "pro"
        assert current["cancel_at_period_end"] is True
        assert current["status"] != "trialing"
