"""Internal autonomous workflow APIs for ai-services and post-call resume."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field

from app.api.deps import DbSession
from app.core.config.settings import settings
from app.modules.execution.schemas import WorkflowCreateRequest
from app.modules.execution.service import ExecutionService

router = APIRouter()


async def verify_internal_token(
    x_internal_token: Annotated[str | None, Header()] = None,
) -> None:
    if not settings.INTERNAL_API_KEY:
        return
    if not x_internal_token or x_internal_token != settings.INTERNAL_API_KEY:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")


class InternalWorkflowCreateRequest(WorkflowCreateRequest):
    tenant_id: UUID


class InternalResumeRequest(BaseModel):
    tenant_id: UUID
    workflow_id: UUID | None = None
    call_id: UUID | None = None
    reason: str = Field(default="resume")


@router.post("/execution/workflows", dependencies=[Depends(verify_internal_token)])
async def internal_create(body: InternalWorkflowCreateRequest, db: DbSession) -> dict:
    result = await ExecutionService(db, body.tenant_id).create(body)
    await db.commit()
    return result.model_dump(mode="json")


@router.post("/execution/resume", dependencies=[Depends(verify_internal_token)])
async def internal_resume(body: InternalResumeRequest, db: DbSession) -> dict:
    service = ExecutionService(db, body.tenant_id)
    if body.workflow_id:
        result = await service.resume(body.workflow_id)
        await db.commit()
        return result.model_dump(mode="json")
    resumed = []
    if body.call_id:
        for workflow in await service._workflows.list_for_call(body.call_id):
            resumed.append((await service.resume(workflow.id)).model_dump(mode="json"))
    await db.commit()
    return {"resumed": resumed}


@router.get("/execution/workflows/{workflow_id}", dependencies=[Depends(verify_internal_token)])
async def internal_get(workflow_id: UUID, tenant_id: UUID, db: DbSession) -> dict:
    result = await ExecutionService(db, tenant_id).get(workflow_id)
    return result.model_dump(mode="json")
