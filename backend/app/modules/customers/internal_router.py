"""Internal customer APIs for ai-services and workers."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.api.deps import DbSession
from app.core.security.internal_auth import verify_internal_token
from app.modules.customers.service import CustomerService

router = APIRouter()


class InternalEnsureRequest(BaseModel):
    tenant_id: UUID
    phone_number: str
    display_name: str | None = None
    email: str | None = None


class InternalOutboundCheckRequest(BaseModel):
    tenant_id: UUID
    phone_number: str | None = None
    channel: str = "sms"
    customer_id: UUID | None = None
    call_id: UUID | None = None


class InternalAdvanceRequest(BaseModel):
    tenant_id: UUID
    journey_id: UUID


@router.post("/customers/ensure", dependencies=[Depends(verify_internal_token)])
async def internal_ensure(body: InternalEnsureRequest, db: DbSession) -> dict:
    service = CustomerService(db, body.tenant_id)
    customer = await service.ensure_customer(
        phone_number=body.phone_number,
        display_name=body.display_name,
        email=body.email,
    )
    await db.commit()
    return await service.get_context(customer.id)


@router.get("/customers/context", dependencies=[Depends(verify_internal_token)])
async def internal_context(
    tenant_id: UUID,
    db: DbSession,
    phone_number: str | None = Query(None),
    customer_id: UUID | None = Query(None),
    call_id: UUID | None = Query(None),
) -> dict:
    service = CustomerService(db, tenant_id)
    if customer_id:
        return await service.get_context(customer_id)
    if call_id and not phone_number:
        from app.repositories.call import CallRepository

        call = await CallRepository(db, tenant_id).get_by_id(call_id)
        if call is not None:
            phone_number = call.phone_number
    if not phone_number:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="phone_number, customer_id, or call_id required")
    customer = await service.ensure_customer(phone_number=phone_number)
    return await service.get_context(customer.id)


@router.post("/customers/check-outbound", dependencies=[Depends(verify_internal_token)])
async def internal_check_outbound(body: InternalOutboundCheckRequest, db: DbSession) -> dict:
    result = await CustomerService(db, body.tenant_id).check_outbound(
        phone_number=body.phone_number,
        channel=body.channel,
        customer_id=body.customer_id,
        call_id=body.call_id,
    )
    await db.commit()
    return result


@router.post("/customers/journeys/advance", dependencies=[Depends(verify_internal_token)])
async def internal_advance(body: InternalAdvanceRequest, db: DbSession) -> dict:
    result = await CustomerService(db, body.tenant_id).advance_journey(body.journey_id)
    await db.commit()
    return result
