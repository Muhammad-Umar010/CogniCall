"""HubSpot CRM HTTP adapter."""

from __future__ import annotations

import time
from typing import Any
from urllib.parse import urlencode

import httpx

from app.core.exceptions.handlers import CogniCallException
from app.modules.crm.config import (
    hubspot_client_id,
    hubspot_client_secret,
    hubspot_redirect_uri,
    is_provider_configured,
)
from app.modules.crm.phone import phone_search_values
from app.modules.crm.providers.base import (
    AccountInfo,
    CallActivityPayload,
    ContactMatch,
    CRMProvider,
    TokenBundle,
)

HUBSPOT_AUTH = "https://app.hubspot.com/oauth/authorize"
HUBSPOT_TOKEN = "https://api.hubapi.com/oauth/v1/token"
HUBSPOT_API = "https://api.hubapi.com"
HUBSPOT_SCOPES = " ".join(
    [
        "oauth",
        "crm.objects.contacts.read",
        "crm.objects.contacts.write",
        "crm.objects.calls.write",
        "crm.objects.notes.write",
    ]
)
CALL_TO_CONTACT_ASSOCIATION = 194
NOTE_TO_CONTACT_ASSOCIATION = 202


def _sanitize_error() -> CogniCallException:
    return CogniCallException("HubSpot request failed", code="CRM_ERROR")


