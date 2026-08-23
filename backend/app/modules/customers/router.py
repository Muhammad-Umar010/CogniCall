"""Tenant-scoped customer lifecycle APIs."""

from uuid import UUID

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, DbSession
from app.modules.customers.schemas import (
    CustomerUpsertRequest,
    FollowupCreateRequest,
    JourneyCreateRequest,
    LifecycleUpdateRequest,
    MemoryCreateRequest,
    MemoryUpdateRequest,
    PreferenceUpdateRequest,
)
from app.modules.customers.service import CustomerService

router = APIRouter()


def _svc(db: DbSession, user: CurrentUser) -> CustomerService:
    return CustomerService(db, user.tenant_id)


@router.post("", status_code=status.HTTP_201_CREATED)
async def upsert_customer(data: CustomerUpsertRequest, user: CurrentUser, db: DbSession) -> dict:
    result = await _svc(db, user).upsert(data)
    await db.commit()
    return result


@router.get("")
async def list_customers(
    user: CurrentUser,
    db: DbSession,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> dict:
    return await _svc(db, user).list_customers(page, page_size)


@router.get("/statistics")
async def customer_statistics(user: CurrentUser, db: DbSession) -> dict:
    return await _svc(db, user).operations_overview()


@router.get("/journeys/{journey_id}")
async def get_journey(journey_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    return await _svc(db, user).get_journey(journey_id)


@router.post("/journeys/{journey_id}/pause")
async def pause_journey(journey_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    result = await _svc(db, user).pause_journey(journey_id)
    await db.commit()
    return result


@router.post("/journeys/{journey_id}/resume")
async def resume_journey(journey_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    result = await _svc(db, user).resume_journey(journey_id)
    await db.commit()
    return result


@router.post("/journeys/{journey_id}/cancel")
async def cancel_journey(journey_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    result = await _svc(db, user).cancel_journey(journey_id)
    await db.commit()
    return result


@router.post("/journeys/{journey_id}/retry")
async def retry_journey(journey_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    result = await _svc(db, user).retry_journey(journey_id)
    await db.commit()
    return result


@router.post("/journeys/{journey_id}/advance")
async def advance_journey(journey_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    result = await _svc(db, user).advance_journey(journey_id)
    await db.commit()
    return result


@router.post("/followups/{followup_id}/cancel")
async def cancel_followup(followup_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    result = await _svc(db, user).cancel_followup(followup_id)
    await db.commit()
    return result


@router.get("/{customer_id}")
async def get_customer_context(customer_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    return await _svc(db, user).get_context(customer_id)


@router.get("/{customer_id}/lifecycle")
async def get_lifecycle(customer_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    return await _svc(db, user).get_lifecycle(customer_id)


@router.put("/{customer_id}/lifecycle")
async def update_lifecycle(
    customer_id: UUID,
    data: LifecycleUpdateRequest,
    user: CurrentUser,
    db: DbSession,
) -> dict:
    result = await _svc(db, user).update_lifecycle(customer_id, data, actor=str(user.id))
    await db.commit()
    return result


@router.get("/{customer_id}/lifecycle/history")
async def lifecycle_history(customer_id: UUID, user: CurrentUser, db: DbSession) -> list:
    return await _svc(db, user).lifecycle_history(customer_id)


@router.get("/{customer_id}/memories")
async def list_memories(customer_id: UUID, user: CurrentUser, db: DbSession) -> list:
    return await _svc(db, user).list_memories(customer_id)


@router.post("/{customer_id}/memories", status_code=status.HTTP_201_CREATED)
async def create_memory(
    customer_id: UUID,
    data: MemoryCreateRequest,
    user: CurrentUser,
    db: DbSession,
) -> dict:
    result = await _svc(db, user).create_memory(customer_id, data)
    await db.commit()
    return result


@router.put("/{customer_id}/memories/{memory_id}")
async def update_memory(
    customer_id: UUID,
    memory_id: UUID,
    data: MemoryUpdateRequest,
    user: CurrentUser,
    db: DbSession,
) -> dict:
    result = await _svc(db, user).update_memory(customer_id, memory_id, data)
    await db.commit()
    return result


@router.delete("/{customer_id}/memories/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_memory(customer_id: UUID, memory_id: UUID, user: CurrentUser, db: DbSession) -> None:
    await _svc(db, user).delete_memory(customer_id, memory_id)
    await db.commit()


@router.get("/{customer_id}/preferences")
async def get_preferences(customer_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    return await _svc(db, user).get_preferences(customer_id)


@router.put("/{customer_id}/preferences")
async def update_preferences(
    customer_id: UUID,
    data: PreferenceUpdateRequest,
    user: CurrentUser,
    db: DbSession,
) -> dict:
    result = await _svc(db, user).update_preferences(customer_id, data)
    await db.commit()
    return result


@router.post("/{customer_id}/journeys", status_code=status.HTTP_201_CREATED)
async def create_journey(
    customer_id: UUID,
    data: JourneyCreateRequest,
    user: CurrentUser,
    db: DbSession,
) -> dict:
    result = await _svc(db, user).create_journey(customer_id, data)
    await db.commit()
    return result


@router.get("/{customer_id}/journeys")
async def list_journeys(customer_id: UUID, user: CurrentUser, db: DbSession) -> list:
    return await _svc(db, user).list_journeys(customer_id)


@router.post("/{customer_id}/followups", status_code=status.HTTP_201_CREATED)
async def schedule_followup(
    customer_id: UUID,
    data: FollowupCreateRequest,
    user: CurrentUser,
    db: DbSession,
) -> dict:
    result = await _svc(db, user).schedule_followup(customer_id, data)
    await db.commit()
    return result


@router.get("/{customer_id}/followups")
async def list_followups(customer_id: UUID, user: CurrentUser, db: DbSession) -> list:
    return await _svc(db, user).list_followups(customer_id)
