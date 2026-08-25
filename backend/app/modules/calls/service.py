"""Call orchestration service layer."""

from uuid import UUID

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config.settings import settings
from app.core.exceptions.handlers import NotFoundError
from app.models import Call
from app.modules.calls.schemas import (
    CallEventResponse,
    CallListFilters,
    CallResponse,
    CallTranscriptResponse,
    OutboundCallRequest,
    TranscriptSegmentResponse,
)
from app.modules.telephony.exceptions import TelephonyNotConfiguredError
from app.modules.telephony.service import TelephonyService
from app.repositories.agent import AgentRepository
from app.repositories.call import CallRepository
from app.repositories.call_event import CallEventRepository
from app.repositories.transcript import TranscriptRepository
from app.utils.pagination import build_paginated_response


class CallService:
    """Manages call lifecycle records — telephony initiation is external."""

    def __init__(self, db: AsyncSession, tenant_id: UUID) -> None:
        self._db = db
        self._tenant_id = tenant_id
        self._repo = CallRepository(db, tenant_id)
        self._agent_repo = AgentRepository(db, tenant_id)

    def _to_response(self, call: Call) -> CallResponse:
        return CallResponse.model_validate(call)

    async def list_calls(self, filters: CallListFilters) -> dict:
        calls, total = await self._repo.list_filtered(filters)
        items = [self._to_response(c) for c in calls]
        return build_paginated_response(items, total, filters.page, filters.page_size)

    async def initiate_outbound(self, data: OutboundCallRequest) -> CallResponse:
        agent = await self._agent_repo.get_by_id(data.agent_id)
        if agent is None:
            raise NotFoundError("Agent", str(data.agent_id))

        telephony = TelephonyService(self._db, self._tenant_id)
        try:
            call = await telephony.initiate_outbound(
                tenant_id=self._tenant_id,
                agent_id=data.agent_id,
                destination_number=data.phone_number,
                metadata=data.metadata,
            )
        except TelephonyNotConfiguredError as exc:
            call = Call(
                tenant_id=self._tenant_id,
                agent_id=data.agent_id,
                direction="outbound",
                status="failed",
                phone_number=data.phone_number,
                failure_reason=exc.message,
                campaign_id=data.campaign_id,
                contact_id=data.contact_id,
                call_metadata={"configuration_required": True, **(data.metadata or {})},
            )
            created = await self._repo.create(call)
            try:
                from app.core.observability.metrics import increment

                await increment("calls_failed")
            except Exception:
                pass
            return self._to_response(created)

        if data.campaign_id or data.contact_id:
            call.campaign_id = data.campaign_id
            call.contact_id = data.contact_id
            await self._db.flush()
            await self._db.refresh(call)
        try:
            from app.core.observability.metrics import increment

            await increment("calls_started")
        except Exception:
            pass
        return self._to_response(call)

    async def get_call(self, call_id: UUID) -> CallResponse:
        call = await self._repo.get_by_id(call_id)
        if call is None:
            raise NotFoundError("Call", str(call_id))
        return self._to_response(call)

    async def get_transcript(self, call_id: UUID) -> CallTranscriptResponse:
        call = await self._repo.get_by_id(call_id)
        if call is None:
            raise NotFoundError("Call", str(call_id))

        transcript_repo = TranscriptRepository(self._db, self._tenant_id)
        segments = await transcript_repo.list_by_call(call_id)
        segment_responses = [
            TranscriptSegmentResponse(
                sequence=s.sequence,
                speaker=s.speaker,
                role=s.role,
                text=s.text,
                is_final=s.is_final,
                created_at=s.created_at,
            )
            for s in segments
        ]
        transcript_text = call.transcript or ""
        if not transcript_text and segment_responses:
            transcript_text = "\n".join(f"{s.speaker}: {s.text}" for s in segment_responses)

        return CallTranscriptResponse(
            call_id=call.id,
            transcript=transcript_text,
            segments=segment_responses or None,
        )

    async def get_events(self, call_id: UUID) -> list[CallEventResponse]:
        call = await self._repo.get_by_id(call_id)
        if call is None:
            raise NotFoundError("Call", str(call_id))
        event_repo = CallEventRepository(self._db, self._tenant_id)
        events = await event_repo.list_by_call(call_id)
        return [
            CallEventResponse(
                id=e.id,
                event_type=e.event_type,
                payload=e.payload,
                created_at=e.created_at,
            )
            for e in events
        ]

    async def get_recording(self, call_id: UUID) -> dict:
        call = await self._repo.get_by_id(call_id)
        if call is None:
            raise NotFoundError("Call", str(call_id))

        if call.recording_status == "started":
            return {
                "recording_sid": call.recording_sid,
                "recording_status": call.recording_status,
                "message": "Recording in progress.",
            }

        if call.recording_url and settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN:
            return {
                "recording_sid": call.recording_sid,
                "recording_status": call.recording_status or "completed",
                "recording_duration_seconds": call.recording_duration_seconds,
                "proxy_url": f"/api/v1/calls/{call_id}/recording/download",
                "message": "Use the authenticated download endpoint — provider URLs require credentials.",
            }

        if call.recording_sid:
            return {
                "recording_sid": call.recording_sid,
                "recording_status": call.recording_status,
                "message": "Recording metadata stored. URL may require provider authentication.",
            }

        recording_disabled = not settings.TELEPHONY_RECORDING_ENABLED
        return {
            "message": "No recording available."
            + (" Recording is disabled." if recording_disabled else " Recording is processing."),
            "recording_status": call.recording_status,
        }

    async def download_recording(self, call_id: UUID) -> tuple[bytes, str, str]:
        """Fetch recording bytes via Twilio credentials (never expose token to client)."""
        call = await self._repo.get_by_id(call_id)
        if call is None:
            raise NotFoundError("Call", str(call_id))
        if not call.recording_url:
            raise NotFoundError("Recording", str(call_id))
        if not settings.TWILIO_ACCOUNT_SID or not settings.TWILIO_AUTH_TOKEN:
            raise NotFoundError("Recording", "Twilio credentials not configured")

        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.get(
                call.recording_url,
                auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN),
                follow_redirects=True,
            )
            response.raise_for_status()

        content_type = response.headers.get("content-type", "audio/mpeg")
        filename = f"{call.recording_sid or call_id}.mp3"
        return response.content, content_type, filename
