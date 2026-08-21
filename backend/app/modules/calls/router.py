"""Call orchestration and recording."""

from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, status
from fastapi.responses import Response

from app.api.deps import CurrentUser, DbSession
from app.modules.calls.schemas import (
    CallEventResponse,
    CallListFilters,
    CallResponse,
    CallTranscriptResponse,
    OutboundCallRequest,
)
from app.modules.calls.service import CallService
from app.modules.intelligence.schemas import (
    ActionItemResponse,
    CallIntelligenceResponse,
    QualityEvaluationResponse,
    TopicResponse,
)
from app.modules.intelligence.service import IntelligenceService
from app.schemas.common import PaginatedResponse

router = APIRouter()


@router.get("/", response_model=PaginatedResponse)
async def list_calls(
    user: CurrentUser,
    db: DbSession,
    agent_id: UUID | None = Query(None),
    direction: str | None = Query(None),
    status: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> dict:
    filters = CallListFilters(
        agent_id=agent_id,
        direction=direction,
        status=status,
        page=page,
        page_size=page_size,
    )
    return await CallService(db, user.tenant_id).list_calls(filters)


@router.post("/outbound", response_model=CallResponse, status_code=status.HTTP_201_CREATED)
async def initiate_outbound_call(
    data: OutboundCallRequest, user: CurrentUser, db: DbSession
) -> CallResponse:
    return await CallService(db, user.tenant_id).initiate_outbound(data)


@router.get("/{call_id}", response_model=CallResponse)
async def get_call(call_id: UUID, user: CurrentUser, db: DbSession) -> CallResponse:
    return await CallService(db, user.tenant_id).get_call(call_id)


@router.get("/{call_id}/transcript", response_model=CallTranscriptResponse)
async def get_call_transcript(
    call_id: UUID, user: CurrentUser, db: DbSession
) -> CallTranscriptResponse:
    return await CallService(db, user.tenant_id).get_transcript(call_id)


@router.get("/{call_id}/events", response_model=list[CallEventResponse])
async def get_call_events(call_id: UUID, user: CurrentUser, db: DbSession) -> list[CallEventResponse]:
    return await CallService(db, user.tenant_id).get_events(call_id)


@router.get("/{call_id}/recording/download")
async def download_call_recording(call_id: UUID, user: CurrentUser, db: DbSession) -> Response:
    content, content_type, filename = await CallService(db, user.tenant_id).download_recording(call_id)
    return Response(
        content=content,
        media_type=content_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{call_id}/recording")
async def get_call_recording(call_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    return await CallService(db, user.tenant_id).get_recording(call_id)


@router.get("/{call_id}/intelligence", response_model=CallIntelligenceResponse)
async def get_call_intelligence(
    call_id: UUID, user: CurrentUser, db: DbSession
) -> CallIntelligenceResponse:
    return await IntelligenceService(db, user.tenant_id).get_intelligence(call_id)


@router.get("/{call_id}/summary")
async def get_call_summary(call_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    return await IntelligenceService(db, user.tenant_id).get_summary(call_id)


@router.get("/{call_id}/topics", response_model=list[TopicResponse])
async def get_call_topics(call_id: UUID, user: CurrentUser, db: DbSession) -> list[TopicResponse]:
    return await IntelligenceService(db, user.tenant_id).get_topics(call_id)


@router.get("/{call_id}/action-items", response_model=list[ActionItemResponse])
async def get_call_action_items(
    call_id: UUID, user: CurrentUser, db: DbSession
) -> list[ActionItemResponse]:
    return await IntelligenceService(db, user.tenant_id).get_action_items(call_id)


@router.get("/{call_id}/quality", response_model=QualityEvaluationResponse | None)
async def get_call_quality(
    call_id: UUID, user: CurrentUser, db: DbSession
) -> QualityEvaluationResponse | None:
    return await IntelligenceService(db, user.tenant_id).get_quality(call_id)


@router.post("/{call_id}/intelligence/reprocess", status_code=status.HTTP_202_ACCEPTED)
async def reprocess_call_intelligence(
    call_id: UUID,
    user: CurrentUser,
    db: DbSession,
    background_tasks: BackgroundTasks,
) -> dict:
    from app.core.rate_limit import check_intelligence_reprocess_limit
    from app.modules.intelligence.processor import _process_call_intelligence

    allowed, retry_after = await check_intelligence_reprocess_limit(
        tenant_id=user.tenant_id,
        call_id=call_id,
        user_id=user.id,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "code": "RATE_LIMIT_EXCEEDED",
                "message": "Intelligence reprocess rate limit exceeded. Try again later.",
                "retry_after_seconds": retry_after,
            },
            headers={"Retry-After": str(retry_after)},
        )

    call = await CallService(db, user.tenant_id).get_call(call_id)
    background_tasks.add_task(_process_call_intelligence, call.id, user.tenant_id, True)
    return {"message": "Intelligence reprocessing scheduled", "call_id": str(call_id)}


@router.get("/{call_id}/crm")
async def get_call_crm(call_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    from app.modules.crm.service import CrmService

    return (await CrmService(db, user.tenant_id, user.id).get_call_crm(call_id)).model_dump(
        mode="json"
    )


@router.get("/{call_id}/crm/sync-status")
async def get_call_crm_sync_status(call_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    from app.modules.crm.service import CrmService

    return (await CrmService(db, user.tenant_id, user.id).get_call_crm(call_id)).model_dump(
        mode="json"
    )


@router.post("/{call_id}/crm/sync", status_code=status.HTTP_202_ACCEPTED)
async def sync_call_crm(
    call_id: UUID,
    user: CurrentUser,
    db: DbSession,
    background_tasks: BackgroundTasks,
    force: bool = Query(False),
    provider: str | None = Query(None),
) -> dict:
    from app.modules.crm.sync import _run_crm_sync

    await CallService(db, user.tenant_id).get_call(call_id)
    background_tasks.add_task(
        _run_crm_sync, call_id, user.tenant_id, force=force, provider=provider
    )
    return {
        "message": "CRM synchronization scheduled",
        "call_id": str(call_id),
        "force": force,
    }
