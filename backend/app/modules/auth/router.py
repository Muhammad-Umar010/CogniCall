"""Authentication API routes."""

from fastapi import APIRouter, Body, status

from app.api.deps import CurrentUserId, DbSession
from app.modules.auth.schemas import TokenRefreshRequest, TokenResponse, UserLoginRequest, UserRegisterRequest
from app.modules.auth.service import AuthService

router = APIRouter()


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(data: UserRegisterRequest, db: DbSession) -> TokenResponse:
    """Register a new user account and organization."""
    return await AuthService(db).register(data)


@router.post("/login", response_model=TokenResponse)
async def login(data: UserLoginRequest, db: DbSession) -> TokenResponse:
    """Authenticate and return JWT tokens."""
    return await AuthService(db).login(data)


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(data: TokenRefreshRequest, db: DbSession) -> TokenResponse:
    """Refresh an expired access token."""
    return await AuthService(db).refresh(data)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    db: DbSession,
    user_id: CurrentUserId,
    data: TokenRefreshRequest | None = Body(None),
) -> None:
    """Invalidate refresh token."""
    refresh_token = data.refresh_token if data else None
    await AuthService(db).logout(refresh_token, user_id)


@router.get("/oauth/{provider}/authorize")
async def oauth_authorize(provider: str) -> dict[str, str]:
    """OAuth authorization — requires external provider configuration."""
    return {
        "message": f"OAuth for {provider} requires external provider configuration",
        "provider": provider,
        "status": "not_configured",
    }


@router.get("/oauth/{provider}/callback")
async def oauth_callback(provider: str) -> dict[str, str]:
    """OAuth callback — requires external provider configuration."""
    return {
        "message": f"OAuth callback for {provider} requires external provider configuration",
        "provider": provider,
        "status": "not_configured",
    }
