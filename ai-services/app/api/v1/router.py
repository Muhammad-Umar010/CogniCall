"""AI Services API v1 router."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import Response

from app.api.deps import get_ai_service, verify_internal_token
from app.providers.factory import get_llm_provider, get_stt_provider, get_tts_provider
from app.schemas.requests import (
    AgentExecuteRequest,
    AgentExecuteResponse,
    ChatRequest,
    ChatResponse,
    EmbedRequest,
    EmbedResponse,
    PracticeEvaluateRequest,
    ProviderStatusResponse,
    SynthesizeRequest,
    TranscribeRequest,
    TranscribeResponse,
    VoiceSessionRequest,
    VoiceSessionResponse,
)
from app.services.ai_service import AIService
from app.services.embedding_service import EmbeddingService
from app.workforce.router import router as workforce_router
from app.execution.router import router as execution_router
from app.customers.router import router as customers_router

router = APIRouter(dependencies=[Depends(verify_internal_token)])
router.include_router(workforce_router)
router.include_router(execution_router)
router.include_router(customers_router)


@router.get("/providers/status", response_model=ProviderStatusResponse)
async def provider_status() -> ProviderStatusResponse:
    llm = get_llm_provider()
    stt = get_stt_provider()
    tts = get_tts_provider()
    return ProviderStatusResponse(
        llm={"provider": llm.provider_name, "configured": llm.is_configured()},
        stt={"provider": stt.provider_name, "configured": stt.is_configured()},
        tts={"provider": tts.provider_name, "configured": tts.is_configured()},
    )


@router.post("/transcribe", response_model=TranscribeResponse)
async def transcribe_audio(
    service: Annotated[AIService, Depends(get_ai_service)],
    file: UploadFile | None = File(None),
    language: str = Form("en"),
    audio_url: str | None = Form(None),
) -> TranscribeResponse:
    audio_bytes: bytes | None = None
    content_type = file.content_type if file else None
    if file is not None:
        audio_bytes = await file.read()
    request = TranscribeRequest(
        audio_url=audio_url,
        language=language,
        content_type=content_type,
    )
    return await service.transcribe(request, audio_bytes=audio_bytes)


@router.post("/synthesize")
async def synthesize_speech(
    request: SynthesizeRequest,
    service: Annotated[AIService, Depends(get_ai_service)],
) -> Response:
    audio, content_type = await service.synthesize(request)
    return Response(content=audio, media_type=content_type)


@router.post("/chat", response_model=ChatResponse)
async def chat_completion(
    request: ChatRequest,
    service: Annotated[AIService, Depends(get_ai_service)],
) -> ChatResponse:
    return await service.chat(request)


@router.post("/agent/execute", response_model=AgentExecuteResponse)
async def execute_agent(
    request: AgentExecuteRequest,
    service: Annotated[AIService, Depends(get_ai_service)],
) -> AgentExecuteResponse:
    return await service.execute_agent(request)


@router.post("/embed", response_model=EmbedResponse)
async def embed_texts(request: EmbedRequest) -> EmbedResponse:
    service = EmbeddingService()
    vectors, model = await service.embed_texts(request.texts)
    dimensions = len(vectors[0]) if vectors else 0
    return EmbedResponse(embeddings=vectors, model=model, dimensions=dimensions)


@router.post("/practice/evaluate")
async def evaluate_practice(request: PracticeEvaluateRequest) -> dict:
    from app.services.evaluation import PracticeEvaluationService

    return await PracticeEvaluationService().evaluate(
        transcript=request.transcript,
        agent_id=request.agent_id,
    )


@router.post("/voice-agent/session", response_model=VoiceSessionResponse)
async def start_voice_session(
    request: VoiceSessionRequest,
    service: Annotated[AIService, Depends(get_ai_service)],
) -> VoiceSessionResponse:
    return await service.start_voice_session(request)
