"""Barge-in / interruption tests for the realtime voice engine."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, patch

from app.voice import protocol as P
from app.voice.engine import RealtimeVoiceEngine


def test_handle_barge_in_cancels_tts_and_preserves_customer_audio():
    sent: list[dict] = []

    async def send(message: dict) -> None:
        sent.append(message)

    engine = RealtimeVoiceEngine(tenant_id="tenant-a", user_id="u1", send=send)
    engine._session_id = "sess-1"
    engine._speaking = True
    engine._tts_cancel = asyncio.Event()
    engine._audio_buffer.extend(b"wait that's not what I asked")

    async def _run():
        with patch.object(engine, "_set_state", AsyncMock()), patch.object(
            engine, "_emit_call_event", AsyncMock()
        ), patch.object(engine, "_stop_live_stt", AsyncMock()):
            await engine.handle_barge_in(preserve_audio=True)
            assert engine._speaking is False
            assert bytes(engine._audio_buffer) == b"wait that's not what I asked"
            assert engine._interruption_count == 1
            assert engine._tts_cancel.is_set() is False
            types = [item.get("type") for item in sent]
            assert P.BARGE_IN_ACK in types
            assert P.AUDIO_CLEAR in types

    asyncio.run(_run())


def test_speaking_partial_transcript_triggers_barge_in():
    engine = RealtimeVoiceEngine(tenant_id="tenant-a", user_id="u1", send=AsyncMock())
    engine._speaking = True
    engine._interruption_sensitivity = "medium"
    assert engine._should_interrupt("wait that's") is True
    assert engine._should_interrupt("uh") is False
    engine._interruption_sensitivity = "high"
    assert engine._should_interrupt("wait") is True
