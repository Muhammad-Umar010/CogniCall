"""Multi-tenant management."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/me")
async def get_current_tenant() -> dict[str, str]:
    return {"message": "Get current tenant — not yet implemented"}


@router.put("/me")
async def update_current_tenant() -> dict[str, str]:
    return {"message": "Update current tenant — not yet implemented"}


@router.get("/me/members")
async def list_tenant_members() -> dict[str, str]:
    return {"message": "List tenant members — not yet implemented"}


@router.post("/me/members/invite")
async def invite_member() -> dict[str, str]:
    return {"message": "Invite member — not yet implemented"}
