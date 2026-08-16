"""Analytics service layer with intelligence-aware metrics."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Agent, Call, CallIntelligence, CallQualityEvaluation, CallTopic
from app.modules.analytics.schemas import (
    AgentAnalyticsResponse,
    AnalyticsExportRequest,
    AnalyticsOverviewResponse,
    CallAnalyticsResponse,
    IntelligenceAnalyticsResponse,
)


class AnalyticsService:
    """Call metrics, agent performance, and intelligence reporting from stored data."""

    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        self._db = db
        self._tenant_id = tenant_id

    async def _intelligence_stats(self) -> dict:
        base = select(CallIntelligence).where(
            CallIntelligence.tenant_id == self._tenant_id,
            CallIntelligence.processing_status == "completed",
        )
        count_result = await self._db.execute(select(func.count()).select_from(base.subquery()))
        completed_count = int(count_result.scalar_one() or 0)

        if completed_count == 0:
            return {
                "completed_count": 0,
                "resolution_rate": 0.0,
                "escalation_rate": 0.0,
                "avg_quality_score": None,
            }

        resolved = await self._db.execute(
            select(func.count(CallIntelligence.id)).where(
                CallIntelligence.tenant_id == self._tenant_id,
                CallIntelligence.processing_status == "completed",
                CallIntelligence.outcome == "resolved",
            )
        )
        resolved_count = int(resolved.scalar_one() or 0)

        escalated = await self._db.execute(
            select(func.count(CallIntelligence.id)).where(
                CallIntelligence.tenant_id == self._tenant_id,
                CallIntelligence.processing_status == "completed",
                CallIntelligence.outcome.in_(["transferred", "follow_up_required"]),
            )
        )
        escalated_count = int(escalated.scalar_one() or 0)

        avg_q = await self._db.execute(
            select(func.avg(CallQualityEvaluation.quality_score))
            .join(CallIntelligence, CallQualityEvaluation.intelligence_id == CallIntelligence.id)
            .where(
                CallIntelligence.tenant_id == self._tenant_id,
                CallIntelligence.processing_status == "completed",
            )
        )
        avg_quality = avg_q.scalar_one()

        return {
            "completed_count": completed_count,
            "resolution_rate": round(resolved_count / completed_count * 100, 2),
            "escalation_rate": round(escalated_count / completed_count * 100, 2),
            "avg_quality_score": round(float(avg_quality), 2) if avg_quality else None,
        }

    async def get_overview(self) -> AnalyticsOverviewResponse:
        call_stats = await self._db.execute(
            select(
                func.count(Call.id),
                func.coalesce(func.avg(Call.duration_seconds), 0),
                func.sum(case((Call.status == "completed", 1), else_=0)),
                func.sum(case((Call.status == "failed", 1), else_=0)),
            ).where(Call.tenant_id == self._tenant_id)
        )
        total_calls, avg_duration, completed, failed = call_stats.one()
        total_calls = int(total_calls or 0)
        completed = int(completed or 0)
        failed = int(failed or 0)
        success_rate = (completed / total_calls * 100) if total_calls else 0.0

        active_agents_result = await self._db.execute(
            select(func.count(Agent.id)).where(
                Agent.tenant_id == self._tenant_id, Agent.is_active.is_(True)
            )
        )
        active_agents = int(active_agents_result.scalar_one() or 0)
        intel = await self._intelligence_stats()

        return AnalyticsOverviewResponse(
            total_calls=total_calls,
            active_agents=active_agents,
            avg_call_duration_seconds=float(avg_duration or 0),
            success_rate=round(success_rate, 2),
            completed_calls=completed,
            failed_calls=failed,
            resolution_rate=intel["resolution_rate"] if intel["completed_count"] else None,
            escalation_rate=intel["escalation_rate"] if intel["completed_count"] else None,
            avg_quality_score=intel["avg_quality_score"],
            intelligence_processed_count=intel["completed_count"],
        )

    async def get_call_analytics(self, period: str = "7d") -> CallAnalyticsResponse:
        days = 7
        if period.endswith("d"):
            try:
                days = int(period[:-1])
            except ValueError:
                days = 7
        since = datetime.now(UTC) - timedelta(days=days)

        stats = await self._db.execute(
            select(
                func.count(Call.id),
                func.sum(case((Call.direction == "inbound", 1), else_=0)),
                func.sum(case((Call.direction == "outbound", 1), else_=0)),
                func.coalesce(func.avg(Call.duration_seconds), 0),
                func.sum(case((Call.status == "completed", 1), else_=0)),
                func.sum(case((Call.status == "failed", 1), else_=0)),
            ).where(Call.tenant_id == self._tenant_id, Call.created_at >= since)
        )
        total, inbound, outbound, avg_duration, completed, failed = stats.one()

        daily = await self._db.execute(
            select(
                func.date_trunc("day", Call.created_at).label("day"),
                func.count(Call.id),
            )
            .where(Call.tenant_id == self._tenant_id, Call.created_at >= since)
            .group_by("day")
            .order_by("day")
        )
        data_points = [
            {"date": row.day.isoformat() if row.day else None, "count": int(row[1])}
            for row in daily.all()
        ]

        return CallAnalyticsResponse(
            period=period,
            total_calls=int(total or 0),
            inbound_calls=int(inbound or 0),
            outbound_calls=int(outbound or 0),
            avg_duration_seconds=float(avg_duration or 0),
            completed_calls=int(completed or 0),
            failed_calls=int(failed or 0),
            data_points=data_points,
        )

    async def get_agent_analytics(self) -> list[AgentAnalyticsResponse]:
        rows = await self._db.execute(
            select(
                Agent.id,
                Agent.name,
                func.count(Call.id),
                func.coalesce(func.avg(Call.duration_seconds), 0),
                func.sum(case((Call.status == "completed", 1), else_=0)),
            )
            .outerjoin(Call, Call.agent_id == Agent.id)
            .where(Agent.tenant_id == self._tenant_id)
            .group_by(Agent.id, Agent.name)
        )
        results = []
        for agent_id, name, total, avg_dur, completed in rows.all():
            total = int(total or 0)
            completed = int(completed or 0)
            success_rate = (completed / total * 100) if total else 0.0

            intel_rows = await self._db.execute(
                select(
                    func.count(CallIntelligence.id),
                    func.sum(case((CallIntelligence.outcome == "resolved", 1), else_=0)),
                    func.sum(
                        case(
                            (CallIntelligence.outcome.in_(["transferred", "follow_up_required"]), 1),
                            else_=0,
                        )
                    ),
                    func.avg(CallQualityEvaluation.quality_score),
                )
                .outerjoin(
                    CallQualityEvaluation,
                    CallQualityEvaluation.intelligence_id == CallIntelligence.id,
                )
                .where(
                    CallIntelligence.tenant_id == self._tenant_id,
                    CallIntelligence.agent_id == agent_id,
                    CallIntelligence.processing_status == "completed",
                )
            )
            i_total, i_resolved, i_escalated, i_quality = intel_rows.one()
            i_total = int(i_total or 0)

            top_intent_row = await self._db.execute(
                select(CallIntelligence.primary_intent, func.count(CallIntelligence.id))
                .where(
                    CallIntelligence.tenant_id == self._tenant_id,
                    CallIntelligence.agent_id == agent_id,
                    CallIntelligence.processing_status == "completed",
                    CallIntelligence.primary_intent.isnot(None),
                )
                .group_by(CallIntelligence.primary_intent)
                .order_by(func.count(CallIntelligence.id).desc())
                .limit(1)
            )
            top_intent = top_intent_row.first()

            results.append(
                AgentAnalyticsResponse(
                    agent_id=str(agent_id),
                    agent_name=name,
                    total_calls=total,
                    avg_duration_seconds=float(avg_dur or 0),
                    success_rate=round(success_rate, 2),
                    resolution_rate=round(int(i_resolved or 0) / i_total * 100, 2) if i_total else None,
                    escalation_rate=round(int(i_escalated or 0) / i_total * 100, 2) if i_total else None,
                    avg_quality_score=round(float(i_quality), 2) if i_quality else None,
                    top_intent=top_intent[0] if top_intent else None,
                )
            )
        return results

    async def get_intelligence_analytics(self, period: str = "30d") -> IntelligenceAnalyticsResponse:
        days = 30
        if period.endswith("d"):
            try:
                days = int(period[:-1])
            except ValueError:
                days = 30
        since = datetime.now(UTC) - timedelta(days=days)

        intel = await self._db.execute(
            select(CallIntelligence)
            .options(selectinload(CallIntelligence.quality_evaluation))
            .where(
                CallIntelligence.tenant_id == self._tenant_id,
                CallIntelligence.processing_status == "completed",
                CallIntelligence.generated_at >= since,
            )
        )
        records = list(intel.scalars().all())
        completed_count = len(records)

        if completed_count == 0:
            return IntelligenceAnalyticsResponse(
                resolution_rate=0.0,
                escalation_rate=0.0,
                avg_quality_score=None,
                sentiment_distribution={"positive": 0, "neutral": 0, "negative": 0},
                top_intents=[],
                top_topics=[],
                completed_intelligence_count=0,
            )

        resolved = sum(1 for r in records if r.outcome == "resolved")
        escalated = sum(1 for r in records if r.outcome in ("transferred", "follow_up_required"))

        sentiment_dist = {"positive": 0, "neutral": 0, "negative": 0}
        for r in records:
            if r.overall_sentiment in sentiment_dist:
                sentiment_dist[r.overall_sentiment] += 1

        intent_counts: dict[str, int] = {}
        for r in records:
            if r.primary_intent:
                intent_counts[r.primary_intent] = intent_counts.get(r.primary_intent, 0) + 1
        top_intents = sorted(
            [{"intent": k, "count": v} for k, v in intent_counts.items()],
            key=lambda x: x["count"],
            reverse=True,
        )[:10]

        topic_rows = await self._db.execute(
            select(CallTopic.name, func.count(CallTopic.id))
            .where(CallTopic.tenant_id == self._tenant_id, CallTopic.created_at >= since)
            .group_by(CallTopic.name)
            .order_by(func.count(CallTopic.id).desc())
            .limit(10)
        )
        top_topics = [{"topic": row[0], "count": int(row[1])} for row in topic_rows.all()]

        quality_scores = [
            r.quality_evaluation.quality_score
            for r in records
            if r.quality_evaluation and r.quality_evaluation.quality_score is not None
        ]
        avg_quality = sum(quality_scores) / len(quality_scores) if quality_scores else None

        return IntelligenceAnalyticsResponse(
            resolution_rate=round(resolved / completed_count * 100, 2),
            escalation_rate=round(escalated / completed_count * 100, 2),
            avg_quality_score=round(avg_quality, 2) if avg_quality else None,
            sentiment_distribution=sentiment_dist,
            top_intents=top_intents,
            top_topics=top_topics,
            completed_intelligence_count=completed_count,
        )

    async def export_analytics(self, request: AnalyticsExportRequest) -> dict:
        overview = await self.get_overview()
        call_analytics = await self.get_call_analytics()
        agent_analytics = await self.get_agent_analytics()
        intelligence = await self.get_intelligence_analytics()
        return {
            "format": request.format,
            "message": "Analytics export generated from stored data",
            "overview": overview.model_dump(),
            "calls": call_analytics.model_dump(),
            "agents": [a.model_dump() for a in agent_analytics],
            "intelligence": intelligence.model_dump(),
        }
