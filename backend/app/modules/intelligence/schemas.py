"""Call intelligence Pydantic schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class TopicResponse(BaseModel):
    name: str
    confidence: float | None = None
    reference_text: str | None = None


class ActionItemResponse(BaseModel):
    id: UUID
    description: str
    priority: str | None = None
    responsible_party: str | None = None
    status: str = "open"


class QualityDimensionResponse(BaseModel):
    name: str
    score: float | None = None
    notes: str | None = None


class QualityEvaluationResponse(BaseModel):
    quality_score: float | None = None
    dimensions: list[QualityDimensionResponse] = Field(default_factory=list)
    model_provider: str | None = None
    model_name: str | None = None
    prompt_version: str | None = None
    generated_at: datetime | None = None


class HandoffAnalysisResponse(BaseModel):
    requested_human: bool | None = None
    handoff_occurred: bool = False
    factual_handoff_status: str | None = None
    escalation_indicators: list[str] = Field(default_factory=list)
    source: str = "both"


class AgentPerformanceResponse(BaseModel):
    duration_seconds: int | None = None
    customer_turn_count: int | None = None
    agent_turn_count: int | None = None
    tool_usage_count: int | None = None
    knowledge_search_count: int | None = None
    escalation_occurred: bool | None = None
    resolution_achieved: bool | None = None
    measured: dict[str, str | int | float | bool | None] = Field(default_factory=dict)
    evaluated: dict[str, str | bool | None] = Field(default_factory=dict)


class CallIntelligenceResponse(BaseModel):
    call_id: UUID
    processing_status: str
    processing_error: str | None = None
    summary: str | None = None
    short_summary: str | None = None
    outcome: str | None = None
    outcome_confidence: float | None = None
    outcome_reason: str | None = None
    primary_intent: str | None = None
    intent_confidence: float | None = None
    secondary_intents: list[str] | None = None
    overall_sentiment: str | None = None
    sentiment_score: float | None = None
    sentiment_confidence: float | None = None
    sentiment_reason: str | None = None
    topics: list[TopicResponse] = Field(default_factory=list)
    action_items: list[ActionItemResponse] = Field(default_factory=list)
    agent_performance: AgentPerformanceResponse | None = None
    quality: QualityEvaluationResponse | None = None
    handoff: HandoffAnalysisResponse | None = None
    rag_analysis: dict | None = None
    model_provider: str | None = None
    model_name: str | None = None
    prompt_version: str | None = None
    processing_version: str | None = None
    generated_at: datetime | None = None
    configuration_required: list[str] | None = None


class IntelligenceAnalyticsResponse(BaseModel):
    resolution_rate: float
    escalation_rate: float
    avg_quality_score: float | None
    sentiment_distribution: dict[str, int]
    top_intents: list[dict]
    top_topics: list[dict]
    completed_intelligence_count: int
