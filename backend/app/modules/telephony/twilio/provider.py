"""Twilio telephony provider."""

from __future__ import annotations

import logging
from typing import Any
from xml.sax.saxutils import escape

from twilio.request_validator import RequestValidator
from twilio.rest import Client

from app.core.config.settings import settings
from app.modules.telephony.exceptions import TelephonyNotConfiguredError
from app.modules.telephony.protocol import (
    CallStatusEvent,
    InboundCallContext,
    OutboundCallContext,
    ProviderCallResult,
    RecordingEvent,
    TelephonyProvider,
)

logger = logging.getLogger(__name__)

TWILIO_STATUS_MAP = {
    "queued": "queued",
    "initiated": "initiating",
    "ringing": "ringing",
    "in-progress": "in_progress",
    "completed": "completed",
    "busy": "failed",
    "failed": "failed",
    "no-answer": "no_answer",
    "canceled": "cancelled",
}

MACHINE_ANSWERED_BY = {
    "machine_start",
    "machine_end_beep",
    "machine_end_silence",
    "machine_end_other",
    "machine",
    "fax",
}


class TwilioTelephonyProvider(TelephonyProvider):
    def __init__(
        self,
        account_sid: str | None = None,
        auth_token: str | None = None,
        from_number: str | None = None,
    ) -> None:
        self._account_sid = account_sid if account_sid is not None else settings.TWILIO_ACCOUNT_SID
        self._auth_token = auth_token if auth_token is not None else settings.TWILIO_AUTH_TOKEN
        self._from_number = from_number if from_number is not None else settings.TWILIO_PHONE_NUMBER
        self._client: Client | None = None

    @property
    def provider_name(self) -> str:
        return "twilio"

    def is_configured(self) -> bool:
        return bool(self._account_sid.strip() and self._auth_token.strip() and self._from_number.strip())

    def _require_configured(self) -> None:
        if not self.is_configured():
            raise TelephonyNotConfiguredError(
                "twilio",
                "TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, and TWILIO_PHONE_NUMBER are required",
            )

    def _get_client(self) -> Client:
        self._require_configured()
        if self._client is None:
            self._client = Client(self._account_sid, self._auth_token)
        return self._client

    def verify_webhook_signature(
        self,
        url: str,
        params: dict[str, str],
        signature: str | None,
    ) -> bool:
        if not self._auth_token.strip():
            return False
        if not signature:
            return False
        validator = RequestValidator(self._auth_token)
        return validator.validate(url, params, signature)

    async def initiate_outbound_call(self, context: OutboundCallContext) -> ProviderCallResult:
        client = self._get_client()
        create_kwargs: dict[str, Any] = {
            "to": context.to_number,
            "from_": context.from_number,
            "url": context.voice_callback_url,
            "status_callback": context.status_callback_url,
            "status_callback_event": ["initiated", "ringing", "answered", "completed"],
            "status_callback_method": "POST",
        }
        if context.recording_callback_url:
            create_kwargs["record"] = True
            create_kwargs["recording_status_callback"] = context.recording_callback_url
            create_kwargs["recording_status_callback_method"] = "POST"
        if settings.TELEPHONY_AMD_ENABLED:
            create_kwargs["machine_detection"] = "DetectMessageEnd"
            create_kwargs["async_amd"] = True
            create_kwargs["async_amd_status_callback"] = context.status_callback_url

        call = client.calls.create(**create_kwargs)
        return ProviderCallResult(
            provider_call_id=call.sid,
            status=self.map_provider_status(call.status or "queued"),
            raw={"sid": call.sid, "status": call.status},
        )

    def _connect_stream_twiml(self, media_stream_url: str) -> str:
        safe_url = escape(media_stream_url, {'"': "&quot;"})
        return (
            '<?xml version="1.0" encoding="UTF-8"?>'
            "<Response>"
            "<Connect>"
            f'<Stream url="{safe_url}"/>'
            "</Connect>"
            "</Response>"
        )

    def build_inbound_connect_twiml(self, context: InboundCallContext) -> str:
        return self._connect_stream_twiml(context.media_stream_url)

    def build_outbound_connect_twiml(self, context: InboundCallContext) -> str:
        return self._connect_stream_twiml(context.media_stream_url)

    async def terminate_call(self, provider_call_id: str) -> None:
        client = self._get_client()
        client.calls(provider_call_id).update(status="completed")

    def parse_status_event(self, params: dict[str, str]) -> CallStatusEvent:
        provider_status = params.get("CallStatus", "")
        answered_by = (params.get("AnsweredBy") or "").strip().lower() or None
        mapped = self.map_provider_status(provider_status)
        failure_reason = params.get("ErrorMessage") or params.get("SipResponseCode")
        if provider_status.lower() in {"busy", "no-answer"} and not failure_reason:
            failure_reason = provider_status.lower()
        if answered_by in MACHINE_ANSWERED_BY:
            mapped = "voicemail"
            failure_reason = failure_reason or f"voicemail:{answered_by}"
        return CallStatusEvent(
            provider_call_id=params.get("CallSid", ""),
            status=mapped,
            duration_seconds=int(params.get("CallDuration", "0") or "0") or None,
            failure_reason=failure_reason,
            answered_by=answered_by,
            raw=dict(params),
        )

    def parse_recording_event(self, params: dict[str, str]) -> RecordingEvent | None:
        recording_sid = params.get("RecordingSid")
        if not recording_sid:
            return None
        return RecordingEvent(
            provider_call_id=params.get("CallSid", ""),
            recording_sid=recording_sid,
            recording_url=params.get("RecordingUrl"),
            duration_seconds=int(params.get("RecordingDuration", "0") or "0") or None,
            raw=dict(params),
        )

    def map_provider_status(self, provider_status: str) -> str:
        return TWILIO_STATUS_MAP.get(provider_status.lower(), provider_status.lower())
