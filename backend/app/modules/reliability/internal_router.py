"""Internal reliability ingest for ai-services."""

from fastapi import APIRouter, Depends, status

from app.api.deps import DbSession
from app.core.security.internal_auth import verify_internal_token
from app.modules.reliability.schemas import ReliabilityIngestRequest
from app.modules.reliability.service import ReliabilityService

router = APIRouter()


@router.post(
    "/reliability/events",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_internal_token)],
)
async def ingest_reliability_event(body: ReliabilityIngestRequest, db: DbSession) -> None:
    await ReliabilityService(db, body.tenant_id).ingest_event(
        event_type=body.event_type,
        call_id=body.call_id,
        payload=body.payload,
        dedup_key=body.dedup_key,
        dependency=body.dependency,
        success=body.success,
        error=body.error,
        provider=body.provider,
        category=body.category,
    )
    await db.commit()
