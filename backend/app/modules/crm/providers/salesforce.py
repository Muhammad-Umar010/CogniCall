"""Salesforce CRM HTTP adapter."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote, urlencode

import httpx

from app.core.exceptions.handlers import CogniCallException
from app.modules.crm.config import (
    is_provider_configured,
    salesforce_client_id,
    salesforce_client_secret,
    salesforce_login_url,
    salesforce_redirect_uri,
)
from app.modules.crm.phone import phone_search_values
from app.modules.crm.providers.base import (
    AccountInfo,
    CallActivityPayload,
    ContactMatch,
    CRMProvider,
    TokenBundle,
)


def _sanitize_error() -> CogniCallException:
    return CogniCallException("Salesforce request failed", code="CRM_ERROR")


def _soql_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("'", "\\'")


class SalesforceProvider(CRMProvider):
    @property
    def provider_name(self) -> str:
        return "salesforce"

    def is_configured(self) -> bool:
        return is_provider_configured("salesforce")

    def authorization_url(self, state: str) -> str:
        params = {
            "response_type": "code",
            "client_id": salesforce_client_id(),
            "redirect_uri": salesforce_redirect_uri(),
            "scope": "api refresh_token id",
            "state": state,
        }
        return f"{salesforce_login_url()}/services/oauth2/authorize?{urlencode(params)}"

    async def exchange_code(self, code: str) -> TokenBundle:
        return await self._token_request(
            {
                "grant_type": "authorization_code",
                "client_id": salesforce_client_id(),
                "client_secret": salesforce_client_secret(),
                "redirect_uri": salesforce_redirect_uri(),
                "code": code,
            }
        )

    async def refresh_access_token(self, refresh_token: str) -> TokenBundle:
        return await self._token_request(
            {
                "grant_type": "refresh_token",
                "client_id": salesforce_client_id(),
                "client_secret": salesforce_client_secret(),
                "refresh_token": refresh_token,
            }
        )

    async def _token_request(self, data: dict[str, str]) -> TokenBundle:
        url = f"{salesforce_login_url()}/services/oauth2/token"
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(url, data=data)
        except httpx.HTTPError as exc:
            raise _sanitize_error() from exc
        if response.status_code >= 400:
            raise _sanitize_error()
        body = response.json()
        return TokenBundle(
            access_token=str(body.get("access_token") or ""),
            refresh_token=body.get("refresh_token"),
            expires_in=body.get("issued_at") and None,
            extra={
                "instance_url": str(body.get("instance_url") or ""),
                "id": str(body.get("id") or ""),
            },
        )

    def _instance(self, extra: dict[str, Any]) -> str:
        instance = str(extra.get("instance_url") or "").rstrip("/")
        if not instance:
            raise CogniCallException("Salesforce instance URL is missing", code="CRM_ERROR")
        return instance

    async def _api(
        self,
        method: str,
        path: str,
        access_token: str,
        extra: dict[str, Any],
        *,
        json_body: dict | None = None,
    ) -> dict[str, Any]:
        url = f"{self._instance(extra)}{path}"
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.request(
                    method,
                    url,
                    headers={
                        "Authorization": f"Bearer {access_token}",
                        "Content-Type": "application/json",
                    },
                    json=json_body,
                )
        except httpx.HTTPError as exc:
            raise _sanitize_error() from exc
        if response.status_code >= 400:
            raise _sanitize_error()
        if not response.content:
            return {}
        body = response.json()
        if isinstance(body, list):
            return {"records": body}
        return body if isinstance(body, dict) else {}

    async def get_account(self, access_token: str, extra: dict[str, Any]) -> AccountInfo:
        identity_url = str(extra.get("id") or "")
        if not identity_url:
            return AccountInfo(account_id=self._instance(extra))
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(
                    identity_url,
                    headers={"Authorization": f"Bearer {access_token}"},
                )
        except httpx.HTTPError as exc:
            raise _sanitize_error() from exc
        if response.status_code >= 400:
            return AccountInfo(account_id=self._instance(extra))
        body = response.json()
        return AccountInfo(
            account_id=str(body.get("organization_id") or extra.get("id") or ""),
            display_name=body.get("display_name") or body.get("username"),
        )

    async def _query_sobject(
        self,
        access_token: str,
        extra: dict[str, Any],
        sobject: str,
        phone: str,
        contact_type: str,
    ) -> ContactMatch | None:
        values = phone_search_values(phone)
        if not values:
            return None
        last10 = values[-1]
        escaped = _soql_escape(last10)
        soql = (
            f"SELECT Id, Name, Phone, MobilePhone FROM {sobject} "
            f"WHERE Phone LIKE '%{escaped}%' OR MobilePhone LIKE '%{escaped}%' "
            "LIMIT 1"
        )
        path = f"/services/data/v59.0/query?q={quote(soql)}"
        body = await self._api("GET", path, access_token, extra)
        records = body.get("records") or []
        if not records:
            return None
        record = records[0]
        return ContactMatch(
            external_id=str(record.get("Id")),
            contact_type=contact_type,
            display_name=record.get("Name"),
            phone_number=record.get("Phone") or record.get("MobilePhone") or phone,
        )

    async def search_contact(
        self, access_token: str, phone: str, extra: dict[str, Any]
    ) -> ContactMatch | None:
        return await self._query_sobject(access_token, extra, "Contact", phone, "contact")

    async def search_lead(
        self, access_token: str, phone: str, extra: dict[str, Any]
    ) -> ContactMatch | None:
        return await self._query_sobject(access_token, extra, "Lead", phone, "lead")

    async def create_contact(
        self, access_token: str, phone: str, extra: dict[str, Any]
    ) -> ContactMatch:
        last = phone[-10:] if len(phone) >= 10 else phone
        body = await self._api(
            "POST",
            "/services/data/v59.0/sobjects/Contact",
            access_token,
            extra,
            json_body={"LastName": "CogniCall Caller", "Phone": phone or last},
        )
        return ContactMatch(
            external_id=str(body.get("id") or body.get("Id") or ""),
            contact_type="contact",
            phone_number=phone,
            created=True,
        )

    def _task_description(self, activity: CallActivityPayload) -> str:
        return (
            f"CogniCall ID: {activity.call_id}\n"
            f"Direction: {activity.direction}\n"
            f"Status: {activity.status}\n"
            f"Duration (seconds): {activity.duration_seconds or 0}\n"
            f"Agent: {activity.agent_name or 'n/a'}\n"
            f"Outcome: {activity.outcome or 'n/a'}\n"
            f"Intent: {activity.intent or 'n/a'}\n"
            f"Sentiment: {activity.sentiment or 'n/a'}\n\n"
            f"{activity.summary or activity.short_summary or ''}"
        )

    async def log_call_activity(
        self,
        access_token: str,
        contact: ContactMatch,
        activity: CallActivityPayload,
        extra: dict[str, Any],
    ) -> str:
        payload = {
            "Subject": f"CogniCall {activity.direction} call",
            "Status": "Completed",
            "Priority": "Normal",
            "WhoId": contact.external_id,
            "Description": self._task_description(activity),
            "CallType": "Inbound" if activity.direction == "inbound" else "Outbound",
            "CallDurationInSeconds": activity.duration_seconds or 0,
            "TaskSubtype": "Call",
        }
        body = await self._api(
            "POST",
            "/services/data/v59.0/sobjects/Task",
            access_token,
            extra,
            json_body=payload,
        )
        return str(body.get("id") or body.get("Id") or "")

    async def add_intelligence_note(
        self,
        access_token: str,
        contact: ContactMatch,
        activity: CallActivityPayload,
        extra: dict[str, Any],
    ) -> str | None:
        # Salesforce Task Description already includes intelligence.
        return None
