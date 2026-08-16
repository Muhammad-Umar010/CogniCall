"""Backend API client for internal service calls."""

from __future__ import annotations

from typing import Any

import httpx

from app.core.config import settings
from app.core.exceptions import UnauthorizedError, ValidationError


class BackendClient:
    """Calls backend internal APIs (agent verification, etc.)."""

    def __init__(self, base_url: str | None = None, api_key: str | None = None) -> None:
        self._base_url = (base_url or settings.BACKEND_URL).rstrip("/")
        self._api_key = api_key if api_key is not None else settings.INTERNAL_API_KEY

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["X-Internal-Token"] = self._api_key
        return headers

    async def verify_agent(self, *, tenant_id: str, agent_id: str) -> dict[str, Any]:
        url = f"{self._base_url}/api/v1/internal/agents/{agent_id}/verify"
        params = {"tenant_id": tenant_id}
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.get(url, params=params, headers=self._headers())
        except httpx.HTTPError as exc:
            raise ValidationError(f"Agent verification failed: {exc}") from exc

        if response.status_code == 404:
            raise UnauthorizedError("Agent not found for this tenant")
        if response.status_code == 401:
            raise UnauthorizedError("Internal agent verification unauthorized")
        if response.status_code >= 400:
            raise ValidationError(f"Agent verification error: HTTP {response.status_code}")
        return response.json()
