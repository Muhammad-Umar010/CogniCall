"""Tenant-scoped reliability, operations, scoring, and optimization service."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config.settings import settings
from app.core.exceptions.handlers import ForbiddenError, NotFoundError
from app.core.redis.client import get_redis
from app.models import (
    Agent,
    AgentActionLog,
    AgentPerformanceScore,
    AgentVersion,
    AuditLog,
    Call,
    Campaign,
    CampaignStatistics,
    CircuitBreaker,
    KnowledgeGap,
    OptimizationRecommendation,
    ProviderHealth,
    VoiceReliabilityEvent,
    VoiceSession,
)
from app.modules.calls.state_machine import TERMINAL_STATUSES
from app.modules.reliability.circuit import CircuitBreakerLogic
from app.modules.reliability.optimizer import apply_safe_change, build_recommendations
from app.modules.autonomy.safety import classify_change
from app.modules.reliability.scoring import compute_performance_score

_process_circuits = CircuitBreakerLogic()


def snapshot_hash(snapshot: dict[str, Any]) -> str:
    encoded = json.dumps(snapshot, sort_keys=True, default=str).encode()
    return hashlib.sha256(encoded).hexdigest()


class ReliabilityService:
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        self._db = db
        self._tenant_id = tenant_id

    async def _audit(
        self,
        action: str,
        resource_type: str,
        resource_id: str | None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self._db.add(
            AuditLog(
                tenant_id=self._tenant_id,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                metadata_=metadata,
            )
        )

    async def ingest_event(
        self,
        *,
        event_type: str,
        call_id: UUID | None = None,
        payload: dict[str, Any] | None = None,
        dedup_key: str | None = None,
        dependency: str | None = None,
        success: bool | None = None,
        error: str | None = None,
        provider: str | None = None,
        category: str | None = None,
    ) -> VoiceReliabilityEvent | None:
        if call_id is not None:
            call = await self._db.get(Call, call_id)
            if call is None or call.tenant_id != self._tenant_id:
                raise NotFoundError("Call", str(call_id))
        if dedup_key:
            existing = (
                await self._db.execute(
                    select(VoiceReliabilityEvent).where(VoiceReliabilityEvent.dedup_key == dedup_key)
                )
            ).scalar_one_or_none()
            if existing is not None:
                if existing.tenant_id != self._tenant_id:
                    raise NotFoundError("ReliabilityEvent", dedup_key)
                return existing
        row = VoiceReliabilityEvent(
            tenant_id=self._tenant_id,
            call_id=call_id,
            event_type=event_type,
            payload=payload,
            dedup_key=dedup_key,
        )
        self._db.add(row)
        if dependency:
            await self.record_circuit(dependency, success=bool(success), error=error)
        if provider and category:
            await self.record_provider_health(
                provider=provider,
                category=category,
                success=success,
                error=error,
            )
        await self._db.flush()
        await self._record_event_metrics(event_type=event_type, category=category, success=success)
        return row

    async def _record_event_metrics(
        self,
        *,
        event_type: str,
        category: str | None,
        success: bool | None,
    ) -> None:
        try:
            from app.core.observability.metrics import increment

            if success is False:
                mapped = {"stt": "stt_failures", "tts": "tts_failures", "llm": "llm_failures", "tool": "tool_failures"}
                if category in mapped:
                    await increment(mapped[category])
            lowered = (event_type or "").lower()
            if "session" in lowered and "fail" in lowered:
                await increment("voice_session_failures")
            if "barge" in lowered:
                await increment("barge_ins")
        except Exception:
            return

    async def record_circuit(self, dependency: str, *, success: bool, error: str | None = None) -> CircuitBreaker:
        result = await self._db.execute(
            select(CircuitBreaker).where(
                CircuitBreaker.tenant_id == self._tenant_id,
                CircuitBreaker.dependency == dependency,
            )
        )
        row = result.scalar_one_or_none()
        now = datetime.now(UTC)
        if row is None:
            row = CircuitBreaker(
                tenant_id=self._tenant_id,
                dependency=dependency,
                state="closed",
            )
            self._db.add(row)
        if success:
            snap = _process_circuits.record_success(f"{self._tenant_id}:{dependency}")
            row.success_count = (row.success_count or 0) + 1
            row.failure_count = 0 if snap.state == "closed" else row.failure_count
            row.state = snap.state
            row.last_success_at = now
            row.last_error = None
            if snap.state == "closed":
                row.opened_at = None
                await self._audit("voice.circuit.closed", "circuit_breaker", dependency)
        else:
            snap = _process_circuits.record_failure(f"{self._tenant_id}:{dependency}", error)
            row.failure_count = (row.failure_count or 0) + 1
            row.state = snap.state
            row.last_failure_at = now
            row.last_error = (error or "")[:500] or None
            if snap.state == "open":
                row.opened_at = row.opened_at or now
                await self._audit("voice.circuit.opened", "circuit_breaker", dependency, {"error": row.last_error})
        row.updated_at = now
        await self._db.flush()
        return row

    async def record_provider_health(
        self,
        *,
        provider: str,
        category: str,
        success: bool | None,
        error: str | None = None,
        configured: bool | None = None,
    ) -> ProviderHealth:
        result = await self._db.execute(
            select(ProviderHealth).where(
                ProviderHealth.tenant_id == self._tenant_id,
                ProviderHealth.provider == provider,
                ProviderHealth.category == category,
            )
        )
        row = result.scalar_one_or_none()
        now = datetime.now(UTC)
        if row is None:
            row = ProviderHealth(
                tenant_id=self._tenant_id,
                provider=provider,
                category=category,
                status="unknown",
            )
            self._db.add(row)
        if configured is False:
            row.status = "configuration_required"
        elif success is True:
            row.status = "healthy"
            row.last_error = None
        elif success is False:
            row.failure_count = (row.failure_count or 0) + 1
            row.last_error = (error or "")[:500] or None
            row.status = "provider_error" if configured is not False else "configuration_required"
            if row.failure_count >= 5:
                row.status = "provider_unavailable"
        row.last_checked_at = now
        row.updated_at = now
        await self._db.flush()
        return row

    async def list_circuits(self) -> list[CircuitBreaker]:
        result = await self._db.execute(
            select(CircuitBreaker).where(CircuitBreaker.tenant_id == self._tenant_id)
        )
        return list(result.scalars().all())

    async def list_provider_health(self) -> list[dict[str, Any]]:
        result = await self._db.execute(
            select(ProviderHealth).where(ProviderHealth.tenant_id == self._tenant_id)
        )
        rows = list(result.scalars().all())
        telephony_configured = bool(settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN)
        synthesized = [
            {
                "provider": settings.TELEPHONY_PROVIDER or "twilio",
                "category": "telephony",
                "status": "unknown" if telephony_configured else "configuration_required",
                "failure_count": 0,
                "last_error": None,
                "last_checked_at": None,
                "configured": telephony_configured,
            }
        ]
        seen = {(item["provider"], item["category"]) for item in synthesized}
        out: list[dict[str, Any]] = list(synthesized)
        for row in rows:
            key = (row.provider, row.category)
            item = {
                "provider": row.provider,
                "category": row.category,
                "status": row.status,
                "failure_count": row.failure_count,
                "last_error": row.last_error,
                "last_checked_at": row.last_checked_at,
                "configured": row.status != "configuration_required",
            }
            if key in seen:
                out = [item if (i["provider"], i["category"]) == key else i for i in out]
            else:
                out.append(item)
                seen.add(key)
        return out

    async def list_events(self, limit: int = 50) -> list[VoiceReliabilityEvent]:
        result = await self._db.execute(
            select(VoiceReliabilityEvent)
            .where(VoiceReliabilityEvent.tenant_id == self._tenant_id)
            .order_by(VoiceReliabilityEvent.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def operations_overview(self) -> dict[str, Any]:
        system: list[dict[str, str | None]] = []
        try:
            await self._db.execute(select(1))
            system.append({"name": "postgresql", "status": "healthy", "detail": None})
        except Exception:
            system.append({"name": "postgresql", "status": "failed", "detail": "unreachable"})
        try:
            redis = await get_redis()
            await redis.ping()
            system.append({"name": "redis", "status": "healthy", "detail": None})
        except Exception:
            system.append({"name": "redis", "status": "failed", "detail": "unreachable"})
        system.append({"name": "backend", "status": "healthy", "detail": None})
        ai_status = "unknown"
        ai_detail = None
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                response = await client.get(f"{settings.AI_SERVICES_URL}/health")
            if response.status_code == 200:
                ai_status = "healthy"
            else:
                ai_status = "degraded"
                ai_detail = f"status {response.status_code}"
        except Exception:
            ai_status = "failed"
            ai_detail = "unreachable"
        system.append({"name": "ai-services", "status": ai_status, "detail": ai_detail})

        now = datetime.now(UTC)
        hour_ago = now - timedelta(hours=1)
        calls = list(
            (
                await self._db.execute(
                    select(Call).where(Call.tenant_id == self._tenant_id, Call.is_practice.is_(False))
                )
            ).scalars().all()
        )
        recent = [c for c in calls if c.created_at and c.created_at >= hour_ago]
        active = [c for c in calls if c.status not in TERMINAL_STATUSES]
        today = now.date()
        completed_with_duration = [
            c for c in calls if c.status == "completed" and getattr(c, "duration_seconds", None)
        ]
        voice = {
            "active_calls": len(active),
            "calls_last_hour": len(recent),
            "calls_today": sum(1 for c in calls if c.created_at and c.created_at.date() == today),
            "failed_calls": sum(1 for c in calls if c.status == "failed"),
            "average_duration_seconds": (
                round(sum(int(c.duration_seconds) for c in completed_with_duration) / len(completed_with_duration), 1)
                if completed_with_duration
                else None
            ),
            "stt_failures": 0,
            "tts_failures": 0,
            "llm_failures": 0,
            "average_latency_ms": None,
        }
        events = await self.list_events(limit=200)
        for event in events:
            if event.event_type == "voice.provider.failed":
                category = (event.payload or {}).get("category")
                if category == "stt":
                    voice["stt_failures"] += 1
                elif category == "tts":
                    voice["tts_failures"] += 1
                elif category == "llm":
                    voice["llm_failures"] += 1

        campaign_rows = list(
            (
                await self._db.execute(select(Campaign).where(Campaign.tenant_id == self._tenant_id))
            ).scalars().all()
        )
        from app.models import CampaignContact

        queued = (
            await self._db.execute(
                select(func.count())
                .select_from(CampaignContact)
                .where(
                    CampaignContact.tenant_id == self._tenant_id,
                    CampaignContact.status.in_(("pending", "queued", "retry")),
                )
            )
        ).scalar_one()
        calling = (
            await self._db.execute(
                select(func.count())
                .select_from(CampaignContact)
                .where(CampaignContact.tenant_id == self._tenant_id, CampaignContact.status == "calling")
            )
        ).scalar_one()
        campaigns = {
            "total": len(campaign_rows),
            "queued": int(queued or 0),
            "calling": int(calling or 0),
            "completed": sum(1 for c in campaign_rows if c.status == "completed"),
            "failed": sum(1 for c in calls if c.status == "failed"),
            "retrying": int(
                (
                    await self._db.execute(
                        select(func.count())
                        .select_from(CampaignContact)
                        .where(
                            CampaignContact.tenant_id == self._tenant_id,
                            CampaignContact.status == "retry",
                        )
                    )
                ).scalar_one()
                or 0
            ),
        }
        circuits = await self.list_circuits()
        reliability = {
            "open_circuits": sum(1 for item in circuits if item.state == "open"),
            "half_open_circuits": sum(1 for item in circuits if item.state == "half_open"),
            "provider_failures": voice["stt_failures"] + voice["tts_failures"] + voice["llm_failures"],
            "recovery_events": sum(1 for event in events if event.event_type == "voice.session.recovered"),
        }
        scores = list(
            (
                await self._db.execute(
                    select(AgentPerformanceScore)
                    .where(AgentPerformanceScore.tenant_id == self._tenant_id)
                    .order_by(AgentPerformanceScore.created_at.desc())
                    .limit(20)
                )
            ).scalars().all()
        )
        gaps = await self.list_knowledge_gaps(limit=20)
        completed = sum(1 for c in calls if c.status == "completed")
        ai = {
            "agent_scores": [
                {"agent_id": str(row.agent_id), "score": row.score, "metrics": row.metrics}
                for row in scores[:5]
            ],
            "completion_rate": round(completed / len(calls), 4) if calls else None,
            "knowledge_gaps": len(gaps),
            "tool_success_rate": None,
        }
        overview = {
            "generated_at": now,
            "system": system,
            "voice": voice,
            "campaigns": campaigns,
            "reliability": reliability,
            "ai": ai,
        }
        try:
            from app.modules.autonomy.service import AutonomyService

            intelligence = await AutonomyService(self._db, self._tenant_id).intelligence_overview()
            overview.update(intelligence)
        except Exception:
            overview["workforce"] = None
            overview["quality"] = None
            overview["problems"] = None
            overview["optimization"] = None
            overview["cost"] = None
        try:
            from app.core.observability.metrics import snapshot

            overview["metrics"] = await snapshot()
        except Exception:
            overview["metrics"] = None
        return overview

    async def list_agent_versions(self, agent_id: UUID) -> list[AgentVersion]:
        agent = await self._db.get(Agent, agent_id)
        if agent is None or agent.tenant_id != self._tenant_id:
            raise NotFoundError("Agent", str(agent_id))
        result = await self._db.execute(
            select(AgentVersion)
            .where(AgentVersion.tenant_id == self._tenant_id, AgentVersion.agent_id == agent_id)
            .order_by(AgentVersion.version_number.desc())
        )
        return list(result.scalars().all())

    async def publish_agent_version(self, agent: Agent, snapshot: dict[str, Any]) -> AgentVersion:
        next_number = int(agent.current_version or 0) + 1
        version = AgentVersion(
            tenant_id=self._tenant_id,
            agent_id=agent.id,
            version_number=next_number,
            config_hash=snapshot_hash(snapshot),
            snapshot=snapshot,
            status="published",
            creation_reason="manual_publish",
        )
        self._db.add(version)
        agent.current_version = next_number
        await self._db.flush()
        await self._audit(
            "agent.version.published",
            "agent_version",
            str(version.id),
            {"agent_id": str(agent.id), "version_number": next_number},
        )
        return version

    async def score_agent(self, agent_id: UUID, version_id: UUID | None = None) -> dict[str, Any]:
        agent = await self._db.get(Agent, agent_id)
        if agent is None or agent.tenant_id != self._tenant_id:
            raise NotFoundError("Agent", str(agent_id))
        query = select(Call).where(
            Call.tenant_id == self._tenant_id,
            Call.agent_id == agent_id,
            Call.is_practice.is_(False),
        )
        if version_id is not None:
            query = query.where(Call.agent_version_id == version_id)
        calls = list((await self._db.execute(query)).scalars().all())
        logs = list(
            (
                await self._db.execute(
                    select(AgentActionLog).where(
                        AgentActionLog.tenant_id == self._tenant_id,
                        AgentActionLog.agent_id == agent_id,
                    )
                )
            ).scalars().all()
        )
        gaps = list(
            (
                await self._db.execute(
                    select(KnowledgeGap).where(
                        KnowledgeGap.tenant_id == self._tenant_id,
                        KnowledgeGap.agent_id == agent_id,
                    )
                )
            ).scalars().all()
        )
        events = list(
            (
                await self._db.execute(
                    select(VoiceReliabilityEvent).where(
                        VoiceReliabilityEvent.tenant_id == self._tenant_id,
                        VoiceReliabilityEvent.event_type == "voice.loop.detected",
                    )
                )
            ).scalars().all()
        )
        loop_call_ids = {row.call_id for row in events if row.call_id}
        latencies: list[float] = []
        for call in calls:
            meta = call.call_metadata if isinstance(call.call_metadata, dict) else {}
            if meta.get("response_latency_ms") is not None:
                latencies.append(float(meta["response_latency_ms"]))
        metrics = {
            "total_calls": len(calls),
            "completed_calls": sum(1 for c in calls if c.status == "completed"),
            "failed_calls": sum(1 for c in calls if c.status == "failed"),
            "resolved_calls": sum(1 for c in calls if c.resolution_outcome == "autonomously_resolved"),
            "tool_attempts": len(logs),
            "tool_successes": sum(1 for log in logs if log.status == "ok"),
            "repetition_rate": (len(loop_call_ids) / len(calls)) if calls else 0.0,
            "unsupported_answer_rate": (len(gaps) / max(len(calls), 1)) if calls else 0.0,
            "avg_response_latency_ms": sum(latencies) / len(latencies) if latencies else 0.0,
            "dispositions": {},
        }
        dispositions: dict[str, int] = {}
        for call in calls:
            if call.disposition:
                dispositions[call.disposition] = dispositions.get(call.disposition, 0) + 1
        metrics["dispositions"] = dispositions
        scored = compute_performance_score(metrics)
        row = AgentPerformanceScore(
            tenant_id=self._tenant_id,
            agent_id=agent_id,
            version_id=version_id,
            score=scored["score"],
            metrics={"weights": scored["weights"], "components": scored["components"], **metrics},
            window_end=datetime.now(UTC),
        )
        self._db.add(row)
        await self._db.flush()
        return {
            "agent_id": agent_id,
            "version_id": version_id,
            "score": scored["score"],
            "label": scored["label"],
            "csat_claimed": False,
            "weights": scored["weights"],
            "components": scored["components"],
            "metrics": metrics,
            "created_at": row.created_at,
        }

    async def campaign_performance(self, campaign_id: UUID) -> dict[str, Any]:
        campaign = await self._db.get(Campaign, campaign_id)
        if campaign is None or campaign.tenant_id != self._tenant_id:
            raise NotFoundError("Campaign", str(campaign_id))
        stats = (
            await self._db.execute(
                select(CampaignStatistics).where(
                    CampaignStatistics.tenant_id == self._tenant_id,
                    CampaignStatistics.campaign_id == campaign_id,
                )
            )
        ).scalar_one_or_none()
        calls = list(
            (
                await self._db.execute(
                    select(Call).where(
                        Call.tenant_id == self._tenant_id,
                        Call.campaign_id == campaign_id,
                        Call.is_practice.is_(False),
                    )
                )
            ).scalars().all()
        )
        variants: dict[str, dict[str, int]] = {}
        for call in calls:
            key = call.experiment_variant or "default"
            bucket = variants.setdefault(key, {"total": 0, "completed": 0, "failed": 0})
            bucket["total"] += 1
            if call.status == "completed":
                bucket["completed"] += 1
            if call.status == "failed":
                bucket["failed"] += 1
        payload = {
            "campaign_id": str(campaign_id),
            "max_concurrent_calls": campaign.max_concurrent_calls,
            "experiment_config": campaign.experiment_config,
            "optimization_policy": campaign.optimization_policy,
            "variant_performance": variants,
            "statistics": None,
        }
        if stats is not None:
            payload["statistics"] = {
                "total_calls": stats.total_calls,
                "completed_calls": stats.completed_calls,
                "failed_calls": stats.failed_calls,
                "no_answer_calls": stats.no_answer_calls,
                "answered_calls": stats.answered_calls,
                "tool_attempts": stats.tool_attempts,
                "tool_successes": stats.tool_successes,
                "avg_duration_seconds": (
                    stats.total_duration_seconds / stats.answered_calls if stats.answered_calls else 0
                ),
                "dispositions": stats.dispositions or {},
            }
        return payload

    async def generate_recommendations(self, campaign_id: UUID | None = None) -> list[OptimizationRecommendation]:
        created: list[OptimizationRecommendation] = []
        query = select(Campaign).where(Campaign.tenant_id == self._tenant_id)
        if campaign_id is not None:
            query = query.where(Campaign.id == campaign_id)
        campaigns = list((await self._db.execute(query)).scalars().all())
        for campaign in campaigns:
            perf = await self.campaign_performance(campaign.id)
            stats = perf.get("statistics") or {}
            recs = build_recommendations(
                campaign_id=str(campaign.id),
                agent_id=str(campaign.agent_id) if campaign.agent_id else None,
                stats=stats,
                current_concurrency=campaign.max_concurrent_calls,
            )
            for rec in recs:
                safety = classify_change(rec.get("proposed_change"))
                row = OptimizationRecommendation(
                    tenant_id=self._tenant_id,
                    campaign_id=campaign.id,
                    agent_id=UUID(rec["agent_id"]) if rec.get("agent_id") else None,
                    category=rec["category"],
                    recommendation=rec["recommendation"],
                    evidence=rec.get("evidence"),
                    proposed_change=rec.get("proposed_change"),
                    expected_impact=rec.get("expected_impact"),
                    confidence=rec.get("confidence") or 0.5,
                    status="pending",
                    current_configuration=rec.get("current_configuration"),
                    safety_class=safety["safety_class"],
                    safety_result=safety,
                )
                self._db.add(row)
                created.append(row)
                await self._audit(
                    "optimization.recommendation.created",
                    "optimization_recommendation",
                    None,
                    {"category": rec["category"], "campaign_id": str(campaign.id)},
                )
            policy = campaign.optimization_policy if isinstance(campaign.optimization_policy, dict) else {}
            if policy.get("auto_apply_safe"):
                for rec in recs:
                    if rec.get("safe_auto"):
                        await self._db.flush()
                        matching = next(
                            (item for item in created if item.campaign_id == campaign.id and item.category == rec["category"]),
                            None,
                        )
                        if matching:
                            await self.apply_recommendation(matching.id, automatic=True)
        await self._db.flush()
        return created

    async def list_recommendations(self) -> list[OptimizationRecommendation]:
        result = await self._db.execute(
            select(OptimizationRecommendation)
            .where(OptimizationRecommendation.tenant_id == self._tenant_id)
            .order_by(OptimizationRecommendation.created_at.desc())
        )
        return list(result.scalars().all())

    async def apply_recommendation(self, recommendation_id: UUID, *, automatic: bool = False) -> OptimizationRecommendation:
        row = await self._db.get(OptimizationRecommendation, recommendation_id)
        if row is None or row.tenant_id != self._tenant_id:
            raise NotFoundError("OptimizationRecommendation", str(recommendation_id))
        if row.status == "applied":
            return row
        change = row.proposed_change or {}
        if automatic and not (row.campaign_id and change.get("action") == "adjust_concurrency"):
            raise ForbiddenError("Automatic application is only allowed for configured safe concurrency changes")
        if row.campaign_id and change.get("action") == "adjust_concurrency":
            campaign = await self._db.get(Campaign, row.campaign_id)
            if campaign is None or campaign.tenant_id != self._tenant_id:
                raise NotFoundError("Campaign", str(row.campaign_id))
            policy = campaign.optimization_policy if isinstance(campaign.optimization_policy, dict) else {}
            cap = int(policy.get("max_concurrency") or campaign.max_concurrent_calls or 1)
            next_value = apply_safe_change(campaign.max_concurrent_calls, change, cap)
            if next_value is None:
                raise ForbiddenError("Proposed concurrency change exceeds safety bounds")
            campaign.max_concurrent_calls = next_value
        elif automatic:
            raise ForbiddenError("This recommendation cannot be auto-applied")
        else:
            from app.modules.autonomy.service import AutonomyService

            return await AutonomyService(self._db, self._tenant_id).apply_recommendation(
                recommendation_id, automatic=False
            )
        row.status = "applied"
        row.auto_applied = automatic
        row.applied_at = datetime.now(UTC)
        await self._audit(
            "optimization.applied",
            "optimization_recommendation",
            str(row.id),
            {"automatic": automatic, "change": change},
        )
        await self._db.flush()
        return row

    async def record_knowledge_gap(
        self,
        *,
        query: str,
        reason: str,
        campaign_id: UUID | None = None,
        agent_id: UUID | None = None,
    ) -> KnowledgeGap:
        normalized = query.strip()[:500]
        result = await self._db.execute(
            select(KnowledgeGap).where(
                KnowledgeGap.tenant_id == self._tenant_id,
                KnowledgeGap.query == normalized,
                KnowledgeGap.reason == reason,
                KnowledgeGap.campaign_id == campaign_id,
                KnowledgeGap.agent_id == agent_id,
            )
        )
        row = result.scalar_one_or_none()
        now = datetime.now(UTC)
        if row is None:
            row = KnowledgeGap(
                tenant_id=self._tenant_id,
                campaign_id=campaign_id,
                agent_id=agent_id,
                query=normalized,
                reason=reason,
            )
            self._db.add(row)
        else:
            row.occurrence_count = (row.occurrence_count or 1) + 1
            row.last_seen_at = now
        await self._db.flush()
        dedup = f"knowledge.gap:{self._tenant_id}:{reason}:{hashlib.sha256(normalized.encode()).hexdigest()[:16]}"
        existing_event = (
            await self._db.execute(
                select(VoiceReliabilityEvent).where(VoiceReliabilityEvent.dedup_key == dedup)
            )
        ).scalar_one_or_none()
        if existing_event is None:
            self._db.add(
                VoiceReliabilityEvent(
                    tenant_id=self._tenant_id,
                    event_type="knowledge.gap.detected",
                    payload={"query": normalized, "reason": reason},
                    dedup_key=dedup,
                )
            )
        return row

    async def list_knowledge_gaps(self, limit: int = 100) -> list[KnowledgeGap]:
        result = await self._db.execute(
            select(KnowledgeGap)
            .where(KnowledgeGap.tenant_id == self._tenant_id)
            .order_by(KnowledgeGap.last_seen_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def assign_call_experiment(self, call: Call, campaign: Campaign) -> None:
        from app.modules.reliability.experiments import assign_experiment_variant

        assignment = assign_experiment_variant(
            campaign_id=campaign.id,
            contact_id=call.contact_id,
            call_id=call.id,
            experiment_config=campaign.experiment_config,
        )
        if assignment:
            call.experiment_variant = assignment["name"]
            version_number = assignment.get("agent_version")
            if version_number is not None and campaign.agent_id:
                version = (
                    await self._db.execute(
                        select(AgentVersion).where(
                            AgentVersion.tenant_id == self._tenant_id,
                            AgentVersion.agent_id == campaign.agent_id,
                            AgentVersion.version_number == int(version_number),
                        )
                    )
                ).scalar_one_or_none()
                if version:
                    call.agent_version_id = version.id
        elif campaign.agent_id:
            latest = (
                await self._db.execute(
                    select(AgentVersion)
                    .where(
                        AgentVersion.tenant_id == self._tenant_id,
                        AgentVersion.agent_id == campaign.agent_id,
                    )
                    .order_by(AgentVersion.version_number.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            if latest:
                call.agent_version_id = latest.id
        await self._db.flush()
