"""Voice agent pipeline — orchestrates STT → LLM → TTS for a conversation turn."""

from app.core.exceptions import ProviderNotConfiguredError, ValidationError
from app.providers.factory import get_stt_provider, get_tts_provider
from app.providers.protocols import LLMMessage
from app.services.agent_service import AgentService
from app.services.conversation import ConversationStore


class VoiceAgentPipeline:
    """Manages voice agent sessions and processes audio turns."""

    def __init__(
        self,
        agent_service: AgentService | None = None,
        conversation_store: ConversationStore | None = None,
    ) -> None:
        self._agent = agent_service or AgentService()
        self._conversations = conversation_store or ConversationStore()
        self._stt = get_stt_provider()
        self._tts = get_tts_provider()

    async def start_session(
        self,
        *,
        agent_id: str,
        call_id: str,
        system_prompt: str,
        voice_id: str | None = None,
        tenant_id: str | None = None,
    ) -> dict:
        meta = await self._conversations.create(
            agent_id=agent_id,
            call_id=call_id,
            tenant_id=tenant_id,
            system_prompt=system_prompt,
            voice_id=voice_id,
        )
        missing: list[str] = []
        if not self._stt.is_configured():
            missing.append("STT (DEEPGRAM_API_KEY)")
        if not self._tts.is_configured():
            missing.append("TTS (ELEVENLABS_API_KEY)")

        status = "ready" if not missing else "pending_configuration"
        return {
            "session_id": meta.conversation_id,
            "status": status,
            "configuration_required": missing or None,
        }

    async def process_turn(self, session_id: str, audio_chunk: bytes) -> dict:
        if not audio_chunk:
            raise ValidationError("audio_chunk is required")
        if not self._stt.is_configured():
            raise ProviderNotConfiguredError("deepgram", "DEEPGRAM_API_KEY is not configured")
        if not self._tts.is_configured():
            raise ProviderNotConfiguredError("elevenlabs", "ELEVENLABS_API_KEY is not configured")

        meta = await self._conversations.get_metadata(session_id)
        stt_result = await self._stt.transcribe(audio_chunk)
        if not stt_result.text.strip():
            return {
                "session_id": session_id,
                "transcript": "",
                "response_text": "",
                "audio": b"",
                "content_type": "audio/mpeg",
            }

        agent_result = await self._agent.execute_turn(
            user_message=stt_result.text,
            conversation_id=session_id,
            agent_id=meta.agent_id,
            call_id=meta.call_id,
            tenant_id=meta.tenant_id,
            system_prompt=meta.system_prompt,
            voice_id=meta.voice_id,
        )

        tts_result = await self._tts.synthesize(
            agent_result["content"],
            voice_id=meta.voice_id,
        )

        return {
            "session_id": session_id,
            "transcript": stt_result.text,
            "response_text": agent_result["content"],
            "audio": tts_result.audio,
            "content_type": tts_result.content_type,
        }

    async def end_session(self, session_id: str) -> None:
        await self._conversations.delete(session_id)
