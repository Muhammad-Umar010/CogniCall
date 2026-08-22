"""Tenant-scoped quality, optimization, versioning, experiments, incidents, and cost intelligence."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config.settings import settings
from app.core.exceptions.handlers import ForbiddenError, NotFoundError
from app.models import (
    Agent,
    AgentActionLog,
    AgentVersion,
    AuditLog,
    Call,
    CallCostRecord,
    CallEvent,
    CallIntelligence,
    CallQualityRecord,
    Campaign,
    KnowledgeGap,
    OperationalIncident,
    OptimizationExperiment,
    OptimizationRecommendation,
    VoiceReliabilityEvent,
)
from app.modules.autonomy.costs import estimate_call_cost
from app.modules.autonomy.detection import DEFAULT_THRESHOLDS, detect_failure_patterns
from app.modules.autonomy.knowledge import normalize_question, suggest_knowledge_action
from app.modules.autonomy.optimizer import build_agent_recommendations
from app.modules.autonomy.quality import score_call_quality
from app.modules.autonomy.rca import hypothesize_root_cause
from app.modules.autonomy.safety import NEVER_AUTONOMOUS, REQUIRES_APPROVAL, classify_change
from app.modules.calls.events import emit_call_event
from app.modules.calls.state_machine import TERMINAL_STATUSES
from app.modules.reliability.service import snapshot_hash

AGENT_SNAPSHOT_KEYS = (
    "name",
    "display_name",
    "voice_id",
    "system_prompt",
    "greeting",
    "personality",
    "closing_behavior",
    "language",
    "business_rules",
    "operating_config",
    "conversation_style",
)


class AutonomyService:
    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        self._db = db
        self._tenant_id = tenant_id

    def _reliability_service(self):
        from app.modules.reliability.service import ReliabilityService

        return ReliabilityService(self._db, self._tenant_id)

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

    async def _event(
        self,
        event_type: str,
        *,
        call_id: UUID | None = None,
        payload: dict[str, Any] | None = None,
        dedup_key: str | None = None,
    ) -> None:
        if dedup_key:
            existing = (
                await self._db.execute(
                    select(VoiceReliabilityEvent).where(VoiceReliabilityEvent.dedup_key == dedup_key)
                )
            ).scalar_one_or_none()
            if existing is not None:
                if existing.tenant_id != self._tenant_id:
                    raise NotFoundError("ReliabilityEvent", dedup_key)
                return
        self._db.add(
            VoiceReliabilityEvent(
                tenant_id=self._tenant_id,
                call_id=call_id,
                event_type=event_type,
                payload=payload,
                dedup_key=dedup_key,
            )
        )
        if call_id is not None:
            await emit_call_event(
                self._db,
                tenant_id=self._tenant_id,
                call_id=call_id,
                event_type=event_type,
                payload=payload,
                dedup_key=dedup_key,
            )

    def _configured_rates(self) -> dict[str, float] | None:
        rates = {
            "llm_per_1k_tokens": getattr(settings, "COST_LLM_PER_1K_TOKENS_USD", None),
            "stt_per_minute": getattr(settings, "COST_STT_PER_MINUTE_USD", None),
            "tts_per_1k_chars": getattr(settings, "COST_TTS_PER_1K_CHARS_USD", None),
            "telephony_per_minute": getattr(settings, "COST_TELEPHONY_PER_MINUTE_USD", None),
        }
        present = {key: float(value) for key, value in rates.items() if value not in (None, "")}
        return present or None

    async def _get_agent(self, agent_id: UUID) -> Agent:
        agent = await self._db.get(Agent, agent_id)
        if agent is None or agent.tenant_id != self._tenant_id:
            raise NotFoundError("Agent", str(agent_id))
        return agent

    async def _get_campaign(self, campaign_id: UUID) -> Campaign:
        campaign = await self._db.get(Campaign, campaign_id)
        if campaign is None or campaign.tenant_id != self._tenant_id:
            raise NotFoundError("Campaign", str(campaign_id))
        return campaign

    async def _get_version(self, version_id: UUID) -> AgentVersion:
        version = await self._db.get(AgentVersion, version_id)
        if version is None or version.tenant_id != self._tenant_id:
            raise NotFoundError("AgentVersion", str(version_id))
        return version

    def _agent_snapshot(self, agent: Agent) -> dict[str, Any]:
        return {key: getattr(agent, key) for key in AGENT_SNAPSHOT_KEYS}

    def _apply_snapshot(self, agent: Agent, snapshot: dict[str, Any]) -> None:
        for key in AGENT_SNAPSHOT_KEYS:
            if key in snapshot:
                setattr(agent, key, snapshot[key])
        agent.published_snapshot = dict(snapshot)

    async def analyze_completed_call(self, call_id: UUID) -> CallQualityRecord | None:
        call = await self._db.get(Call, call_id)
        if call is None or call.tenant_id != self._tenant_id:
            return None
        if call.status not in TERMINAL_STATUSES or call.is_practice:
            return None
        quality = await self.score_call(call_id)
        await self.record_call_cost(call_id)
        return quality

    async def score_call(self, call_id: UUID) -> CallQualityRecord:
        call = await self._db.get(Call, call_id)
        if call is None or call.tenant_id != self._tenant_id:
            raise NotFoundError("Call", str(call_id))
        events = list(
            (
                await self._db.execute(
                    select(CallEvent).where(
                        CallEvent.tenant_id == self._tenant_id, CallEvent.call_id == call_id
                    )
                )
            ).scalars().all()
        )
        intel = (
            await self._db.execute(
                select(CallIntelligence).where(
                    CallIntelligence.tenant_id == self._tenant_id, CallIntelligence.call_id == call_id
                )
            )
        ).scalar_one_or_none()
        logs = list(
            (
                await self._db.execute(
                    select(AgentActionLog).where(
                        AgentActionLog.tenant_id == self._tenant_id, AgentActionLog.call_id == call_id
                    )
                )
            ).scalars().all()
        )
        tool_attempts = len(logs) or sum(1 for event in events if event.event_type == "call.tool.started")
        tool_successes = sum(1 for log in logs if log.status in {"ok", "success", "completed"}) if logs else sum(
            1
            for event in events
            if event.event_type == "call.tool.completed" and not (event.payload or {}).get("error")
        )
        knowledge_attempts = sum(
            1
            for event in events
            if event.event_type == "call.tool.started" and (event.payload or {}).get("name") == "knowledge_search"
        )
        knowledge_hits = sum(
            1
            for event in events
            if event.event_type == "call.tool.completed"
            and (event.payload or {}).get("name") == "knowledge_search"
            and not (event.payload or {}).get("error")
            and (event.payload or {}).get("hit") is not False
        )
        reliability = list(
            (
                await self._db.execute(
                    select(VoiceReliabilityEvent).where(
                        VoiceReliabilityEvent.tenant_id == self._tenant_id,
                        VoiceReliabilityEvent.call_id == call_id,
                    )
                )
            ).scalars().all()
        )
        evidence = {
            "call_status": call.status,
            "disposition": call.disposition,
            "resolution_outcome": call.resolution_outcome,
            "failure_reason": call.failure_reason,
            "duration_seconds": call.duration_seconds,
            "conversation_turns": sum(
                1 for event in events if event.event_type in {"call.transcript.final", "voice.turn.completed"}
            ),
            "repeated_agent_turns": sum(1 for event in reliability if event.event_type == "voice.loop.detected"),
            "tool_attempts": tool_attempts,
            "tool_successes": tool_successes,
            "knowledge_attempts": knowledge_attempts,
            "knowledge_hits": knowledge_hits,
            "guardrail_violation": any(
                event.event_type in {"call.guardrail.violated", "voice.response.rejected"}
                and (event.payload or {}).get("reason") == "unsafe"
                for event in list(events) + list(reliability)
            ),
            "hallucination_detected": any(
                event.event_type == "voice.response.rejected"
                and (event.payload or {}).get("reason") in {"tool_hallucination", "unsupported_fact"}
                for event in reliability
            ),
            "unsupported_answer": any(
                event.event_type == "voice.response.rejected"
                and (event.payload or {}).get("reason") in {"unsupported_fact", "irrelevant"}
                for event in reliability
            ),
            "quality_rejected": any(event.event_type == "voice.response.rejected" for event in reliability),
            "events_available": True,
        }
        if intel is not None:
            evidence["intelligence_outcome"] = intel.outcome
            evidence["customer_sentiment"] = intel.overall_sentiment
            evidence["sentiment_score"] = intel.sentiment_score
            evidence["agent_sentiment"] = (intel.agent_performance or {}).get("evaluated", {}).get("tone")
        scored = score_call_quality(evidence)
        existing = (
            await self._db.execute(
                select(CallQualityRecord).where(
                    CallQualityRecord.tenant_id == self._tenant_id, CallQualityRecord.call_id == call_id
                )
            )
        ).scalar_one_or_none()
        payload = {
            "agent_id": call.agent_id,
            "campaign_id": call.campaign_id,
            "quality_score": scored["quality_score"],
            "resolution_score": scored["resolution_score"],
            "accuracy_score": scored["accuracy_score"],
            "compliance_score": scored["compliance_score"],
            "efficiency_score": scored["efficiency_score"],
            "sentiment_score": scored["sentiment_score"],
            "customer_sentiment": scored["customer_sentiment"],
            "agent_sentiment": scored.get("agent_sentiment"),
            "hallucination_detected": scored["hallucination_detected"],
            "guardrail_violation": scored["guardrail_violation"],
            "tool_accuracy": scored["tool_accuracy"],
            "knowledge_accuracy": scored["knowledge_accuracy"],
            "failure_category": scored["failure_category"],
            "analysis_version": scored["analysis_version"],
            "components": scored["components"],
            "evidence": {"unavailable": scored["unavailable"], "csat_claimed": False},
        }
        if existing is None:
            existing = CallQualityRecord(tenant_id=self._tenant_id, call_id=call_id, **payload)
            self._db.add(existing)
        else:
            for key, value in payload.items():
                setattr(existing, key, value)
        await self._db.flush()
        await self._event(
            "call.quality.scored",
            call_id=call_id,
            payload={"quality_score": scored["quality_score"], "analysis_version": scored["analysis_version"]},
            dedup_key=f"call.quality.scored:{call_id}:{scored['analysis_version']}",
        )
        return existing

    async def record_call_cost(self, call_id: UUID) -> CallCostRecord:
        call = await self._db.get(Call, call_id)
        if call is None or call.tenant_id != self._tenant_id:
            raise NotFoundError("Call", str(call_id))
        events = list(
            (
                await self._db.execute(
                    select(CallEvent).where(
                        CallEvent.tenant_id == self._tenant_id, CallEvent.call_id == call_id
                    )
                )
            ).scalars().all()
        )
        logs = list(
            (
                await self._db.execute(
                    select(AgentActionLog).where(
                        AgentActionLog.tenant_id == self._tenant_id, AgentActionLog.call_id == call_id
                    )
                )
            ).scalars().all()
        )
        intel = (
            await self._db.execute(
                select(CallIntelligence).where(
                    CallIntelligence.tenant_id == self._tenant_id, CallIntelligence.call_id == call_id
                )
            )
        ).scalar_one_or_none()
        llm_tokens = None
        stt_seconds = call.duration_seconds
        tts_chars = None
        for event in events:
            payload = event.payload or {}
            if payload.get("prompt_tokens") is not None or payload.get("llm_tokens") is not None:
                llm_tokens = int(payload.get("llm_tokens") or payload.get("prompt_tokens") or 0) + int(
                    payload.get("completion_tokens") or 0
                )
            if payload.get("tts_chars") is not None:
                tts_chars = int(payload["tts_chars"])
        usage = {
            "llm_tokens": llm_tokens,
            "stt_seconds": stt_seconds,
            "tts_chars": tts_chars,
            "duration_seconds": call.duration_seconds,
            "telephony_seconds": call.duration_seconds,
            "tool_calls": len(logs) or None,
            "outcome": (intel.outcome if intel else None) or call.resolution_outcome or call.disposition,
        }
        estimated = estimate_call_cost(usage, configured_rates=self._configured_rates())
        existing = (
            await self._db.execute(
                select(CallCostRecord).where(
                    CallCostRecord.tenant_id == self._tenant_id, CallCostRecord.call_id == call_id
                )
            )
        ).scalar_one_or_none()
        resolved = bool(estimated.get("successful_resolution"))
        row_data = {
            "campaign_id": call.campaign_id,
            "agent_id": call.agent_id,
            "llm_usage": {"tokens": llm_tokens, "cost": (estimated.get("parts") or {}).get("llm")},
            "stt_usage": {"seconds": stt_seconds, "cost": (estimated.get("parts") or {}).get("stt")},
            "tts_usage": {"chars": tts_chars, "cost": (estimated.get("parts") or {}).get("tts")},
            "telephony_usage": {
                "seconds": call.duration_seconds,
                "cost": (estimated.get("parts") or {}).get("telephony"),
            },
            "tool_usage": {"count": len(logs), "cost": (estimated.get("parts") or {}).get("tools")},
            "estimated_cost": estimated.get("estimated_cost"),
            "successful_resolution": resolved,
            "cost_per_resolution": estimated.get("cost_per_resolution"),
            "pricing_mode": estimated.get("pricing_mode") or "unavailable",
        }
        if existing is None:
            existing = CallCostRecord(tenant_id=self._tenant_id, call_id=call_id, **row_data)
            self._db.add(existing)
        else:
            for key, value in row_data.items():
                setattr(existing, key, value)
        await self._db.flush()
        return existing

    async def get_call_quality(self, call_id: UUID) -> CallQualityRecord:
        row = (
            await self._db.execute(
                select(CallQualityRecord).where(
                    CallQualityRecord.tenant_id == self._tenant_id, CallQualityRecord.call_id == call_id
                )
            )
        ).scalar_one_or_none()
        if row is None:
            return await self.score_call(call_id)
        return row

    async def quality_summary(self, *, agent_id: UUID | None = None, campaign_id: UUID | None = None) -> dict[str, Any]:
        query = select(CallQualityRecord).where(CallQualityRecord.tenant_id == self._tenant_id)
        if agent_id is not None:
            query = query.where(CallQualityRecord.agent_id == agent_id)
        if campaign_id is not None:
            query = query.where(CallQualityRecord.campaign_id == campaign_id)
        rows = list((await self._db.execute(query)).scalars().all())
        scores = [row.quality_score for row in rows if row.quality_score is not None]
        return {
            "count": len(rows),
            "average_quality": round(sum(scores) / len(scores), 2) if scores else None,
            "resolution_rate": _avg([row.resolution_score for row in rows]),
            "accuracy": _avg([row.accuracy_score for row in rows]),
            "compliance": _avg([row.compliance_score for row in rows]),
            "sentiment": _avg([row.sentiment_score for row in rows]),
            "hallucination_rate": (
                sum(1 for row in rows if row.hallucination_detected) / len(rows) if rows else None
            ),
            "analysis_version": "quality-v1",
            "csat_claimed": False,
        }

    async def quality_trends(self, days: int = 14) -> list[dict[str, Any]]:
        since = datetime.now(UTC) - timedelta(days=days)
        rows = list(
            (
                await self._db.execute(
                    select(CallQualityRecord).where(
                        CallQualityRecord.tenant_id == self._tenant_id,
                        CallQualityRecord.created_at >= since,
                    )
                )
            ).scalars().all()
        )
        buckets: dict[str, list[float]] = {}
        for row in rows:
            if row.quality_score is None or row.created_at is None:
                continue
            key = row.created_at.date().isoformat()
            buckets.setdefault(key, []).append(row.quality_score)
        return [
            {"date": day, "average_quality": round(sum(values) / len(values), 2), "count": len(values)}
            for day, values in sorted(buckets.items())
        ]

    async def collect_stats(
        self, *, agent_id: UUID | None = None, campaign_id: UUID | None = None
    ) -> dict[str, Any]:
        query = select(Call).where(Call.tenant_id == self._tenant_id, Call.is_practice.is_(False))
        if agent_id is not None:
            query = query.where(Call.agent_id == agent_id)
        if campaign_id is not None:
            query = query.where(Call.campaign_id == campaign_id)
        calls = list((await self._db.execute(query)).scalars().all())
        call_ids = [call.id for call in calls]
        qualities = []
        if call_ids:
            qualities = list(
                (
                    await self._db.execute(
                        select(CallQualityRecord).where(
                            CallQualityRecord.tenant_id == self._tenant_id,
                            CallQualityRecord.call_id.in_(call_ids),
                        )
                    )
                ).scalars().all()
            )
        gaps = list(
            (
                await self._db.execute(
                    select(KnowledgeGap).where(KnowledgeGap.tenant_id == self._tenant_id)
                )
            ).scalars().all()
        )
        logs_query = select(AgentActionLog).where(AgentActionLog.tenant_id == self._tenant_id)
        if agent_id is not None:
            logs_query = logs_query.where(AgentActionLog.agent_id == agent_id)
        logs = list((await self._db.execute(logs_query)).scalars().all())
        costs = []
        if call_ids:
            costs = list(
                (
                    await self._db.execute(
                        select(CallCostRecord).where(
                            CallCostRecord.tenant_id == self._tenant_id,
                            CallCostRecord.call_id.in_(call_ids),
                        )
                    )
                ).scalars().all()
            )
        total = len(calls)
        durations = [call.duration_seconds for call in calls if call.duration_seconds]
        negative = sum(1 for row in qualities if str(row.customer_sentiment or "").lower() in {"negative", "frustrated"})
        top_gap = max(gaps, key=lambda item: item.occurrence_count or 0) if gaps else None
        provider_events = list(
            (
                await self._db.execute(
                    select(VoiceReliabilityEvent).where(
                        VoiceReliabilityEvent.tenant_id == self._tenant_id,
                        VoiceReliabilityEvent.event_type == "voice.provider.failed",
                    )
                )
            ).scalars().all()
        )
        stats = {
            "total_calls": total,
            "completed_calls": sum(1 for call in calls if call.status == "completed"),
            "failed_calls": sum(1 for call in calls if call.status == "failed"),
            "voicemail_calls": sum(1 for call in calls if call.status == "voicemail" or call.disposition == "VOICEMAIL"),
            "no_answer_calls": sum(1 for call in calls if call.status == "no_answer" or call.disposition == "NO_ANSWER"),
            "negative_sentiment_calls": negative,
            "hallucination_calls": sum(1 for row in qualities if row.hallucination_detected),
            "guardrail_calls": sum(1 for row in qualities if row.guardrail_violation),
            "long_calls": sum(1 for seconds in durations if seconds and seconds > 480),
            "avg_duration_seconds": (sum(durations) / len(durations)) if durations else 0,
            "avg_quality": _avg([row.quality_score for row in qualities]),
            "tool_attempts": len(logs),
            "tool_successes": sum(1 for log in logs if log.status in {"ok", "success", "completed"}),
            "knowledge_attempts": sum(gap.occurrence_count or 0 for gap in gaps) + sum(
                1 for row in qualities if row.knowledge_accuracy is not None
            ),
            "knowledge_hits": sum(
                1 for row in qualities if row.knowledge_accuracy is not None and (row.knowledge_accuracy or 0) >= 0.5
            ),
            "unanswered_same_query_max": max((gap.occurrence_count or 0) for gap in gaps) if gaps else 0,
            "top_unanswered_query": top_gap.query if top_gap else None,
            "provider_failures": len(provider_events),
            "provider_failure_rate": (len(provider_events) / total) if total else 0,
            "avg_cost": _avg([row.estimated_cost for row in costs]),
            "dispositions": {},
        }
        for call in calls:
            key = call.disposition or call.status
            stats["dispositions"][key] = stats["dispositions"].get(key, 0) + 1
        return stats

    async def detect_and_record_problems(
        self, *, agent_id: UUID | None = None, campaign_id: UUID | None = None
    ) -> list[dict[str, Any]]:
        stats = await self.collect_stats(agent_id=agent_id, campaign_id=campaign_id)
        problems = detect_failure_patterns(stats)
        recorded = []
        for problem in problems:
            rca = hypothesize_root_cause(
                problem,
                {
                    "affected_campaigns": [str(campaign_id)] if campaign_id else [],
                    "affected_agents": [str(agent_id)] if agent_id else [],
                    "top_unanswered_query": stats.get("top_unanswered_query"),
                },
            )
            incident = await self._upsert_incident(
                incident_type=str(problem["problem_type"]),
                component=str(problem["component"]),
                severity="high" if float(problem.get("observed") or 0) >= 0.5 else "medium",
                evidence={**problem, "root_cause": rca},
                root_cause=rca["hypothesis"],
                agent_id=agent_id,
                campaign_id=campaign_id,
            )
            recorded.append({"problem": problem, "root_cause": rca, "incident_id": str(incident.id)})
            await self._event(
                "quality.problem.detected",
                payload={"problem": problem, "root_cause": rca},
                dedup_key=f"quality.problem:{self._tenant_id}:{problem['problem_type']}:{campaign_id or agent_id or 'tenant'}",
            )
        await self._maybe_open_reliability_incidents()
        return recorded

    async def _upsert_incident(
        self,
        *,
        incident_type: str,
        component: str,
        severity: str,
        evidence: dict[str, Any],
        root_cause: str | None,
        agent_id: UUID | None = None,
        campaign_id: UUID | None = None,
        automated_action: str | None = None,
    ) -> OperationalIncident:
        existing = (
            await self._db.execute(
                select(OperationalIncident).where(
                    OperationalIncident.tenant_id == self._tenant_id,
                    OperationalIncident.incident_type == incident_type,
                    OperationalIncident.component == component,
                    OperationalIncident.recovery_status.in_(("open", "recovering")),
                )
            )
        ).scalars().first()
        if existing is not None:
            existing.evidence = evidence
            existing.root_cause = root_cause
            if automated_action:
                existing.automated_action = automated_action
            await self._db.flush()
            return existing
        row = OperationalIncident(
            tenant_id=self._tenant_id,
            incident_type=incident_type,
            severity=severity,
            component=component,
            evidence=evidence,
            root_cause=root_cause,
            automated_action=automated_action,
            recovery_status="open",
            affected_agent_id=agent_id,
            affected_campaign_id=campaign_id,
        )
        self._db.add(row)
        await self._db.flush()
        await self._event(
            "incident.detected",
            payload={"incident_type": incident_type, "component": component, "severity": severity},
            dedup_key=f"incident.detected:{self._tenant_id}:{incident_type}:{component}:{row.id}",
        )
        await self._audit(
            "incident.detected",
            "operational_incident",
            str(row.id),
            {"incident_type": incident_type, "component": component, "actor": "system"},
        )
        return row

    async def _maybe_open_reliability_incidents(self) -> None:
        since = datetime.now(UTC) - timedelta(hours=1)
        events = list(
            (
                await self._db.execute(
                    select(VoiceReliabilityEvent).where(
                        VoiceReliabilityEvent.tenant_id == self._tenant_id,
                        VoiceReliabilityEvent.created_at >= since,
                    )
                )
            ).scalars().all()
        )
        mapping = {
            "voice.provider.failed": ("provider_failure_burst", "provider"),
            "voice.circuit.opened": ("circuit_opened", "circuit"),
            "tool.circuit.opened": ("tool_circuit_opened", "tools"),
        }
        for event_type, (incident_type, component) in mapping.items():
            count = sum(1 for event in events if event.event_type == event_type)
            if count >= 5:
                action = "Continue Phase 16 retry/failover. Do not fabricate successful calls."
                if event_type == "voice.circuit.opened":
                    action = "Provider circuit is open; use configured fallback only."
                await self._upsert_incident(
                    incident_type=incident_type,
                    component=component,
                    severity="high",
                    evidence={"event_type": event_type, "count": count, "window_hours": 1},
                    root_cause="Recurring reliability events from Phase 16.",
                    automated_action=action,
                )

    async def knowledge_intelligence(self) -> list[dict[str, Any]]:
        gaps = await self._reliability_service().list_knowledge_gaps(limit=200)
        items = []
        for gap in gaps:
            if not gap.question_pattern:
                gap.question_pattern = normalize_question(gap.query)
            suggestion = suggest_knowledge_action(
                {
                    "reason": gap.reason,
                    "occurrence_count": gap.occurrence_count,
                    "query": gap.query,
                    "question_pattern": gap.question_pattern,
                    "status": gap.status,
                }
            )
            if not gap.suggested_action:
                gap.suggested_action = suggestion["suggested_action"]
            items.append(
                {
                    "id": str(gap.id),
                    "query": gap.query,
                    "question_pattern": gap.question_pattern,
                    "reason": gap.reason,
                    "frequency": gap.occurrence_count,
                    "knowledge_source": gap.knowledge_source,
                    "confidence": gap.confidence,
                    "suggested_action": gap.suggested_action,
                    "status": gap.status,
                    "source_evidence": gap.source_evidence,
                    "invents_facts": False,
                    "campaign_id": str(gap.campaign_id) if gap.campaign_id else None,
                    "agent_id": str(gap.agent_id) if gap.agent_id else None,
                }
            )
        await self._db.flush()
        return items

    async def generate_cycle(
        self, *, campaign_id: UUID | None = None, agent_id: UUID | None = None
    ) -> dict[str, Any]:
        problems = await self.detect_and_record_problems(agent_id=agent_id, campaign_id=campaign_id)
        created: list[OptimizationRecommendation] = []
        query = select(Campaign).where(Campaign.tenant_id == self._tenant_id)
        if campaign_id is not None:
            query = query.where(Campaign.id == campaign_id)
        campaigns = list((await self._db.execute(query)).scalars().all())
        if not campaigns and agent_id is not None:
            agent = await self._get_agent(agent_id)
            stats = await self.collect_stats(agent_id=agent_id)
            recs = build_agent_recommendations(
                agent_id=str(agent.id),
                campaign_id=None,
                stats=stats,
                current_config=agent.operating_config if isinstance(agent.operating_config, dict) else {},
            )
            created.extend(await self._persist_recommendations(recs, None, agent))
        for campaign in campaigns:
            agent = await self._db.get(Agent, campaign.agent_id) if campaign.agent_id else None
            if agent is not None and agent.tenant_id != self._tenant_id:
                agent = None
            stats = await self.collect_stats(campaign_id=campaign.id, agent_id=campaign.agent_id)
            stats["max_concurrent_calls"] = campaign.max_concurrent_calls
            recs = build_agent_recommendations(
                agent_id=str(campaign.agent_id) if campaign.agent_id else None,
                campaign_id=str(campaign.id),
                stats=stats,
                current_config=(agent.operating_config if agent and isinstance(agent.operating_config, dict) else {}),
            )
            created.extend(await self._persist_recommendations(recs, campaign, agent))
            policy = campaign.optimization_policy if isinstance(campaign.optimization_policy, dict) else {}
            if policy.get("auto_apply_safe"):
                for row in list(created):
                    if row.campaign_id == campaign.id and (row.safety_result or {}).get("automatic_allowed"):
                        try:
                            await self.apply_recommendation(row.id, automatic=True)
                        except ForbiddenError:
                            continue
        await self.evaluate_rollbacks()
        await self._db.flush()
        return {"problems": problems, "recommendations": created}

    async def _persist_recommendations(
        self,
        recs: list[dict[str, Any]],
        campaign: Campaign | None,
        agent: Agent | None,
    ) -> list[OptimizationRecommendation]:
        created: list[OptimizationRecommendation] = []
        for rec in recs:
            safety = classify_change(rec.get("proposed_change"))
            if safety["safety_class"] == NEVER_AUTONOMOUS or not safety["allowed"]:
                await self._event(
                    "optimization.rejected",
                    payload={"reason": safety["reasons"], "proposed": rec.get("proposed_change")},
                    dedup_key=None,
                )
                continue
            row = OptimizationRecommendation(
                tenant_id=self._tenant_id,
                campaign_id=campaign.id if campaign else None,
                agent_id=agent.id if agent else (UUID(rec["agent_id"]) if rec.get("agent_id") else None),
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
                "optimization.recommended",
                "optimization_recommendation",
                None,
                {"category": rec["category"], "safety_class": safety["safety_class"], "actor": "system"},
            )
            await self._event(
                "optimization.recommended",
                payload={"category": rec["category"], "safety_class": safety["safety_class"]},
            )
        await self._db.flush()
        return created

    async def validate_recommendation(self, recommendation_id: UUID) -> OptimizationRecommendation:
        row = await self._require_recommendation(recommendation_id)
        safety = classify_change(row.proposed_change)
        row.safety_class = safety["safety_class"]
        row.safety_result = safety
        row.validated_at = datetime.now(UTC)
        if not safety["allowed"] or safety["safety_class"] == NEVER_AUTONOMOUS:
            row.status = "rejected"
            row.rejected_reason = ",".join(safety["reasons"]) or "unsafe"
            await self._event("optimization.rejected", payload={"id": str(row.id), "reasons": safety["reasons"]})
        else:
            if row.status == "pending":
                row.status = "validated"
            await self._event("optimization.validated", payload={"id": str(row.id), "safety_class": safety["safety_class"]})
        await self._audit(
            "optimization.validated",
            "optimization_recommendation",
            str(row.id),
            {"safety": safety, "actor": "system"},
        )
        await self._db.flush()
        return row

    async def apply_recommendation(
        self, recommendation_id: UUID, *, automatic: bool = False
    ) -> OptimizationRecommendation:
        row = await self._require_recommendation(recommendation_id)
        if row.status in {"applied", "rolled_back"}:
            return row
        safety = classify_change(row.proposed_change)
        row.safety_class = safety["safety_class"]
        row.safety_result = safety
        if not safety["allowed"] or safety["safety_class"] == NEVER_AUTONOMOUS:
            row.status = "rejected"
            row.rejected_reason = "never_autonomous" if safety["safety_class"] == NEVER_AUTONOMOUS else "validation_failed"
            await self._db.flush()
            raise ForbiddenError("This change is not allowed through autonomous optimization")
        if automatic and not safety.get("automatic_allowed"):
            raise ForbiddenError("Automatic application is only allowed for classified SAFE bounded changes")
        if automatic and safety["safety_class"] == REQUIRES_APPROVAL:
            raise ForbiddenError("This change requires human approval")
        change = row.proposed_change or {}
        action = change.get("action")
        previous_state: dict[str, Any] = {}
        new_state: dict[str, Any] = {}
        if action == "adjust_concurrency" and row.campaign_id:
            from app.modules.reliability.optimizer import apply_safe_change

            campaign = await self._get_campaign(row.campaign_id)
            policy = campaign.optimization_policy if isinstance(campaign.optimization_policy, dict) else {}
            cap = int(policy.get("max_concurrency") or campaign.max_concurrent_calls or 1)
            next_value = apply_safe_change(campaign.max_concurrent_calls, change, cap)
            if next_value is None:
                raise ForbiddenError("Proposed concurrency change exceeds safety bounds")
            previous_state = {"max_concurrent_calls": campaign.max_concurrent_calls}
            campaign.max_concurrent_calls = next_value
            new_state = {"max_concurrent_calls": next_value}
            row.status = "applied"
            row.auto_applied = automatic
            row.applied_at = datetime.now(UTC)
            await self._audit(
                "optimization.applied",
                "optimization_recommendation",
                str(row.id),
                {"actor": "system" if automatic else "user", "previous_state": previous_state, "new_state": new_state},
            )
            await self._event("optimization.applied", payload={"id": str(row.id), "automatic": automatic})
            await self._db.flush()
            return row
        if row.agent_id and action in {
            "adjust_verbosity",
            "adjust_silence_timeout",
            "adjust_max_call_seconds",
            "adjust_greeting_wording",
            "adjust_retrieval_top_k",
        }:
            agent = await self._get_agent(row.agent_id)
            previous_state = self._agent_snapshot(agent)
            snapshot = dict(previous_state)
            operating = dict(snapshot.get("operating_config") or {})
            if action == "adjust_verbosity":
                operating["response_behavior"] = change.get("value")
                snapshot["conversation_style"] = change.get("value")
            elif action == "adjust_silence_timeout":
                operating["silence_timeout_seconds"] = int(change.get("seconds") or change.get("value"))
            elif action == "adjust_max_call_seconds":
                operating["max_call_duration_seconds"] = int(change.get("seconds") or change.get("value"))
            elif action == "adjust_greeting_wording":
                snapshot["greeting"] = change.get("greeting") or change.get("value")
            elif action == "adjust_retrieval_top_k":
                operating["retrieval_top_k"] = int(change.get("top_k") or change.get("value"))
            snapshot["operating_config"] = operating
            parent = await self._latest_version(agent.id)
            version = await self.create_version(
                agent,
                snapshot,
                reason="autonomous_optimization" if automatic else "approved_optimization",
                status="testing",
                parent=parent,
            )
            deployed = await self.deploy_version(agent.id, version.id, reason="controlled_optimization")
            row.rollback_version_id = deployed.previous_stable_id
            new_state = snapshot
        else:
            raise ForbiddenError("This recommendation cannot be applied automatically; create a new version manually")
        row.status = "applied"
        row.auto_applied = automatic
        row.applied_at = datetime.now(UTC)
        await self._audit(
            "optimization.applied",
            "optimization_recommendation",
            str(row.id),
            {
                "actor": "system" if automatic else "user",
                "reason": row.recommendation,
                "evidence": row.evidence,
                "confidence": row.confidence,
                "previous_state": previous_state,
                "new_state": new_state,
                "automatic": automatic,
            },
        )
        await self._event("optimization.applied", payload={"id": str(row.id), "automatic": automatic})
        await self._db.flush()
        return row

    async def rollback_recommendation(self, recommendation_id: UUID) -> OptimizationRecommendation:
        row = await self._require_recommendation(recommendation_id)
        if row.status == "rolled_back":
            return row
        if row.rollback_version_id is None or row.agent_id is None:
            raise ForbiddenError("No rollback version is recorded for this recommendation")
        await self.rollback_version(row.agent_id, reason="optimization_rollback")
        row.status = "rolled_back"
        await self._audit(
            "optimization.rolled_back",
            "optimization_recommendation",
            str(row.id),
            {"actor": "system", "rollback_version_id": str(row.rollback_version_id)},
        )
        await self._event("optimization.rolled_back", payload={"id": str(row.id)})
        await self._db.flush()
        return row

    async def _require_recommendation(self, recommendation_id: UUID) -> OptimizationRecommendation:
        row = await self._db.get(OptimizationRecommendation, recommendation_id)
        if row is None or row.tenant_id != self._tenant_id:
            raise NotFoundError("OptimizationRecommendation", str(recommendation_id))
        return row

    async def _latest_version(self, agent_id: UUID) -> AgentVersion | None:
        return (
            await self._db.execute(
                select(AgentVersion)
                .where(AgentVersion.tenant_id == self._tenant_id, AgentVersion.agent_id == agent_id)
                .order_by(AgentVersion.version_number.desc())
                .limit(1)
            )
        ).scalar_one_or_none()

    async def create_version(
        self,
        agent: Agent,
        snapshot: dict[str, Any],
        *,
        reason: str,
        status: str = "published",
        parent: AgentVersion | None = None,
    ) -> AgentVersion:
        next_number = int(agent.current_version or 0) + 1
        version = AgentVersion(
            tenant_id=self._tenant_id,
            agent_id=agent.id,
            version_number=next_number,
            config_hash=snapshot_hash(snapshot),
            snapshot=snapshot,
            status=status,
            creation_reason=reason,
            parent_version_id=parent.id if parent else None,
            previous_stable_id=await self._stable_version_id(agent.id),
        )
        self._db.add(version)
        agent.current_version = next_number
        await self._db.flush()
        await self._event(
            "agent.version.created",
            payload={"agent_id": str(agent.id), "version_number": next_number, "status": status},
        )
        await self._audit(
            "agent.version.created",
            "agent_version",
            str(version.id),
            {"actor": "system", "reason": reason, "version_number": next_number},
        )
        return version

    async def _stable_version_id(self, agent_id: UUID) -> UUID | None:
        stable = (
            await self._db.execute(
                select(AgentVersion)
                .where(
                    AgentVersion.tenant_id == self._tenant_id,
                    AgentVersion.agent_id == agent_id,
                    AgentVersion.status.in_(("stable", "deployed")),
                )
                .order_by(AgentVersion.version_number.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        return stable.id if stable else None

    async def deploy_version(self, agent_id: UUID, version_id: UUID, *, reason: str | None = None) -> AgentVersion:
        agent = await self._get_agent(agent_id)
        version = await self._get_version(version_id)
        if version.agent_id != agent.id:
            raise NotFoundError("AgentVersion", str(version_id))
        if version.status == "rolled_back":
            raise ForbiddenError("A rolled-back version cannot be redeployed; publish a new version")
        current_deployed = (
            await self._db.execute(
                select(AgentVersion).where(
                    AgentVersion.tenant_id == self._tenant_id,
                    AgentVersion.agent_id == agent_id,
                    AgentVersion.status == "deployed",
                )
            )
        ).scalar_one_or_none()
        previous_id = current_deployed.id if current_deployed else version.previous_stable_id
        if current_deployed is not None and current_deployed.id != version.id:
            current_deployed.status = "stable"
        self._apply_snapshot(agent, dict(version.snapshot or {}))
        version.status = "deployed"
        version.deployed_at = datetime.now(UTC)
        version.previous_stable_id = previous_id
        agent.status = "deployed"
        await self._db.flush()
        await self._event(
            "agent.version.deployed",
            payload={"agent_id": str(agent.id), "version_id": str(version.id), "version_number": version.version_number},
        )
        await self._audit(
            "agent.version.deployed",
            "agent_version",
            str(version.id),
            {"actor": "system", "reason": reason, "previous_stable_id": str(previous_id) if previous_id else None},
        )
        return version

    async def rollback_version(self, agent_id: UUID, *, reason: str | None = None) -> AgentVersion:
        agent = await self._get_agent(agent_id)
        deployed = (
            await self._db.execute(
                select(AgentVersion).where(
                    AgentVersion.tenant_id == self._tenant_id,
                    AgentVersion.agent_id == agent_id,
                    AgentVersion.status == "deployed",
                )
            )
        ).scalar_one_or_none()
        if deployed is None:
            raise ForbiddenError("No deployed version to roll back")
        if deployed.status == "rolled_back":
            return deployed
        target_id = deployed.previous_stable_id
        if target_id is None:
            raise ForbiddenError("Deployed version has no previous stable version")
        previous = await self._get_version(target_id)
        self._apply_snapshot(agent, dict(previous.snapshot or {}))
        deployed.status = "rolled_back"
        deployed.rolled_back_at = datetime.now(UTC)
        previous.status = "deployed"
        previous.deployed_at = datetime.now(UTC)
        agent.status = "deployed"
        await self._upsert_incident(
            incident_type="version_rollback",
            component="agent_version",
            severity="high",
            evidence={"rolled_back_version": deployed.version_number, "restored_version": previous.version_number},
            root_cause=reason or "Deployed version performed worse than the previous stable version.",
            agent_id=agent_id,
            automated_action="Restored previous stable version. New calls use the restored snapshot.",
        )
        await self._event(
            "agent.version.rolled_back",
            payload={
                "agent_id": str(agent_id),
                "from_version": deployed.version_number,
                "to_version": previous.version_number,
            },
        )
        await self._audit(
            "agent.version.rolled_back",
            "agent_version",
            str(deployed.id),
            {
                "actor": "system",
                "reason": reason,
                "previous_state": {"version": deployed.version_number},
                "new_state": {"version": previous.version_number},
            },
        )
        await self._db.flush()
        return previous

    async def compare_versions(self, agent_id: UUID, left_id: UUID, right_id: UUID) -> dict[str, Any]:
        await self._get_agent(agent_id)
        left = await self._get_version(left_id)
        right = await self._get_version(right_id)
        if left.agent_id != agent_id or right.agent_id != agent_id:
            raise NotFoundError("AgentVersion", str(left_id))
        left_score = await self.version_metrics(agent_id, left.id)
        right_score = await self.version_metrics(agent_id, right.id)
        keys = set((left.snapshot or {}).keys()) | set((right.snapshot or {}).keys())
        diff = {
            key: {"left": (left.snapshot or {}).get(key), "right": (right.snapshot or {}).get(key)}
            for key in keys
            if (left.snapshot or {}).get(key) != (right.snapshot or {}).get(key)
        }
        return {
            "left": {"id": str(left.id), "version_number": left.version_number, "status": left.status, "metrics": left_score},
            "right": {"id": str(right.id), "version_number": right.version_number, "status": right.status, "metrics": right_score},
            "diff": diff,
        }

    async def version_metrics(self, agent_id: UUID, version_id: UUID) -> dict[str, Any]:
        calls = list(
            (
                await self._db.execute(
                    select(Call).where(
                        Call.tenant_id == self._tenant_id,
                        Call.agent_id == agent_id,
                        Call.agent_version_id == version_id,
                        Call.is_practice.is_(False),
                    )
                )
            ).scalars().all()
        )
        qualities = []
        if calls:
            qualities = list(
                (
                    await self._db.execute(
                        select(CallQualityRecord).where(
                            CallQualityRecord.tenant_id == self._tenant_id,
                            CallQualityRecord.call_id.in_([call.id for call in calls]),
                        )
                    )
                ).scalars().all()
            )
        return {
            "sample": len(calls),
            "completed": sum(1 for call in calls if call.status == "completed"),
            "failed": sum(1 for call in calls if call.status == "failed"),
            "average_quality": _avg([row.quality_score for row in qualities]),
            "average_resolution": _avg([row.resolution_score for row in qualities]),
        }

    async def evaluate_rollbacks(self) -> list[dict[str, Any]]:
        deployed = list(
            (
                await self._db.execute(
                    select(AgentVersion).where(
                        AgentVersion.tenant_id == self._tenant_id, AgentVersion.status == "deployed"
                    )
                )
            ).scalars().all()
        )
        actions = []
        min_samples = int(DEFAULT_THRESHOLDS["rollback_min_samples"])
        delta = float(DEFAULT_THRESHOLDS["degradation_score_delta"])
        for version in deployed:
            if version.previous_stable_id is None:
                continue
            current = await self.version_metrics(version.agent_id, version.id)
            previous = await self.version_metrics(version.agent_id, version.previous_stable_id)
            if current["sample"] < min_samples or previous["sample"] < min_samples:
                continue
            current_score = current.get("average_quality")
            previous_score = previous.get("average_quality")
            if current_score is None or previous_score is None:
                continue
            if previous_score - current_score >= delta:
                restored = await self.rollback_version(
                    version.agent_id,
                    reason=f"Quality dropped {previous_score - current_score:.1f} points vs stable version",
                )
                actions.append(
                    {
                        "agent_id": str(version.agent_id),
                        "rolled_back": version.version_number,
                        "restored": restored.version_number,
                    }
                )
        return actions

    async def create_experiment(self, data) -> OptimizationExperiment:
        agent = await self._get_agent(data.agent_id)
        control = await self._get_version(data.control_version_id)
        variant = await self._get_version(data.variant_version_id)
        if control.agent_id != agent.id or variant.agent_id != agent.id:
            raise ForbiddenError("Experiment versions must belong to the same agent")
        if data.control_weight + data.variant_weight != 100:
            raise ForbiddenError("Traffic weights must sum to 100")
        safety = {
            "control_immutable": True,
            "variant_immutable": True,
            "guardrails_preserved": True,
            "tenant_isolated": True,
        }
        if control.status in {"draft"} or variant.status in {"draft"}:
            raise ForbiddenError("Experiments require published or deployed versions")
        row = OptimizationExperiment(
            tenant_id=self._tenant_id,
            agent_id=agent.id,
            campaign_id=data.campaign_id,
            control_version_id=control.id,
            variant_version_id=variant.id,
            traffic_allocation={"control": data.control_weight, "variant": data.variant_weight},
            status="draft",
            safety_result=safety,
        )
        if data.campaign_id:
            await self._get_campaign(data.campaign_id)
        self._db.add(row)
        await self._db.flush()
        return row

    async def start_experiment(self, experiment_id: UUID) -> OptimizationExperiment:
        row = await self._get_experiment(experiment_id)
        if row.status == "running":
            return row
        if not (row.safety_result or {}).get("tenant_isolated"):
            raise ForbiddenError("Experiment failed safety validation")
        if row.campaign_id is None:
            raise ForbiddenError("A campaign is required to expose an experiment to traffic")
        campaign = await self._get_campaign(row.campaign_id)
        control = await self._get_version(row.control_version_id)
        variant = await self._get_version(row.variant_version_id)
        allocation = row.traffic_allocation or {}
        campaign.experiment_config = {
            "enabled": True,
            "experiment_id": str(row.id),
            "variants": [
                {"name": "control", "agent_version": control.version_number, "weight": int(allocation.get("control") or 50)},
                {"name": "variant", "agent_version": variant.version_number, "weight": int(allocation.get("variant") or 50)},
            ],
        }
        row.status = "running"
        row.start_at = datetime.now(UTC)
        await self._event("experiment.started", payload={"experiment_id": str(row.id)})
        await self._audit("experiment.started", "optimization_experiment", str(row.id), {"actor": "system"})
        await self._db.flush()
        return row

    async def stop_experiment(self, experiment_id: UUID) -> OptimizationExperiment:
        row = await self._get_experiment(experiment_id)
        if row.status in {"stopped", "completed"}:
            return row
        if row.campaign_id:
            campaign = await self._get_campaign(row.campaign_id)
            config = dict(campaign.experiment_config or {})
            config["enabled"] = False
            campaign.experiment_config = config
        row.status = "stopped"
        row.end_at = datetime.now(UTC)
        await self._db.flush()
        return row

    async def experiment_metrics(self, experiment_id: UUID) -> OptimizationExperiment:
        row = await self._get_experiment(experiment_id)
        if row.campaign_id is None:
            row.metrics = {"insufficient_data": True, "reason": "no_campaign"}
            return row
        calls = list(
            (
                await self._db.execute(
                    select(Call).where(
                        Call.tenant_id == self._tenant_id,
                        Call.campaign_id == row.campaign_id,
                        Call.experiment_variant.in_(("control", "variant")),
                    )
                )
            ).scalars().all()
        )
        metrics: dict[str, Any] = {}
        for name in ("control", "variant"):
            bucket = [call for call in calls if call.experiment_variant == name]
            qualities = []
            costs = []
            if bucket:
                qualities = list(
                    (
                        await self._db.execute(
                            select(CallQualityRecord).where(
                                CallQualityRecord.tenant_id == self._tenant_id,
                                CallQualityRecord.call_id.in_([call.id for call in bucket]),
                            )
                        )
                    ).scalars().all()
                )
                costs = list(
                    (
                        await self._db.execute(
                            select(CallCostRecord).where(
                                CallCostRecord.tenant_id == self._tenant_id,
                                CallCostRecord.call_id.in_([call.id for call in bucket]),
                            )
                        )
                    ).scalars().all()
                )
            metrics[name] = {
                "sample": len(bucket),
                "resolution_rate": (
                    sum(1 for call in bucket if call.status == "completed") / len(bucket) if bucket else None
                ),
                "quality": _avg([item.quality_score for item in qualities]),
                "sentiment": _avg([item.sentiment_score for item in qualities]),
                "accuracy": _avg([item.accuracy_score for item in qualities]),
                "avg_duration": _avg([call.duration_seconds for call in bucket]),
                "cost": _avg([item.estimated_cost for item in costs]),
            }
        row.sample_size = len(calls)
        row.metrics = metrics
        control_n = int((metrics.get("control") or {}).get("sample") or 0)
        variant_n = int((metrics.get("variant") or {}).get("sample") or 0)
        min_n = 20
        if control_n >= min_n and variant_n >= min_n:
            c_res = metrics["control"]["resolution_rate"] or 0
            v_res = metrics["variant"]["resolution_rate"] or 0
            if abs(v_res - c_res) >= 0.08:
                row.winner = "variant" if v_res > c_res else "control"
                row.confidence = round(min(0.8, 0.5 + abs(v_res - c_res)), 3)
                row.status = "completed"
                row.end_at = datetime.now(UTC)
                await self._event("experiment.completed", payload={"experiment_id": str(row.id), "winner": row.winner})
            else:
                row.winner = None
                row.confidence = None
        else:
            row.winner = None
            row.confidence = None
        await self._db.flush()
        return row

    async def _get_experiment(self, experiment_id: UUID) -> OptimizationExperiment:
        row = await self._db.get(OptimizationExperiment, experiment_id)
        if row is None or row.tenant_id != self._tenant_id:
            raise NotFoundError("OptimizationExperiment", str(experiment_id))
        return row

    async def list_experiments(self) -> list[OptimizationExperiment]:
        return list(
            (
                await self._db.execute(
                    select(OptimizationExperiment)
                    .where(OptimizationExperiment.tenant_id == self._tenant_id)
                    .order_by(OptimizationExperiment.created_at.desc())
                )
            ).scalars().all()
        )

    async def list_incidents(self, *, status: str | None = None) -> list[OperationalIncident]:
        query = select(OperationalIncident).where(OperationalIncident.tenant_id == self._tenant_id)
        if status:
            query = query.where(OperationalIncident.recovery_status == status)
        query = query.order_by(OperationalIncident.detected_at.desc())
        return list((await self._db.execute(query)).scalars().all())

    async def get_incident(self, incident_id: UUID) -> OperationalIncident:
        row = await self._db.get(OperationalIncident, incident_id)
        if row is None or row.tenant_id != self._tenant_id:
            raise NotFoundError("OperationalIncident", str(incident_id))
        return row

    async def resolve_incident(self, incident_id: UUID, note: str | None = None) -> OperationalIncident:
        row = await self.get_incident(incident_id)
        row.recovery_status = "resolved"
        row.resolved_at = datetime.now(UTC)
        evidence = dict(row.evidence or {})
        if note:
            evidence["resolution_note"] = note
        row.evidence = evidence
        await self._event("incident.recovered", payload={"incident_id": str(row.id)})
        await self._audit("incident.resolved", "operational_incident", str(row.id), {"note": note, "actor": "user"})
        await self._db.flush()
        return row

    async def cost_summary(self, *, agent_id: UUID | None = None, campaign_id: UUID | None = None) -> dict[str, Any]:
        query = select(CallCostRecord).where(CallCostRecord.tenant_id == self._tenant_id)
        if agent_id is not None:
            query = query.where(CallCostRecord.agent_id == agent_id)
        if campaign_id is not None:
            query = query.where(CallCostRecord.campaign_id == campaign_id)
        rows = list((await self._db.execute(query)).scalars().all())
        amounts = [row.estimated_cost for row in rows if row.estimated_cost is not None]
        resolved = [row for row in rows if row.successful_resolution and row.estimated_cost is not None]
        modes = {row.pricing_mode for row in rows}
        pricing_mode = "unavailable"
        if "configured" in modes:
            pricing_mode = "configured"
        elif "estimated" in modes:
            pricing_mode = "estimated"
        total = round(sum(amounts), 6) if amounts else None
        return {
            "pricing_mode": pricing_mode,
            "total_cost": total,
            "call_count": len(rows),
            "cost_per_call": round(total / len(amounts), 6) if amounts and total is not None else None,
            "cost_per_resolution": (
                round(sum(row.estimated_cost or 0 for row in resolved) / len(resolved), 6) if resolved else None
            ),
            "by_agent": _group_cost(rows, "agent_id"),
            "by_campaign": _group_cost(rows, "campaign_id"),
            "note": (
                "Costs use tenant-configured rates."
                if pricing_mode == "configured"
                else "Costs are list-price estimates or unavailable when usage was not stored."
                if pricing_mode == "estimated"
                else "No priced usage has been recorded."
            ),
        }

    async def campaign_intelligence(self, campaign_id: UUID) -> dict[str, Any]:
        campaign = await self._get_campaign(campaign_id)
        base = await self._reliability_service().campaign_performance(campaign_id)
        quality = await self.quality_summary(campaign_id=campaign_id)
        costs = await self.cost_summary(campaign_id=campaign_id)
        stats = await self.collect_stats(campaign_id=campaign_id)
        problems = detect_failure_patterns(stats)
        windows: dict[str, dict[str, int]] = {}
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
        for call in calls:
            hour = (call.started_at or call.created_at).hour if (call.started_at or call.created_at) else None
            if hour is None:
                continue
            bucket = windows.setdefault(str(hour), {"total": 0, "completed": 0, "failed": 0})
            bucket["total"] += 1
            if call.status == "completed":
                bucket["completed"] += 1
            if call.status == "failed":
                bucket["failed"] += 1
        best = None
        worst = None
        if windows:
            ranked = sorted(
                windows.items(),
                key=lambda item: (item[1]["completed"] / item[1]["total"]) if item[1]["total"] else 0,
                reverse=True,
            )
            best = {"hour": ranked[0][0], **ranked[0][1]}
            worst = {"hour": ranked[-1][0], **ranked[-1][1]}
        return {
            **base,
            "quality": quality,
            "cost": costs,
            "calling_windows": windows,
            "best_calling_window": best,
            "worst_calling_window": worst,
            "problems": problems,
            "optimization_policy": campaign.optimization_policy,
        }

    async def agent_performance_detail(self, agent_id: UUID) -> dict[str, Any]:
        await self._get_agent(agent_id)
        score = await self._reliability_service().score_agent(agent_id)
        quality = await self.quality_summary(agent_id=agent_id)
        costs = await self.cost_summary(agent_id=agent_id)
        versions = await self._reliability_service().list_agent_versions(agent_id)
        history = list(
            (
                await self._db.execute(
                    select(OptimizationRecommendation)
                    .where(
                        OptimizationRecommendation.tenant_id == self._tenant_id,
                        OptimizationRecommendation.agent_id == agent_id,
                    )
                    .order_by(OptimizationRecommendation.created_at.desc())
                    .limit(20)
                )
            ).scalars().all()
        )
        version_rows = []
        for version in versions:
            version_rows.append(
                {
                    "id": str(version.id),
                    "version_number": version.version_number,
                    "status": version.status,
                    "metrics": await self.version_metrics(agent_id, version.id),
                }
            )
        return {
            **score,
            "quality": quality,
            "cost": costs,
            "versions": version_rows,
            "optimization_history": [
                {
                    "id": str(row.id),
                    "category": row.category,
                    "status": row.status,
                    "safety_class": row.safety_class,
                    "recommendation": row.recommendation,
                }
                for row in history
            ],
        }

    async def intelligence_overview(self) -> dict[str, Any]:
        agents = list(
            (await self._db.execute(select(Agent).where(Agent.tenant_id == self._tenant_id))).scalars().all()
        )
        campaigns = list(
            (await self._db.execute(select(Campaign).where(Campaign.tenant_id == self._tenant_id))).scalars().all()
        )
        calls = list(
            (
                await self._db.execute(
                    select(Call).where(Call.tenant_id == self._tenant_id, Call.is_practice.is_(False))
                )
            ).scalars().all()
        )
        quality = await self.quality_summary()
        incidents = await self.list_incidents(status="open")
        recs = await self._reliability_service().list_recommendations()
        experiments = await self.list_experiments()
        costs = await self.cost_summary()
        gaps = await self._reliability_service().list_knowledge_gaps(limit=50)
        return {
            "workforce": {
                "active_agents": sum(1 for agent in agents if agent.is_active),
                "agents": len(agents),
                "active_campaigns": sum(1 for campaign in campaigns if campaign.status in {"running", "active"}),
                "campaigns": len(campaigns),
                "active_calls": sum(1 for call in calls if call.status == "in_progress"),
                "completed_calls": sum(1 for call in calls if call.status == "completed"),
            },
            "quality": quality,
            "problems": {
                "active_incidents": len(incidents),
                "knowledge_gaps": len(gaps),
                "tool_failures": sum(
                    1 for incident in incidents if incident.component in {"tools", "tool"}
                ),
            },
            "optimization": {
                "recommendations": len(recs),
                "applied": sum(1 for row in recs if row.status == "applied"),
                "experiments": len(experiments),
                "rollbacks": sum(1 for row in recs if row.status == "rolled_back"),
            },
            "cost": costs,
        }


def _avg(values: list[float | None]) -> float | None:
    present = [float(value) for value in values if value is not None]
    if not present:
        return None
    return round(sum(present) / len(present), 4)


def _group_cost(rows: list[CallCostRecord], field: str) -> list[dict[str, Any]]:
    grouped: dict[str, list[float]] = {}
    for row in rows:
        key = getattr(row, field)
        if key is None or row.estimated_cost is None:
            continue
        grouped.setdefault(str(key), []).append(row.estimated_cost)
    return [
        {"id": key, "total": round(sum(values), 6), "count": len(values)}
        for key, values in grouped.items()
    ]
