"""AI-service planning/preview endpoints. Execution stays on the backend."""

from fastapi import APIRouter
from pydantic import BaseModel

from app.execution.planner import compact_workflow_context, customer_safe_progress, should_create_workflow, validate_suggested_tools

router = APIRouter()


class PlanPreviewRequest(BaseModel):
    customer_request: str
    suggested_steps: list[dict] | None = None


@router.post("/execution/plan-preview")
async def plan_preview(body: PlanPreviewRequest) -> dict:
    validated = validate_suggested_tools(body.suggested_steps)
    return {
        "should_create": should_create_workflow(body.customer_request),
        "validated_steps": validated,
        "rejected_unknown_tools": bool(body.suggested_steps) and len(validated) < len(body.suggested_steps or []),
    }


class WorkflowContextRequest(BaseModel):
    workflow: dict


@router.post("/execution/workflow-context")
async def workflow_context(body: WorkflowContextRequest) -> dict:
    return {
        "prompt": compact_workflow_context(body.workflow),
        "messages": customer_safe_progress(body.workflow),
    }
