"""CRM provider protocol and shared DTOs."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class TokenBundle:
    access_token: str
    refresh_token: str | None = None
    expires_in: int | None = None
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class AccountInfo:
    account_id: str
    display_name: str | None = None


@dataclass
class ContactMatch:
    external_id: str
    contact_type: str
    display_name: str | None = None
    phone_number: str | None = None
    created: bool = False


@dataclass
class CallActivityPayload:
    call_id: str
    direction: str
    status: str
    duration_seconds: int | None
    started_at: str | None
    ended_at: str | None
    agent_name: str | None
    phone_number: str | None
    summary: str | None
    outcome: str | None
    intent: str | None
    sentiment: str | None
    short_summary: str | None = None


class CRMProvider(ABC):
    @property
    @abstractmethod
    def provider_name(self) -> str: ...

    @abstractmethod
    def is_configured(self) -> bool: ...

    @abstractmethod
    def authorization_url(self, state: str) -> str: ...

    @abstractmethod
    async def exchange_code(self, code: str) -> TokenBundle: ...

    @abstractmethod
    async def refresh_access_token(self, refresh_token: str) -> TokenBundle: ...

    @abstractmethod
    async def get_account(self, access_token: str, extra: dict[str, Any]) -> AccountInfo: ...

    @abstractmethod
    async def search_contact(
        self, access_token: str, phone: str, extra: dict[str, Any]
    ) -> ContactMatch | None: ...

    @abstractmethod
    async def search_lead(
        self, access_token: str, phone: str, extra: dict[str, Any]
    ) -> ContactMatch | None: ...

    @abstractmethod
    async def create_contact(
        self, access_token: str, phone: str, extra: dict[str, Any]
    ) -> ContactMatch: ...

    @abstractmethod
    async def log_call_activity(
        self,
        access_token: str,
        contact: ContactMatch,
        activity: CallActivityPayload,
        extra: dict[str, Any],
    ) -> str: ...

    @abstractmethod
    async def add_intelligence_note(
        self,
        access_token: str,
        contact: ContactMatch,
        activity: CallActivityPayload,
        extra: dict[str, Any],
    ) -> str | None: ...
