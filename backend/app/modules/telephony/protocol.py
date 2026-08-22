"""Telephony provider protocol — decoupled from CRM IntegrationAdapter."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID


@dataclass
class ProviderCallResult:
    provider_call_id: str
    status: str
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class CallStatusEvent:
    provider_call_id: str
    status: str
    duration_seconds: int | None = None
    failure_reason: str | None = None
    answered_by: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class RecordingEvent:
    provider_call_id: str
    recording_sid: str
    recording_url: str | None = None
    duration_seconds: int | None = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class InboundCallContext:
    provider_call_id: str
    from_number: str
    to_number: str
    call_id: UUID
    tenant_id: UUID
    agent_id: UUID
    media_stream_url: str


@dataclass
class OutboundCallContext:
    provider_call_id: str | None
    call_id: UUID
    tenant_id: UUID
    agent_id: UUID
    from_number: str
    to_number: str
    status_callback_url: str
    voice_callback_url: str
    recording_callback_url: str | None = None


class TelephonyProvider(ABC):
    @property
    @abstractmethod
    def provider_name(self) -> str: ...

    @abstractmethod
    def is_configured(self) -> bool: ...

    @abstractmethod
    def verify_webhook_signature(
        self,
        url: str,
        params: dict[str, str],
        signature: str | None,
    ) -> bool: ...

    @abstractmethod
    async def initiate_outbound_call(self, context: OutboundCallContext) -> ProviderCallResult: ...

    @abstractmethod
    def build_inbound_connect_twiml(self, context: InboundCallContext) -> str: ...

    @abstractmethod
    def build_outbound_connect_twiml(self, context: InboundCallContext) -> str: ...

    @abstractmethod
    async def terminate_call(self, provider_call_id: str) -> None: ...

    @abstractmethod
    def parse_status_event(self, params: dict[str, str]) -> CallStatusEvent: ...

    @abstractmethod
    def parse_recording_event(self, params: dict[str, str]) -> RecordingEvent | None: ...

    @abstractmethod
    def map_provider_status(self, provider_status: str) -> str: ...
