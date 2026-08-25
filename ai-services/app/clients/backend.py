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
        try:
            import structlog

            request_id = structlog.contextvars.get_contextvars().get("request_id")
            if request_id:
                headers["X-Request-ID"] = str(request_id)
        except Exception:
            pass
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

    async def execute_tool(
        self,
        *,
        tenant_id: str,
        tool_id: str,
        arguments: dict[str, Any],
        agent_id: str | None = None,
        campaign_id: str | None = None,
        call_id: str | None = None,
        practice_session_id: str | None = None,
        is_practice: bool = False,
    ) -> dict[str, Any]:
        url = f"{self._base_url}/api/v1/internal/tools/execute"
        payload = {
            "tenant_id": tenant_id,
            "agent_id": agent_id,
            "campaign_id": campaign_id,
            "call_id": call_id,
            "practice_session_id": practice_session_id,
            "is_practice": is_practice,
            "tool_id": tool_id,
            "arguments": arguments,
        }
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(url, json=payload, headers=self._headers())
        except httpx.HTTPError as exc:
            raise ValidationError(f"Tool execution failed: {exc}") from exc
        if response.status_code >= 400:
            raise ValidationError(f"Tool execution error: HTTP {response.status_code}")
        return response.json()

    async def route_workforce(self, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self._base_url}/api/v1/internal/workforce/route"
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.post(url, json=payload, headers=self._headers())
        except httpx.HTTPError as exc:
            raise ValidationError(f"Workforce routing failed: {exc}") from exc
        if response.status_code >= 400:
            raise ValidationError(f"Workforce routing error: HTTP {response.status_code}")
        return response.json()

    async def request_handoff(self, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self._base_url}/api/v1/internal/workforce/handoff"
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                response = await client.post(url, json=payload, headers=self._headers())
        except httpx.HTTPError as exc:
            raise ValidationError(f"Agent handoff failed: {exc}") from exc
        if response.status_code >= 400:
            raise ValidationError(f"Agent handoff error: HTTP {response.status_code}")
        return response.json()

    async def recover_workforce(self, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self._base_url}/api/v1/internal/workforce/recover"
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                response = await client.post(url, json=payload, headers=self._headers())
        except httpx.HTTPError as exc:
            raise ValidationError(f"Workforce recovery failed: {exc}") from exc
        if response.status_code >= 400:
            raise ValidationError(f"Workforce recovery error: HTTP {response.status_code}")
        return response.json()

    async def create_workflow(self, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self._base_url}/api/v1/internal/execution/workflows"
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(url, json=payload, headers=self._headers())
        except httpx.HTTPError as exc:
            raise ValidationError(f"Workflow create failed: {exc}") from exc
        if response.status_code >= 400:
            raise ValidationError(f"Workflow create error: HTTP {response.status_code}")
        return response.json()

    async def get_customer_context(
        self,
        *,
        tenant_id: str,
        phone_number: str | None = None,
        customer_id: str | None = None,
        call_id: str | None = None,
    ) -> dict[str, Any]:
        url = f"{self._base_url}/api/v1/internal/customers/context"
        params: dict[str, str] = {"tenant_id": tenant_id}
        if phone_number:
            params["phone_number"] = phone_number
        if customer_id:
            params["customer_id"] = customer_id
        if call_id:
            params["call_id"] = call_id
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.get(url, params=params, headers=self._headers())
        except httpx.HTTPError as exc:
            raise ValidationError(f"Customer context failed: {exc}") from exc
        if response.status_code >= 400:
            raise ValidationError(f"Customer context error: HTTP {response.status_code}")
        return response.json()
