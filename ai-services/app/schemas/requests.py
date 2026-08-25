"""AI Services Pydantic schemas."""

from pydantic import BaseModel, Field


class TranscribeRequest(BaseModel):
    audio_url: str | None = None
    language: str = "en"
    content_type: str | None = None


class TranscribeResponse(BaseModel):
    text: str
    confidence: float | None = None
    segments: list[dict] | None = None
    language: str | None = None


class SynthesizeRequest(BaseModel):
    text: str = Field(min_length=1)
    voice_id: str | None = None


class ChatRequest(BaseModel):
    messages: list[dict[str, str]] = Field(min_length=1)
    model: str | None = None
    temperature: float | None = Field(default=None, ge=0, le=2)
    max_tokens: int | None = Field(default=None, ge=1)
    tools: list[dict] | None = None


class ChatResponse(BaseModel):
    content: str
    tool_calls: list[dict] | None = None
    model: str | None = None
    finish_reason: str | None = None


class AgentExecuteRequest(BaseModel):
    """Agent turn execution — compatible with backend Agent model fields."""

    user_message: str = Field(min_length=1)
    conversation_id: str | None = None
    agent_id: str | None = None
    call_id: str | None = None
    tenant_id: str | None = None
    system_prompt: str | None = None
    voice_id: str | None = None
    model: str | None = None
    temperature: float | None = Field(default=None, ge=0, le=2)
    enable_tools: bool = False
    authorized_tools: list[str] | None = None
    knowledge_document_ids: list[str] | None = None
    campaign_id: str | None = None
    fallback_enabled: bool = False
    is_practice: bool = False
    practice_session_id: str | None = None


class AgentExecuteResponse(BaseModel):
    conversation_id: str | None = None
    content: str
    model: str | None = None
    finish_reason: str | None = None
    tool_calls: list[dict] | None = None
    tool_results: list[dict] | None = None
    guardrail: dict | None = None


class VoiceSessionRequest(BaseModel):
    agent_id: str
    call_id: str
    system_prompt: str
    voice_id: str | None = None
    tenant_id: str | None = None


class VoiceSessionResponse(BaseModel):
    session_id: str
    status: str
    configuration_required: list[str] | None = None


class ErrorResponse(BaseModel):
    code: str
    message: str
    provider: str | None = None
    request_id: str | None = None


class ProviderStatusResponse(BaseModel):
    llm: dict
    stt: dict
    tts: dict


class EmbedRequest(BaseModel):
    texts: list[str] = Field(min_length=1)


class EmbedResponse(BaseModel):
    embeddings: list[list[float]]
    model: str
    dimensions: int


class PracticeEvaluateRequest(BaseModel):
    transcript: list[dict] = Field(min_length=1)
    agent_id: str | None = None
    tenant_id: str | None = None
