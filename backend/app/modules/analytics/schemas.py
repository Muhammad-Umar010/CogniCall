"""Analytics Pydantic schemas."""

from pydantic import BaseModel, Field


class AnalyticsOverviewResponse(BaseModel):
    total_calls: int
    active_agents: int
    avg_call_duration_seconds: float
    success_rate: float
    completed_calls: int = 0
    failed_calls: int = 0
    resolution_rate: float | None = None
    escalation_rate: float | None = None
    avg_quality_score: float | None = None
    intelligence_processed_count: int = 0


class CallAnalyticsResponse(BaseModel):
    period: str
    total_calls: int
    inbound_calls: int
    outbound_calls: int
    avg_duration_seconds: float
    completed_calls: int = 0
    failed_calls: int = 0
    data_points: list[dict]


class AgentAnalyticsResponse(BaseModel):
    agent_id: str
    agent_name: str
    total_calls: int
    avg_duration_seconds: float
    success_rate: float
    resolution_rate: float | None = None
    escalation_rate: float | None = None
    avg_quality_score: float | None = None
    top_intent: str | None = None


class IntelligenceAnalyticsResponse(BaseModel):
    resolution_rate: float
    escalation_rate: float
    avg_quality_score: float | None
    sentiment_distribution: dict[str, int] = Field(default_factory=dict)
    top_intents: list[dict] = Field(default_factory=list)
    top_topics: list[dict] = Field(default_factory=list)
    completed_intelligence_count: int = 0


class AnalyticsExportRequest(BaseModel):
    format: str = "csv"
    start_date: str | None = None
    end_date: str | None = None
