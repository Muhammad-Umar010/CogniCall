"""AI-service customer planning endpoints. Execution stays on the backend."""

from fastapi import APIRouter
from pydantic import BaseModel

from app.customers.planner import classify_memory_source, compact_customer_context, next_action_plan, plan_journey
from app.execution.planner import KNOWN_TOOLS

router = APIRouter()


class JourneyPlanRequest(BaseModel):
    journey_type: str = "lead_nurture"
    objective: str | None = None
    authorized_tools: list[str] | None = None
    delay_seconds: int | None = None


class MemoryClassifyRequest(BaseModel):
    source_kind: str
    confidence: float | None = None


class NextActionRequest(BaseModel):
    context: dict


class CustomerContextRequest(BaseModel):
    context: dict


@router.post("/customers/plan-journey")
async def plan_customer_journey(body: JourneyPlanRequest) -> dict:
    plan = plan_journey(
        body.journey_type,
        objective=body.objective,
        authorized_tools=body.authorized_tools,
        delay_seconds=body.delay_seconds,
    )
    unknown = [
        step.get("tool_id")
        for step in plan["steps"]
        if step.get("tool_id") and step.get("tool_id") not in KNOWN_TOOLS
    ]
    return {**plan, "unknown_tools": unknown}


@router.post("/customers/classify-memory")
async def classify_memory(body: MemoryClassifyRequest) -> dict:
    kind, verified = classify_memory_source(body.source_kind, body.confidence)
    return {"source_kind": kind, "is_verified": verified}


@router.post("/customers/next-action")
async def customer_next_action(body: NextActionRequest) -> dict:
    return next_action_plan(body.context)


@router.post("/customers/context-prompt")
async def customer_context_prompt(body: CustomerContextRequest) -> dict:
    return {"prompt": compact_customer_context(body.context)}
