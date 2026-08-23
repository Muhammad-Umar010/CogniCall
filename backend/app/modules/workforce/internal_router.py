"""Internal workforce routing and AI-to-AI handoff for ai-services."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel

from app.api.deps import DbSession
from app.core.config.settings import settings
from app.modules.workforce.schemas import HandoffRequest, RouteRequest
from app.modules.workforce.service import WorkforceService

router = APIRouter()


async def verify_internal_token(
    x_internal_token: Annotated[str | None, Header()] = None,
) -> None:
    if not settings.INTERNAL_API_KEY:
        return
    if not x_internal_token or x_internal_token != settings.INTERNAL_API_KEY:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")


class InternalRouteRequest(RouteRequest):
    tenant_id: UUID
    workforce_id: UUID | None = None


class InternalHandoffRequest(HandoffRequest):
    tenant_id: UUID
    workforce_id: UUID | None = None


class InternalRecoverRequest(BaseModel):
    tenant_id: UUID
    call_id: UUID
    reason: str
    failed_agent_id: UUID | None = None


@router.post("/workforce/route", dependencies=[Depends(verify_internal_token)])
async def internal_route(body: InternalRouteRequest, db: DbSession) -> dict:
    result = await WorkforceService(db, body.tenant_id).route(body.workforce_id, body)
    await db.commit()
    return result.model_dump(mode="json")


@router.post("/workforce/handoff", dependencies=[Depends(verify_internal_token)])
async def internal_handoff(body: InternalHandoffRequest, db: DbSession) -> dict:
    result = await WorkforceService(db, body.tenant_id).initiate_handoff(body.workforce_id, body)
    await db.commit()
    return result.model_dump(mode="json")


@router.post("/workforce/recover", dependencies=[Depends(verify_internal_token)])
async def internal_recover(body: InternalRecoverRequest, db: DbSession) -> dict:
    result = await WorkforceService(db, body.tenant_id).recover_call(
        body.call_id, reason=body.reason, failed_agent_id=body.failed_agent_id
    )
    await db.commit()
    return result.model_dump(mode="json")


@router.get("/workforce/context/{call_id}", dependencies=[Depends(verify_internal_token)])
async def internal_context(call_id: UUID, tenant_id: UUID, db: DbSession) -> dict:
    return await WorkforceService(db, tenant_id).customer_context(call_id)
