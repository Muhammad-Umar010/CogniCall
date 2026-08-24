"""Fail-closed internal service authentication."""

from __future__ import annotations

import hmac
from typing import Annotated
from uuid import UUID

from fastapi import Header, HTTPException, status

from app.core.config.settings import get_settings
from app.core.security.audit import log_security_event


async def verify_internal_token(
    x_internal_token: Annotated[str | None, Header()] = None,
) -> None:
    """Require a configured INTERNAL_API_KEY on every internal request."""
    expected = (get_settings().INTERNAL_API_KEY or "").strip()
    if not expected:
        log_security_event("internal_auth_rejected", reason="key_not_configured")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Internal API key is not configured",
        )
    provided = (x_internal_token or "").strip()
    if not provided or not hmac.compare_digest(provided, expected):
        log_security_event("internal_auth_rejected", reason="invalid_or_missing_key")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized",
        )
    from app.core.rate_limit import enforce_rate_limit

    await enforce_rate_limit(f"internal:{provided[:8]}", limit=1200, window_seconds=60)


def assert_internal_tenant(claimed_tenant_id: UUID | None, resource_tenant_id: UUID | None) -> None:
    """Reject cross-tenant internal calls when a resource tenant is known."""
    if claimed_tenant_id is None or resource_tenant_id is None:
        return
    if claimed_tenant_id != resource_tenant_id:
        log_security_event(
            "cross_tenant_internal_access",
            claimed_tenant_id=str(claimed_tenant_id),
            resource_tenant_id=str(resource_tenant_id),
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant access denied",
        )
