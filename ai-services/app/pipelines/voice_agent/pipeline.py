"""Voice agent pipeline — orchestrates STT → LLM → TTS."""

# TODO: Implement voice agent conversation loop
# 1. Receive audio stream (Deepgram STT)
# 2. Process with LLM (OpenAI)
# 3. Generate speech response (ElevenLabs TTS)
# 4. Handle function calling, handoff triggers

class VoiceAgentPipeline:
    def __init__(self, agent_config: dict) -> None:
        self._config = agent_config

    async def process_turn(self, audio_chunk: bytes) -> bytes:
        raise NotImplementedError("Voice agent pipeline — not yet implemented")

    async def start_session(self, call_id: str) -> None:
        raise NotImplementedError

    async def end_session(self, call_id: str) -> None:
        raise NotImplementedError
