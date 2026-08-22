"""Voice WebSocket message schemas."""

from typing import Any

from pydantic import BaseModel, Field


class VoiceErrorPayload(BaseModel):
    code: str
    message: str
    provider: str | None = None


class SessionStartPayload(BaseModel):
    agent_id: str
    system_prompt: str = ""
    voice_id: str | None = None
    call_id: str | None = None
    conversation_id: str | None = None
    enable_tools: bool = False
    content_type: str = "audio/webm"
    tts_output_format: str | None = None


class SessionStartedPayload(BaseModel):
    session_id: str
    conversation_id: str | None = None
    status: str
    configuration_required: list[str] | None = None


def ws_message(msg_type: str, **fields: Any) -> dict[str, Any]:
    return {"type": msg_type, **fields}
