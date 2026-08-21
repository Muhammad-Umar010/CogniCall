"""AI orchestration service."""

from app.pipelines.llm.pipeline import LLMPipeline
from app.pipelines.stt.pipeline import STTPipeline
from app.pipelines.tts.pipeline import TTSPipeline
from app.pipelines.voice_agent.pipeline import VoiceAgentPipeline
from app.schemas.requests import (
    AgentExecuteRequest,
    AgentExecuteResponse,
    ChatRequest,
    ChatResponse,
    SynthesizeRequest,
    TranscribeRequest,
    TranscribeResponse,
    VoiceSessionRequest,
    VoiceSessionResponse,
)
from app.services.agent_service import AgentService


class AIService:
    """Orchestrates AI provider operations through pipelines."""

    def __init__(self) -> None:
        self._stt = STTPipeline()
        self._tts = TTSPipeline()
        self._llm = LLMPipeline()
        self._agent = AgentService()
        self._voice_agent = VoiceAgentPipeline(agent_service=self._agent)

    async def transcribe(self, request: TranscribeRequest, audio_bytes: bytes | None = None) -> TranscribeResponse:
        if audio_bytes:
            result = await self._stt.transcribe_bytes(
                audio_bytes, language=request.language, content_type=request.content_type or "audio/wav"
            )
        elif request.audio_url:
            result = await self._stt.transcribe_url(request.audio_url, language=request.language)
        else:
            from app.core.exceptions import ValidationError

            raise ValidationError("Either audio file or audio_url is required")
        return TranscribeResponse(**result)

    async def synthesize(self, request: SynthesizeRequest) -> tuple[bytes, str]:
        result = await self._tts.synthesize(request.text, voice_id=request.voice_id)
        return result["audio"], result["content_type"]

    async def chat(self, request: ChatRequest) -> ChatResponse:
        result = await self._llm.chat(
            request.messages,
            model=request.model,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            tools=request.tools,
        )
        return ChatResponse(**result)

    async def execute_agent(self, request: AgentExecuteRequest) -> AgentExecuteResponse:
        result = await self._agent.execute_turn(
            user_message=request.user_message,
            conversation_id=request.conversation_id,
            agent_id=request.agent_id,
            call_id=request.call_id,
            tenant_id=request.tenant_id,
            system_prompt=request.system_prompt or "",
            voice_id=request.voice_id,
            model=request.model,
            temperature=request.temperature,
            enable_tools=request.enable_tools,
            authorized_tools=request.authorized_tools,
            knowledge_document_ids=request.knowledge_document_ids,
            campaign_id=request.campaign_id,
            fallback_enabled=request.fallback_enabled,
            is_practice=request.is_practice,
            practice_session_id=request.practice_session_id,
        )
        return AgentExecuteResponse(**result)

    async def start_voice_session(self, request: VoiceSessionRequest) -> VoiceSessionResponse:
        result = await self._voice_agent.start_session(
            agent_id=request.agent_id,
            call_id=request.call_id,
            system_prompt=request.system_prompt,
            voice_id=request.voice_id,
            tenant_id=request.tenant_id,
        )
        return VoiceSessionResponse(
            session_id=result["session_id"],
            status=result["status"],
            configuration_required=result.get("configuration_required"),
        )
