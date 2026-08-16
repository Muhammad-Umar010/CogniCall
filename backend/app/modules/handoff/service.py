"""Human agent handoff service."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions.handlers import ConflictError, NotFoundError
from app.models import HandoffQueueItem, User
from app.modules.handoff.schemas import HandoffQueueItemResponse, HandoffRequest
from app.repositories.call import CallRepository
from app.repositories.handoff import HandoffRepository


class HandoffService:
    """Escalation queue for human agent handoff."""

    def __init__(self, db: AsyncSession, tenant_id: UUID, user: User | None = None) -> None:
        self._db = db
        self._tenant_id = tenant_id
        self._user = user
        self._repo = HandoffRepository(db, tenant_id)
        self._call_repo = CallRepository(db, tenant_id)

    def _to_response(self, item: HandoffQueueItem) -> HandoffQueueItemResponse:
        return HandoffQueueItemResponse.model_validate(item)

    async def escalate(self, call_id: UUID, data: HandoffRequest) -> HandoffQueueItemResponse:
        call = await self._call_repo.get_by_id(call_id)
        if call is None:
            raise NotFoundError("Call", str(call_id))
        existing = await self._repo.get_by_call_id(call_id)
        if existing and existing.status == "pending":
            raise ConflictError("Call is already in the handoff queue")
        item = HandoffQueueItem(
            tenant_id=self._tenant_id,
            call_id=call_id,
            status="pending",
            reason=data.reason,
            priority=data.priority or "normal",
        )
        created = await self._repo.create(item)
        call.status = "handoff_pending"
        await self._db.flush()
        return self._to_response(created)

    async def list_queue(self) -> list[HandoffQueueItemResponse]:
        items = await self._repo.list_pending()
        return [self._to_response(i) for i in items]

    async def accept(self, call_id: UUID) -> HandoffQueueItemResponse:
        item = await self._repo.get_by_call_id(call_id)
        if item is None or item.status != "pending":
            raise NotFoundError("HandoffQueueItem", str(call_id))
        item.status = "accepted"
        if self._user:
            item.assigned_to = self._user.id
        call = await self._call_repo.get_by_id(call_id)
        if call:
            call.status = "handoff_active"
        await self._db.flush()
        await self._db.refresh(item)
        return self._to_response(item)
