"""AI Services API v1 router."""

from fastapi import APIRouter

router = APIRouter()


@router.post("/transcribe")
async def transcribe_audio() -> dict[str, str]:
    return {"message": "Transcribe — not yet implemented"}


@router.post("/synthesize")
async def synthesize_speech() -> dict[str, str]:
    return {"message": "Synthesize — not yet implemented"}


@router.post("/chat")
async def chat_completion() -> dict[str, str]:
    return {"message": "Chat — not yet implemented"}


@router.post("/voice-agent/session")
async def start_voice_session() -> dict[str, str]:
    return {"message": "Voice agent session — not yet implemented"}
