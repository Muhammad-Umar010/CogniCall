"""End-to-end voice pipeline performance smoke test (mocked providers)."""

import base64
import json
import time

import pytest
from fastapi.testclient import TestClient

from app.voice import protocol as P
from tests.conftest import make_voice_token


def test_pipeline_latency_metrics(voice_client, voice_jwt_secret):
    token = make_voice_token(secret=voice_jwt_secret)
    t0 = time.monotonic()
    with voice_client.websocket_connect(f"/api/v1/voice/ws?token={token}") as ws:
        connect_ms = (time.monotonic() - t0) * 1000
        ws.send_json({"type": P.SESSION_START, "agent_id": "agent-1"})
        started = json.loads(ws.receive_text())
        assert started["type"] == P.SESSION_STARTED

        t_turn = time.monotonic()
        ws.send_json(
            {
                "type": P.AUDIO_INPUT,
                "data": base64.b64encode(b"test-audio").decode("ascii"),
            }
        )
        ws.send_json({"type": P.AUDIO_END})

        first_transcript_ms = None
        first_llm_ms = None
        first_audio_ms = None

        for _ in range(30):
            msg = json.loads(ws.receive_text())
            elapsed = (time.monotonic() - t_turn) * 1000
            if msg["type"] == P.TRANSCRIPT_FINAL and first_transcript_ms is None:
                first_transcript_ms = elapsed
            if msg["type"] == P.RESPONSE_TEXT_DELTA and first_llm_ms is None:
                first_llm_ms = elapsed
            if msg["type"] == P.AUDIO_OUTPUT and first_audio_ms is None:
                first_audio_ms = elapsed
            if msg["type"] == P.RESPONSE_END:
                total_ms = elapsed
                break
        else:
            pytest.fail("Pipeline did not complete")

        ws.send_json({"type": P.SESSION_END})
        json.loads(ws.receive_text())

    # Report metrics (mocked — expect sub-second)
    assert connect_ms < 5000
    assert first_transcript_ms is not None
    assert first_llm_ms is not None
    assert first_audio_ms is not None
    assert total_ms < 10000

    print(
        json.dumps(
            {
                "connect_ms": round(connect_ms, 2),
                "first_transcript_ms": round(first_transcript_ms, 2),
                "first_llm_token_ms": round(first_llm_ms, 2),
                "first_audio_chunk_ms": round(first_audio_ms, 2),
                "total_response_ms": round(total_ms, 2),
            }
        )
    )
