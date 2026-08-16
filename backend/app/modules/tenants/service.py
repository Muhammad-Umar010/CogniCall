"""Tenant service layer."""

import secrets
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions.handlers import ConflictError, ForbiddenError, NotFoundError
from app.core.security.jwt import hash_password
from app.models import User
from app.modules.tenants.schemas import InviteMemberRequest, TenantMemberResponse, TenantResponse, TenantUpdateRequest
from app.repositories.tenant import TenantRepository
from app.repositories.user import UserRepository


class TenantService:
    """Multi-tenant organization management."""

    def __init__(self, db: AsyncSession, tenant_id: UUID, actor: User | None = None) -> None:
        self._db = db
        self._tenant_id = tenant_id
        self._actor = actor
        self._tenant_repo = TenantRepository(db)
        self._user_repo = UserRepository(db, tenant_id)

    async def get_current_tenant(self) -> TenantResponse:
        tenant = await self._tenant_repo.get_by_id_unscoped(self._tenant_id)
        if tenant is None:
            raise NotFoundError("Tenant", str(self._tenant_id))
        return TenantResponse.model_validate(tenant)

    async def update_tenant(self, data: TenantUpdateRequest) -> TenantResponse:
        if self._actor and self._actor.role not in ("owner", "admin"):
            raise ForbiddenError("Only owners and admins can update organization settings")
        tenant = await self._tenant_repo.get_by_id_unscoped(self._tenant_id)
        if tenant is None:
            raise NotFoundError("Tenant", str(self._tenant_id))
        if data.name is not None:
            tenant.name = data.name
        await self._db.flush()
        await self._db.refresh(tenant)
        return TenantResponse.model_validate(tenant)

    async def list_members(self) -> list[TenantMemberResponse]:
        members = await self._user_repo.list_by_tenant()
        return [
            TenantMemberResponse(
                id=m.id,
                email=m.email,
                full_name=m.full_name,
                role=m.role,
                is_active=m.is_active,
            )
            for m in members
        ]

    async def invite_member(self, data: InviteMemberRequest) -> TenantMemberResponse:
        if self._actor and self._actor.role not in ("owner", "admin"):
            raise ForbiddenError("Only owners and admins can invite members")
        if data.role not in ("member", "admin"):
            raise ForbiddenError("Invalid role for invitation")

        global_repo = UserRepository(self._db, self._tenant_id)
        existing = await global_repo.get_by_email(data.email.lower())
        if existing:
            if existing.tenant_id != self._tenant_id:
                raise ConflictError("User belongs to another organization")
            raise ConflictError("User is already a member")

        temp_password = secrets.token_urlsafe(16)
        member = User(
            tenant_id=self._tenant_id,
            email=data.email.lower(),
            hashed_password=hash_password(temp_password),
            full_name=data.email.split("@")[0],
            role=data.role,
            is_active=False,
        )
        await self._user_repo.create(member)
        return TenantMemberResponse(
            id=member.id,
            email=member.email,
            full_name=member.full_name,
            role=member.role,
            is_active=member.is_active,
        )
