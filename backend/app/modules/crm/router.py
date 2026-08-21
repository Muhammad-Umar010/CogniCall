"""CRM API routes."""

from uuid import UUID

from fastapi import APIRouter, Query
from fastapi.responses import RedirectResponse

from app.api.deps import CurrentUser, DbSession
from app.modules.crm.schemas import CrmConnectResponse, CrmIntegrationResponse
from app.modules.crm.service import CrmService

router = APIRouter()


@router.get("/integrations", response_model=list[CrmIntegrationResponse])
async def list_crm_integrations(
    user: CurrentUser, db: DbSession
) -> list[CrmIntegrationResponse]:
    return await CrmService(db, user.tenant_id, user.id).list_integrations()


@router.get("/{provider}/connect", response_model=CrmConnectResponse)
async def start_crm_oauth(
    provider: str, user: CurrentUser, db: DbSession
) -> CrmConnectResponse:
    return await CrmService(db, user.tenant_id, user.id).start_oauth(provider)


@router.get("/{provider}/callback")
async def crm_oauth_callback(
    provider: str,
    db: DbSession,
    code: str | None = Query(None),
    state: str | None = Query(None),
    error: str | None = Query(None),
) -> RedirectResponse:
    service = CrmService(db, tenant_id=UUID(int=0))
    if error or not code or not state:
        url = service.frontend_redirect(error="oauth_denied", provider=provider)
        return RedirectResponse(url)
    try:
        await service.complete_oauth(provider, code, state)
        url = service.frontend_redirect(provider=provider)
    except Exception:
        url = service.frontend_redirect(error="oauth_failed", provider=provider)
    return RedirectResponse(url)


@router.post("/{provider}/disconnect", response_model=CrmIntegrationResponse)
async def disconnect_crm(
    provider: str, user: CurrentUser, db: DbSession
) -> CrmIntegrationResponse:
    return await CrmService(db, user.tenant_id, user.id).disconnect(provider)
