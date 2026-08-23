"""SQLAlchemy ORM models."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from pgvector.sqlalchemy import Vector

from app.core.database.session import Base


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Tenant(Base, TimestampMixin):
    __tablename__ = "tenants"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    plan: Mapped[str] = mapped_column(String(50), default="free_trial")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    users: Mapped[list["User"]] = relationship(back_populates="tenant")
    agents: Mapped[list["Agent"]] = relationship(back_populates="tenant")


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(50), default="member")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    tenant: Mapped["Tenant"] = relationship(back_populates="users")


class Agent(Base, TimestampMixin):
    __tablename__ = "agents"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    voice_id: Mapped[str | None] = mapped_column(String(100))
    system_prompt: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(50), default="draft")
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    phone_number: Mapped[str | None] = mapped_column(String(20), unique=True, nullable=True)
    display_name: Mapped[str | None] = mapped_column(String(255))
    language: Mapped[str] = mapped_column(String(20), default="en")
    personality: Mapped[str | None] = mapped_column(Text)
    greeting: Mapped[str | None] = mapped_column(Text)
    closing_behavior: Mapped[str | None] = mapped_column(Text)
    conversation_style: Mapped[str | None] = mapped_column(String(50))
    business_rules: Mapped[dict | None] = mapped_column(JSONB)
    operating_config: Mapped[dict | None] = mapped_column(JSONB)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_snapshot: Mapped[dict | None] = mapped_column(JSONB)
    current_version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    capabilities: Mapped[list | None] = mapped_column(JSONB)
    supported_languages: Mapped[list | None] = mapped_column(JSONB)
    knowledge_domains: Mapped[list | None] = mapped_column(JSONB)
    max_concurrency: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    availability: Mapped[str] = mapped_column(String(30), default="available", nullable=False)
    routing_priority: Mapped[int] = mapped_column(Integer, default=50, nullable=False)

    tenant: Mapped["Tenant"] = relationship(back_populates="agents")


class Call(Base, TimestampMixin):
    __tablename__ = "calls"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False)
    agent_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("agents.id"), nullable=False)
    direction: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="initiated")
    phone_number: Mapped[str | None] = mapped_column(String(20))
    duration_seconds: Mapped[int | None] = mapped_column()
    transcript: Mapped[str | None] = mapped_column(Text)
    recording_url: Mapped[str | None] = mapped_column(String(500))
    provider: Mapped[str | None] = mapped_column(String(50))
    provider_call_id: Mapped[str | None] = mapped_column(String(100))
    from_number: Mapped[str | None] = mapped_column(String(20))
    to_number: Mapped[str | None] = mapped_column(String(20))
    failure_reason: Mapped[str | None] = mapped_column(Text)
    queued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    initiated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ringing_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    recording_sid: Mapped[str | None] = mapped_column(String(100))
    recording_status: Mapped[str | None] = mapped_column(String(50))
    recording_duration_seconds: Mapped[int | None] = mapped_column()
    conversation_id: Mapped[str | None] = mapped_column(String(100))
    call_metadata: Mapped[dict | None] = mapped_column(JSONB)
    campaign_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("campaigns.id", ondelete="SET NULL"))
    contact_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("campaign_contacts.id", ondelete="SET NULL")
    )
    resolution_outcome: Mapped[str | None] = mapped_column(String(50))
    is_practice: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    disposition: Mapped[str | None] = mapped_column(String(50))
    conversation_state: Mapped[str | None] = mapped_column(String(40))
    answered_by: Mapped[str | None] = mapped_column(String(40))
    agent_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("agent_versions.id", ondelete="SET NULL")
    )
    experiment_variant: Mapped[str | None] = mapped_column(String(50))
    workforce_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("workforces.id", ondelete="SET NULL")
    )

    transcript_segments: Mapped[list["CallTranscriptSegment"]] = relationship(
        back_populates="call",
        cascade="all, delete-orphan",
        order_by="CallTranscriptSegment.sequence",
    )
    events: Mapped[list["CallEvent"]] = relationship(
        back_populates="call",
        cascade="all, delete-orphan",
        order_by="CallEvent.created_at",
    )


class CallTranscriptSegment(Base):
    __tablename__ = "call_transcript_segments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False)
    call_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("calls.id", ondelete="CASCADE"), nullable=False)
    sequence: Mapped[int] = mapped_column(nullable=False)
    speaker: Mapped[str] = mapped_column(String(50), nullable=False)
    role: Mapped[str] = mapped_column(String(50), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    is_final: Mapped[bool] = mapped_column(Boolean, default=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    call: Mapped["Call"] = relationship(back_populates="transcript_segments")


class CallEvent(Base):
    __tablename__ = "call_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False)
    call_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("calls.id", ondelete="CASCADE"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    payload: Mapped[dict | None] = mapped_column(JSONB)
    dedup_key: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    call: Mapped["Call"] = relationship(back_populates="events")


class CallIntelligence(Base):
    __tablename__ = "call_intelligence"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False)
    call_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("calls.id", ondelete="CASCADE"), nullable=False, unique=True)
    agent_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("agents.id"), nullable=False)
    processing_status: Mapped[str] = mapped_column(String(50), default="pending")
    processing_error: Mapped[str | None] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)
    short_summary: Mapped[str | None] = mapped_column(Text)
    outcome: Mapped[str | None] = mapped_column(String(50))
    outcome_confidence: Mapped[float | None] = mapped_column()
    outcome_reason: Mapped[str | None] = mapped_column(Text)
    primary_intent: Mapped[str | None] = mapped_column(String(100))
    intent_confidence: Mapped[float | None] = mapped_column()
    secondary_intents: Mapped[list | None] = mapped_column(JSONB)
    overall_sentiment: Mapped[str | None] = mapped_column(String(20))
    sentiment_score: Mapped[float | None] = mapped_column()
    sentiment_confidence: Mapped[float | None] = mapped_column()
    sentiment_reason: Mapped[str | None] = mapped_column(Text)
    agent_performance: Mapped[dict | None] = mapped_column(JSONB)
    handoff_analysis: Mapped[dict | None] = mapped_column(JSONB)
    rag_analysis: Mapped[dict | None] = mapped_column(JSONB)
    model_provider: Mapped[str | None] = mapped_column(String(50))
    model_name: Mapped[str | None] = mapped_column(String(100))
    prompt_version: Mapped[str | None] = mapped_column(String(50))
    processing_version: Mapped[str | None] = mapped_column(String(50))
    generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    topics: Mapped[list["CallTopic"]] = relationship(back_populates="intelligence", cascade="all, delete-orphan")
    action_items: Mapped[list["CallActionItem"]] = relationship(
        back_populates="intelligence", cascade="all, delete-orphan"
    )
    quality_evaluation: Mapped["CallQualityEvaluation | None"] = relationship(
        back_populates="intelligence", cascade="all, delete-orphan", uselist=False
    )


class CallTopic(Base):
    __tablename__ = "call_topics"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False)
    call_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("calls.id", ondelete="CASCADE"), nullable=False)
    intelligence_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("call_intelligence.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    confidence: Mapped[float | None] = mapped_column()
    reference_text: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    intelligence: Mapped["CallIntelligence"] = relationship(back_populates="topics")


class CallActionItem(Base):
    __tablename__ = "call_action_items"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False)
    call_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("calls.id", ondelete="CASCADE"), nullable=False)
    intelligence_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("call_intelligence.id", ondelete="CASCADE"), nullable=False
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str | None] = mapped_column(String(20))
    responsible_party: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(20), default="open")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    intelligence: Mapped["CallIntelligence"] = relationship(back_populates="action_items")


class CallQualityEvaluation(Base):
    __tablename__ = "call_quality_evaluations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False)
    call_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("calls.id", ondelete="CASCADE"), nullable=False, unique=True)
    intelligence_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("call_intelligence.id", ondelete="CASCADE"), nullable=False
    )
    quality_score: Mapped[float | None] = mapped_column()
    dimensions: Mapped[dict | None] = mapped_column(JSONB)
    model_provider: Mapped[str | None] = mapped_column(String(50))
    model_name: Mapped[str | None] = mapped_column(String(100))
    prompt_version: Mapped[str | None] = mapped_column(String(50))
    generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    intelligence: Mapped["CallIntelligence"] = relationship(back_populates="quality_evaluation")


class Document(Base, TimestampMixin):
    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False)
    uploaded_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(nullable=False)
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="pending")
    processing_error: Mapped[str | None] = mapped_column(Text)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)

    chunks: Mapped[list["DocumentChunk"]] = relationship(back_populates="document", cascade="all, delete-orphan")


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    chunk_index: Mapped[int] = mapped_column(nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(Vector(1536), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    document: Mapped["Document"] = relationship(back_populates="chunks")


# Re-export enterprise models for Alembic and imports
from app.models.enterprise import (  # noqa: E402
    AgentActionLog,
    AgentEvaluation,
    AgentPerformanceScore,
    AgentPracticeSession,
    AgentTool,
    AgentVersion,
    AuditLog,
    CallCostRecord,
    CallQualityRecord,
    Campaign,
    CampaignAgentAssignment,
    CampaignCallSettings,
    CampaignContact,
    CampaignEvent,
    CampaignKnowledgeLink,
    CampaignPhoneNumber,
    CampaignStatistics,
    CircuitBreaker,
    CrmContactLink,
    CrmIntegration,
    CrmSyncJob,
    HandoffQueueItem,
    Integration,
    KnowledgeGap,
    OperationalIncident,
    OptimizationExperiment,
    OptimizationRecommendation,
    ProviderHealth,
    Subscription,
    SubscriptionEvent,
    VoiceReliabilityEvent,
    VoiceSession,
    Workforce,
    WorkforceAgent,
    AgentCapability,
    RoutingRule,
    RoutingDecision,
    ConversationContext,
    AgentHandoff,
    WorkforceWorkflow,
    WorkflowVersion,
    WorkflowExecution,
    WorkforceEvent,
    WorkforceStatistics,
    WorkforceExperiment,
    AutonomousWorkflow,
    AutonomousWorkflowStep,
    AutonomousWorkflowEvent,
    AutonomousWorkflowAction,
    Customer,
    CustomerLifecycle,
    CustomerLifecycleEvent,
    CustomerMemory,
    CustomerPreference,
    CustomerJourney,
    CustomerJourneyStep,
    CustomerFollowup,
    CustomerInteraction,
)

__all__ = [
    "Tenant",
    "User",
    "Agent",
    "Call",
    "CallTranscriptSegment",
    "CallEvent",
    "CallIntelligence",
    "CallTopic",
    "CallActionItem",
    "CallQualityEvaluation",
    "Document",
    "DocumentChunk",
    "Subscription",
    "SubscriptionEvent",
    "CrmIntegration",
    "CrmContactLink",
    "CrmSyncJob",
    "Integration",
    "AuditLog",
    "HandoffQueueItem",
    "Campaign",
    "CampaignAgentAssignment",
    "CampaignKnowledgeLink",
    "CampaignCallSettings",
    "CampaignContact",
    "CampaignPhoneNumber",
    "CampaignEvent",
    "CampaignStatistics",
    "AgentTool",
    "AgentActionLog",
    "AgentPracticeSession",
    "AgentEvaluation",
    "VoiceSession",
    "CircuitBreaker",
    "ProviderHealth",
    "VoiceReliabilityEvent",
    "AgentVersion",
    "AgentPerformanceScore",
    "OptimizationRecommendation",
    "KnowledgeGap",
    "CallQualityRecord",
    "OptimizationExperiment",
    "OperationalIncident",
    "CallCostRecord",
    "Workforce",
    "WorkforceAgent",
    "AgentCapability",
    "RoutingRule",
    "RoutingDecision",
    "ConversationContext",
    "AgentHandoff",
    "WorkforceWorkflow",
    "WorkflowVersion",
    "WorkflowExecution",
    "WorkforceEvent",
    "WorkforceStatistics",
    "WorkforceExperiment",
    "AutonomousWorkflow",
    "AutonomousWorkflowStep",
    "AutonomousWorkflowEvent",
    "AutonomousWorkflowAction",
    "Customer",
    "CustomerLifecycle",
    "CustomerLifecycleEvent",
    "CustomerMemory",
    "CustomerPreference",
    "CustomerJourney",
    "CustomerJourneyStep",
    "CustomerFollowup",
    "CustomerInteraction",
]
