"""Internal call APIs for ai-services (transcript, events, lifecycle)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.api.deps import DbSession
from app.core.exceptions.handlers import NotFoundError
from app.core.security.internal_auth import assert_internal_tenant, verify_internal_token
from app.models import Call
from app.modules.calls.events import emit_call_event
from app.modules.calls.state_machine import TERMINAL_STATUSES, apply_transition
from app.repositories.telephony_call import TelephonyCallRepository
from app.repositories.transcript import TranscriptRepository

router = APIRouter()


class TranscriptSegmentRequest(BaseModel):
    tenant_id: UUID
    speaker: str = Field(min_length=1, max_length=50)
    role: str = Field(min_length=1, max_length=50)
    text: str = Field(min_length=1)
    sequence: int | None = None
    is_final: bool = True
    dedup_key: str | None = None


class CallEventRequest(BaseModel):
    tenant_id: UUID
    event_type: str = Field(min_length=1, max_length=100)
    payload: dict[str, Any] | None = None
    dedup_key: str | None = None


class CallFinalizeRequest(BaseModel):
    tenant_id: UUID
    conversation_id: str | None = None
    status: str | None = None
    failure_reason: str | None = None


class ConversationLinkRequest(BaseModel):
    tenant_id: UUID
    conversation_id: str


class VoiceSessionUpsertRequest(BaseModel):
    tenant_id: UUID
    session_key: str | None = None
    conversation_id: str | None = None
    conversation_state: str | None = None
    provider: str | None = None
    provider_stream_sid: str | None = None
    turn_index: int | None = None
    interruption_count: int | None = None
    error_state: str | None = None
    voice_config: dict[str, Any] | None = None
    last_event_id: str | None = None
    provider_state: dict[str, Any] | None = None
    retry_state: dict[str, Any] | None = None
    recovery_status: str | None = None
    facts: dict[str, Any] | None = None
    active_providers: dict[str, Any] | None = None
    ended: bool = False


async def _get_call_for_tenant(db: DbSession, call_id: UUID, tenant_id: UUID) -> Call:
    repo = TelephonyCallRepository(db)
    call = await repo.get_by_id(call_id)
    if call is None or call.tenant_id != tenant_id:
        raise NotFoundError("Call", str(call_id))
    return call


@router.post(
    "/calls/{call_id}/transcript",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_internal_token)],
)
async def internal_append_transcript(
    call_id: UUID,
    body: TranscriptSegmentRequest,
    db: DbSession,
) -> None:
    call = await _get_call_for_tenant(db, call_id, body.tenant_id)
    repo = TranscriptRepository(db, body.tenant_id)

    sequence = body.sequence
    if sequence is None:
        sequence = await repo.next_sequence(call_id)

    await repo.upsert_final_segment(
        call_id=call_id,
        sequence=sequence,
        speaker=body.speaker,
        role=body.role,
        text=body.text,
        is_final=body.is_final,
    )

    if body.is_final:
        segments = await repo.list_by_call(call_id)
        call.transcript = "\n".join(
            f"{s.speaker}: {s.text}" for s in segments if s.is_final
        )
        await db.flush()

        await emit_call_event(
            db,
            tenant_id=body.tenant_id,
            call_id=call_id,
            event_type="call.transcript.final",
            payload={
                "sequence": sequence,
                "speaker": body.speaker,
                "role": body.role,
                "text": body.text,
            },
            dedup_key=body.dedup_key,
        )
    else:
        await emit_call_event(
            db,
            tenant_id=body.tenant_id,
            call_id=call_id,
            event_type="call.transcript.partial",
            payload={
                "sequence": sequence,
                "speaker": body.speaker,
                "role": body.role,
                "text": body.text,
            },
            dedup_key=body.dedup_key,
            broadcast=True,
        )


@router.post(
    "/calls/{call_id}/events",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_internal_token)],
)
async def internal_emit_call_event(
    call_id: UUID,
    body: CallEventRequest,
    db: DbSession,
) -> None:
    await _get_call_for_tenant(db, call_id, body.tenant_id)
    await emit_call_event(
        db,
        tenant_id=body.tenant_id,
        call_id=call_id,
        event_type=body.event_type,
        payload=body.payload,
        dedup_key=body.dedup_key,
    )


@router.post(
    "/calls/{call_id}/conversation",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_internal_token)],
)
async def internal_link_conversation(
    call_id: UUID,
    body: ConversationLinkRequest,
    db: DbSession,
) -> None:
    call = await _get_call_for_tenant(db, call_id, body.tenant_id)
    call.conversation_id = body.conversation_id
    await db.flush()


@router.post(
    "/calls/{call_id}/finalize",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_internal_token)],
)
async def internal_finalize_call(
    call_id: UUID,
    body: CallFinalizeRequest,
    db: DbSession,
) -> None:
    call = await _get_call_for_tenant(db, call_id, body.tenant_id)
    now = datetime.now(UTC)
    was_terminal = call.status in TERMINAL_STATUSES

    if body.conversation_id:
        call.conversation_id = body.conversation_id

    if body.status:
        call.status = apply_transition(call.status, body.status)

    if body.failure_reason:
        call.failure_reason = body.failure_reason

    if call.status in TERMINAL_STATUSES and call.ended_at is None:
        call.ended_at = now
        if call.started_at:
            call.duration_seconds = max(0, int((now - call.started_at).total_seconds()))
        call.conversation_state = call.status
        if not was_terminal:
            try:
                from app.core.observability.metrics import increment, observe_ms

                if call.status == "completed":
                    await increment("calls_completed")
                elif call.status == "no_answer":
                    await increment("no_answer_calls")
                elif call.status == "voicemail":
                    await increment("voicemail_calls")
                else:
                    await increment("calls_failed")
                if call.campaign_id:
                    await increment(
                        "campaign_calls_completed" if call.status == "completed" else "campaign_calls_failed"
                    )
                if call.duration_seconds:
                    await observe_ms(
                        "call_duration_ms_sum",
                        "call_duration_count",
                        int(call.duration_seconds) * 1000,
                    )
            except Exception:
                pass

    if call.status == "completed" and not call.is_practice and not call.resolution_outcome:
        call.resolution_outcome = "unresolved"
    if call.status == "failed" and not call.resolution_outcome:
        call.resolution_outcome = "technical_failure"

    if call.campaign_id and call.status in TERMINAL_STATUSES and not was_terminal:
        from app.models import Campaign, CampaignContact
        from app.modules.campaigns.dispositions import map_disposition
        from app.modules.campaigns.events import emit_campaign_event
        from app.modules.campaigns.queue import apply_contact_result, clear_inflight
        from app.modules.campaigns.statistics import record_call_finished

        campaign = await db.get(Campaign, call.campaign_id)
        if campaign is not None:
            disposition = map_disposition(
                call_status=call.status,
                failure_reason=call.failure_reason,
                resolution_outcome=call.resolution_outcome,
                intelligence_outcome=None,
                configured=campaign.disposition_config,
            )
            if not call.disposition:
                call.disposition = disposition
            answered = call.status == "completed" and call.duration_seconds not in (None, 0)
            await record_call_finished(
                db,
                tenant_id=body.tenant_id,
                campaign_id=campaign.id,
                status=call.status,
                disposition=call.disposition,
                duration_seconds=call.duration_seconds,
                answered=answered or call.status == "completed",
            )
            if call.contact_id:
                contact = await db.get(CampaignContact, call.contact_id)
                if contact is not None:
                    await apply_contact_result(
                        db,
                        contact=contact,
                        campaign=campaign,
                        call=call,
                        disposition=call.disposition or disposition,
                    )
            else:
                await clear_inflight(campaign.id, call.id)
            event_name = (
                "campaign.call.completed" if call.status == "completed" else "campaign.call.failed"
            )
            await emit_campaign_event(
                db,
                tenant_id=body.tenant_id,
                campaign_id=campaign.id,
                event_type=event_name,
                payload={
                    "call_id": str(call.id),
                    "status": call.status,
                    "disposition": call.disposition,
                    "resolution_outcome": call.resolution_outcome,
                },
                dedup_key=f"{event_name}:{call.id}",
            )

    await db.flush()

    await emit_call_event(
        db,
        tenant_id=body.tenant_id,
        call_id=call_id,
        event_type=f"call.{call.status}",
        payload={
            "status": call.status,
            "duration_seconds": call.duration_seconds,
            "failure_reason": call.failure_reason,
            "resolution_outcome": call.resolution_outcome,
            "campaign_id": str(call.campaign_id) if call.campaign_id else None,
        },
    )
    if call.campaign_id and call.status in TERMINAL_STATUSES:
        resolved_event = (
            "campaign.call.resolved"
            if call.resolution_outcome == "autonomously_resolved"
            else "campaign.call.failed"
        )
        await emit_call_event(
            db,
            tenant_id=body.tenant_id,
            call_id=call_id,
            event_type=resolved_event,
            payload={
                "campaign_id": str(call.campaign_id),
                "resolution_outcome": call.resolution_outcome,
                "status": call.status,
            },
        )
    if call.disposition:
        await emit_call_event(
            db,
            tenant_id=body.tenant_id,
            call_id=call_id,
            event_type="call.dispositioned",
            payload={"disposition": call.disposition, "status": call.status},
            dedup_key=f"disposition:{call.id}:{call.disposition}",
        )

    await db.commit()

    if call.status in TERMINAL_STATUSES:
        from app.modules.intelligence.processor import _process_call_intelligence
        from app.repositories.intelligence import IntelligenceRepository

        existing = await IntelligenceRepository(db, body.tenant_id).get_by_call_id(call_id)
        if existing is None or existing.processing_status not in ("completed", "processing"):
            await _process_call_intelligence(call_id, body.tenant_id)


@router.post(
    "/calls/{call_id}/voice-session",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_internal_token)],
)
async def internal_upsert_voice_session(
    call_id: UUID,
    body: VoiceSessionUpsertRequest,
    db: DbSession,
) -> None:
    from datetime import UTC, datetime

    from sqlalchemy import select

    from app.models import VoiceSession

    call = await _get_call_for_tenant(db, call_id, body.tenant_id)
    result = await db.execute(
        select(VoiceSession).where(
            VoiceSession.tenant_id == body.tenant_id,
            VoiceSession.call_id == call_id,
        )
    )
    session = result.scalar_one_or_none()
    now = datetime.now(UTC)
    if session is None:
        session = VoiceSession(
            tenant_id=body.tenant_id,
            call_id=call_id,
            agent_id=call.agent_id,
            campaign_id=call.campaign_id,
            contact_id=call.contact_id,
            conversation_id=body.conversation_id or call.conversation_id,
            provider=body.provider or call.provider,
            provider_stream_sid=body.provider_stream_sid,
            session_key=body.session_key,
            conversation_state=body.conversation_state or "connected",
            turn_index=body.turn_index or 0,
            interruption_count=body.interruption_count or 0,
            error_state=body.error_state,
            voice_config=body.voice_config,
            last_event_id=body.last_event_id,
            provider_state=body.provider_state,
            retry_state=body.retry_state,
            recovery_status=body.recovery_status,
            facts=body.facts,
            active_providers=body.active_providers,
            checkpoint_at=now,
        )
        db.add(session)
        await emit_call_event(
            db,
            tenant_id=body.tenant_id,
            call_id=call_id,
            event_type="call.session.created",
            payload={"conversation_id": session.conversation_id, "state": session.conversation_state},
            dedup_key=f"session.created:{call_id}",
        )
    else:
        if body.conversation_id:
            session.conversation_id = body.conversation_id
        if body.conversation_state:
            session.conversation_state = body.conversation_state
        if body.provider:
            session.provider = body.provider
        if body.provider_stream_sid:
            session.provider_stream_sid = body.provider_stream_sid
        if body.session_key:
            session.session_key = body.session_key
        if body.turn_index is not None:
            session.turn_index = body.turn_index
        if body.interruption_count is not None:
            session.interruption_count = body.interruption_count
        if body.error_state is not None:
            session.error_state = body.error_state
        if body.voice_config is not None:
            session.voice_config = body.voice_config
        if body.last_event_id is not None:
            session.last_event_id = body.last_event_id
        if body.provider_state is not None:
            session.provider_state = body.provider_state
        if body.retry_state is not None:
            session.retry_state = body.retry_state
        if body.recovery_status is not None:
            session.recovery_status = body.recovery_status
        if body.facts is not None:
            session.facts = body.facts
        if body.active_providers is not None:
            session.active_providers = body.active_providers
        session.checkpoint_at = now
        session.updated_at = now
        if body.ended:
            session.ended_at = session.ended_at or now

    if body.conversation_state:
        call.conversation_state = body.conversation_state
    if body.conversation_id:
        call.conversation_id = body.conversation_id
    await db.flush()
    await db.commit()


@router.get(
    "/calls/{call_id}/voice-session",
    dependencies=[Depends(verify_internal_token)],
)
async def internal_get_voice_session(
    call_id: UUID,
    tenant_id: UUID,
    db: DbSession,
) -> dict:
    from sqlalchemy import select

    from app.models import VoiceSession

    await _get_call_for_tenant(db, call_id, tenant_id)
    result = await db.execute(
        select(VoiceSession).where(
            VoiceSession.tenant_id == tenant_id,
            VoiceSession.call_id == call_id,
        )
    )
    session = result.scalar_one_or_none()
    if session is None:
        return {"found": False}
    return {
        "found": True,
        "conversation_id": session.conversation_id,
        "conversation_state": session.conversation_state,
        "turn_index": session.turn_index,
        "interruption_count": session.interruption_count,
        "last_event_id": session.last_event_id,
        "provider_state": session.provider_state,
        "retry_state": session.retry_state,
        "recovery_status": session.recovery_status,
        "facts": session.facts,
        "active_providers": session.active_providers,
        "checkpoint_at": session.checkpoint_at.isoformat() if session.checkpoint_at else None,
        "error_state": session.error_state,
        "voice_config": session.voice_config,
    }

