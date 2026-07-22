"""Salesforce CRM integration adapter."""

from typing import Any

from app.modules.integrations.base import IntegrationAdapter


class SalesforceAdapter(IntegrationAdapter):
    @property
    def provider_name(self) -> str:
        return "salesforce"

    async def connect(self, credentials: dict[str, Any]) -> bool:
        raise NotImplementedError

    async def disconnect(self) -> bool:
        raise NotImplementedError

    async def sync_contact(self, contact_data: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError

    async def log_call_activity(self, call_data: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError
