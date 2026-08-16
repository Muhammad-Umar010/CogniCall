"""Call intelligence read service."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions.handlers import NotFoundError
from app.models import CallIntelligence
from app.modules.intelligence.schemas import (
    ActionItemResponse,
    AgentPerformanceResponse,
    CallIntelligenceResponse,
    HandoffAnalysisResponse,
    QualityDimensionResponse,
    QualityEvaluationResponse,
    TopicResponse,
)
from app.repositories.call import CallRepository
from app.repositories.intelligence import IntelligenceRepository


class IntelligenceService:
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        self._db = db
        self._tenant_id = tenant_id
        self._call_repo = CallRepository(db, tenant_id)
        self._intel_repo = IntelligenceRepository(db, tenant_id)

    def _to_response(self, record: CallIntelligence) -> CallIntelligenceResponse:
        quality = None
        if record.quality_evaluation:
            qe = record.quality_evaluation
            dims_raw = (qe.dimensions or {}).get("items") or []
            quality = QualityEvaluationResponse(
                quality_score=qe.quality_score,
                dimensions=[
                    QualityDimensionResponse(
                        name=d.get("name", ""),
                        score=d.get("score"),
                        notes=d.get("notes"),
                    )
                    for d in dims_raw
                ],
                model_provider=qe.model_provider,
                model_name=qe.model_name,
                prompt_version=qe.prompt_version,
                generated_at=qe.generated_at,
            )

        handoff = None
        if record.handoff_analysis:
            ha = record.handoff_analysis
            handoff = HandoffAnalysisResponse(
                requested_human=ha.get("requested_human"),
                handoff_occurred=bool(ha.get("handoff_occurred")),
                factual_handoff_status=ha.get("factual_handoff_status"),
                escalation_indicators=ha.get("escalation_indicators") or [],
                source=ha.get("source", "both"),
            )

        perf = None
        if record.agent_performance:
            ap = record.agent_performance
            perf = AgentPerformanceResponse(
                duration_seconds=ap.get("duration_seconds"),
                customer_turn_count=ap.get("customer_turn_count"),
                agent_turn_count=ap.get("agent_turn_count"),
                tool_usage_count=ap.get("tool_usage_count"),
                knowledge_search_count=ap.get("knowledge_search_count"),
                escalation_occurred=ap.get("escalation_occurred"),
                resolution_achieved=ap.get("resolution_achieved"),
                measured={
                    k: v
                    for k, v in ap.items()
                    if k not in ("evaluated", "source", "resolution_achieved")
                },
                evaluated={
                    k: (str(v) if isinstance(v, bool) else v)
                    for k, v in (ap.get("evaluated") or {}).items()
                },
            )

        config_required = None
        if record.processing_status == "failed" and record.processing_error:
            if "configured" in (record.processing_error or "").lower():
                config_required = ["OPENAI_API_KEY"]

        return CallIntelligenceResponse(
            call_id=record.call_id,
            processing_status=record.processing_status,
            processing_error=record.processing_error,
            summary=record.summary,
            short_summary=record.short_summary,
            outcome=record.outcome,
            outcome_confidence=record.outcome_confidence,
            outcome_reason=record.outcome_reason,
            primary_intent=record.primary_intent,
            intent_confidence=record.intent_confidence,
            secondary_intents=record.secondary_intents,
            overall_sentiment=record.overall_sentiment,
            sentiment_score=record.sentiment_score,
            sentiment_confidence=record.sentiment_confidence,
            sentiment_reason=record.sentiment_reason,
            topics=[
                TopicResponse(
                    name=t.name,
                    confidence=t.confidence,
                    reference_text=t.reference_text,
                )
                for t in record.topics
            ],
            action_items=[
                ActionItemResponse(
                    id=a.id,
                    description=a.description,
                    priority=a.priority,
                    responsible_party=a.responsible_party,
                    status=a.status,
                )
                for a in record.action_items
            ],
            agent_performance=perf,
            quality=quality,
            handoff=handoff,
            rag_analysis=record.rag_analysis,
            model_provider=record.model_provider,
            model_name=record.model_name,
            prompt_version=record.prompt_version,
            processing_version=record.processing_version,
            generated_at=record.generated_at,
            configuration_required=config_required,
        )

    async def get_intelligence(self, call_id: UUID) -> CallIntelligenceResponse:
        call = await self._call_repo.get_by_id(call_id)
        if call is None:
            raise NotFoundError("Call", str(call_id))
        record = await self._intel_repo.get_by_call_id(call_id)
        if record is None:
            return CallIntelligenceResponse(call_id=call_id, processing_status="pending")
        return self._to_response(record)

    async def get_summary(self, call_id: UUID) -> dict:
        intel = await self.get_intelligence(call_id)
        return {
            "call_id": str(call_id),
            "processing_status": intel.processing_status,
            "summary": intel.summary,
            "short_summary": intel.short_summary,
            "generated_at": intel.generated_at.isoformat() if intel.generated_at else None,
        }

    async def get_topics(self, call_id: UUID) -> list[TopicResponse]:
        intel = await self.get_intelligence(call_id)
        return intel.topics

    async def get_action_items(self, call_id: UUID) -> list[ActionItemResponse]:
        intel = await self.get_intelligence(call_id)
        return intel.action_items

    async def get_quality(self, call_id: UUID) -> QualityEvaluationResponse | None:
        intel = await self.get_intelligence(call_id)
        return intel.quality
