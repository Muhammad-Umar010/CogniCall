"""OAuth package."""

from app.core.oauth.providers import (
    OAuthProvider,
    get_google_oauth_provider,
    get_microsoft_oauth_provider,
)

__all__ = ["OAuthProvider", "get_google_oauth_provider", "get_microsoft_oauth_provider"]
