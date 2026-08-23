"""AI-service workforce routing/handoff helpers."""

from fastapi import APIRouter
from pydantic import BaseModel

from app.workforce.capabilities import detect_required_capabilities, validate_suggested_agent
from app.workforce.handoff import build_handoff_prompt, should_request_handoff
from app.providers.protocols import LLMMessage

router = APIRouter()


class RoutePreviewRequest(BaseModel):
    utterance: str
    agent_capabilities: dict[str, list[str]] = {}
    suggested_agent_id: str | None = None
    current_capabilities: list[str] | None = None


class HandoffContextRequest(BaseModel):
    summary: str | None = None
    current_intent: str | None = None
    customer_identifier: str | None = None
    previous_actions: list[str] | None = None
    messages: list[dict] | None = None


@router.post("/workforce/route-preview")
async def route_preview(body: RoutePreviewRequest) -> dict:
    detected = detect_required_capabilities(body.utterance)
    required = detected.get("required_capabilities") or []
    qualified = [
        agent_id
        for agent_id, caps in body.agent_capabilities.items()
        if not required or set(required) & {str(item).lower() for item in caps}
    ]
    selected = validate_suggested_agent(
        suggested_agent_id=body.suggested_agent_id,
        qualified_agent_ids=qualified,
    )
    if selected is None and qualified:
        selected = qualified[0]
        reason = "best_qualified"
    elif selected is not None:
        reason = "validated_suggestion"
    else:
        reason = "no_qualified_agent"
    return {
        "intent": detected.get("intent"),
        "required_capabilities": required,
        "language": detected.get("language"),
        "qualified_agent_ids": qualified,
        "selected_agent_id": selected,
        "routing_reason": reason,
        "should_handoff": should_request_handoff(
            current_capabilities=body.current_capabilities,
            required_capabilities=required,
        ),
        "rejected_suggestion": bool(
            body.suggested_agent_id and body.suggested_agent_id not in qualified
        ),
    }


@router.post("/workforce/handoff-context")
async def handoff_context(body: HandoffContextRequest) -> dict:
    messages = [
        LLMMessage(role=item.get("role") or "user", content=item.get("content") or "")
        for item in body.messages or []
    ]
    prompt = build_handoff_prompt(body.model_dump(), messages)
    return {"prompt": prompt, "includes_summary": bool(body.summary or messages)}
