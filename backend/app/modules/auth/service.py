"""Authentication service layer."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config.settings import settings
from app.core.exceptions.handlers import ConflictError, UnauthorizedError
from app.core.security.jwt import create_access_token, hash_password, verify_password
from app.core.security.refresh_tokens import (
    issue_refresh_token,
    revoke_all_user_refresh_tokens,
    revoke_refresh_token,
    validate_refresh_token,
)
from app.models import Tenant, User
from app.modules.auth.schemas import (
    TokenRefreshRequest,
    TokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
)
from app.modules.billing.service import BillingService
from app.repositories.tenant import TenantRepository
from app.repositories.user import UserRepository
from app.utils.helpers import slugify


class AuthService:
    """Registration, login, token refresh, and logout."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def _issue_tokens(self, user: User) -> TokenResponse:
        access = create_access_token({"sub": str(user.id), "tenant_id": str(user.tenant_id)})
        refresh = await issue_refresh_token(str(user.id), str(user.tenant_id))
        return TokenResponse(access_token=access, refresh_token=refresh)

    async def register(self, data: UserRegisterRequest) -> TokenResponse:
        user_repo = UserRepository(self._db, tenant_id=uuid.UUID(int=0))
        existing = await user_repo.get_by_email(data.email.lower())
        if existing:
            raise ConflictError("Email already registered")

        org_name = data.organization_name or f"{data.full_name}'s Organization"
        base_slug = slugify(org_name) or "organization"
        tenant_repo = TenantRepository(self._db)
        slug = base_slug
        suffix = 1
        while await tenant_repo.get_by_slug(slug):
            slug = f"{base_slug}-{suffix}"
            suffix += 1

        tenant = Tenant(name=org_name, slug=slug, plan=settings.DEFAULT_TENANT_PLAN)
        await tenant_repo.create(tenant)

        user = User(
            tenant_id=tenant.id,
            email=data.email.lower(),
            hashed_password=hash_password(data.password),
            full_name=data.full_name,
            role="owner",
        )
        await user_repo.create(user)
        billing = BillingService(self._db, tenant.id, user.email)
        await billing.ensure_trial()
        return await self._issue_tokens(user)

    async def login(self, data: UserLoginRequest) -> TokenResponse:
        user_repo = UserRepository(self._db, tenant_id=uuid.UUID(int=0))
        user = await user_repo.get_by_email(data.email.lower())
        if user is None or not verify_password(data.password, user.hashed_password):
            from app.core.security.audit import log_security_event

            log_security_event("authentication_failed", reason="invalid_credentials")
            raise UnauthorizedError("Invalid email or password")
        if not user.is_active:
            raise UnauthorizedError("Account is inactive")
        return await self._issue_tokens(user)

    async def refresh(self, data: TokenRefreshRequest) -> TokenResponse:
        if not data.refresh_token:
            raise UnauthorizedError("Invalid or expired refresh token")
        payload = await validate_refresh_token(data.refresh_token)
        if payload is None:
            raise UnauthorizedError("Invalid or expired refresh token")
        user_repo = UserRepository(self._db, tenant_id=uuid.UUID(int=0))
        user = await user_repo.get_by_id_unscoped(uuid.UUID(payload["sub"]))
        if user is None or not user.is_active:
            raise UnauthorizedError("User not found or inactive")
        await revoke_refresh_token(data.refresh_token)
        return await self._issue_tokens(user)

    async def logout(self, refresh_token: str | None, user_id: str | None = None) -> None:
        if refresh_token:
            await revoke_refresh_token(refresh_token)
        elif user_id:
            await revoke_all_user_refresh_tokens(user_id)
