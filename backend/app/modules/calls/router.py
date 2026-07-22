"""Call orchestration and recording."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/")
async def list_calls() -> dict[str, str]:
    return {"message": "List calls — not yet implemented"}


@router.post("/outbound")
async def initiate_outbound_call() -> dict[str, str]:
    return {"message": "Initiate outbound call — not yet implemented"}


@router.get("/{call_id}")
async def get_call(call_id: str) -> dict[str, str]:
    return {"message": f"Get call {call_id} — not yet implemented"}


@router.get("/{call_id}/transcript")
async def get_call_transcript(call_id: str) -> dict[str, str]:
    return {"message": f"Get transcript for {call_id} — not yet implemented"}


@router.get("/{call_id}/recording")
async def get_call_recording(call_id: str) -> dict[str, str]:
    return {"message": f"Get recording for {call_id} — not yet implemented"}
