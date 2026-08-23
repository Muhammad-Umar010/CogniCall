"""Customer lifecycle API schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import BaseSchema, TimestampSchema


class CustomerUpsertRequest(BaseModel):
    phone_number: str = Field(min_length=5, max_length=32)
    email: str | None = None
    display_name: str | None = None
    contact_id: UUID | None = None


class LifecycleUpdateRequest(BaseModel):
    state: str
    source: str = "human"
    confidence: float | None = Field(default=None, ge=0, le=1)
    reason: str | None = None
    extra: dict | None = None


class MemoryCreateRequest(BaseModel):
    key: str = Field(min_length=1, max_length=120)
    value: str = Field(min_length=1, max_length=4000)
    category: str = "general"
    source_kind: str = "customer_provided"
    confidence: float | None = Field(default=None, ge=0, le=1)
    extra: dict | None = None


class MemoryUpdateRequest(BaseModel):
    value: str | None = Field(default=None, max_length=4000)
    category: str | None = None
    source_kind: str | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)
    extra: dict | None = None


class PreferenceUpdateRequest(BaseModel):
    preferred_channel: str | None = None
    preferred_language: str | None = None
    timezone: str | None = None
    sms_enabled: bool | None = None
    email_enabled: bool | None = None
    voice_enabled: bool | None = None
    opted_out: bool | None = None
    do_not_contact: bool | None = None
    quiet_hours_start: str | None = None
    quiet_hours_end: str | None = None
    frequency_limit_per_day: int | None = Field(default=None, ge=0, le=50)
    extra: dict | None = None


class JourneyCreateRequest(BaseModel):
    journey_type: str = "lead_nurture"
    objective: str | None = None
    channel: str = "sms"
    delay_seconds: int | None = Field(default=None, ge=0)
    idempotency_key: str | None = Field(default=None, max_length=255)
    authorized_tools: list[str] | None = None
    suggested_steps: list[dict] | None = None
    contact_id: UUID | None = None
    execute: bool = True


class FollowupCreateRequest(BaseModel):
    objective: str = Field(min_length=1, max_length=2000)
    channel: str = "sms"
    scheduled_at: datetime | None = None
    delay_seconds: int | None = Field(default=None, ge=0)
    maximum_retries: int = Field(default=3, ge=0, le=10)
    journey_id: UUID | None = None
    idempotency_key: str | None = Field(default=None, max_length=255)
    payload: dict | None = None


class CustomerResponse(TimestampSchema):
    id: UUID
    tenant_id: UUID
    phone_number: str
    email: str | None = None
    display_name: str | None = None
    primary_contact_id: UUID | None = None
    lifecycle_state: str | None = None


class LifecycleResponse(BaseSchema):
    customer_id: UUID
    state: str
    previous_state: str | None = None
    source: str
    confidence: float | None = None
    reason: str | None = None
    extra: dict | None = None
    updated_at: datetime


class LifecycleEventResponse(BaseSchema):
    id: UUID
    from_state: str | None = None
    to_state: str
    source: str
    confidence: float | None = None
    reason: str | None = None
    actor: str | None = None
    created_at: datetime


class MemoryResponse(BaseSchema):
    id: UUID
    customer_id: UUID
    key: str
    value: str
    category: str
    source_kind: str
    confidence: float | None = None
    is_verified: bool
    extra: dict | None = None
    created_at: datetime
    updated_at: datetime


class PreferenceResponse(BaseSchema):
    customer_id: UUID
    preferred_channel: str | None = None
    preferred_language: str | None = None
    timezone: str | None = None
    sms_enabled: bool
    email_enabled: bool
    voice_enabled: bool
    opted_out: bool
    do_not_contact: bool
    quiet_hours_start: str | None = None
    quiet_hours_end: str | None = None
    frequency_limit_per_day: int
    extra: dict | None = None
    updated_at: datetime


class JourneyStepResponse(BaseSchema):
    id: UUID
    sequence: int
    step_type: str
    tool_id: str | None = None
    workflow_id: UUID | None = None
    status: str
    scheduled_at: datetime | None = None
    input: dict | None = None
    output: dict | None = None
    error_information: str | None = None


class JourneyResponse(TimestampSchema):
    id: UUID
    customer_id: UUID
    journey_type: str
    current_objective: str | None = None
    current_step: int
    next_action: str | None = None
    status: str
    workflow_id: UUID | None = None
    scheduled_at: datetime | None = None
    plan: dict | None = None
    error_information: str | None = None
    steps: list[JourneyStepResponse] = []


class FollowupResponse(TimestampSchema):
    id: UUID
    customer_id: UUID
    journey_id: UUID | None = None
    workflow_id: UUID | None = None
    channel: str
    objective: str
    status: str
    scheduled_at: datetime
    retry_count: int
    maximum_retries: int
    block_reason: str | None = None


class InteractionResponse(BaseSchema):
    id: UUID
    channel: str | None = None
    event_type: str
    outcome: str | None = None
    source: str | None = None
    call_id: UUID | None = None
    workflow_id: UUID | None = None
    journey_id: UUID | None = None
    payload: dict | None = None
    created_at: datetime
