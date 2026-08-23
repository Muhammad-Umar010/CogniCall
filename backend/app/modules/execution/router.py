"""Tenant-scoped autonomous operations APIs."""

from uuid import UUID

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, DbSession
from app.modules.execution.schemas import WorkflowCreateRequest, WorkflowResponse, WorkflowStepResponse
from app.modules.execution.service import ExecutionService
from app.schemas.common import PaginatedResponse

router = APIRouter()


@router.post("/workflows", response_model=WorkflowResponse, status_code=status.HTTP_201_CREATED)
async def create_workflow(data: WorkflowCreateRequest, user: CurrentUser, db: DbSession) -> WorkflowResponse:
    result = await ExecutionService(db, user.tenant_id).create(data)
    await db.commit()
    return result


@router.get("/workflows", response_model=PaginatedResponse)
async def list_workflows(
    user: CurrentUser,
    db: DbSession,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: str | None = Query(None, alias="status"),
) -> dict:
    return await ExecutionService(db, user.tenant_id).list_workflows(page, page_size, status_filter)


@router.get("/workflows/statistics")
async def workflow_statistics(user: CurrentUser, db: DbSession) -> dict:
    return await ExecutionService(db, user.tenant_id).statistics()


@router.get("/workflows/{workflow_id}", response_model=WorkflowResponse)
async def get_workflow(workflow_id: UUID, user: CurrentUser, db: DbSession) -> WorkflowResponse:
    return await ExecutionService(db, user.tenant_id).get(workflow_id)


@router.post("/workflows/{workflow_id}/cancel", response_model=WorkflowResponse)
async def cancel_workflow(workflow_id: UUID, user: CurrentUser, db: DbSession) -> WorkflowResponse:
    result = await ExecutionService(db, user.tenant_id).cancel(workflow_id)
    await db.commit()
    return result


@router.post("/workflows/{workflow_id}/retry", response_model=WorkflowResponse)
async def retry_workflow(workflow_id: UUID, user: CurrentUser, db: DbSession) -> WorkflowResponse:
    result = await ExecutionService(db, user.tenant_id).retry(workflow_id)
    await db.commit()
    return result


@router.post("/workflows/{workflow_id}/resume", response_model=WorkflowResponse)
async def resume_workflow(workflow_id: UUID, user: CurrentUser, db: DbSession) -> WorkflowResponse:
    result = await ExecutionService(db, user.tenant_id).resume(workflow_id)
    await db.commit()
    return result


@router.get("/workflows/{workflow_id}/steps", response_model=list[WorkflowStepResponse])
async def list_steps(workflow_id: UUID, user: CurrentUser, db: DbSession) -> list[WorkflowStepResponse]:
    return await ExecutionService(db, user.tenant_id).list_steps(workflow_id)


@router.get("/workflows/{workflow_id}/steps/{step_id}", response_model=WorkflowStepResponse)
async def get_step(workflow_id: UUID, step_id: UUID, user: CurrentUser, db: DbSession) -> WorkflowStepResponse:
    return await ExecutionService(db, user.tenant_id).get_step(workflow_id, step_id)
