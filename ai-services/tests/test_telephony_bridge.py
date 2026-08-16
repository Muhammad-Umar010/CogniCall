"""Telephony media bridge tests."""

import json
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.api.deps import reset_ai_service
from app.main import app
from app.providers.factory import reset_providers, set_providers
from tests.conftest import make_voice_token


@pytest.fixture
def telephony_media_client(fake_redis, mock_llm, mock_stt, mock_tts, voice_jwt_secret):
    reset_providers()
    reset_ai_service()
    set_providers(llm=mock_llm, stt=mock_stt, tts=mock_tts)
    mock_verify = AsyncMock(
        return_value={
            "agent_id": "agent-1",
            "tenant_id": "tenant-a",
            "voice_id": "voice-1",
            "system_prompt": "Telephony agent",
        }
    )
    with patch("app.services.conversation.get_redis", return_value=fake_redis), patch(
        "app.voice.session_registry.get_redis", return_value=fake_redis
    ), patch("app.voice.engine.BackendClient.verify_agent", mock_verify), patch(
        "app.clients.backend.BackendClient.verify_agent", mock_verify
    ):
        yield TestClient(app)
    reset_providers()
    reset_ai_service()


def test_media_stream_rejects_missing_token(telephony_media_client):
    with pytest.raises(Exception):
        with telephony_media_client.websocket_connect("/api/v1/telephony/twilio/media"):
            pass


def test_media_stream_accepts_twilio_events(telephony_media_client, voice_jwt_secret):
    import base64

    token = make_voice_token(secret=voice_jwt_secret)
    with patch("app.telephony.ws_router.decode_media_token") as decode:
        decode.return_value = {
            "call_id": "call-1",
            "tenant_id": "tenant-a",
            "agent_id": "agent-1",
            "direction": "inbound",
        }
        with telephony_media_client.websocket_connect(
            f"/api/v1/telephony/twilio/media?token={token}"
        ) as ws:
            ws.send_text(json.dumps({"event": "start", "start": {"streamSid": "MZ123"}}))
            ws.send_text(
                json.dumps(
                    {
                        "event": "media",
                        "media": {"payload": base64.b64encode(b"audio").decode("ascii")},
                    }
                )
            )
            ws.send_text(json.dumps({"event": "stop"}))
