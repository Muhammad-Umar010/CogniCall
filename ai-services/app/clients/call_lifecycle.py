"""Backend call lifecycle client — transcript, events, finalization."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.clients.backend import BackendClient

logger = logging.getLogger(__name__)


class CallLifecycleClient(BackendClient):
    """Extends BackendClient with Phase 9 call lifecycle APIs."""

    async def link_conversation(
        self, *, tenant_id: str, call_id: str, conversation_id: str
    ) -> None:
        url = f"{self._base_url}/api/v1/internal/calls/{call_id}/conversation"
        await self._post(
            url,
            {
                "tenant_id": tenant_id,
                "conversation_id": conversation_id,
            },
        )

    async def append_transcript(
        self,
        *,
        tenant_id: str,
        call_id: str,
        speaker: str,
        role: str,
        text: str,
        sequence: int | None = None,
        is_final: bool = True,
        dedup_key: str | None = None,
    ) -> None:
        url = f"{self._base_url}/api/v1/internal/calls/{call_id}/transcript"
        await self._post(
            url,
            {
                "tenant_id": tenant_id,
                "speaker": speaker,
                "role": role,
                "text": text,
                "sequence": sequence,
                "is_final": is_final,
                "dedup_key": dedup_key,
            },
        )

    async def emit_event(
        self,
        *,
        tenant_id: str,
        call_id: str,
        event_type: str,
        payload: dict[str, Any] | None = None,
        dedup_key: str | None = None,
    ) -> None:
        url = f"{self._base_url}/api/v1/internal/calls/{call_id}/events"
        await self._post(
            url,
            {
                "tenant_id": tenant_id,
                "event_type": event_type,
                "payload": payload,
                "dedup_key": dedup_key,
            },
        )

    async def finalize_call(
        self,
        *,
        tenant_id: str,
        call_id: str,
        conversation_id: str | None = None,
        status: str | None = None,
        failure_reason: str | None = None,
    ) -> None:
        url = f"{self._base_url}/api/v1/internal/calls/{call_id}/finalize"
        await self._post(
            url,
            {
                "tenant_id": tenant_id,
                "conversation_id": conversation_id,
                "status": status,
                "failure_reason": failure_reason,
            },
        )

    async def upsert_voice_session(
        self,
        *,
        tenant_id: str,
        call_id: str,
        **kwargs: Any,
    ) -> None:
        url = f"{self._base_url}/api/v1/internal/calls/{call_id}/voice-session"
        await self._post(url, {"tenant_id": tenant_id, **kwargs})

    async def get_voice_session(self, *, tenant_id: str, call_id: str) -> dict[str, Any] | None:
        url = f"{self._base_url}/api/v1/internal/calls/{call_id}/voice-session"
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.get(
                    url,
                    params={"tenant_id": tenant_id},
                    headers=self._headers(),
                )
            if response.status_code >= 400:
                return None
            return response.json()
        except Exception as exc:
            logger.warning("Voice session recovery lookup failed: %s", exc)
            return None

    async def emit_reliability(
        self,
        *,
        tenant_id: str,
        call_id: str | None = None,
        event_type: str,
        payload: dict[str, Any] | None = None,
        dedup_key: str | None = None,
        dependency: str | None = None,
        success: bool | None = None,
        error: str | None = None,
        provider: str | None = None,
        category: str | None = None,
    ) -> None:
        url = f"{self._base_url}/api/v1/internal/reliability/events"
        await self._post(
            url,
            {
                "tenant_id": tenant_id,
                "call_id": call_id,
                "event_type": event_type,
                "payload": payload,
                "dedup_key": dedup_key,
                "dependency": dependency,
                "success": success,
                "error": error,
                "provider": provider,
                "category": category,
            },
        )

    async def _post(self, url: str, body: dict[str, Any]) -> None:
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.post(url, json=body, headers=self._headers())
                if response.status_code >= 400:
                    logger.warning(
                        "Call lifecycle API failed url=%s status=%s body=%s",
                        url,
                        response.status_code,
                        response.text[:200],
                    )
        except Exception as exc:
            logger.warning("Call lifecycle API error url=%s err=%s", url, exc)
