"""Telephony orchestration — inbound/outbound call routing and lifecycle."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config.settings import settings
from app.core.exceptions.handlers import ForbiddenError, NotFoundError
from app.models import Call
from app.modules.calls.events import emit_call_event
from app.modules.calls.state_machine import TERMINAL_STATUSES, apply_transition
from app.modules.telephony.exceptions import (
    TelephonyNotConfiguredError,
    TelephonyWebhookError,
)
from app.modules.telephony.factory import get_telephony_provider
from app.modules.telephony.protocol import InboundCallContext, OutboundCallContext
from app.modules.telephony.tokens import create_media_token
from app.modules.telephony.webhook_dedup import WebhookDedupStore
from app.repositories.agent import AgentRepository
from app.repositories.call import CallRepository
from app.repositories.telephony_call import TelephonyCallRepository

logger = logging.getLogger(__name__)


class TelephonyService:
    def __init__(self, db: AsyncSession, tenant_id: UUID | None = None) -> None:
        self._db = db
        self._tenant_id = tenant_id
        self._telephony = get_telephony_provider()
        self._telephony_repo = TelephonyCallRepository(db)
        self._dedup = WebhookDedupStore()

    def _webhook_url(self, path: str) -> str:
        base = settings.TELEPHONY_WEBHOOK_BASE_URL.rstrip("/")
        return f"{base}/api/v1/telephony/twilio/{path}"

    def _media_stream_url(self, call_id: UUID, tenant_id: UUID, agent_id: UUID, direction: str) -> str:
        token = create_media_token(
            call_id=call_id,
            tenant_id=tenant_id,
            agent_id=agent_id,
            direction=direction,
            ttl_seconds=settings.TELEPHONY_MEDIA_TOKEN_TTL_SECONDS,
        )
        ws_base = settings.AI_SERVICES_WS_URL.rstrip("/")
        return f"{ws_base}/api/v1/telephony/twilio/media?token={token}"

    def _now(self) -> datetime:
        return datetime.now(UTC)

    def _set_lifecycle_timestamp(self, call: Call, status: str) -> None:
        now = self._now()
        if status == "queued" and call.queued_at is None:
            call.queued_at = now
        elif status in ("initiating", "initiated") and call.initiated_at is None:
            call.initiated_at = now
        elif status == "ringing" and call.ringing_at is None:
            call.ringing_at = now
        elif status == "in_progress" and call.started_at is None:
            call.started_at = now

    async def _transition_call(
        self,
        call: Call,
        new_status: str,
        *,
        failure_reason: str | None = None,
        duration_seconds: int | None = None,
        event_type: str | None = None,
        event_payload: dict | None = None,
        dedup_key: str | None = None,
        answered_by: str | None = None,
    ) -> bool:
        """Apply guarded status transition. Returns True if status changed."""
        previous = call.status
        applied = apply_transition(previous, new_status)
        if applied == previous and applied != new_status:
            logger.info(
                "Rejected invalid call transition call_id=%s %s -> %s",
                call.id,
                previous,
                new_status,
            )
            return False

        if applied == previous and applied == new_status:
            await self._db.flush()
            return False

        call.status = applied
        self._set_lifecycle_timestamp(call, applied)

        if failure_reason:
            call.failure_reason = failure_reason
        if duration_seconds is not None:
            call.duration_seconds = duration_seconds
        if answered_by:
            call.answered_by = answered_by
        if applied in {"voicemail", "no_answer", "disconnected", "failed", "completed"}:
            call.conversation_state = applied

        if applied in TERMINAL_STATUSES:
            call.ended_at = call.ended_at or self._now()
            if call.started_at and call.duration_seconds is None:
                call.duration_seconds = max(
                    0, int((call.ended_at - call.started_at).total_seconds())
                )

        await self._db.flush()

        await emit_call_event(
            self._db,
            tenant_id=call.tenant_id,
            call_id=call.id,
            event_type=event_type or f"call.{applied}",
            payload={
                "status": applied,
                "previous_status": previous,
                "direction": call.direction,
                "agent_id": str(call.agent_id),
                "duration_seconds": call.duration_seconds,
                "failure_reason": call.failure_reason,
                **(event_payload or {}),
            },
            dedup_key=dedup_key,
        )
        if applied in TERMINAL_STATUSES and previous not in TERMINAL_STATUSES:
            from app.modules.intelligence.processor import schedule_intelligence_processing

            if call.campaign_id:
                from app.models import Campaign, CampaignContact
                from app.modules.campaigns.dispositions import map_disposition
                from app.modules.campaigns.events import emit_campaign_event
                from app.modules.campaigns.queue import apply_contact_result, clear_inflight
                from app.modules.campaigns.statistics import record_call_finished

                campaign = await self._db.get(Campaign, call.campaign_id)
                if campaign is not None:
                    disposition = map_disposition(
                        call_status=applied,
                        failure_reason=call.failure_reason,
                        resolution_outcome=call.resolution_outcome,
                        intelligence_outcome=None,
                        configured=campaign.disposition_config,
                    )
                    if not call.disposition:
                        call.disposition = disposition
                    await record_call_finished(
                        self._db,
                        tenant_id=call.tenant_id,
                        campaign_id=campaign.id,
                        status=applied,
                        disposition=call.disposition,
                        duration_seconds=call.duration_seconds,
                        answered=applied == "completed",
                    )
                    if call.contact_id:
                        contact = await self._db.get(CampaignContact, call.contact_id)
                        if contact is not None:
                            await apply_contact_result(
                                self._db,
                                contact=contact,
                                campaign=campaign,
                                call=call,
                                disposition=call.disposition or disposition,
                            )
                    else:
                        await clear_inflight(campaign.id, call.id)
                    await emit_campaign_event(
                        self._db,
                        tenant_id=call.tenant_id,
                        campaign_id=campaign.id,
                        event_type="campaign.call.completed"
                        if applied == "completed"
                        else "campaign.call.failed",
                        payload={
                            "call_id": str(call.id),
                            "status": applied,
                            "disposition": call.disposition,
                        },
                        dedup_key=f"telephony-terminal:{call.id}:{applied}",
                    )
            schedule_intelligence_processing(call.id, call.tenant_id)
            from app.modules.execution.worker import schedule_resume_for_call

            schedule_resume_for_call(call.id, call.tenant_id)
        return True

    async def get_configuration_status(self) -> dict:
        missing: list[str] = []
        if not settings.TWILIO_ACCOUNT_SID:
            missing.append("TWILIO_ACCOUNT_SID")
        if not settings.TWILIO_AUTH_TOKEN:
            missing.append("TWILIO_AUTH_TOKEN")
        if not settings.TWILIO_PHONE_NUMBER:
            missing.append("TWILIO_PHONE_NUMBER")
        return {
            "provider": self._telephony.provider_name,
            "configured": self._telephony.is_configured(),
            "configuration_required": missing or None,
            "recording_enabled": settings.TELEPHONY_RECORDING_ENABLED,
        }

    async def initiate_outbound(
        self,
        *,
        tenant_id: UUID,
        agent_id: UUID,
        destination_number: str,
        metadata: dict | None = None,
    ) -> Call:
        if not self._telephony.is_configured():
            raise TelephonyNotConfiguredError(
                self._telephony.provider_name,
                "Twilio credentials are not configured",
            )

        agent_repo = AgentRepository(self._db, tenant_id)
        agent = await agent_repo.get_by_id(agent_id)
        if agent is None:
            raise NotFoundError("Agent", str(agent_id))
        if not agent.is_active:
            raise ForbiddenError("Agent must be deployed and active before placing calls")
        from app.modules.campaigns.state import CALLABLE_AGENT_STATUSES

        if agent.status not in CALLABLE_AGENT_STATUSES:
            raise ForbiddenError(f"Agent status '{agent.status}' is not eligible for outbound calls")

        from_number = agent.phone_number or settings.TWILIO_PHONE_NUMBER
        now = self._now()
        call = Call(
            tenant_id=tenant_id,
            agent_id=agent_id,
            direction="outbound",
            status="queued",
            phone_number=destination_number,
            from_number=from_number,
            to_number=destination_number,
            provider=self._telephony.provider_name,
            call_metadata=metadata,
            queued_at=now,
        )
        call_repo = CallRepository(self._db, tenant_id)
        created = await call_repo.create(call)
        await self._db.flush()

        await emit_call_event(
            self._db,
            tenant_id=tenant_id,
            call_id=created.id,
            event_type="call.created",
            payload={
                "status": "queued",
                "direction": "outbound",
                "agent_id": str(agent_id),
                "phone_number": destination_number,
            },
        )

        status_url = self._webhook_url("status")
        voice_url = self._webhook_url("voice")
        recording_url = self._webhook_url("recording") if settings.TELEPHONY_RECORDING_ENABLED else None

        context = OutboundCallContext(
            provider_call_id=None,
            call_id=created.id,
            tenant_id=tenant_id,
            agent_id=agent_id,
            from_number=from_number,
            to_number=destination_number,
            status_callback_url=status_url,
            voice_callback_url=voice_url,
            recording_callback_url=recording_url,
        )

        await self._transition_call(created, "initiating", event_type="call.initiating")

        try:
            result = await self._telephony.initiate_outbound_call(context)
            created.provider_call_id = result.provider_call_id
            await self._db.flush()
            await self._transition_call(
                created,
                result.status,
                event_type=f"call.{result.status}",
            )
        except Exception as exc:
            await self._transition_call(
                created,
                "failed",
                failure_reason=str(exc),
                event_type="call.failed",
            )
            logger.exception("Outbound call initiation failed call_id=%s", created.id)

        await self._db.refresh(created)
        return created

    async def handle_inbound_voice(
        self,
        *,
        params: dict[str, str],
        signature: str | None,
        request_url: str,
    ) -> str:
        if not self._telephony.verify_webhook_signature(request_url, params, signature):
            raise TelephonyWebhookError("Invalid Twilio webhook signature")

        provider_call_id = params.get("CallSid", "")
        if provider_call_id:
            if await self._dedup.seen("twilio", f"voice:{provider_call_id}"):
                call = await self._telephony_repo.get_by_provider_call_id("twilio", provider_call_id)
                if call:
                    return self._telephony.build_inbound_connect_twiml(
                        InboundCallContext(
                            provider_call_id=provider_call_id,
                            from_number=params.get("From", ""),
                            to_number=params.get("To", ""),
                            call_id=call.id,
                            tenant_id=call.tenant_id,
                            agent_id=call.agent_id,
                            media_stream_url=self._media_stream_url(
                                call.id, call.tenant_id, call.agent_id, call.direction
                            ),
                        )
                    )
                return (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    "<Response><Say>Please wait while we connect your call.</Say>"
                    "<Pause length=\"2\"/><Hangup/></Response>"
                )

        to_number = params.get("To", "")
        from_number = params.get("From", "")
        agent = await self._telephony_repo.find_agent_by_phone(to_number)
        campaign_id = None
        workforce_id = None
        from app.modules.campaigns.state import CALLABLE_AGENT_STATUSES, is_operational
        from app.modules.crm.phone import normalize_phone
        from app.repositories.campaign import (
            CampaignCallSettingsRepository,
            CampaignPhoneNumberRepository,
            CampaignRepository,
        )

        settings_repo = CampaignCallSettingsRepository(self._db)
        phone_repo = CampaignPhoneNumberRepository(self._db)
        normalized_to = normalize_phone(to_number) or to_number
        campaign_settings = await settings_repo.find_by_phone(to_number)
        if campaign_settings is None and normalized_to != to_number:
            campaign_settings = await settings_repo.find_by_phone(normalized_to)
        campaign_phone = await phone_repo.find_by_phone(to_number)
        if campaign_phone is None and normalized_to != to_number:
            campaign_phone = await phone_repo.find_by_phone(normalized_to)
        campaign = None
        if campaign_phone is not None:
            campaign = await CampaignRepository(self._db, campaign_phone.tenant_id).get_by_id(
                campaign_phone.campaign_id
            )
        elif campaign_settings is not None:
            campaign = await CampaignRepository(self._db, campaign_settings.tenant_id).get_by_id(
                campaign_settings.campaign_id
            )
        if campaign is not None and is_operational(campaign.status):
            campaign_id = campaign.id
            try:
                from app.core.exceptions.handlers import NotFoundError
                from app.modules.workforce.schemas import RouteRequest
                from app.modules.workforce.service import WorkforceService

                routed = await WorkforceService(self._db, campaign.tenant_id).route(
                    campaign.workforce_id,
                    RouteRequest(
                        campaign_id=campaign.id,
                        phone_number=from_number,
                        language=campaign.language,
                    ),
                )
                if routed.selected_agent_id is not None:
                    agent_repo = AgentRepository(self._db, campaign.tenant_id)
                    routed_agent = await agent_repo.get_by_id(routed.selected_agent_id)
                    if routed_agent is not None:
                        agent = routed_agent
                        workforce_id = routed.workforce_id
            except NotFoundError:
                logger.info("No active workforce for inbound routing; using campaign agent")
            if agent is None and campaign.agent_id is not None:
                agent_repo = AgentRepository(self._db, campaign.tenant_id)
                agent = await agent_repo.get_by_id(campaign.agent_id)
        if agent is None:
            logger.warning("Inbound call to unconfigured number %s", to_number)
            return (
                '<?xml version="1.0" encoding="UTF-8"?>'
                "<Response><Say>This number is not configured.</Say><Hangup/></Response>"
            )
        if not agent.is_active or agent.status not in CALLABLE_AGENT_STATUSES:
            return (
                '<?xml version="1.0" encoding="UTF-8"?>'
                "<Response><Say>This agent is not available.</Say><Hangup/></Response>"
            )

        now = self._now()
        call = Call(
            tenant_id=agent.tenant_id,
            agent_id=agent.id,
            direction="inbound",
            status="ringing",
            phone_number=from_number,
            from_number=from_number,
            to_number=to_number,
            provider="twilio",
            provider_call_id=provider_call_id or None,
            ringing_at=now,
            campaign_id=campaign_id,
            workforce_id=workforce_id,
        )
        self._db.add(call)
        await self._db.flush()
        await self._db.refresh(call)

        await emit_call_event(
            self._db,
            tenant_id=call.tenant_id,
            call_id=call.id,
            event_type="call.created",
            payload={
                "status": "ringing",
                "direction": "inbound",
                "agent_id": str(call.agent_id),
                "phone_number": from_number,
                "campaign_id": str(campaign_id) if campaign_id else None,
            },
            dedup_key=f"voice-created:{provider_call_id}" if provider_call_id else None,
        )

        media_url = self._media_stream_url(call.id, call.tenant_id, call.agent_id, "inbound")
        context = InboundCallContext(
            provider_call_id=provider_call_id,
            from_number=from_number,
            to_number=to_number,
            call_id=call.id,
            tenant_id=call.tenant_id,
            agent_id=call.agent_id,
            media_stream_url=media_url,
        )
        await self._transition_call(call, "in_progress", event_type="call.started")
        if campaign_id:
            await emit_call_event(
                self._db,
                tenant_id=call.tenant_id,
                call_id=call.id,
                event_type="campaign.call.connected",
                payload={"campaign_id": str(campaign_id), "agent_id": str(call.agent_id)},
            )
        return self._telephony.build_inbound_connect_twiml(context)

    async def handle_status_webhook(
        self,
        *,
        params: dict[str, str],
        signature: str | None,
        request_url: str,
    ) -> None:
        if not self._telephony.verify_webhook_signature(request_url, params, signature):
            raise TelephonyWebhookError("Invalid Twilio webhook signature")

        event = self._telephony.parse_status_event(params)
        if not event.provider_call_id:
            return

        seq = params.get("SequenceNumber", "")
        dedup_key = f"status:{event.provider_call_id}:{params.get('CallStatus', '')}:{seq}"
        if await self._dedup.seen("twilio", dedup_key):
            return

        call = await self._telephony_repo.get_by_provider_call_id("twilio", event.provider_call_id)
        if call is None:
            logger.warning("Status webhook for unknown call %s", event.provider_call_id)
            return

        await self._transition_call(
            call,
            event.status,
            failure_reason=event.failure_reason,
            duration_seconds=event.duration_seconds,
            answered_by=event.answered_by,
            dedup_key=f"event:{dedup_key}",
        )

    async def handle_recording_webhook(
        self,
        *,
        params: dict[str, str],
        signature: str | None,
        request_url: str,
    ) -> None:
        if not self._telephony.verify_webhook_signature(request_url, params, signature):
            raise TelephonyWebhookError("Invalid Twilio webhook signature")

        event = self._telephony.parse_recording_event(params)
        if event is None:
            return

        dedup_key = f"recording:{event.recording_sid}"
        if await self._dedup.seen("twilio", dedup_key):
            return

        call = await self._telephony_repo.get_by_provider_call_id("twilio", event.provider_call_id)
        if call is None:
            return

        recording_status = params.get("RecordingStatus", "completed")
        if recording_status in ("in-progress", "processing"):
            call.recording_status = "started"
            await self._db.flush()
            await emit_call_event(
                self._db,
                tenant_id=call.tenant_id,
                call_id=call.id,
                event_type="call.recording.started",
                payload={"recording_sid": event.recording_sid},
                dedup_key=f"rec-start:{event.recording_sid}",
            )
            return

        call.recording_sid = event.recording_sid
        call.recording_status = "completed"
        if event.recording_url:
            call.recording_url = event.recording_url
        duration = params.get("RecordingDuration")
        if duration and duration.isdigit():
            call.recording_duration_seconds = int(duration)

        await self._db.flush()
        await emit_call_event(
            self._db,
            tenant_id=call.tenant_id,
            call_id=call.id,
            event_type="call.recording.completed",
            payload={
                "recording_sid": event.recording_sid,
                "recording_status": call.recording_status,
                "has_url": bool(call.recording_url),
            },
            dedup_key=f"rec-complete:{event.recording_sid}",
        )

    async def resolve_outbound_twiml(
        self,
        *,
        params: dict[str, str],
        signature: str | None,
        request_url: str,
    ) -> str:
        if not self._telephony.verify_webhook_signature(request_url, params, signature):
            raise TelephonyWebhookError("Invalid Twilio webhook signature")

        provider_call_id = params.get("CallSid", "")
        if provider_call_id and await self._dedup.seen("twilio", f"voice-out:{provider_call_id}"):
            call = await self._telephony_repo.get_by_provider_call_id("twilio", provider_call_id)
            if call:
                context = InboundCallContext(
                    provider_call_id=provider_call_id,
                    from_number=call.from_number or "",
                    to_number=call.to_number or "",
                    call_id=call.id,
                    tenant_id=call.tenant_id,
                    agent_id=call.agent_id,
                    media_stream_url=self._media_stream_url(
                        call.id, call.tenant_id, call.agent_id, call.direction
                    ),
                )
                return self._telephony.build_outbound_connect_twiml(context)

        call = await self._telephony_repo.get_by_provider_call_id("twilio", provider_call_id)
        if call is None:
            return (
                '<?xml version="1.0" encoding="UTF-8"?>'
                "<Response><Say>Call session not found.</Say><Hangup/></Response>"
            )

        if not call.provider_call_id:
            call.provider_call_id = provider_call_id

        await self._transition_call(call, "in_progress", event_type="call.started")

        context = InboundCallContext(
            provider_call_id=provider_call_id,
            from_number=call.from_number or "",
            to_number=call.to_number or "",
            call_id=call.id,
            tenant_id=call.tenant_id,
            agent_id=call.agent_id,
            media_stream_url=self._media_stream_url(
                call.id, call.tenant_id, call.agent_id, call.direction
            ),
        )
        return self._telephony.build_outbound_connect_twiml(context)
