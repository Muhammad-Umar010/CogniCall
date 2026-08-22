"""Async post-call intelligence processing."""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select

from app.clients.ai_services import AIServicesClient, AIServicesConfigurationError
from app.core.database.session import async_session_factory
from app.models import (
    Agent,
    Call,
    CallActionItem,
    CallEvent,
    CallIntelligence,
    CallQualityEvaluation,
    CallTopic,
)
from app.modules.calls.events import emit_call_event
from app.modules.calls.state_machine import TERMINAL_STATUSES
from app.repositories.call_event import CallEventRepository
from app.modules.intelligence.transcript_recovery import (
    TranscriptRecoveryError,
    TranscriptRecoveryService,
)
from app.repositories.intelligence import IntelligenceRepository
from app.repositories.transcript import TranscriptRepository

logger = logging.getLogger(__name__)

PROCESSING_VERSION = "1.0.0"
_active_tasks: set[asyncio.Task] = set()


def schedule_intelligence_processing(call_id: UUID, tenant_id: UUID, *, force: bool = False) -> None:
    """Enqueue async intelligence processing (non-blocking)."""
    task = asyncio.create_task(_process_call_intelligence(call_id, tenant_id, force=force))
    _active_tasks.add(task)
    task.add_done_callback(_active_tasks.discard)


async def _process_call_intelligence(call_id: UUID, tenant_id: UUID, *, force: bool = False) -> None:
    async with async_session_factory() as db:
        try:
            processor = IntelligenceProcessor(db)
            await processor.process(call_id, tenant_id, force=force)
            await db.commit()
            from app.modules.crm.sync import schedule_crm_sync

            try:
                schedule_crm_sync(call_id, tenant_id)
            except Exception:
                logger.exception("Failed to schedule CRM sync call_id=%s", call_id)
        except Exception:
            await db.rollback()
            logger.exception("Intelligence processing failed call_id=%s", call_id)
        try:
            from app.modules.autonomy.service import AutonomyService

            await AutonomyService(db, tenant_id).analyze_completed_call(call_id)
            await db.commit()
        except Exception:
            await db.rollback()
            logger.exception("Phase 17 quality analysis failed call_id=%s", call_id)


