"""Recover call transcripts from recordings via ai-services STT."""

from __future__ import annotations

import logging

import httpx

from app.clients.ai_services import AIServicesClient, AIServicesConfigurationError
from app.core.config.settings import settings
from app.models import Call
from app.repositories.transcript import TranscriptRepository

logger = logging.getLogger(__name__)


class TranscriptRecoveryError(Exception):
    """Recording transcript recovery failed."""

    def __init__(self, message: str, *, reason: str = "error") -> None:
        super().__init__(message)
        self.message = message
        self.reason = reason


class TranscriptRecoveryService:
    """Download a call recording and transcribe it through ai-services."""

    def __init__(self, db, tenant_id, ai_client: AIServicesClient | None = None) -> None:
        self._db = db
        self._tenant_id = tenant_id
        self._ai = ai_client or AIServicesClient()

    async def recover_from_recording(self, call: Call) -> str:
        if not call.recording_url:
            raise TranscriptRecoveryError("No recording available", reason="no_recording")

        audio_bytes, content_type = await self._download_recording(call)
        if not audio_bytes:
            raise TranscriptRecoveryError("Recording download returned empty audio", reason="empty_audio")

        try:
            result = await self._ai.transcribe_audio(audio_bytes, content_type=content_type)
        except AIServicesConfigurationError:
            raise
        except Exception as exc:
            raise TranscriptRecoveryError(str(exc), reason="stt_error") from exc

        text = (result.get("text") or "").strip()
        if not text:
            raise TranscriptRecoveryError("STT produced no transcript", reason="empty_transcript")

        repo = TranscriptRepository(self._db, self._tenant_id)
        sequence = await repo.next_sequence(call.id)
        await repo.upsert_final_segment(
            call_id=call.id,
            sequence=sequence,
            speaker="caller",
            role="user",
            text=text,
            is_final=True,
        )
        segments = await repo.list_by_call(call.id)
        call.transcript = "\n".join(f"{s.speaker}: {s.text}" for s in segments if s.is_final)
        await self._db.flush()
        logger.info(
            "Recovered transcript from recording call_id=%s segments=%d chars=%d",
            call.id,
            len(segments),
            len(text),
        )
        return call.transcript

    async def _download_recording(self, call: Call) -> tuple[bytes, str]:
        if not settings.TWILIO_ACCOUNT_SID or not settings.TWILIO_AUTH_TOKEN:
            raise TranscriptRecoveryError(
                "Twilio credentials not configured for recording download",
                reason="twilio_not_configured",
            )

        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.get(
                call.recording_url,
                auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN),
                follow_redirects=True,
            )
            response.raise_for_status()

        content_type = response.headers.get("content-type", "audio/mpeg")
        return response.content, content_type
