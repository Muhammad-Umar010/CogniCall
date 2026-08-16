"""Integration Pydantic schemas."""

from pydantic import BaseModel


class IntegrationProviderResponse(BaseModel):
    id: str
    name: str
    category: str
    description: str
    is_connected: bool
    logo_url: str | None = None


class IntegrationConnectRequest(BaseModel):
    credentials: dict


class IntegrationStatusResponse(BaseModel):
    provider: str
    is_connected: bool
    last_synced_at: str | None
    error: str | None = None
