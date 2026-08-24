"""Integrations API routes."""

from fastapi import APIRouter

from app.api.deps import AdminUser, CurrentUser, DbSession
from app.modules.integrations.schemas import (
    IntegrationConnectRequest,
    IntegrationProviderResponse,
    IntegrationStatusResponse,
)
from app.modules.integrations.service import IntegrationService

router = APIRouter()


@router.get("/", response_model=list[IntegrationProviderResponse])
async def list_integrations(user: CurrentUser, db: DbSession) -> list[IntegrationProviderResponse]:
    return await IntegrationService(db, user.tenant_id).list_integrations()


@router.post("/{provider}/connect", response_model=IntegrationStatusResponse)
async def connect_integration(
    provider: str, data: IntegrationConnectRequest, user: AdminUser, db: DbSession
) -> IntegrationStatusResponse:
    return await IntegrationService(db, user.tenant_id).connect(provider, data)


@router.delete("/{provider}/disconnect", response_model=IntegrationStatusResponse)
async def disconnect_integration(
    provider: str, user: AdminUser, db: DbSession
) -> IntegrationStatusResponse:
    return await IntegrationService(db, user.tenant_id).disconnect(provider)


@router.get("/{provider}/status", response_model=IntegrationStatusResponse)
async def integration_status(
    provider: str, user: CurrentUser, db: DbSession
) -> IntegrationStatusResponse:
    return await IntegrationService(db, user.tenant_id).get_status(provider)
