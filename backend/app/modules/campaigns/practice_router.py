"""Practice Lab routes — isolated from production calls."""

from uuid import UUID

from fastapi import APIRouter, status

from app.api.deps import CurrentUser, DbSession
from app.modules.campaigns.practice import PracticeService
from app.modules.campaigns.schemas import (
    AgentEvaluationResponse,
    PracticeSessionCreateRequest,
    PracticeSessionResponse,
    PracticeTurnRequest,
    PracticeTurnResponse,
)

router = APIRouter()


@router.get("/sessions", response_model=list[PracticeSessionResponse])
async def list_practice_sessions(
    user: CurrentUser, db: DbSession
) -> list[PracticeSessionResponse]:
    return await PracticeService(db, user.tenant_id, user.id).list_sessions()


@router.post(
    "/sessions",
    response_model=PracticeSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_practice_session(
    data: PracticeSessionCreateRequest, user: CurrentUser, db: DbSession
) -> PracticeSessionResponse:
    return await PracticeService(db, user.tenant_id, user.id).create_session(data)


@router.get("/sessions/{session_id}", response_model=PracticeSessionResponse)
async def get_practice_session(
    session_id: UUID, user: CurrentUser, db: DbSession
) -> PracticeSessionResponse:
    return await PracticeService(db, user.tenant_id, user.id).get_session(session_id)


@router.post("/sessions/{session_id}/turns", response_model=PracticeTurnResponse)
async def practice_turn(
    session_id: UUID, data: PracticeTurnRequest, user: CurrentUser, db: DbSession
) -> PracticeTurnResponse:
    return await PracticeService(db, user.tenant_id, user.id).run_turn(session_id, data)


@router.post("/sessions/{session_id}/evaluate", response_model=AgentEvaluationResponse)
async def evaluate_practice(
    session_id: UUID, user: CurrentUser, db: DbSession
) -> AgentEvaluationResponse:
    return await PracticeService(db, user.tenant_id, user.id).evaluate(session_id)


@router.get("/sessions/{session_id}/evaluations", response_model=list[AgentEvaluationResponse])
async def list_practice_evaluations(
    session_id: UUID, user: CurrentUser, db: DbSession
) -> list[AgentEvaluationResponse]:
    return await PracticeService(db, user.tenant_id, user.id).list_evaluations(session_id)


@router.post("/sessions/{session_id}/end", response_model=PracticeSessionResponse)
async def end_practice_session(
    session_id: UUID, user: CurrentUser, db: DbSession
) -> PracticeSessionResponse:
    return await PracticeService(db, user.tenant_id, user.id).end_session(session_id)
