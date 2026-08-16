"""Human agent handoff and escalation."""

from uuid import UUID

from fastapi import APIRouter, status

from app.api.deps import CurrentUser, DbSession
from app.modules.handoff.schemas import HandoffAcceptResponse, HandoffQueueItemResponse, HandoffRequest
from app.modules.handoff.service import HandoffService

router = APIRouter()


@router.post("/escalate/{call_id}", response_model=HandoffQueueItemResponse, status_code=status.HTTP_201_CREATED)
async def escalate_to_human(
    call_id: UUID, data: HandoffRequest, user: CurrentUser, db: DbSession
) -> HandoffQueueItemResponse:
    return await HandoffService(db, user.tenant_id, user).escalate(call_id, data)


@router.get("/queue", response_model=list[HandoffQueueItemResponse])
async def get_handoff_queue(user: CurrentUser, db: DbSession) -> list[HandoffQueueItemResponse]:
    return await HandoffService(db, user.tenant_id, user).list_queue()


@router.post("/accept/{call_id}", response_model=HandoffAcceptResponse)
async def accept_handoff(call_id: UUID, user: CurrentUser, db: DbSession) -> HandoffAcceptResponse:
    item = await HandoffService(db, user.tenant_id, user).accept(call_id)
    return HandoffAcceptResponse(
        call_id=item.call_id,
        status=item.status,
        message="Handoff accepted",
    )