class HubSpotProvider(CRMProvider):
    @property
    def provider_name(self) -> str:
        return "hubspot"

    def is_configured(self) -> bool:
        return is_provider_configured("hubspot")

    def authorization_url(self, state: str) -> str:
        params = {
            "client_id": hubspot_client_id(),
            "redirect_uri": hubspot_redirect_uri(),
            "scope": HUBSPOT_SCOPES,
            "state": state,
        }
        return f"{HUBSPOT_AUTH}?{urlencode(params)}"

    async def exchange_code(self, code: str) -> TokenBundle:
        return await self._token_request(
            {
                "grant_type": "authorization_code",
                "client_id": hubspot_client_id(),
                "client_secret": hubspot_client_secret(),
                "redirect_uri": hubspot_redirect_uri(),
                "code": code,
            }
        )

    async def refresh_access_token(self, refresh_token: str) -> TokenBundle:
        return await self._token_request(
            {
                "grant_type": "refresh_token",
                "client_id": hubspot_client_id(),
                "client_secret": hubspot_client_secret(),
                "refresh_token": refresh_token,
            }
        )

    async def _token_request(self, data: dict[str, str]) -> TokenBundle:
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(HUBSPOT_TOKEN, data=data)
        except httpx.HTTPError as exc:
            raise _sanitize_error() from exc
        if response.status_code >= 400:
            raise _sanitize_error()
        body = response.json()
        return TokenBundle(
            access_token=str(body.get("access_token") or ""),
            refresh_token=body.get("refresh_token"),
            expires_in=body.get("expires_in"),
            extra={"hub_id": str(body.get("hub_id") or body.get("hubId") or "")},
        )

    async def _api(
        self,
        method: str,
        path: str,
        access_token: str,
        *,
        json_body: dict | None = None,
    ) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.request(
                    method,
                    f"{HUBSPOT_API}{path}",
                    headers={"Authorization": f"Bearer {access_token}"},
                    json=json_body,
                )
        except httpx.HTTPError as exc:
            raise _sanitize_error() from exc
        if response.status_code >= 400:
            raise _sanitize_error()
        if not response.content:
            return {}
        body = response.json()
        return body if isinstance(body, dict) else {}

    async def get_account(self, access_token: str, extra: dict[str, Any]) -> AccountInfo:
        hub_id = str(extra.get("hub_id") or "")
        return AccountInfo(account_id=hub_id or "hubspot")

    async def search_contact(
        self, access_token: str, phone: str, extra: dict[str, Any]
    ) -> ContactMatch | None:
        filters = []
        for value in phone_search_values(phone)[:2]:
            filters.append({"propertyName": "phone", "operator": "EQ", "value": value})
        if not filters:
            return None
        body = await self._api(
            "POST",
            "/crm/v3/objects/contacts/search",
            access_token,
            json_body={
                "filterGroups": [{"filters": [filters[0]]}],
                "properties": ["phone", "firstname", "lastname", "email"],
                "limit": 1,
            },
        )
        results = body.get("results") or []
        if not results:
            return None
        record = results[0]
        props = record.get("properties") or {}
        name = " ".join(
            part for part in (props.get("firstname"), props.get("lastname")) if part
        ).strip()
        return ContactMatch(
            external_id=str(record.get("id")),
            contact_type="contact",
            display_name=name or None,
            phone_number=props.get("phone") or phone,
        )

    async def search_lead(
        self, access_token: str, phone: str, extra: dict[str, Any]
    ) -> ContactMatch | None:
        return None

    async def create_contact(
        self, access_token: str, phone: str, extra: dict[str, Any]
    ) -> ContactMatch:
        body = await self._api(
            "POST",
            "/crm/v3/objects/contacts",
            access_token,
            json_body={"properties": {"phone": phone}},
        )
        return ContactMatch(
            external_id=str(body.get("id")),
            contact_type="contact",
            phone_number=phone,
            created=True,
        )

    def _activity_body(self, activity: CallActivityPayload) -> str:
        lines = [
            f"CogniCall ID: {activity.call_id}",
            f"Direction: {activity.direction}",
            f"Status: {activity.status}",
            f"Duration (seconds): {activity.duration_seconds or 0}",
            f"Started: {activity.started_at or 'n/a'}",
            f"Ended: {activity.ended_at or 'n/a'}",
            f"Agent: {activity.agent_name or 'n/a'}",
            f"Outcome: {activity.outcome or 'n/a'}",
            f"Intent: {activity.intent or 'n/a'}",
            f"Sentiment: {activity.sentiment or 'n/a'}",
            "",
            activity.summary or activity.short_summary or "",
        ]
        return "\n".join(lines)

    async def log_call_activity(
        self,
        access_token: str,
        contact: ContactMatch,
        activity: CallActivityPayload,
        extra: dict[str, Any],
    ) -> str:
        direction = "INBOUND" if activity.direction == "inbound" else "OUTBOUND"
        duration_ms = (activity.duration_seconds or 0) * 1000
        body = await self._api(
            "POST",
            "/crm/v3/objects/calls",
            access_token,
            json_body={
                "properties": {
                    "hs_timestamp": str(int(time.time() * 1000)),
                    "hs_call_title": f"CogniCall {activity.direction} call",
                    "hs_call_body": self._activity_body(activity),
                    "hs_call_duration": str(duration_ms),
                    "hs_call_direction": direction,
                    "hs_call_status": "COMPLETED",
                    "hs_call_from_number": activity.phone_number or "",
                },
                "associations": [
                    {
                        "to": {"id": contact.external_id},
                        "types": [
                            {
                                "associationCategory": "HUBSPOT_DEFINED",
                                "associationTypeId": CALL_TO_CONTACT_ASSOCIATION,
                            }
                        ],
                    }
                ],
            },
        )
        return str(body.get("id") or "")

    async def add_intelligence_note(
        self,
        access_token: str,
        contact: ContactMatch,
        activity: CallActivityPayload,
        extra: dict[str, Any],
    ) -> str | None:
        note = self._activity_body(activity)
        body = await self._api(
            "POST",
            "/crm/v3/objects/notes",
            access_token,
            json_body={
                "properties": {
                    "hs_timestamp": str(int(time.time() * 1000)),
                    "hs_note_body": note,
                },
                "associations": [
                    {
                        "to": {"id": contact.external_id},
                        "types": [
                            {
                                "associationCategory": "HUBSPOT_DEFINED",
                                "associationTypeId": NOTE_TO_CONTACT_ASSOCIATION,
                            }
                        ],
                    }
                ],
            },
        )
        return str(body.get("id") or "") or None
