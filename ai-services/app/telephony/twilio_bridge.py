"""Twilio Media Stream ↔ Phase 7 RealtimeVoiceEngine bridge."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Awaitable, Callable

from fastapi import WebSocket

from app.core.config import settings
from app.voice.engine import RealtimeVoiceEngine
from app.voice import protocol as P
from app.voice.schemas import SessionStartPayload

logger = logging.getLogger(__name__)

SendFn = Callable[[dict[str, Any]], Awaitable[None]]


class TwilioMediaBridge:
    """Translates Twilio bidirectional media streams to the voice engine protocol."""

    def __init__(self, websocket: WebSocket, claims: dict[str, Any]) -> None:
        self._ws = websocket
        self._claims = claims
        self._stream_sid: str | None = None
        self._engine: RealtimeVoiceEngine | None = None
        self._turn_timer: asyncio.Task | None = None
        self._speaking = False
        self._closed = False

    @property
    def silence_flush_seconds(self) -> float:
        if self._engine is not None:
            return float(getattr(self._engine, "_silence_timeout", settings.VOICE_SILENCE_TIMEOUT_SECONDS))
        return settings.VOICE_SILENCE_TIMEOUT_SECONDS

    async def _send_to_twilio(self, message: dict[str, Any]) -> None:
        if self._closed:
            return
        msg_type = message.get("type")
        if msg_type == P.AUDIO_OUTPUT and self._stream_sid:
            payload = message.get("data", "")
            if payload:
                self._speaking = True
                await self._ws.send_text(
                    json.dumps(
                        {
                            "event": "media",
                            "streamSid": self._stream_sid,
                            "media": {"payload": payload},
                        }
                    )
                )
            if message.get("is_final"):
                self._speaking = False
        elif msg_type == P.AUDIO_CLEAR and self._stream_sid:
            self._speaking = False
            await self._ws.send_text(
                json.dumps({"event": "clear", "streamSid": self._stream_sid})
            )
        elif msg_type == P.ERROR:
            logger.warning(
                "Telephony voice error call_id=%s code=%s message=%s",
                self._claims.get("call_id"),
                message.get("code"),
                message.get("message"),
            )
            self._closed = True
            try:
                await self._ws.close()
            except Exception:
                pass

    async def _schedule_turn_end(self) -> None:
        if self._turn_timer and not self._turn_timer.done():
            self._turn_timer.cancel()
        self._turn_timer = asyncio.create_task(self._flush_after_silence())

    async def _flush_after_silence(self) -> None:
        try:
            await asyncio.sleep(self.silence_flush_seconds)
            if self._engine and not self._closed:
                await self._engine.handle_audio_end()
        except asyncio.CancelledError:
            raise

    async def run(self) -> None:
        tenant_id = str(self._claims["tenant_id"])
        user_id = f"telephony:{self._claims['call_id']}"
        self._engine = RealtimeVoiceEngine(
            tenant_id=tenant_id,
            user_id=user_id,
            send=self._send_to_twilio,
        )

        await self._engine.start_session(
            SessionStartPayload(
                agent_id=str(self._claims["agent_id"]),
                call_id=str(self._claims["call_id"]),
                enable_tools=True,
                content_type="audio/x-mulaw",
                tts_output_format="ulaw_8000",
            )
        )

        try:
            while True:
                raw = await self._ws.receive_text()
                try:
                    event = json.loads(raw)
                except json.JSONDecodeError:
                    logger.debug("Ignoring malformed telephony media JSON")
                    continue

                event_type = event.get("event")
                if event_type in {"connected", "mark", "dtmf"}:
                    continue
                if event_type == "start":
                    self._stream_sid = event.get("start", {}).get("streamSid") or event.get("streamSid")
                    if self._engine and self._engine.session_id:
                        await self._engine._set_state("listening")
                    continue
                if event_type == "media":
                    payload = event.get("media", {}).get("payload", "")
                    if not payload:
                        continue
                    await self._engine.handle_audio_input(payload)
                    await self._schedule_turn_end()
                    continue
                if event_type == "stop":
                    break
                logger.debug("Ignoring unknown telephony media event type=%s", event_type)
        except asyncio.CancelledError:
            raise
        finally:
            await self.cleanup()

    async def cleanup(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._turn_timer and not self._turn_timer.done():
            self._turn_timer.cancel()
        if self._engine:
            await self._engine.end_session()