class IntelligenceProcessor:
    def __init__(self, db) -> None:
        self._db = db
        self._ai = AIServicesClient()

    async def process(self, call_id: UUID, tenant_id: UUID, *, force: bool = False) -> None:
        call = await self._db.get(Call, call_id)
        if call is None or call.tenant_id != tenant_id:
            return
        if call.status not in TERMINAL_STATUSES:
            return

        repo = IntelligenceRepository(self._db, tenant_id)
        record = await repo.get_or_create_pending(call_id=call_id, agent_id=call.agent_id)
        record = await repo.get_by_call_id(call_id)
        if record is None:
            return

        if record.processing_status == "completed" and not force:
            return
        if record.processing_status == "processing" and not force:
            return

        record.processing_status = "processing"
        record.processing_error = None
        await self._db.flush()
        await emit_call_event(
            self._db,
            tenant_id=tenant_id,
            call_id=call_id,
            event_type="call.intelligence.processing",
            payload={"processing_status": "processing"},
            dedup_key=f"intel-processing:{call_id}" if not force else None,
        )

        transcript_repo = TranscriptRepository(self._db, tenant_id)
        segments = await transcript_repo.list_by_call(call_id)
        transcript_text = call.transcript or ""
        if not transcript_text and segments:
            transcript_text = "\n".join(f"{s.speaker}: {s.text}" for s in segments)

        if not transcript_text.strip() and call.recording_url:
            recovery = TranscriptRecoveryService(self._db, tenant_id, ai_client=self._ai)
            try:
                transcript_text = await recovery.recover_from_recording(call)
                segments = await transcript_repo.list_by_call(call_id)
            except AIServicesConfigurationError as exc:
                record.processing_status = "failed"
                record.processing_error = exc.message
                await self._db.flush()
                await emit_call_event(
                    self._db,
                    tenant_id=tenant_id,
                    call_id=call_id,
                    event_type="call.intelligence.failed",
                    payload={"reason": "configuration_required", "message": exc.message},
                )
                return
            except TranscriptRecoveryError as exc:
                record.processing_status = "skipped"
                record.processing_error = exc.message
                await self._db.flush()
                await emit_call_event(
                    self._db,
                    tenant_id=tenant_id,
                    call_id=call_id,
                    event_type="call.intelligence.failed",
                    payload={"reason": exc.reason, "processing_status": "skipped"},
                )
                return

        if not transcript_text.strip():
            record.processing_status = "skipped"
            record.processing_error = "No transcript available for analysis"
            await self._db.flush()
            await emit_call_event(
                self._db,
                tenant_id=tenant_id,
                call_id=call_id,
                event_type="call.intelligence.failed",
                payload={"reason": "no_transcript", "processing_status": "skipped"},
            )
            return

        event_repo = CallEventRepository(self._db, tenant_id)
        events = await event_repo.list_by_call(call_id)
        agent = await self._db.get(Agent, call.agent_id)

        factual_handoff = call.status in ("handoff_pending", "handoff_active", "completed") and (
            call.status.startswith("handoff") or any(
                e.event_type.startswith("call.handoff") for e in events
            )
        )
        handoff_status = call.status if call.status.startswith("handoff") else None

        measured = self._compute_measured_metrics(call, segments, events)
        rag_analysis = self._compute_rag_analysis(events)

        try:
            response = await self._ai.analyze_call_intelligence(
                call_id=str(call_id),
                tenant_id=str(tenant_id),
                agent_id=str(call.agent_id),
                agent_name=agent.name if agent else None,
                system_prompt=agent.system_prompt if agent else None,
                call_status=call.status,
                call_direction=call.direction,
                duration_seconds=call.duration_seconds,
                transcript=transcript_text,
                transcript_segments=[
                    {"speaker": s.speaker, "role": s.role, "text": s.text, "sequence": s.sequence}
                    for s in segments
                ],
                call_events=[
                    {"event_type": e.event_type, "payload": e.payload or {}} for e in events
                ],
                factual_handoff_status=handoff_status,
                factual_handoff_occurred=factual_handoff,
            )
        except AIServicesConfigurationError as exc:
            record.processing_status = "failed"
            record.processing_error = exc.message
            await self._db.flush()
            await emit_call_event(
                self._db,
                tenant_id=tenant_id,
                call_id=call_id,
                event_type="call.intelligence.failed",
                payload={"reason": "configuration_required", "message": exc.message},
            )
            return
        except Exception as exc:
            record.processing_status = "failed"
            record.processing_error = str(exc)
            await self._db.flush()
            await emit_call_event(
                self._db,
                tenant_id=tenant_id,
                call_id=call_id,
                event_type="call.intelligence.failed",
                payload={"reason": "error", "message": str(exc)},
            )
            return

        if response.get("status") == "configuration_required":
            record.processing_status = "failed"
            record.processing_error = "LLM provider not configured"
            await self._db.flush()
            await emit_call_event(
                self._db,
                tenant_id=tenant_id,
                call_id=call_id,
                event_type="call.intelligence.failed",
                payload={"reason": "configuration_required"},
            )
            return

        if response.get("status") != "completed" or not response.get("result"):
            record.processing_status = "failed"
            record.processing_error = response.get("error") or "Analysis failed"
            await self._db.flush()
            await emit_call_event(
                self._db,
                tenant_id=tenant_id,
                call_id=call_id,
                event_type="call.intelligence.failed",
                payload={"reason": record.processing_error},
            )
            return

        result = response["result"]
        now = datetime.now(UTC)

        record.summary = result.get("summary")
        record.short_summary = result.get("short_summary")
        record.outcome = result.get("outcome")
        record.outcome_confidence = result.get("outcome_confidence")
        record.outcome_reason = result.get("outcome_reason")
        record.primary_intent = result.get("primary_intent")
        record.intent_confidence = result.get("intent_confidence")
        record.secondary_intents = result.get("secondary_intents")
        record.overall_sentiment = result.get("overall_sentiment")
        record.sentiment_score = result.get("sentiment_score")
        record.sentiment_confidence = result.get("sentiment_confidence")
        record.sentiment_reason = result.get("sentiment_reason")
        record.model_provider = response.get("model_provider")
        record.model_name = response.get("model_name")
        record.prompt_version = response.get("prompt_version")
        record.processing_version = response.get("processing_version") or PROCESSING_VERSION
        record.generated_at = now
        record.processing_status = "completed"
        record.processing_error = None

        if call.campaign_id:
            from app.models import Campaign
            from app.modules.campaigns.dispositions import map_disposition

            campaign = await self._db.get(Campaign, call.campaign_id)
            if campaign is not None:
                call.disposition = map_disposition(
                    call_status=call.status,
                    failure_reason=call.failure_reason,
                    resolution_outcome=call.resolution_outcome,
                    intelligence_outcome=record.outcome,
                    configured=campaign.disposition_config,
                )

        perf_eval = result.get("agent_performance_eval") or {}
        record.agent_performance = {
            **measured,
            "evaluated": perf_eval,
            "resolution_achieved": perf_eval.get("resolution_achieved"),
        }
        record.rag_analysis = rag_analysis

        handoff_inf = result.get("handoff_inference") or {}
        record.handoff_analysis = {
            "requested_human": handoff_inf.get("requested_human"),
            "handoff_occurred": factual_handoff,
            "factual_handoff_status": handoff_status,
            "escalation_indicators": handoff_inf.get("escalation_indicators") or [],
            "source": "both" if handoff_inf else "event",
        }

        topics = [
            CallTopic(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                call_id=call_id,
                intelligence_id=record.id,
                name=t["name"],
                confidence=t.get("confidence"),
                reference_text=t.get("reference_text"),
            )
            for t in result.get("topics") or []
        ]
        await repo.replace_topics(record, topics)

        action_items = [
            CallActionItem(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                call_id=call_id,
                intelligence_id=record.id,
                description=a["description"],
                priority=a.get("priority"),
                responsible_party=a.get("responsible_party"),
                status="open",
            )
            for a in result.get("action_items") or []
        ]
        await repo.replace_action_items(record, action_items)

        quality = None
        if result.get("quality_score") is not None or result.get("quality_dimensions"):
            quality = CallQualityEvaluation(
                id=uuid.uuid4(),
                tenant_id=tenant_id,
                call_id=call_id,
                intelligence_id=record.id,
                quality_score=result.get("quality_score"),
                dimensions={"items": result.get("quality_dimensions") or []},
                model_provider=record.model_provider,
                model_name=record.model_name,
                prompt_version=record.prompt_version,
                generated_at=now,
            )
        await repo.set_quality_evaluation(record, quality)
        await self._db.flush()

        await emit_call_event(
            self._db,
            tenant_id=tenant_id,
            call_id=call_id,
            event_type="call.intelligence.completed",
            payload={
                "processing_status": "completed",
                "outcome": record.outcome,
                "primary_intent": record.primary_intent,
                "overall_sentiment": record.overall_sentiment,
            },
            dedup_key=f"intel-complete:{call_id}:{record.processing_version}" if not force else None,
        )

    def _compute_measured_metrics(self, call: Call, segments, events) -> dict:
        customer_turns = sum(1 for s in segments if s.role == "user" or s.speaker == "caller")
        agent_turns = sum(1 for s in segments if s.role == "assistant" or s.speaker == "assistant")
        tool_usage = sum(1 for e in events if e.event_type == "call.tool.started")
        knowledge = sum(
            1
            for e in events
            if e.event_type == "call.tool.started"
            and (e.payload or {}).get("name") == "knowledge_search"
        )
        return {
            "duration_seconds": call.duration_seconds,
            "customer_turn_count": customer_turns,
            "agent_turn_count": agent_turns,
            "tool_usage_count": tool_usage,
            "knowledge_search_count": knowledge,
            "escalation_occurred": call.status.startswith("handoff"),
            "source": "measured",
        }

    def _compute_rag_analysis(self, events) -> dict:
        tool_starts = [
            e for e in events if e.event_type == "call.tool.started"
        ]
        knowledge = [e for e in tool_starts if (e.payload or {}).get("name") == "knowledge_search"]
        failures = [
            e
            for e in events
            if e.event_type == "call.tool.completed" and (e.payload or {}).get("error")
        ]
        return {
            "knowledge_search_used": len(knowledge) > 0,
            "knowledge_search_count": len(knowledge),
            "tool_usage_count": len(tool_starts),
            "tool_failure_count": len(failures),
        }
