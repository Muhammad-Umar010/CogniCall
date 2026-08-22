"""Phase 17 autonomy schemas."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class CallQualityResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: UUID
    call_id: UUID
    agent_id: UUID | None = None
    campaign_id: UUID | None = None
    quality_score: float | None = None
    resolution_score: float | None = None
    accuracy_score: float | None = None
    compliance_score: float | None = None
    efficiency_score: float | None = None
    sentiment_score: float | None = None
    customer_sentiment: str | None = None
    agent_sentiment: str | None = None
    hallucination_detected: bool = False
    guardrail_violation: bool = False
    tool_accuracy: float | None = None
    knowledge_accuracy: float | None = None
    failure_category: str | None = None
    analysis_version: str
    components: dict[str, Any] | None = None
    evidence: dict[str, Any] | None = None
    created_at: datetime | None = None


class ExperimentCreateRequest(BaseModel):
    agent_id: UUID
    campaign_id: UUID | None = None
    control_version_id: UUID
    variant_version_id: UUID
    control_weight: int = Field(default=50, ge=1, le=99)
    variant_weight: int = Field(default=50, ge=1, le=99)


class IncidentResolveRequest(BaseModel):
    note: str | None = None


class VersionDeployRequest(BaseModel):
    reason: str | None = None
