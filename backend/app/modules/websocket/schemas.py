"""WebSocket event schemas."""

from typing import Any
from uuid import UUID

from pydantic import BaseModel


class WebSocketEvent(BaseModel):
    event_type: str
    tenant_id: UUID
    payload: dict[str, Any]
    timestamp: str


class CallEventPayload(BaseModel):
    call_id: UUID
    agent_id: UUID
    status: str
    direction: str
    phone_number: str | None = None


class DashboardMetricsPayload(BaseModel):
    active_calls: int
    queued_handoffs: int
    agents_online: int
    calls_today: int
