"""Billing API routes."""

from fastapi import APIRouter, Request

router = APIRouter()


@router.get("/plans")
async def list_plans() -> dict[str, str]:
    """List available subscription plans."""
    return {"message": "List plans — not yet implemented"}


@router.post("/checkout")
async def create_checkout() -> dict[str, str]:
    """Create a checkout session via the active payment provider."""
    return {"message": "Create checkout — not yet implemented"}


@router.get("/subscription")
async def get_subscription() -> dict[str, str]:
    """Get current tenant subscription status."""
    return {"message": "Get subscription — not yet implemented"}


@router.post("/subscription/cancel")
async def cancel_subscription() -> dict[str, str]:
    """Cancel the current subscription."""
    return {"message": "Cancel subscription — not yet implemented"}


@router.get("/portal")
async def customer_portal() -> dict[str, str]:
    """Get customer billing portal URL."""
    return {"message": "Customer portal — not yet implemented"}


@router.post("/webhooks/{provider}")
async def payment_webhook(provider: str, request: Request) -> dict[str, str]:
    """Handle payment provider webhook events."""
    return {"message": f"Webhook for {provider} — not yet implemented"}
