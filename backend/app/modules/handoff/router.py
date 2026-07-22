"""Human agent handoff and escalation."""

from fastapi import APIRouter

router = APIRouter()


@router.post("/escalate/{call_id}")
async def escalate_to_human(call_id: str) -> dict[str, str]:
    return {"message": f"Escalate call {call_id} — not yet implemented"}


@router.get("/queue")
async def get_handoff_queue() -> dict[str, str]:
    return {"message": "Handoff queue — not yet implemented"}


@router.post("/accept/{call_id}")
async def accept_handoff(call_id: str) -> dict[str, str]:
    return {"message": f"Accept handoff for {call_id} — not yet implemented"}
