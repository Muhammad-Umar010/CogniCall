"""Autonomous business execution schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import BaseSchema, TimestampSchema


class WorkflowCreateRequest(BaseModel):
    customer_request: str = Field(min_length=1, max_length=4000)
    workflow_type: str | None = None
    channel: str = "voice"
    call_id: UUID | None = None
    contact_id: UUID | None = None
    campaign_id: UUID | None = None
    agent_id: UUID | None = None
    priority: int = Field(default=50, ge=0, le=100)
    continue_after_call: bool = True
    idempotency_key: str | None = Field(default=None, max_length=255)
    authorized_tools: list[str] | None = None
    suggested_steps: list[dict] | None = None
    execute: bool = True
    extra: dict | None = None


class WorkflowStepResponse(BaseSchema):
    id: UUID
    workflow_id: UUID
    sequence: int
    step_type: str
    action: str | None = None
    tool_id: str | None = None
    input: dict | None = None
    output: dict | None = None
    status: str
    retry_count: int
    verification_status: str | None = None
    verify_tool_id: str | None = None
    error_information: str | None = None
    defer_until_call_end: bool = False
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime | None = None


class WorkflowResponse(TimestampSchema):
    id: UUID
    tenant_id: UUID
    call_id: UUID | None = None
    contact_id: UUID | None = None
    campaign_id: UUID | None = None
    agent_id: UUID | None = None
    workflow_type: str
    channel: str
    customer_request: str
    current_state: str
    status: str
    priority: int
    attempt_count: int
    maximum_steps: int
    maximum_retries: int
    current_step: int
    human_intervened: bool
    recovered: bool
    continue_after_call: bool
    plan: dict | None = None
    memory: dict | None = None
    error_information: str | None = None
    outcome: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    failed_at: datetime | None = None
    steps: list[WorkflowStepResponse] = []


class WorkflowEventResponse(BaseSchema):
    id: UUID
    event_type: str
    payload: dict | None = None
    created_at: datetime
