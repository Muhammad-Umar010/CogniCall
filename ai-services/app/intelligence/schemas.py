"""Structured call intelligence output schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

PROMPT_VERSION = "1.0.0"
PROCESSING_VERSION = "1.0.0"

OutcomeType = Literal[
    "resolved",
    "unresolved",
    "transferred",
    "voicemail",
    "appointment_booked",
    "information_provided",
    "follow_up_required",
    "cancelled",
    "unknown",
]

SentimentLabel = Literal["positive", "neutral", "negative"]


class TopicItem(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    reference_text: str | None = Field(default=None, max_length=500)


class ActionItemOutput(BaseModel):
    description: str = Field(min_length=1)
    priority: Literal["low", "medium", "high"] | None = None
    responsible_party: str | None = Field(default=None, max_length=100)


class QualityDimension(BaseModel):
    name: str
    score: float | None = Field(default=None, ge=0.0, le=100.0)
    notes: str | None = None


class AgentPerformanceEval(BaseModel):
    resolution_achieved: bool | None = None
    helpfulness: str | None = None
    professionalism: str | None = None
    adherence_to_instructions: str | None = None
    escalation_handling: str | None = None
    notes: str | None = None


class HandoffInference(BaseModel):
    requested_human: bool | None = None
    escalation_indicators: list[str] = Field(default_factory=list)
    notes: str | None = None


class CallIntelligenceOutput(BaseModel):
    summary: str = Field(min_length=1)
    short_summary: str = Field(min_length=1, max_length=500)
    outcome: OutcomeType = "unknown"
    outcome_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    outcome_reason: str | None = None
    primary_intent: str = Field(min_length=1, max_length=100)
    intent_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    secondary_intents: list[str] = Field(default_factory=list)
    overall_sentiment: SentimentLabel = "neutral"
    sentiment_score: float | None = Field(
        default=None,
        ge=-1.0,
        le=1.0,
        description="Model-derived score from -1 (negative) to 1 (positive)",
    )
    sentiment_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    sentiment_reason: str | None = None
    topics: list[TopicItem] = Field(default_factory=list)
    action_items: list[ActionItemOutput] = Field(default_factory=list)
    agent_performance_eval: AgentPerformanceEval | None = None
    quality_score: float | None = Field(default=None, ge=0.0, le=100.0)
    quality_dimensions: list[QualityDimension] = Field(default_factory=list)
    handoff_inference: HandoffInference | None = None


class AnalyzeCallRequest(BaseModel):
    call_id: str
    tenant_id: str
    agent_id: str
    agent_name: str | None = None
    system_prompt: str | None = None
    call_status: str
    call_direction: str
    duration_seconds: int | None = None
    transcript: str
    transcript_segments: list[dict] = Field(default_factory=list)
    call_events: list[dict] = Field(default_factory=list)
    factual_handoff_status: str | None = None
    factual_handoff_occurred: bool = False


class AnalyzeCallResponse(BaseModel):
    status: Literal["completed", "configuration_required", "failed"]
    configuration_required: list[str] | None = None
    error: str | None = None
    result: CallIntelligenceOutput | None = None
    model_provider: str | None = None
    model_name: str | None = None
    prompt_version: str = PROMPT_VERSION
    processing_version: str = PROCESSING_VERSION
