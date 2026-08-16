"""Billing plan catalog and subscription persistence."""
PLAN_CATALOG = [
    {
        "id": "free",
        "name": "Free",
        "price": 0.0,
        "currency": "USD",
        "interval": "month",
        "features": ["Up to 2 agents", "100 call minutes/month", "Basic analytics"],
    },
    {
        "id": "starter",
        "name": "Starter",
        "price": 49.0,
        "currency": "USD",
        "interval": "month",
        "features": ["Up to 5 agents", "1,000 call minutes/month", "CRM integrations"],
    },
    {
        "id": "pro",
        "name": "Pro",
        "price": 149.0,
        "currency": "USD",
        "interval": "month",
        "features": ["Up to 20 agents", "5,000 call minutes/month", "Priority support"],
    },
    {
        "id": "enterprise",
        "name": "Enterprise",
        "price": 499.0,
        "currency": "USD",
        "interval": "month",
        "features": ["Unlimited agents", "Custom minutes", "Dedicated support"],
    },
]


def get_plan(plan_id: str) -> dict | None:
    return next((p for p in PLAN_CATALOG if p["id"] == plan_id), None)


def is_payment_provider_configured(provider_name: str) -> bool:
    import os

    keys_by_provider = {
        "paddle": ["PADDLE_API_KEY", "PADDLE_VENDOR_ID"],
        "lemon_squeezy": ["LEMON_SQUEEZY_API_KEY", "LEMON_SQUEEZY_STORE_ID"],
        "paypal": ["PAYPAL_CLIENT_ID", "PAYPAL_CLIENT_SECRET"],
        "stripe": ["STRIPE_API_KEY"],
    }
    required = keys_by_provider.get(provider_name, [])
    return all(os.getenv(k, "").strip() for k in required)
