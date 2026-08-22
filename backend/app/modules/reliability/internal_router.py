"""Internal reliability ingest for ai-services."""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, status

from app.api.deps import DbSession
from app.core.config.settings import settings
from app.modules.reliability.schemas import ReliabilityIngestRequest
from app.modules.reliability.service import ReliabilityService

router = APIRouter()


async def verify_internal_token(
    x_internal_token: Annotated[str | None, Header()] = None,
) -> None:
    if not settings.INTERNAL_API_KEY:
        return
    if not x_internal_token or x_internal_token != settings.INTERNAL_API_KEY:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")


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
