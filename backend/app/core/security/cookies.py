"""HttpOnly auth cookie helpers."""

from __future__ import annotations

from fastapi import Response

from app.core.config.settings import get_settings

ACCESS_COOKIE = "cognicall_access"
REFRESH_COOKIE = "cognicall_refresh"
SESSION_COOKIE = "cognicall-auth"


def _cookie_kwargs() -> dict:
    settings = get_settings()
    secure = settings.APP_ENV in {"production", "staging"}
    return {
        "httponly": True,
        "secure": secure,
        "samesite": "lax",
        "path": "/",
    }


def set_auth_cookies(response: Response, *, access_token: str, refresh_token: str) -> None:
    settings = get_settings()
    kwargs = _cookie_kwargs()
    response.set_cookie(
        ACCESS_COOKIE,
        access_token,
        max_age=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        **kwargs,
    )
    response.set_cookie(
        REFRESH_COOKIE,
        refresh_token,
        max_age=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
        **kwargs,
    )
    response.set_cookie(
        SESSION_COOKIE,
        "1",
        max_age=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
        httponly=False,
        secure=kwargs["secure"],
        samesite="lax",
        path="/",
    )


def clear_auth_cookies(response: Response) -> None:
    kwargs = _cookie_kwargs()
    response.delete_cookie(ACCESS_COOKIE, path=kwargs["path"])
    response.delete_cookie(REFRESH_COOKIE, path=kwargs["path"])
    response.delete_cookie(SESSION_COOKIE, path="/")
