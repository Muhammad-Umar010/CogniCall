"""Workforce orchestration schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import BaseSchema, TimestampSchema


class WorkforceCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    routing_config: dict | None = None
    performance_config: dict | None = None
    fallback_policy: dict | None = None


class WorkforceUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    routing_config: dict | None = None
    performance_config: dict | None = None
    fallback_policy: dict | None = None


class WorkforceResponse(TimestampSchema):
    id: UUID
    tenant_id: UUID
    name: str
    description: str | None
    status: str
    routing_config: dict | None = None
    performance_config: dict | None = None
    fallback_policy: dict | None = None


class WorkforceAgentAssignRequest(BaseModel):
    agent_id: UUID
    priority: int = Field(default=50, ge=0, le=100)
    max_concurrency: int | None = Field(default=None, ge=1, le=100)
    availability: str = "available"
    campaign_compatibility: list[UUID] | None = None


class WorkforceAgentResponse(BaseSchema):
    id: UUID
    workforce_id: UUID
    agent_id: UUID
    agent_name: str | None = None
    priority: int
    max_concurrency: int | None = None
    availability: str
    capabilities: list[str] = []
    languages: list[str] = []
    knowledge_domains: list[str] = []
    authorized_tools: list[str] = []
    active_calls: int = 0


class AgentCapabilityUpdateRequest(BaseModel):
    capabilities: list[str] = Field(default_factory=list)
    supported_languages: list[str] | None = None
    knowledge_domains: list[str] | None = None
    max_concurrency: int | None = Field(default=None, ge=1, le=100)
    availability: str | None = None
    routing_priority: int | None = Field(default=None, ge=0, le=100)


class RoutingRuleCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    priority: int = Field(default=100, ge=0, le=1000)
    match: dict = Field(default_factory=dict)
    target_agent_id: UUID | None = None
    target_capability: str | None = None
    enabled: bool = True


class RoutingRuleResponse(TimestampSchema):
    id: UUID
    workforce_id: UUID
    name: str
    priority: int
    match: dict
    target_agent_id: UUID | None
    target_capability: str | None
    enabled: bool


class RouteRequest(BaseModel):
    utterance: str | None = None
    intent: str | None = None
    required_capabilities: list[str] | None = None
    language: str | None = None
    required_knowledge: list[str] | None = None
    required_tools: list[str] | None = None
    campaign_id: UUID | None = None
    call_id: UUID | None = None
    phone_number: str | None = None
    customer_priority: int = Field(default=40, ge=0, le=100)
    suggested_agent_id: UUID | None = None
    exclude_agent_ids: list[UUID] | None = None
    conversation_id: str | None = None


class RoutingDecisionResponse(BaseSchema):
    id: UUID
    tenant_id: UUID
    workforce_id: UUID | None
    call_id: UUID | None
    selected_agent_id: UUID | None
    candidate_agents: list | None = None
    intent: str | None = None
    required_capabilities: list | None = None
    language: str | None = None
    routing_reason: str
    routing_rule_id: UUID | None = None
    confidence: float | None = None
    outcome: str
    created_at: datetime


class HandoffRequest(BaseModel):
    call_id: UUID
    utterance: str | None = None
    intent: str | None = None
    required_capabilities: list[str] | None = None
    destination_agent_id: UUID | None = None
    suggested_agent_id: UUID | None = None
    reason: str | None = None
    idempotency_key: str | None = None
    extra_context: dict | None = None


class HandoffResponse(BaseSchema):
    id: UUID
    tenant_id: UUID
    workforce_id: UUID | None
    call_id: UUID
    source_agent_id: UUID | None
    destination_agent_id: UUID | None
    status: str
    reason: str | None = None
    context: dict | None = None
    authorized_tools: list[str] = []
    failure_reason: str | None = None
    created_at: datetime
    updated_at: datetime


class WorkflowCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    definition: dict = Field(default_factory=dict)


class WorkflowUpdateRequest(BaseModel):
    name: str | None = None
    definition: dict | None = None


class WorkflowResponse(TimestampSchema):
    id: UUID
    workforce_id: UUID
    name: str
    status: str
    current_version: int
    definition: dict | None = None


class WorkflowExecuteRequest(BaseModel):
    call_id: UUID | None = None
    utterance: str | None = None


class WorkflowExecutionResponse(BaseSchema):
    id: UUID
    workflow_id: UUID
    version_id: UUID | None
    call_id: UUID | None
    status: str
    current_step: int
    state: dict | None = None
    error_message: str | None = None
    created_at: datetime


class ExperimentCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    control_allocation: dict
    variant_allocation: dict
    traffic_split: dict = Field(default_factory=lambda: {"control": 50, "variant": 50})


class ExperimentResponse(BaseModel):
    id: UUID
    workforce_id: UUID
    name: str
    control_allocation: dict
    variant_allocation: dict
    traffic_split: dict
    status: str
    sample_size: int
    metrics: dict | None = None
    winner: str | None = None
    confidence: float | None = None
    created_at: datetime
