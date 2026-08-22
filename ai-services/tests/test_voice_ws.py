"""Voice WebSocket integration tests — mocked provider boundaries."""

from __future__ import annotations

import base64
import json
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.api.deps import reset_ai_service
from app.main import app
from app.providers.factory import reset_providers, set_providers
from app.voice import protocol as P
from tests.conftest import MockLLMProvider, MockSTTProvider, MockTTSProvider, make_voice_token


def _connect(voice_client: TestClient, token: str):
    return voice_client.websocket_connect(f"/api/v1/voice/ws?token={token}")


def test_unauthorized_without_token(voice_client):
    with voice_client.websocket_connect("/api/v1/voice/ws") as ws:
        msg = json.loads(ws.receive_text())
        assert msg["type"] == P.ERROR
        assert msg["code"] == "UNAUTHORIZED"


def test_unauthorized_invalid_token(voice_client, voice_jwt_secret):
    with _connect(voice_client, "not-a-valid-token") as ws:
        msg = json.loads(ws.receive_text())
        assert msg["type"] == P.ERROR
        assert msg["code"] == "UNAUTHORIZED"


def test_session_lifecycle(voice_client, voice_jwt_secret):
    token = make_voice_token(secret=voice_jwt_secret)
    with _connect(voice_client, token) as ws:
        ws.send_json(
            {
                "type": P.SESSION_START,
                "agent_id": "agent-1",
                "enable_tools": False,
            }
        )
        started = json.loads(ws.receive_text())
        assert started["type"] == P.SESSION_STARTED
        assert started["status"] == "ready"
        assert started["session_id"]

        audio = base64.b64encode(b"\x00\x01audio").decode("ascii")
        ws.send_json({"type": P.AUDIO_INPUT, "data": audio})
        ws.send_json({"type": P.AUDIO_END})

        events = []
        for _ in range(20):
            raw = ws.receive_text()
            events.append(json.loads(raw))
            if any(e.get("type") == P.RESPONSE_END for e in events):
                break

        types = {e["type"] for e in events}
        assert P.TRANSCRIPT_FINAL in types
        assert P.RESPONSE_START in types
        assert P.RESPONSE_TEXT_DELTA in types
        assert P.AUDIO_OUTPUT in types
        assert P.RESPONSE_END in types

        ws.send_json({"type": P.SESSION_END})
        ended = json.loads(ws.receive_text())
        assert ended["type"] == P.SESSION_ENDED


def test_empty_audio_sends_response_end(voice_client, voice_jwt_secret):
    token = make_voice_token(secret=voice_jwt_secret)
    with _connect(voice_client, token) as ws:
        ws.send_json({"type": P.SESSION_START, "agent_id": "agent-1"})
        json.loads(ws.receive_text())
        ws.send_json({"type": P.AUDIO_END})
        msg = json.loads(ws.receive_text())
        assert msg["type"] == P.RESPONSE_END


def test_barge_in_cancels_turn(voice_client, voice_jwt_secret):
    token = make_voice_token(secret=voice_jwt_secret)
    with _connect(voice_client, token) as ws:
        ws.send_json({"type": P.SESSION_START, "agent_id": "agent-1"})
        json.loads(ws.receive_text())
        ws.send_json(
            {
                "type": P.AUDIO_INPUT,
                "data": base64.b64encode(b"audio").decode("ascii"),
            }
        )
        ws.send_json({"type": P.BARGE_IN})
        ack = json.loads(ws.receive_text())
        assert ack["type"] == "barge_in.ack"
        clear = json.loads(ws.receive_text())
        assert clear["type"] == P.AUDIO_CLEAR
        ws.send_json({"type": P.SESSION_END})
        ended = json.loads(ws.receive_text())
        assert ended["type"] == P.SESSION_ENDED


def test_provider_not_configured(voice_client, voice_jwt_secret, unconfigured_llm):
    reset_providers()
    set_providers(llm=unconfigured_llm, stt=MockSTTProvider(), tts=MockTTSProvider())
    token = make_voice_token(secret=voice_jwt_secret)
    with _connect(voice_client, token) as ws:
        ws.send_json({"type": P.SESSION_START, "agent_id": "agent-1"})
        started = json.loads(ws.receive_text())
        assert started["status"] == "pending_configuration"
        assert "OPENAI_API_KEY" in started["configuration_required"]


def test_tenant_isolation_registry(fake_redis):
    import asyncio

    from app.core.exceptions import UnauthorizedError
    from app.voice.session_registry import VoiceSessionRecord, VoiceSessionRegistry

    registry = VoiceSessionRegistry()

    async def _run():
        with patch("app.voice.session_registry.get_redis", return_value=fake_redis):
            await registry.register(
                VoiceSessionRecord(
                    session_id="sess-1",
                    tenant_id="tenant-a",
                    user_id="u1",
                    agent_id="agent-1",
                )
            )
            with pytest.raises(UnauthorizedError):
                await registry.verify_owner("sess-1", "tenant-b")

    asyncio.run(_run())


def test_ping_pong(voice_client, voice_jwt_secret):
    token = make_voice_token(secret=voice_jwt_secret)
    with _connect(voice_client, token) as ws:
        ws.send_json({"type": P.PING})
        msg = json.loads(ws.receive_text())
        assert msg["type"] == P.PONG


def test_malformed_audio(voice_client, voice_jwt_secret):
    token = make_voice_token(secret=voice_jwt_secret)
    with _connect(voice_client, token) as ws:
        ws.send_json({"type": P.SESSION_START, "agent_id": "agent-1"})
        json.loads(ws.receive_text())
        ws.send_json({"type": P.AUDIO_INPUT, "data": "!!!not-base64!!!"})
        err = json.loads(ws.receive_text())
        assert err["type"] == P.ERROR


def test_rag_tool_invocation(voice_client, voice_jwt_secret, mock_llm):
    mock_llm._response = "Based on docs, the answer is 42."

    class ToolCallingLLM(MockLLMProvider):
        async def complete(self, messages, options=None):
            from app.providers.protocols import LLMCompletionResult, ToolCall

            if options and options.tools:
                return LLMCompletionResult(
                    content="",
                    tool_calls=[ToolCall(id="tc1", name="knowledge_search", arguments={"query": "policy"})],
                    model="mock",
                    finish_reason="tool_calls",
                )
            return await super().complete(messages, options)

    reset_providers()
    set_providers(llm=ToolCallingLLM(), stt=MockSTTProvider(), tts=MockTTSProvider())

    token = make_voice_token(secret=voice_jwt_secret)
    with patch("app.tools.knowledge.KnowledgeSearchTool.execute", AsyncMock(return_value="Relevant knowledge: policy doc")):
        with _connect(voice_client, token) as ws:
            ws.send_json({"type": P.SESSION_START, "agent_id": "agent-1", "enable_tools": True})
            json.loads(ws.receive_text())
            ws.send_json(
                {
                    "type": P.AUDIO_INPUT,
                    "data": base64.b64encode(b"audio").decode("ascii"),
                }
            )
            ws.send_json({"type": P.AUDIO_END})

            events = []
            for _ in range(30):
                events.append(json.loads(ws.receive_text()))
                if any(e.get("type") == P.RESPONSE_END for e in events):
                    break

            types = [e["type"] for e in events]
            assert P.TOOL_START in types
            assert P.TOOL_RESULT in types
