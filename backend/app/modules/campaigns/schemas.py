"""Campaign, contact, tool, practice, and workforce schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import BaseSchema, TimestampSchema


class CampaignCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    industry: str | None = None
    country: str | None = None
    region: str | None = None
    language: str = "en"
    timezone: str = "UTC"
    mode: str | None = None
    campaign_type: str | None = None
    agent_id: UUID | None = None
    business_rules: dict | None = None
    operating_hours: dict | None = None
    fallback_enabled: bool = False
    fallback_policy: str | None = None
    max_concurrent_calls: int = Field(default=1, ge=1, le=50)
    schedule_config: dict | None = None
    retry_config: dict | None = None
    disposition_config: dict | None = None
    guardrail_config: dict | None = None
    allowed_tools: list[str] | None = None
    max_call_seconds: int | None = Field(default=None, ge=30, le=7200)
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    experiment_config: dict | None = None
    optimization_policy: dict | None = None


class CampaignUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    industry: str | None = None
    country: str | None = None
    region: str | None = None
    language: str | None = None
    timezone: str | None = None
    mode: str | None = None
    campaign_type: str | None = None
    agent_id: UUID | None = None
    business_rules: dict | None = None
    operating_hours: dict | None = None
    fallback_enabled: bool | None = None
    fallback_policy: str | None = None
    max_concurrent_calls: int | None = Field(default=None, ge=1, le=50)
    schedule_config: dict | None = None
    retry_config: dict | None = None
    disposition_config: dict | None = None
    guardrail_config: dict | None = None
    allowed_tools: list[str] | None = None
    max_call_seconds: int | None = Field(default=None, ge=30, le=7200)
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    experiment_config: dict | None = None
    optimization_policy: dict | None = None


class CampaignResponse(TimestampSchema):
    id: UUID
    tenant_id: UUID
    name: str
    description: str | None
    industry: str | None
    country: str | None
    region: str | None
    language: str
    timezone: str
    mode: str
    campaign_type: str = "blended"
    status: str
    agent_id: UUID | None
    business_rules: dict | None = None
    operating_hours: dict | None = None
    fallback_enabled: bool
    fallback_policy: str | None = None
    max_concurrent_calls: int = 1
    schedule_config: dict | None = None
    retry_config: dict | None = None
    disposition_config: dict | None = None
    guardrail_config: dict | None = None
    allowed_tools: list[str] | None = None
    max_call_seconds: int | None = None
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    experiment_config: dict | None = None
    optimization_policy: dict | None = None


class CampaignAssignmentRequest(BaseModel):
    agent_id: UUID
    is_primary: bool = True


class CampaignAssignmentResponse(BaseSchema):
    id: UUID
    campaign_id: UUID
    agent_id: UUID
    is_primary: bool
    created_at: datetime | None = None


class CampaignKnowledgeRequest(BaseModel):
    document_id: UUID


class CampaignKnowledgeResponse(BaseSchema):
    id: UUID
    campaign_id: UUID
    document_id: UUID
    created_at: datetime | None = None


class CampaignCallSettingsRequest(BaseModel):
    phone_number: str | None = None
    provider: str | None = None
    recording_enabled: bool | None = None
    greeting_override: str | None = None
    max_call_seconds: int | None = None
    configuration: dict | None = None


class CampaignCallSettingsResponse(BaseSchema):
    id: UUID
    campaign_id: UUID
    phone_number: str | None
    provider: str | None
    recording_enabled: bool
    greeting_override: str | None
    max_call_seconds: int | None
    configuration: dict | None = None


class CampaignContactCreateRequest(BaseModel):
    name: str | None = None
    phone_number: str = Field(min_length=8, max_length=32)
    email: str | None = None
    crm_external_id: str | None = None
    notes: str | None = None


class CampaignContactUpdateRequest(BaseModel):
    name: str | None = None
    phone_number: str | None = None
    email: str | None = None
    crm_external_id: str | None = None
    status: str | None = None
    notes: str | None = None


class CampaignContactResponse(TimestampSchema):
    id: UUID
    tenant_id: UUID
    campaign_id: UUID
    name: str | None
    phone_number: str
    email: str | None
    crm_external_id: str | None
    status: str
    notes: str | None
    last_called_at: datetime | None = None
    attempt_count: int = 0
    next_retry_at: datetime | None = None
    last_outcome: str | None = None
    last_disposition: str | None = None
    last_call_id: UUID | None = None


class CampaignContactImportResponse(BaseModel):
    created: int
    duplicates: int
    invalid: int
    errors: list[str] = Field(default_factory=list)


class CampaignScheduleRequest(BaseModel):
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    timezone: str | None = None
    schedule_config: dict | None = None


class CampaignPhoneNumberRequest(BaseModel):
    phone_number: str = Field(min_length=8, max_length=32)
    provider: str | None = None
    is_primary: bool = False


class CampaignPhoneNumberResponse(BaseSchema):
    id: UUID
    campaign_id: UUID
    phone_number: str
    provider: str | None = None
    is_primary: bool = False
    created_at: datetime | None = None


class CampaignLiveStatusResponse(BaseModel):
    campaign_id: UUID
    status: str
    active_calls: int
    queued_contacts: int
    calling_contacts: int
    completed_contacts: int
    failed_contacts: int
    within_calling_window: bool
    max_concurrent_calls: int


class CampaignAnalyticsResponse(BaseModel):
    campaign_id: UUID
    eligible_completed_calls: int
    autonomously_resolved: int
    unresolved: int
    exceptional_fallback: int
    autonomous_resolution_rate: float
    contact_count: int
    knowledge_document_count: int
    total_calls: int = 0
    attempted_calls: int = 0
    answered_calls: int = 0
    completed_calls: int = 0
    failed_calls: int = 0
    no_answer_calls: int = 0
    no_answer_rate: float = 0.0
    answer_rate: float = 0.0
    completion_rate: float = 0.0
    average_duration: float = 0.0
    successful_outcomes: int = 0
    failed_outcomes: int = 0
    dispositions: dict = Field(default_factory=dict)
    calls_per_hour: float = 0.0
    agent_utilization: float = 0.0
    tool_success_rate: float = 0.0
    knowledge_retrieval_success: float = 0.0
    objective_completion: int = 0
    active_calls: int = 0


class AgentPerformanceResponse(BaseModel):
    agent_id: UUID
    successful_conversations: int
    failed_conversations: int
    objective_completion: int
    average_duration: float
    tool_success_rate: float
    knowledge_retrieval_success: float
    unanswered_questions: int
    common_failure_reasons: list[dict]
    sentiment_trends: dict
    termination_reasons: dict


class LiveCallMonitorResponse(BaseModel):
    id: UUID
    campaign_id: UUID | None = None
    campaign_name: str | None = None
    agent_id: UUID
    agent_name: str | None = None
    status: str
    direction: str
    duration_seconds: int | None = None
    contact_id: UUID | None = None
    phone_number: str | None = None
    transcript: str | None = None
    current_action: str | None = None
    tool_status: str | None = None
    started_at: datetime | None = None
    conversation_state: str | None = None
    contact_name: str | None = None
    latest_event: str | None = None
    error_state: str | None = None
    agent_version_id: UUID | None = None
    experiment_variant: str | None = None
    recovery_status: str | None = None
    active_providers: dict | None = None
    call_health: str | None = None
    latest_handoff_status: str | None = None
    routing_reason: str | None = None


class AgentToolUpdateRequest(BaseModel):
    enabled: bool
    configuration: dict | None = None


class AgentToolResponse(BaseModel):
    id: UUID | None = None
    tool_id: str
    name: str
    description: str
    category: str
    enabled: bool
    requires_configuration: bool
    configuration: dict | None = None
    executable: bool = True


class PracticeSessionCreateRequest(BaseModel):
    agent_id: UUID
    campaign_id: UUID | None = None


class PracticeTurnRequest(BaseModel):
    message: str = Field(min_length=1)


class PracticeSessionResponse(BaseSchema):
    id: UUID
    tenant_id: UUID
    agent_id: UUID
    campaign_id: UUID | None
    status: str
    conversation_id: str | None
    transcript: list | None = None
    created_at: datetime
    updated_at: datetime | None = None
    ended_at: datetime | None = None


class PracticeTurnResponse(BaseModel):
    session: PracticeSessionResponse
    content: str
    tool_results: list[dict] | None = None
    configuration_required: list[str] | None = None


class AgentEvaluationResponse(BaseSchema):
    id: UUID
    practice_session_id: UUID
    agent_id: UUID
    status: str
    overall_score: float | None = None
    dimensions: dict | None = None
    summary: str | None = None
    model_provider: str | None = None
    error_message: str | None = None
    created_at: datetime


class WorkforceAnalyticsResponse(BaseModel):
    eligible_completed_calls: int
    autonomously_resolved: int
    unresolved: int
    exceptional_fallback: int
    customer_abandoned: int
    technical_failure: int
    provider_failure: int
    autonomous_resolution_rate: float
    campaign_count: int
    active_campaign_count: int
    active_agent_count: int


class CampaignOutboundRequest(BaseModel):
    phone_number: str | None = Field(default=None, min_length=10, max_length=32)
    contact_id: UUID | None = None
    agent_id: UUID | None = None
    metadata: dict | None = None


class InternalToolExecuteRequest(BaseModel):
    tenant_id: UUID
    agent_id: UUID | None = None
    campaign_id: UUID | None = None
    call_id: UUID | None = None
    practice_session_id: UUID | None = None
    is_practice: bool = False
    tool_id: str
    arguments: dict = Field(default_factory=dict)


class InternalToolExecuteResponse(BaseModel):
    tool_id: str
    success: bool
    verified: bool
    status: str
    output: str
    result: dict | None = None
    error: str | None = None
    configuration_required: list[str] | None = None
