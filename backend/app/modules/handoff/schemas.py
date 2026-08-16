"""Handoff Pydantic schemas."""

from uuid import UUID

from pydantic import BaseModel

from app.schemas.common import TimestampSchema


class HandoffRequest(BaseModel):
    reason: str | None = None
    priority: str = "normal"


class HandoffQueueItemResponse(TimestampSchema):
    id: UUID
    tenant_id: UUID
    call_id: UUID
    status: str
    reason: str | None
    priority: str
    assigned_to: UUID | None = None


class HandoffAcceptResponse(BaseModel):
    call_id: UUID
    status: str
    message: str
