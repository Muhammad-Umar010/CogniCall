"""Shared API dependencies."""

from typing import Annotated, Callable
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database.session import get_db
from app.core.exceptions.handlers import ForbiddenError
from app.core.security.cookies import ACCESS_COOKIE
from app.core.security.jwt import decode_token
from app.models import User
from app.repositories.user import UserRepository

security_scheme = HTTPBearer(auto_error=False)

DbSession = Annotated[AsyncSession, Depends(get_db)]


async def get_current_user_id(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security_scheme)],
) -> str:
    """Extract authenticated user ID from JWT bearer token or HttpOnly cookie."""
    token = credentials.credentials if credentials is not None else None
    if not token:
        token = request.cookies.get(ACCESS_COOKIE)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    payload = decode_token(token)
    if payload is None or payload.get("type") != "access":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload")
    return user_id


CurrentUserId = Annotated[str, Depends(get_current_user_id)]


async def get_current_user(request: Request, db: DbSession, user_id: CurrentUserId) -> User:
    """Load the authenticated user from the database."""
    import structlog

    repo = UserRepository(db, tenant_id=UUID(int=0))
    user = await repo.get_by_id_unscoped(UUID(user_id))
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account is inactive")
    request.state.tenant_id = str(user.tenant_id)
    request.state.user_id = str(user.id)
    structlog.contextvars.bind_contextvars(tenant_id=str(user.tenant_id), user_id=str(user.id))
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: str) -> Callable[..., User]:
    """Dependency factory enforcing one of the given roles."""

    async def _require(user: CurrentUser) -> User:
        if user.role not in roles:
            raise ForbiddenError("Insufficient permissions")
        return user

    return _require


AdminUser = Annotated[User, Depends(require_roles("owner", "admin"))]
