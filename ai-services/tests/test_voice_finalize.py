"""Voice engine finalize_call integration tests."""

from __future__ import annotations

import base64
import json
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.voice import protocol as P
from tests.conftest import make_voice_token


def _connect(voice_client: TestClient, token: str):
    return voice_client.websocket_connect(f"/api/v1/voice/ws?token={token}")


def test_end_session_finalizes_call_once(voice_client, voice_jwt_secret):
    token = make_voice_token(secret=voice_jwt_secret)
    finalize_mock = AsyncMock()

    with patch("app.voice.engine.CallLifecycleClient.finalize_call", new=finalize_mock):
        with _connect(voice_client, token) as ws:
            ws.send_json(
                {
                    "type": P.SESSION_START,
                    "agent_id": "agent-1",
                    "call_id": "call-finalize-1",
                    "enable_tools": False,
                }
            )
            json.loads(ws.receive_text())

            ws.send_json({"type": P.SESSION_END})
            ended = json.loads(ws.receive_text())
            assert ended["type"] == P.SESSION_ENDED

    finalize_mock.assert_called_once()
    kwargs = finalize_mock.call_args.kwargs
    assert kwargs["call_id"] == "call-finalize-1"
    assert kwargs["status"] == "completed"


def test_cleanup_does_not_duplicate_finalize(voice_client, voice_jwt_secret):
    token = make_voice_token(secret=voice_jwt_secret)
    finalize_mock = AsyncMock()

    with patch("app.voice.engine.CallLifecycleClient.finalize_call", new=finalize_mock):
        with _connect(voice_client, token) as ws:
            ws.send_json(
                {
                    "type": P.SESSION_START,
                    "agent_id": "agent-1",
                    "call_id": "call-finalize-2",
                }
            )
            json.loads(ws.receive_text())

            audio = base64.b64encode(b"\x00\x01audio").decode("ascii")
            ws.send_json({"type": P.AUDIO_INPUT, "data": audio})
            ws.send_json({"type": P.AUDIO_END})

            for _ in range(20):
                msg = json.loads(ws.receive_text())
                if msg.get("type") == P.RESPONSE_END:
                    break

            ws.send_json({"type": P.SESSION_END})
            json.loads(ws.receive_text())

    assert finalize_mock.call_count == 1


def test_disconnect_finalizes_call(voice_client, voice_jwt_secret):
    token = make_voice_token(secret=voice_jwt_secret)
    finalize_mock = AsyncMock()

    with patch("app.voice.engine.CallLifecycleClient.finalize_call", new=finalize_mock):
        with _connect(voice_client, token) as ws:
            ws.send_json(
                {
                    "type": P.SESSION_START,
                    "agent_id": "agent-1",
                    "call_id": "call-finalize-3",
                }
            )
            json.loads(ws.receive_text())

    finalize_mock.assert_called_once()
    assert finalize_mock.call_args.kwargs["call_id"] == "call-finalize-3"
