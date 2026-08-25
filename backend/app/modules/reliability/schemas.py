"""Reliability and operations API schemas."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CircuitBreakerResponse(BaseModel):
    id: UUID | None = None
    tenant_id: UUID | None = None
    dependency: str
    state: str
    failure_count: int = 0
    success_count: int = 0
    last_error: str | None = None
    opened_at: datetime | None = None
    last_failure_at: datetime | None = None
    last_success_at: datetime | None = None
    updated_at: datetime | None = None


class ProviderHealthResponse(BaseModel):
    provider: str
    category: str
    status: str
    failure_count: int = 0
    last_error: str | None = None
    last_checked_at: datetime | None = None
    configured: bool = False


class ComponentHealth(BaseModel):
    name: str
    status: str
    detail: str | None = None


class OperationsOverviewResponse(BaseModel):
    generated_at: datetime
    system: list[ComponentHealth]
    voice: dict[str, Any]
    campaigns: dict[str, Any]
    reliability: dict[str, Any]
    ai: dict[str, Any]
    workforce: dict[str, Any] | None = None
    quality: dict[str, Any] | None = None
    problems: dict[str, Any] | None = None
    optimization: dict[str, Any] | None = None
    cost: dict[str, Any] | None = None
    metrics: dict[str, Any] | None = None


class ReliabilityEventResponse(BaseModel):
    id: UUID
    event_type: str
    call_id: UUID | None = None
    payload: dict[str, Any] | None = None
    created_at: datetime | None = None


class AgentVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    agent_id: UUID
    version_number: int
    config_hash: str
    snapshot: dict[str, Any]
    published_at: datetime | None = None
    status: str | None = None
    creation_reason: str | None = None
    deployed_at: datetime | None = None
    rolled_back_at: datetime | None = None


class AgentScoreResponse(BaseModel):
    agent_id: UUID
    version_id: UUID | None = None
    score: float
    label: str
    csat_claimed: bool = False
    weights: dict[str, float]
    components: dict[str, float]
    metrics: dict[str, Any]
    created_at: datetime | None = None


class OptimizationRecommendationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    campaign_id: UUID | None = None
    agent_id: UUID | None = None
    category: str
    recommendation: str
    evidence: dict[str, Any] | None = None
    proposed_change: dict[str, Any] | None = None
    expected_impact: str | None = None
    confidence: float
    status: str
    auto_applied: bool = False
    created_at: datetime | None = None
    applied_at: datetime | None = None
    current_configuration: dict[str, Any] | None = None
    safety_class: str | None = None
    safety_result: dict[str, Any] | None = None
    rollback_version_id: UUID | None = None
    validated_at: datetime | None = None
    rejected_reason: str | None = None


class KnowledgeGapResponse(BaseModel):
    id: UUID
    campaign_id: UUID | None = None
    agent_id: UUID | None = None
    query: str
    reason: str
    occurrence_count: int
    last_seen_at: datetime | None = None
    question_pattern: str | None = None
    suggested_action: str | None = None
    status: str | None = None
    confidence: float | None = None


class ReliabilityIngestRequest(BaseModel):
    tenant_id: UUID
    call_id: UUID | None = None
    event_type: str = Field(min_length=1, max_length=100)
    payload: dict[str, Any] | None = None
    dedup_key: str | None = None
    dependency: str | None = None
    success: bool | None = None
    error: str | None = None
    provider: str | None = None
    category: str | None = None


class ApplyOptimizationRequest(BaseModel):
    auto: bool = False
