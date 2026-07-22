"""Integrations API routes."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/")
async def list_integrations() -> dict[str, str]:
    """List available and connected integrations."""
    return {"message": "List integrations — not yet implemented"}


@router.post("/{provider}/connect")
async def connect_integration(provider: str) -> dict[str, str]:
    """Connect a new integration provider."""
    return {"message": f"Connect {provider} — not yet implemented"}


@router.delete("/{provider}/disconnect")
async def disconnect_integration(provider: str) -> dict[str, str]:
    """Disconnect an integration provider."""
    return {"message": f"Disconnect {provider} — not yet implemented"}


@router.get("/{provider}/status")
async def integration_status(provider: str) -> dict[str, str]:
    """Check integration connection status."""
    return {"message": f"Status for {provider} — not yet implemented"}
