"""Call Pydantic schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import TimestampSchema


class OutboundCallRequest(BaseModel):
    agent_id: UUID
    phone_number: str = Field(min_length=10, max_length=20)
    metadata: dict | None = None
    campaign_id: UUID | None = None
    contact_id: UUID | None = None


class CallResponse(TimestampSchema):
    id: UUID
    tenant_id: UUID
    agent_id: UUID
    direction: str
    status: str
    phone_number: str | None
    from_number: str | None = None
    to_number: str | None = None
    provider: str | None = None
    provider_call_id: str | None = None
    failure_reason: str | None = None
    duration_seconds: int | None
    recording_url: str | None
    recording_sid: str | None = None
    recording_status: str | None = None
    recording_duration_seconds: int | None = None
    conversation_id: str | None = None
    queued_at: datetime | None = None
    initiated_at: datetime | None = None
    ringing_at: datetime | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None
    campaign_id: UUID | None = None
    contact_id: UUID | None = None
    resolution_outcome: str | None = None
    is_practice: bool = False
    disposition: str | None = None
    conversation_state: str | None = None
    answered_by: str | None = None
    agent_version_id: UUID | None = None
    experiment_variant: str | None = None


class TranscriptSegmentResponse(BaseModel):
    sequence: int
    speaker: str
    role: str
    text: str
    is_final: bool = True
    created_at: datetime | None = None


class CallTranscriptResponse(BaseModel):
    call_id: UUID
    transcript: str
    segments: list[TranscriptSegmentResponse] | None = None


class CallEventResponse(BaseModel):
    id: UUID
    event_type: str
    payload: dict | None = None
    created_at: datetime


class CallListFilters(BaseModel):
    agent_id: UUID | None = None
    direction: str | None = None
    status: str | None = None
    page: int = 1
    page_size: int = 20
