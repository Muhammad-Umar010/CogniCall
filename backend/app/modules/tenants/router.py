"""Multi-tenant management."""

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.modules.tenants.schemas import InviteMemberRequest, TenantMemberResponse, TenantResponse, TenantUpdateRequest
from app.modules.tenants.service import TenantService

router = APIRouter()


@router.get("/me", response_model=TenantResponse)
async def get_current_tenant(user: CurrentUser, db: DbSession) -> TenantResponse:
    return await TenantService(db, user.tenant_id).get_current_tenant()


@router.put("/me", response_model=TenantResponse)
async def update_current_tenant(
    data: TenantUpdateRequest, user: CurrentUser, db: DbSession
) -> TenantResponse:
    return await TenantService(db, user.tenant_id, actor=user).update_tenant(data)


@router.get("/me/members", response_model=list[TenantMemberResponse])
async def list_tenant_members(user: CurrentUser, db: DbSession) -> list[TenantMemberResponse]:
    return await TenantService(db, user.tenant_id).list_members()


@router.post("/me/members/invite", response_model=TenantMemberResponse, status_code=201)
async def invite_member(
    data: InviteMemberRequest, user: CurrentUser, db: DbSession
) -> TenantMemberResponse:
    return await TenantService(db, user.tenant_id, actor=user).invite_member(data)
