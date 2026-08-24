"""Authentication API routes."""

from fastapi import APIRouter, Body, HTTPException, Request, Response, status

from app.api.deps import CurrentUserId, DbSession
from app.core.rate_limit import enforce_rate_limit
from app.core.security.cookies import REFRESH_COOKIE, clear_auth_cookies, set_auth_cookies
from app.modules.auth.schemas import TokenRefreshRequest, TokenResponse, UserLoginRequest, UserRegisterRequest
from app.modules.auth.service import AuthService

router = APIRouter()


async def _auth_limited(request: Request, action: str) -> None:
    identity = request.client.host if request.client else "unknown"
    await enforce_rate_limit(f"auth:{action}:{identity}", limit=20, window_seconds=60)


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(data: UserRegisterRequest, db: DbSession, request: Request, response: Response) -> TokenResponse:
    """Register a new user account and organization."""
    await _auth_limited(request, "register")
    tokens = await AuthService(db).register(data)
    set_auth_cookies(response, access_token=tokens.access_token, refresh_token=tokens.refresh_token)
    return tokens


@router.post("/login", response_model=TokenResponse)
async def login(data: UserLoginRequest, db: DbSession, request: Request, response: Response) -> TokenResponse:
    """Authenticate and return JWT tokens."""
    await _auth_limited(request, "login")
    tokens = await AuthService(db).login(data)
    set_auth_cookies(response, access_token=tokens.access_token, refresh_token=tokens.refresh_token)
    return tokens


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    db: DbSession,
    request: Request,
    response: Response,
    data: TokenRefreshRequest | None = Body(None),
) -> TokenResponse:
    """Refresh an expired access token from body or HttpOnly refresh cookie."""
    await _auth_limited(request, "refresh")
    token = (data.refresh_token if data else None) or request.cookies.get(REFRESH_COOKIE)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    tokens = await AuthService(db).refresh(TokenRefreshRequest(refresh_token=token))
    set_auth_cookies(response, access_token=tokens.access_token, refresh_token=tokens.refresh_token)
    return tokens


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    db: DbSession,
    user_id: CurrentUserId,
    request: Request,
    response: Response,
    data: TokenRefreshRequest | None = Body(None),
) -> None:
    """Invalidate refresh token from body or HttpOnly cookie."""
    refresh_token = (data.refresh_token if data else None) or request.cookies.get(REFRESH_COOKIE)
    await AuthService(db).logout(refresh_token, user_id)
    clear_auth_cookies(response)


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
